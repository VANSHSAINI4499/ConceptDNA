import uuid

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.adaptive_engine.models import AdaptiveEngineConfig
from app.analytics import adaptive_practice as _ap

# The real shipped defaults, read directly off the module so this can
# never drift out of sync with what adaptive_practice.py actually ships —
# get_active_config_values merges an admin override JSONB blob over this,
# key by key, so a config row missing a key (e.g. saved before a new
# tunable was added) never breaks selection.
DEFAULT_VALUES = {
    "recent_attempts_window": _ap.RECENT_ATTEMPTS_WINDOW,
    "min_attempts_for_adaptive_subject": _ap.MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT,
    "min_attempts_for_topic_confidence": _ap.MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE,
    "adaptive_pool_weights": dict(_ap.ADAPTIVE_POOL_WEIGHTS),
    "baseline_pool_weights": dict(_ap.BASELINE_POOL_WEIGHTS),
    "weakness_score_weights": dict(_ap.WEAKNESS_SCORE_WEIGHTS),
    "max_weak_topics_per_set": _ap.MAX_WEAK_TOPICS_PER_SET,
    "max_recent_mistake_topics": _ap.MAX_RECENT_MISTAKE_TOPICS,
    "max_exploration_topics": _ap.MAX_EXPLORATION_TOPICS,
    "max_maintenance_topics": _ap.MAX_MAINTENANCE_TOPICS,
}


def get_active_config_values(db: Session) -> dict:
    """The dict passed as `engine_config` into
    select_adaptive_practice_questions — real shipped defaults merged
    with whatever an admin has overridden, so no active row at all (the
    common case, day one) behaves identically to before this module
    existed."""
    row = db.query(AdaptiveEngineConfig).filter_by(is_active=True).one_or_none()
    if row is None:
        return dict(DEFAULT_VALUES)
    merged = dict(DEFAULT_VALUES)
    merged.update(row.config)
    return merged


def list_config_versions(db: Session) -> list[AdaptiveEngineConfig]:
    return db.query(AdaptiveEngineConfig).order_by(AdaptiveEngineConfig.version.desc()).all()


def create_config_version(db: Session, admin_id: uuid.UUID, values: dict, notes: str | None) -> AdaptiveEngineConfig:
    db.query(AdaptiveEngineConfig).filter_by(is_active=True).update({"is_active": False})
    next_version = (db.query(func.max(AdaptiveEngineConfig.version)).scalar() or 0) + 1
    row = AdaptiveEngineConfig(version=next_version, config=values, notes=notes, is_active=True, created_by=admin_id)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
