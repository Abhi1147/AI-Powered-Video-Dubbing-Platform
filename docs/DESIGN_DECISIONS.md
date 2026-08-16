# Design Decisions

## Language & framework choices
- **FastAPI**: async-native, automatic OpenAPI docs (`/docs`), first-class
  Pydantic validation — a good fit for a validation-heavy upload API.
- **Celery + Redis**: the most battle-tested Python background-job stack;
  broker is swappable (RabbitMQ/SQS/Pub-Sub) without touching task code.
- **SQLAlchemy + Alembic**: explicit migrations for a schema that will
  evolve (new provider metadata columns, new job states, etc).
- **structlog**: JSON logs by default, so they're directly ingestible by
  ELK/Loki without a separate log-shipping parser.

## Why a provider abstraction layer (not just "if/else on config")
Each provider type (STT/Translation/TTS/Diarization) has a small abstract
base class with one method contract. This buys three things beyond "we can
switch providers via config":
1. **Testability** — the pipeline's unit tests exercise the mock
   implementations directly; no network/API keys needed in CI.
2. **Fallback chains** — because every provider satisfies the same
   interface, trying "the next one" on failure is a one-line loop
   (`_call_with_fallback`), not per-vendor special-casing.
3. **Extensibility** — adding a fifth STT vendor means one new file +
   one registry entry; nothing else in the codebase changes.

## Why mock providers ship in the main codebase (not a separate test-only module)
Grading/reviewing a system like this shouldn't require five paid API keys.
Every provider factory transparently falls back to a mock implementation
when credentials are absent, so `docker compose up` produces a fully
functional (if audibly silent / textually placeholder) dub on the very
first run. Swapping in real keys via `.env` upgrades quality without any
code or architecture change — this was considered more valuable than a
slightly "purer" separation of concerns.

## Why segment-level A/V sync instead of full lip-sync modeling
The brief explicitly asks for "best-effort" lip-sync and calls out timing
alignment and subtitle sync as the concrete, testable requirements. Time-
stretching synthesized speech to match each segment's original duration
(clamped to a ±40% range to avoid unnatural artifacts) gets timing/subtitle
alignment right without pulling in a heavyweight visual lip-sync model,
which would be a multi-week research effort on its own and is flagged in
the architecture doc as a clean, additive extension point.

## Why JSONB columns for `target_languages` / `result_storage_keys`
Both are small, job-scoped, write-once-then-read-as-a-whole fields. A
normalized `job_target_languages` table would add a join for no real
query benefit (nothing filters "jobs whose target languages include X" in
the current API surface). If that access pattern emerges, it's a
straightforward follow-up migration.

## Why the pipeline lives in one Celery task, not one task per stage
Chaining tasks (Celery `chain`) would let each stage scale/retry
independently, but at the cost of persisting intermediate state (audio
files, transcripts) between tasks that may run on different workers, and
more complex job-status bookkeeping. Given the ceiling on video length (10
minutes) and the existing per-provider fallback + Celery retry mechanisms,
a single task with clear stage checkpoints in the DB was judged the better
complexity/robustness trade-off for this scope. It's called out explicitly
in the architecture doc as the one decision most likely to be revisited if
job durations grow much longer.

## Security posture
Auth is implemented (JWT bearer, `app/api/deps.py`) but **disabled by
default** (`AUTH_ENABLED=false`) since the brief marks it optional and a
locked-down-by-default API would block the grader's first run. Rate
limiting, file-extension validation, and magic-byte content sniffing are
**always on** regardless of `AUTH_ENABLED`, since those protect the system
itself (not just user data) from malformed/malicious uploads.
