# API Documentation

Base URL: `http://localhost:8000/api/v1`
Interactive docs (Swagger UI): `http://localhost:8000/docs`
Interactive docs (ReDoc): `http://localhost:8000/redoc`

Auth: disabled by default (`AUTH_ENABLED=false`). When enabled, send
`Authorization: Bearer <jwt>` on every request.

All errors follow the same envelope:
```json
{ "error_code": "unsupported_format", "message": "...", "details": {} }
```

---

### `POST /upload`
Upload a video and start dubbing.

**Form fields**
| Field | Type | Required | Description |
|---|---|---|---|
| `file` | file | yes | mp4 / mov / avi / mkv, ≤ `MAX_UPLOAD_SIZE_MB`, ≤ `MAX_VIDEO_DURATION_SECONDS` |
| `target_languages` | string | yes | Comma-separated language codes, e.g. `es,fr` |
| `source_language` | string | no | Omit to auto-detect |

**Response 200**
```json
{ "job_id": "b3f1...", "status": "uploaded", "message": "Video uploaded and queued for processing" }
```
**Errors**: `400 unsupported_format`, `400 file_too_large`, `400 validation_error` (video too long).

---

### `GET /jobs/{job_id}/status`
```json
{
  "job_id": "b3f1...",
  "status": "translating",
  "current_stage": "translation",
  "progress_percent": 50,
  "retry_attempts": 0,
  "error_message": null,
  "source_language": "en",
  "target_languages": ["es", "fr"],
  "speakers": [{"label": "SPEAKER_00", "total_speaking_seconds": 42.1, "segment_count": 12}],
  "created_at": "...", "updated_at": "...", "completed_at": null
}
```
Status values: `uploaded, queued, diarizing, transcribing, translating,
synthesizing_voice, syncing_av, completed, failed, cancelled`.

---

### `GET /jobs/{job_id}/transcript`
Returns timestamped source + translated segments per speaker.

---

### `GET /jobs/{job_id}/download/video?language=es`
302-redirects to the dubbed video (signed URL for cloud storage, or a local
file route for `STORAGE_PROVIDER=local`). Only valid once `status=completed`.

### `GET /jobs/{job_id}/download/subtitles?language=es`
Same as above, for the `.srt` file.

---

### `POST /jobs/{job_id}/retry`
Only valid when `status=failed`. Re-queues the job and resets its error.

### `POST /jobs/{job_id}/cancel`
Valid unless the job is already `completed`, `failed`, or `cancelled`.
The worker checks for cancellation between pipeline stages.

---

### `GET /health`
Liveness/readiness probe target.

### `GET /metrics`
Prometheus exposition format (disable via `PROMETHEUS_METRICS_ENABLED=false`).

See `postman/VideoDubbing.postman_collection.json` for a ready-to-import
collection covering every endpoint above.
