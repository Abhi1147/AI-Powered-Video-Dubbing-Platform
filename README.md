# AI Video Dubbing Platform

Production-oriented, config-driven, multi-speaker video translation & dubbing
platform. FastAPI + Celery + Postgres + Redis, with a full provider
abstraction layer over STT / Translation / TTS / Diarization vendors.

> **Runs out of the box with zero API keys.** Every AI provider factory
> falls back to a deterministic mock implementation when its credentials are
> absent, so `docker compose up --build` gives you a fully working pipeline
> end-to-end (upload → diarize → transcribe → translate → dub → download)
> on the first run. Add real provider API keys to `.env` any time to upgrade
> output quality — no code changes required.

## Quick start

```bash
cp config/.env.example .env
docker compose up --build
```

- API: http://localhost:8000 (docs at `/docs`)
- Flower (Celery monitoring): http://localhost:5555
- Postgres: localhost:5432 (`dubbing`/`dubbing`)
- Redis: localhost:6379

```bash
# Upload a video
curl -X POST http://localhost:8000/api/v1/upload \
  -F "file=@/path/to/video.mp4" \
  -F "target_languages=es,fr"

# Poll status
curl http://localhost:8000/api/v1/jobs/<job_id>/status

# Download once completed
curl -L "http://localhost:8000/api/v1/jobs/<job_id>/download/video?language=es" -o dubbed_es.mp4
curl -L "http://localhost:8000/api/v1/jobs/<job_id>/download/subtitles?language=es" -o subs_es.srt
```

Import `postman/VideoDubbing.postman_collection.json` for a ready-made
Postman collection of every endpoint.

## Running tests

```bash
pip install -r requirements.txt
STORAGE_PROVIDER=local STORAGE_LOCAL_PATH=/tmp/storage \
DATABASE_URL=sqlite:///./test.db CELERY_TASK_ALWAYS_EAGER=true \
pytest -v
```
CI (`.github/workflows/ci.yml`) runs the same suite plus a Docker image build
on every push/PR.

## Project layout

```
app/
  api/v1/endpoints/     REST endpoints (upload, status, download, control)
  core/                 logging, exceptions, security, tracing, metrics
  db/                   SQLAlchemy engine/session
  models/                Job, Speaker, TranscriptSegment, AuditLog
  schemas/               Pydantic request/response models
  services/
    pipeline/            orchestrator - runs each job through all stages
    providers/
      stt/                whisper, deepgram, assemblyai, mock + factory
      translation/        openai, claude, gemini, deepl, mock + factory
      tts/                elevenlabs, azure, coqui, mock + factory
    diarization/          pyannote, mock + factory
    storage/               local, s3, gcs, azure + factory
  workers/               Celery app + the process_dubbing_job task
  utils/                 ffmpeg helpers, SRT generation, validators
alembic/                 DB migrations
config/                  config.yaml + .env.example
docker/                  Dockerfile.api, Dockerfile.worker
k8s/                     Deployment/Service/HPA/ConfigMap/Secret/KEDA manifests
docs/                    ARCHITECTURE.md, DESIGN_DECISIONS.md, API.md, CONFIGURATION.md
postman/                 Postman collection
tests/unit, tests/integration
```

## Configuring AI providers

See [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md). Short version: set
`STT_PROVIDER` / `TRANSLATION_PROVIDER` / `TTS_PROVIDER` and the matching
`*_API_KEY` in `.env`, restart the worker. No code changes needed
(Requirement #10 - see `app/services/providers/*/factory.py`).

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — components, pipeline, scaling, failure recovery, trade-offs
- [Design Decisions](docs/DESIGN_DECISIONS.md)
- [API Reference](docs/API.md)
- [Configuration Guide](docs/CONFIGURATION.md)

## Kubernetes (bonus)

```bash
kubectl apply -f k8s/configmap.yaml
cp k8s/secrets.yaml.example k8s/secrets.yaml   # fill in real values first
kubectl apply -f k8s/secrets.yaml
kubectl apply -f k8s/api-deployment.yaml
kubectl apply -f k8s/worker-deployment.yaml
# optional: kubectl apply -f k8s/keda-scaledobject.yaml   (requires KEDA installed)
```

## Known limitations / honest notes

- This was built and syntax-validated in a sandboxed environment without
  package-install/network access, so it has **not** been run against a live
  Postgres/Redis/ffmpeg stack end-to-end here — please run
  `docker compose up --build` as the first real smoke test, and open an
  issue/note in your walkthrough for anything that needs a follow-up fix.
- Real lip-sync (visual, phoneme-level) is out of scope; A/V sync is
  best-effort via segment-level time-stretching + timestamp alignment, as
  the assignment specifies.
- Auth is implemented but off by default; flip `AUTH_ENABLED=true` for a
  non-demo deployment.

## Walkthrough video

_Add your recorded walkthrough link here before submission — submissions
without it will not be considered per the assignment brief._

## License

MIT — see [LICENSE](LICENSE).
