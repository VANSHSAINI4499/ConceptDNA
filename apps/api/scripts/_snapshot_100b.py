"""One-off, read-only snapshot of the first 100 eligible questions'
answer-key/verification fields + AiUsageEvent count, for the cooldown
100-question validation run's before/after integrity check."""
import json
import sys

from sqlalchemy import func, text

from app.core.db import SessionLocal
from app.questions.models import Question
from app.ai_pipeline.usage_models import AiUsageEvent

db = SessionLocal()
db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
db.execute(text("SET TRANSACTION READ ONLY"))
try:
    questions = (
        db.query(Question)
        .filter(Question.status == "approved", Question.answer_key_confidence.is_not(None))
        .order_by(Question.source_page_number, Question.source_question_number, Question.id)
        .limit(100)
        .all()
    )
    snapshot = {}
    for q in questions:
        opts = sorted(q.options, key=lambda o: o.order_index)
        answer_key = (q.extra or {}).get("answer_key", {}) if q.extra else {}
        snapshot[str(q.id)] = {
            "correct_option_order_index": next((i for i, o in enumerate(opts) if o.is_correct), None),
            "options_is_correct": [o.is_correct for o in opts],
            "explanation": answer_key.get("explanation"),
            "reasoning": answer_key.get("reasoning"),
            "answer_key_confidence": q.answer_key_confidence,
            "status": q.status,
            "verification_status": q.verification_status,
            "verification_confidence": q.verification_confidence,
            "verification_version": q.verification_version,
            "verified_at": str(q.verified_at) if q.verified_at else None,
            "updated_at": str(q.updated_at),
        }
    ai_usage_count = db.query(func.count(AiUsageEvent.id)).scalar()
    out = {
        "question_ids_in_order": [str(q.id) for q in questions],
        "count": len(questions),
        "ai_usage_event_count": ai_usage_count,
        "snapshot": snapshot,
    }
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str)
    print(f"Wrote snapshot of {len(questions)} question(s), ai_usage_event_count={ai_usage_count}, to {sys.argv[1]}")
finally:
    db.rollback()
    db.close()
