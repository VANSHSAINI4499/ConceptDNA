from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.ai_pipeline.usage_models import AiUsageEvent
from app.core.config import get_settings
from app.system_health.schemas import HealthCheckItem

_ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def check_database(db: Session) -> HealthCheckItem:
    try:
        db.execute(text("SELECT 1"))
        return HealthCheckItem(name="Database", status="operational", detail="Connection succeeded.")
    except Exception as exc:  # noqa: BLE001 - genuinely any DB failure is worth surfacing here
        return HealthCheckItem(name="Database", status="down", detail=str(exc)[:200])


def check_migrations(db: Session) -> HealthCheckItem:
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        row = db.execute(text("SELECT version_num FROM alembic_version")).first()
        current = row[0] if row else None

        config = Config(str(_ALEMBIC_INI))
        script = ScriptDirectory.from_config(config)
        head = script.get_current_head()

        if current == head:
            return HealthCheckItem(name="Migrations", status="operational", detail=f"Up to date at {current}.")
        return HealthCheckItem(
            name="Migrations", status="degraded", detail=f"DB is at {current}, latest migration is {head}."
        )
    except Exception as exc:  # noqa: BLE001
        return HealthCheckItem(name="Migrations", status="down", detail=str(exc)[:200])


def check_storage() -> HealthCheckItem:
    settings = get_settings()
    if not settings.supabase_storage_bucket:
        return HealthCheckItem(name="Storage (Supabase)", status="not_configured", detail="No bucket configured.")
    try:
        from supabase import create_client

        client = create_client(settings.supabase_url, settings.supabase_service_role_key)
        client.storage.from_(settings.supabase_storage_bucket).list()
        return HealthCheckItem(name="Storage (Supabase)", status="operational", detail=f"Bucket '{settings.supabase_storage_bucket}' reachable.")
    except Exception as exc:  # noqa: BLE001
        return HealthCheckItem(name="Storage (Supabase)", status="down", detail=str(exc)[:200])


def check_background_worker() -> HealthCheckItem:
    settings = get_settings()
    if not settings.celery_broker_url:
        return HealthCheckItem(name="Background Worker (Celery)", status="not_configured", detail="No broker configured.")
    try:
        from workers.celery_app import celery_app

        pong = celery_app.control.inspect(timeout=2.0).ping()
        if not pong:
            return HealthCheckItem(name="Background Worker (Celery)", status="down", detail="No workers responded to ping.")
        return HealthCheckItem(name="Background Worker (Celery)", status="operational", detail=f"{len(pong)} worker(s) online.")
    except Exception as exc:  # noqa: BLE001
        return HealthCheckItem(name="Background Worker (Celery)", status="down", detail=str(exc)[:200])


def check_ai_pipeline(db: Session) -> HealthCheckItem:
    """Real signal from ai_usage_events (app/ai_pipeline/gemini_router.py's
    single recording choke point) — the most recent 20 real Gemini calls
    across every stage, never a live ping (that would itself cost real
    money for a health check)."""
    recent = db.query(AiUsageEvent).order_by(AiUsageEvent.created_at.desc()).limit(20).all()
    if not recent:
        return HealthCheckItem(name="External AI API (Gemini)", status="not_configured", detail="No calls recorded yet.")
    successes = sum(1 for r in recent if r.success)
    rate = successes / len(recent)
    status = "operational" if rate >= 0.8 else "degraded" if rate > 0 else "down"
    return HealthCheckItem(
        name="External AI API (Gemini)", status=status,
        detail=f"{successes}/{len(recent)} of the last {len(recent)} real calls succeeded.",
    )


def check_error_rate(db: Session) -> HealthCheckItem:
    """Same ai_usage_events source, wider 24h window — this codebase has
    no general HTTP request-logging table, so this is honestly scoped to
    AI-pipeline call failures, not every endpoint's error rate."""
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    total = db.query(func.count(AiUsageEvent.id)).filter(AiUsageEvent.created_at >= since).scalar() or 0
    if total == 0:
        return HealthCheckItem(name="Recent Error Rate (24h, AI pipeline)", status="not_configured", detail="No calls in the last 24 hours.")
    failed = db.query(func.count(AiUsageEvent.id)).filter(
        AiUsageEvent.created_at >= since, AiUsageEvent.success.is_(False)
    ).scalar() or 0
    rate = failed / total
    status = "operational" if rate < 0.1 else "degraded" if rate < 0.5 else "down"
    return HealthCheckItem(
        name="Recent Error Rate (24h, AI pipeline)", status=status,
        detail=f"{failed}/{total} calls failed in the last 24 hours ({rate:.0%}).",
    )


def run_all_checks(db: Session) -> list[HealthCheckItem]:
    return [
        check_database(db),
        check_migrations(db),
        check_storage(),
        check_background_worker(),
        check_ai_pipeline(db),
        check_error_rate(db),
    ]
