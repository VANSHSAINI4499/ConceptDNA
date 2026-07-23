from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    supabase_url: str
    supabase_service_role_key: str
    cors_origins: list[str] = ["http://localhost:3000"]

    # --- Phase 2: ingestion pipeline ---
    # Optional so the API still boots for auth-only work before these exist.
    celery_broker_url: str = ""
    celery_result_backend: str = ""

    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = ""
    # Public base URL for served objects; empty means serve via presigned URLs.
    r2_public_base_url: str = ""

    openai_api_key: str = ""
    # Per Architecture.md: specify capability, don't hard-pin a version that
    # will be superseded. Mid-tier multimodal for high-volume extraction,
    # top tier for harder reasoning. CONFIRM BOTH before the first real run.
    openai_extraction_model: str = "gpt-5.6-terra"
    openai_reasoning_model: str = "gpt-5.6-sol"

    # Page render resolution for vision extraction. 200 DPI verified legible
    # on the sample NEET paper incl. superscripts like "m s^-2"; 150 is not
    # reliably so.
    render_dpi: int = 200

    max_upload_mb: int = 50

    def require(self, *names: str) -> None:
        """Fail loudly and specifically when a pipeline call needs config
        that was left blank, instead of surfacing an opaque SDK error."""
        missing = [n for n in names if not getattr(self, n, "")]
        if missing:
            raise RuntimeError(f"Missing required settings: {', '.join(missing)}")


@lru_cache
def get_settings() -> Settings:
    return Settings()
