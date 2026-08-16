"""
Central configuration module.

Design goal (Requirement #9 - Configuration Driven Architecture):
    Every tunable of the system is sourced from, in order of precedence:
      1. Environment variables (highest precedence - 12-factor style)
      2. A YAML config file (config/config.yaml, path overridable via CONFIG_FILE)
      3. Secrets manager (optional hook - see `load_secrets()`)
      4. Hardcoded defaults (lowest precedence, used only as a last resort)

No processing limits, provider names, queue names, or storage buckets are
hardcoded anywhere else in the codebase - every other module imports `settings`
from here.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import List, Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _load_yaml_defaults() -> dict:
    """Load defaults from a YAML file if present. Env vars always win."""
    path = os.getenv("CONFIG_FILE", "config/config.yaml")
    if os.path.exists(path):
        with open(path, "r") as f:
            data = yaml.safe_load(f) or {}
        # flatten one level (e.g. processing.max_upload_size_mb -> MAX_UPLOAD_SIZE_MB)
        flat = {}
        for section, values in data.items():
            if isinstance(values, dict):
                for k, v in values.items():
                    flat[k.upper()] = v
            else:
                flat[section.upper()] = values
        return flat
    return {}


def load_secrets() -> dict:
    """
    Hook for a secrets manager (AWS Secrets Manager, GCP Secret Manager,
    HashiCorp Vault, Azure Key Vault, etc).

    Kept as a pluggable function so ops teams can swap in a real client
    without touching the rest of the app. Returns a flat dict of
    UPPER_CASE keys -> values, merged on top of YAML defaults but below
    real environment variables.
    """
    provider = os.getenv("SECRETS_PROVIDER", "none").lower()
    if provider == "none":
        return {}
    if provider == "aws":
        try:
            import boto3
            import json

            client = boto3.client("secretsmanager")
            secret_id = os.environ["AWS_SECRET_ID"]
            resp = client.get_secret_value(SecretId=secret_id)
            return {k.upper(): v for k, v in json.loads(resp["SecretString"]).items()}
        except Exception:
            return {}
    # Additional providers (gcp, vault, azure_kv) can be added here following
    # the same contract: return a flat dict or {} on failure (never raise -
    # a secrets backend being unreachable should not crash app boot in dev).
    return {}


_yaml_defaults = _load_yaml_defaults()
_secret_defaults = load_secrets()
_merged_defaults = {**_yaml_defaults, **_secret_defaults}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # ---------------- App ----------------
    APP_NAME: str = "video-dubbing-platform"
    ENV: str = Field(default=_merged_defaults.get("ENV", "development"))
    LOG_LEVEL: str = Field(default=_merged_defaults.get("LOG_LEVEL", "INFO"))
    API_PREFIX: str = "/api/v1"

    # ---------------- Processing limits (Req #9) ----------------
    MAX_UPLOAD_SIZE_MB: int = Field(default=_merged_defaults.get("MAX_UPLOAD_SIZE_MB", 500))
    MAX_VIDEO_DURATION_SECONDS: int = Field(
        default=_merged_defaults.get("MAX_VIDEO_DURATION_SECONDS", 600)
    )
    ALLOWED_VIDEO_FORMATS: List[str] = Field(
        default=_merged_defaults.get("ALLOWED_VIDEO_FORMATS", ["mp4", "mov", "avi", "mkv"])
    )
    MAX_CONCURRENT_UPLOADS: int = Field(default=_merged_defaults.get("MAX_CONCURRENT_UPLOADS", 10))
    MAX_CONCURRENT_PROCESSING_JOBS: int = Field(
        default=_merged_defaults.get("MAX_CONCURRENT_PROCESSING_JOBS", 5)
    )
    PROCESSING_TIMEOUT_SECONDS: int = Field(
        default=_merged_defaults.get("PROCESSING_TIMEOUT_SECONDS", 1800)
    )
    RETRY_COUNT: int = Field(default=_merged_defaults.get("RETRY_COUNT", 3))
    RETRY_BACKOFF_SECONDS: int = Field(default=_merged_defaults.get("RETRY_BACKOFF_SECONDS", 30))
    QUEUE_MAX_LENGTH: int = Field(default=_merged_defaults.get("QUEUE_MAX_LENGTH", 1000))
    RATE_LIMIT_PER_MINUTE: int = Field(default=_merged_defaults.get("RATE_LIMIT_PER_MINUTE", 60))

    # ---------------- Database ----------------
    DATABASE_URL: str = Field(
        default=_merged_defaults.get(
            "DATABASE_URL",
            "postgresql://dubbing:dubbing@postgres:5432/dubbing",
        )
    )

    # ---------------- Queue / Broker ----------------
    CELERY_BROKER_URL: str = Field(
        default=_merged_defaults.get("CELERY_BROKER_URL", "redis://redis:6379/0")
    )
    CELERY_RESULT_BACKEND: str = Field(
        default=_merged_defaults.get("CELERY_RESULT_BACKEND", "redis://redis:6379/1")
    )

    # ---------------- Storage (Req #13) ----------------
    STORAGE_PROVIDER: str = Field(default=_merged_defaults.get("STORAGE_PROVIDER", "local"))
    STORAGE_LOCAL_PATH: str = Field(default=_merged_defaults.get("STORAGE_LOCAL_PATH", "/data/storage"))
    STORAGE_S3_BUCKET: Optional[str] = Field(default=_merged_defaults.get("STORAGE_S3_BUCKET"))
    STORAGE_GCS_BUCKET: Optional[str] = Field(default=_merged_defaults.get("STORAGE_GCS_BUCKET"))
    STORAGE_AZURE_CONTAINER: Optional[str] = Field(default=_merged_defaults.get("STORAGE_AZURE_CONTAINER"))

    # ---------------- AI provider selection (Req #10) ----------------
    STT_PROVIDER: str = Field(default=_merged_defaults.get("STT_PROVIDER", "whisper"))
    TRANSLATION_PROVIDER: str = Field(default=_merged_defaults.get("TRANSLATION_PROVIDER", "openai"))
    TTS_PROVIDER: str = Field(default=_merged_defaults.get("TTS_PROVIDER", "elevenlabs"))
    DIARIZATION_PROVIDER: str = Field(default=_merged_defaults.get("DIARIZATION_PROVIDER", "pyannote"))

    # Model fallback chain (bonus: automatic failover). Comma separated in env.
    STT_FALLBACK_CHAIN: List[str] = Field(default=_merged_defaults.get("STT_FALLBACK_CHAIN", ["whisper"]))
    TRANSLATION_FALLBACK_CHAIN: List[str] = Field(
        default=_merged_defaults.get("TRANSLATION_FALLBACK_CHAIN", ["openai"])
    )
    TTS_FALLBACK_CHAIN: List[str] = Field(default=_merged_defaults.get("TTS_FALLBACK_CHAIN", ["elevenlabs"]))

    # ---------------- Provider credentials (pulled from secrets/env only) ----------------
    OPENAI_API_KEY: Optional[str] = Field(default=_merged_defaults.get("OPENAI_API_KEY"))
    ANTHROPIC_API_KEY: Optional[str] = Field(default=_merged_defaults.get("ANTHROPIC_API_KEY"))
    DEEPL_API_KEY: Optional[str] = Field(default=_merged_defaults.get("DEEPL_API_KEY"))
    GEMINI_API_KEY: Optional[str] = Field(default=_merged_defaults.get("GEMINI_API_KEY"))
    DEEPGRAM_API_KEY: Optional[str] = Field(default=_merged_defaults.get("DEEPGRAM_API_KEY"))
    ASSEMBLYAI_API_KEY: Optional[str] = Field(default=_merged_defaults.get("ASSEMBLYAI_API_KEY"))
    ELEVENLABS_API_KEY: Optional[str] = Field(default=_merged_defaults.get("ELEVENLABS_API_KEY"))
    AZURE_SPEECH_KEY: Optional[str] = Field(default=_merged_defaults.get("AZURE_SPEECH_KEY"))
    AZURE_SPEECH_REGION: Optional[str] = Field(default=_merged_defaults.get("AZURE_SPEECH_REGION"))

    # ---------------- Observability ----------------
    OTEL_EXPORTER_OTLP_ENDPOINT: Optional[str] = Field(
        default=_merged_defaults.get("OTEL_EXPORTER_OTLP_ENDPOINT")
    )
    PROMETHEUS_METRICS_ENABLED: bool = Field(
        default=_merged_defaults.get("PROMETHEUS_METRICS_ENABLED", True)
    )

    # ---------------- Security ----------------
    AUTH_ENABLED: bool = Field(default=_merged_defaults.get("AUTH_ENABLED", False))
    JWT_SECRET: str = Field(default=_merged_defaults.get("JWT_SECRET", "change-me-in-production"))
    JWT_ALGORITHM: str = Field(default=_merged_defaults.get("JWT_ALGORITHM", "HS256"))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
