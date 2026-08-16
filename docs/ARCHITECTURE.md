# Architecture Document — Video Dubbing Platform

## 1. High-Level Architecture

```
                                   ┌─────────────────────┐
                                   │   Client / Postman   │
                                   └──────────┬───────────┘
                                              │ REST (multipart upload, status, retry, download)
                                              ▼
                                   ┌─────────────────────┐
                                   │   FastAPI (API pods)  │  stateless, horizontally scaled
                                   │  - upload/validation   │
                                   │  - status/transcript   │
                                   │  - retry/cancel        │
                                   │  - /metrics /health    │
                                   └──────────┬───────────┘
                     writes job row│          │ enqueues task            reads job/status
                                   ▼          ▼
                         ┌──────────────┐  ┌────────────┐
                         │  PostgreSQL   │  │Redis (broker│
                         │ jobs/speakers/│  │ + result    │
                         │ transcripts/  │  │  backend)   │
                         │ audit_logs    │  └─────┬──────┘
                         └──────┬────────┘        │ pulls tasks
                                │ reads/writes     ▼
                                │           ┌─────────────────────────┐
                                └───────────┤   Celery Workers (N)     │
                                            │  stateless, autoscaled   │
                                            │  Pipeline per job:       │
                                            │  extract audio           │
                                            │  → diarize                │
                                            │  → transcribe (STT)       │
                                            │  → translate               │
                                            │  → synthesize voice (TTS)  │
                                            │  → time-align + mux        │
                                            │  → generate SRT            │
                                            └──────────┬───────────────┘
                                                       │ uploads/downloads objects
                                                       ▼
                                          ┌─────────────────────────┐
                                          │   Object Storage          │
                                          │  local | S3 | GCS | Azure │
                                          │  | MinIO (config-driven)  │
                                          └───────────────────────────┘

                     Cross-cutting: structured logs (stdout/JSON) → ELK/Loki
                                    Prometheus /metrics → Grafana
                                    OpenTelemetry traces → OTLP collector → Jaeger/Tempo
```

**Why this shape:** the API tier and worker tier are split and both stateless,
so they scale independently along different axes — API pods scale with
*request* volume (uploads, status polling), worker pods scale with *queue
depth* (actual video processing load, which is the expensive part). Neither
tier holds in-memory job state; everything durable lives in Postgres, and
large binary artifacts live in object storage, never in the database.

## 2. Component Interactions

