"""Prometheus metrics (Requirement #16)."""
from prometheus_client import Counter, Histogram

JOBS_CREATED = Counter("dubbing_jobs_created_total", "Total dubbing jobs created")
JOBS_COMPLETED = Counter("dubbing_jobs_completed_total", "Total dubbing jobs completed", ["status"])
STAGE_DURATION = Histogram(
    "dubbing_pipeline_stage_duration_seconds",
    "Duration of each pipeline stage",
    ["stage"],
)
PROVIDER_CALLS = Counter(
    "dubbing_provider_calls_total", "Calls made to AI providers", ["provider_type", "provider_name", "outcome"]
)
PROVIDER_LATENCY = Histogram(
    "dubbing_provider_latency_seconds", "Provider call latency", ["provider_type", "provider_name"]
)
