# Configuration Guide

Precedence (highest to lowest): **environment variables** → **secrets
manager** (`SECRETS_PROVIDER`) → **`config/config.yaml`** → hardcoded
fallback defaults in `app/config.py`. Nothing is hardcoded elsewhere in the
codebase — every module imports `settings` from `app.config`.

## Quick start
```bash
cp config/.env.example .env
# edit .env - at minimum nothing is required; all AI providers fall back to
# mock implementations automatically when their API key is blank.
docker compose up --build
```

## Full reference

| Variable | Default | Notes |
|---|---|---|
| `MAX_UPLOAD_SIZE_MB` | 500 | Hard cap enforced during streamed upload, not just after |
| `MAX_VIDEO_DURATION_SECONDS` | 600 | Checked via `ffprobe` after upload |
| `ALLOWED_VIDEO_FORMATS` | `["mp4","mov","avi","mkv"]` | Both extension and magic-byte checked |
| `MAX_CONCURRENT_UPLOADS` | 10 | Advisory; enforce via API-layer semaphore/rate limiter or LB config |
| `MAX_CONCURRENT_PROCESSING_JOBS` | 5 | Advisory cap; enforce via worker replica count × concurrency |
| `PROCESSING_TIMEOUT_SECONDS` | 1800 | Celery soft/hard time limit per job |
| `RETRY_COUNT` | 3 | Celery task retries before a job is marked `failed` |
| `RETRY_BACKOFF_SECONDS` | 30 | Delay between retries |
| `QUEUE_MAX_LENGTH` | 1000 | Intended backpressure threshold for the upload endpoint |
| `RATE_LIMIT_PER_MINUTE` | 60 | Per-client-IP sliding window |
| `DATABASE_URL` | postgres in compose | Any SQLAlchemy-compatible URL |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | redis in compose | Swap for RabbitMQ/SQS/Pub-Sub |
| `STORAGE_PROVIDER` | `local` | `local \| s3 \| minio \| gcs \| azure` |
| `STORAGE_LOCAL_PATH` | `/data/storage` | Only used when `STORAGE_PROVIDER=local` |
| `STORAGE_S3_BUCKET` / `STORAGE_GCS_BUCKET` / `STORAGE_AZURE_CONTAINER` | — | Required for the respective backend |
| `STT_PROVIDER` | `whisper` | `whisper \| deepgram \| assemblyai` |
| `TRANSLATION_PROVIDER` | `openai` | `openai \| claude \| gemini \| deepl` |
| `TTS_PROVIDER` | `elevenlabs` | `elevenlabs \| azure \| coqui` |
| `DIARIZATION_PROVIDER` | `pyannote` | `pyannote \| mock` (mock auto-used without `HUGGINGFACE_TOKEN`) |
| `*_FALLBACK_CHAIN` | single-provider list | Ordered list tried on failure, e.g. `STT_FALLBACK_CHAIN=whisper,deepgram` |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPL_API_KEY`, `GEMINI_API_KEY`, `DEEPGRAM_API_KEY`, `ASSEMBLYAI_API_KEY`, `ELEVENLABS_API_KEY`, `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` | blank | Any left blank → that provider's factory falls back to its mock implementation |
| `AUTH_ENABLED` | `false` | Flip on + set `JWT_SECRET` for bearer-token auth |
| `SECRETS_PROVIDER` | `none` | `none \| aws` (stub for gcp/vault/azure_kv in `app/config.py::load_secrets`) |
| `PROMETHEUS_METRICS_ENABLED` | `true` | Toggles `/metrics` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | blank | Set to enable distributed tracing export |

## Using a real secrets manager
Set `SECRETS_PROVIDER=aws` and `AWS_SECRET_ID=<secret name>`; the app pulls a
JSON blob of key/value pairs from AWS Secrets Manager at boot and merges it
underneath real environment variables. See `load_secrets()` in
`app/config.py` to add GCP Secret Manager / HashiCorp Vault / Azure Key
Vault following the same contract (return a flat dict, never raise).

## Switching AI providers with zero code changes
```bash
# .env
STT_PROVIDER=deepgram
DEEPGRAM_API_KEY=sk-...
TRANSLATION_PROVIDER=claude
ANTHROPIC_API_KEY=sk-ant-...
TTS_PROVIDER=azure
AZURE_SPEECH_KEY=...
AZURE_SPEECH_REGION=eastus
```
Restart the worker container — no redeploy of application code required.