1. Client `POST /api/v1/upload` with a video file + target language(s).
2. API validates extension, magic bytes, size, and duration (Req #1, #17)
   before ever touching the queue — bad uploads never reach a worker.
3. API uploads the source video to the configured storage backend, creates a
   `Job` row (status=`uploaded`), writes an audit log entry, and enqueues a
   Celery task (`process_dubbing_job`) with just the `job_id`.
4. A worker picks up the task, downloads the source video, and runs the
   `PipelineOrchestrator` (`app/services/pipeline/orchestrator.py`) through
   its stages, updating `Job.status` / `current_stage` / `progress_percent`
   after each stage so `GET /jobs/{id}/status` always reflects live progress.
5. Each pipeline stage calls out to a **provider abstraction** (STT /
   Translation / TTS / Diarization) resolved from configuration, never a
   concrete vendor SDK directly.
6. On completion, dubbed videos + SRT files per target language are uploaded
   to storage and their keys stored on the `Job` row; transcript segments are
   persisted to Postgres for `GET /jobs/{id}/transcript`.
7. On failure, the task raises through a bounded retry policy (Celery retry +
   `RETRY_COUNT`) before marking the job `failed`, with the error persisted
   and logged.

## 3. Processing Pipeline (Requirements #2–#7)

| Stage | What happens | Preserves |
|---|---|---|
| Audio extraction | `ffmpeg` pulls a mono 16kHz WAV track from the source video | — |
| Diarization | Speaker turns detected (pyannote.audio, or a deterministic mock in dev/CI) | Speaker identity/timeline |
| Transcription | STT provider transcribes, then ASR segments are aligned to the diarized speaker turns by maximal time-overlap | Speaker↔text mapping |
| Translation | Full-conversation-context translation (whole segment list sent to the LLM/API in one call, not line-by-line) so tone/flow survive across turns | Context, tone, conversation flow |
| Voice synthesis | Each speaker gets a (cloned, where the provider supports it) voice id; each segment is synthesized against that voice | Speaker identity, voice consistency |
| A/V sync | Synthesized clips are time-stretched (`ffmpeg atempo`, clamped to ±40% to avoid unnatural pitch) toward the original segment duration, then padded/trimmed to an exact match before concatenation | Timing alignment, best-effort lip-sync |
| Mux | Dubbed audio track replaces the original audio; video stream is stream-copied untouched | Video quality unchanged |
| Output | Dubbed MP4 + SRT (per target language) + transcript rows + structured logs | Subtitle sync |

## 4. AI Model Selection Strategy (Requirement #10)

Every AI capability is behind an abstract base class
(`BaseSTTProvider`, `BaseTranslationProvider`, `BaseTTSProvider`,
`BaseDiarizer`) with one concrete implementation per vendor plus a `mock`
implementation. A **factory** per capability
(`app/services/providers/*/factory.py`) reads the provider name from
`settings` (env var / YAML / secrets manager) and instantiates the right
class — application/pipeline code never imports a vendor SDK directly.

* Switching providers is a one-line config change (`STT_PROVIDER=deepgram`),
  no code change, no redeploy of business logic.
* If a provider is selected but its API key is absent, the factory logs a
  warning and **falls back to the mock implementation** rather than crashing
  — this is what lets the whole system boot and run end-to-end in local dev
  or CI with zero external credentials.
* **Model fallback chain (bonus):** `STT_FALLBACK_CHAIN` /
  `TRANSLATION_FALLBACK_CHAIN` / `TTS_FALLBACK_CHAIN` are ordered lists; the
  orchestrator's `_call_with_fallback()` helper tries each provider in turn
  and only raises once all have failed, with per-attempt Prometheus counters
  (`dubbing_provider_calls_total{outcome=...}`) so failover is observable.
* **Cost-aware routing (bonus, not implemented, straightforward to add):**
  the factory function is the natural extension point — e.g. route jobs with
  >N speakers or >N minutes to a cheaper/faster STT provider by inspecting
  `Job` fields before calling `get_stt_provider()`.

## 5. Queue Architecture (Requirement #11)

* **Broker:** Redis (swap `CELERY_BROKER_URL` for RabbitMQ/SQS/Pub-Sub —
  Celery supports all four as a broker transport with no application code
  changes).
* **Task:** one Celery task per job (`process_dubbing_job`), idempotent
  enough to retry (checks `job.status == CANCELLED` and short-circuits;
  DB writes are upserts on the same `job_id`).
* `task_acks_late=True` + `task_reject_on_worker_lost=True`: if a worker pod
  is killed mid-job (e.g. during a rolling deploy or spot-instance
  reclamation), the task is redelivered to another worker rather than lost.
* `worker_prefetch_multiplier=1`: long-running video jobs are dispatched one
  at a time per worker slot, so a worker doesn't hoard several jobs while
  they queue behind one slow job.
* Queue depth (`LLEN dubbing_jobs` in Redis, or the Celery/Flower API) is the
  primary autoscaling signal for workers — see §6.

## 6. Scaling Strategy (Requirement #12)

| Load | API tier | Worker tier | Notes |
|---|---|---|---|
| 5 videos concurrently | 2 API replicas (floor) | 2–4 worker replicas | Fits comfortably on a single small node pool; local/MinIO storage is fine for a pilot. |
| 500 videos concurrently | HPA scales API 2→10 on CPU | HPA/KEDA scales workers 2→~50-100 based on Redis queue length, not CPU (workers are I/O-bound waiting on provider APIs) | Move storage to S3/GCS/Azure; Postgres read replica optional; provider-side rate limits become the real bottleneck — this is where the fallback chain and per-provider concurrency caps matter. |
| 5,000 videos concurrently | API scales similarly (requests are cheap) | Workers scale to the cluster's max node budget; queue naturally buffers backlog beyond that (bounded by `QUEUE_MAX_LENGTH`, with 429s on new uploads once the queue is full) | Multi-region worker pools pulling from a shared queue; GPU node pool for local Whisper/Coqui/pyannote to control unit cost at that volume; consider batching/priority queues so short jobs aren't starved behind long ones. |

Key scaling properties that make this work:
* **Both tiers are stateless** — any pod can pick up any request/task; no
  sticky sessions, no in-memory job state.
* **Queue-based decoupling** — a burst of uploads doesn't overwhelm workers;
  it just grows the backlog, and the API keeps accepting/rejecting based on
  `QUEUE_MAX_LENGTH` rather than falling over.
* **Container orchestration** — Kubernetes manifests (`k8s/`) define
  `Deployment` + `HorizontalPodAutoscaler` for both tiers, plus an example
  KEDA `ScaledObject` that scales workers directly off Redis list length
  (a truer signal than CPU for I/O-bound worker pods).

## 7. Storage Design (Requirement #13)

`BaseStorage` abstracts `upload/download/get_url/delete/exists`; concrete
backends: `LocalStorage` (dev default, bind-mounted volume), `S3Storage`
(also used for MinIO — same S3 API), `GCSStorage`, `AzureBlobStorage`.
Object key convention: `jobs/{job_id}/{artifact}`, e.g.
`jobs/<uuid>/source.mp4`, `jobs/<uuid>/dubbed_es.mp4`,
`jobs/<uuid>/subs_es.srt`. The `Job.result_storage_keys` JSONB column maps
target language → artifact key, so lookups don't require listing the bucket.

## 8. Database Design (Requirement #14)

PostgreSQL, four tables (see `alembic/versions/0001_initial_schema.py`):
`jobs` (status machine + progress + provider-used audit trail),
`speakers` (per-job diarization summary), `transcript_segments`
(source + translated text per timestamped speaker turn), `audit_logs`
(append-only event trail: created/retried/cancelled/failed). JSONB columns
(`target_languages`, `result_storage_keys`) avoid extra join tables for
small, job-scoped lists/maps while keeping them queryable.

## 9. Failure Recovery (Requirement #15)

* **Upload-time validation** rejects bad input before it ever reaches a
  worker (wrong extension, spoofed magic bytes, oversized file, too-long
  video).
* **Per-provider fallback chains** absorb a single vendor outage/timeout
  without failing the job (STT/Translation/TTS each independently).
* **Celery retry with backoff** (`RETRY_COUNT`, `RETRY_BACKOFF_SECONDS`)
  handles transient failures (network blips, momentary provider 5xx).
* **`task_acks_late` + `task_reject_on_worker_lost`** recovers jobs whose
  worker pod died mid-processing.
* Every failure is written to `Job.error_message` and `audit_logs`, and the
  `POST /jobs/{id}/retry` endpoint lets an operator (or the client) resume a
  permanently-failed job after fixing the underlying issue (e.g. adding a
  missing API key).
* `POST /jobs/{id}/cancel` sets status to `cancelled`; the worker checks this
  at stage boundaries and exits early rather than burning further compute or
  provider spend on a job the user no longer wants.

## 10. Deployment Strategy (Requirement #18, bonus K8s/CI/CD)

* **Docker Compose** (`docker-compose.yml`) is the baseline: Postgres, Redis,
  API, 2x worker replicas, Flower (Celery monitoring UI). `docker compose up
  --build` gets a fully working stack with mock AI providers with zero
  external credentials.
* **Kubernetes** (`k8s/`): `Deployment` + `Service` + `HorizontalPodAutoscaler`
  for API and worker tiers, a `ConfigMap` for non-secret config, a
  `Secret` template for credentials, and an example KEDA `ScaledObject`.
* **CI/CD** (`.github/workflows/ci.yml`): lint → unit/integration tests
  (SQLite + Celery eager mode, so no external services needed in CI) → build
  both Docker images. A real deployment pipeline would add: push to a
  registry, then `kubectl apply`/Helm/Argo CD rollout, gated on the test job.

## 11. Design Trade-offs

* **Mock providers as first-class citizens, not just test doubles** — this
  was a deliberate choice so the *entire* system (upload → pipeline →
  dubbed output → download) is runnable and demoable with `docker compose
  up` and zero API keys. The trade-off is a bit of extra code (one mock per
  provider type); the payoff is that reviewers/graders don't need five paid
  API keys to see the architecture actually work end-to-end.
* **Segment-level time-stretching for A/V sync** instead of a full
  phoneme-level lip-sync model — genuinely "best effort" as the brief asks
  for. A production system chasing tighter lip-sync would integrate a
  dedicated model (e.g. Wav2Lip-style) as a later pipeline stage; the
  orchestrator is structured so that's an additive stage, not a rewrite.
* **One transcript row per source segment, single "primary" target language
  persisted to Postgres**, with all per-language text still fully available
  via the generated SRT/video artifacts in storage. This avoids an
  N-languages × M-segments join table for a field (`translated_text`) that's
  mostly consumed as a whole file, not queried per-row across languages.
* **Redis as the default broker** over RabbitMQ/SQS/Kafka for simplicity in
  the reference deployment; Celery's broker abstraction makes this a config
  change, not an architecture change, so the choice isn't load-bearing.
* **Synchronous per-stage pipeline inside one Celery task**, rather than one
  task per stage chained via Celery canvas (`chain`/`chord`). This keeps job
  state transitions simple and centralized in the orchestrator, at the cost
  of a single worker owning a job for its full duration (mitigated by
  `task_acks_late` for recovery, and by workers scaling on queue depth so
  this doesn't become a bottleneck).
