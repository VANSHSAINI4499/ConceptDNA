"""Seeds/updates the initial milestone catalog (Phase 4,
phases_of_question.md). Phase 1's audit confirmed no milestone
configuration existed anywhere before this — there is nothing to migrate
from, only a starting default to establish.

Idempotent — upserts by `sequence_order`, so it's safe to re-run after
editing the MILESTONES list below. Useful for first-time bootstrap (a
fresh/existing DB has zero milestones until this runs) and local/CI setup.

5 milestones, 180 questions / 720 marks each (real NEET format) and a
500-mark pass threshold, per the phase spec's own numbers — a reasonable
starting count, not a number pulled from any existing config (there
wasn't one). Change/extend this list and re-run to adjust; there's no
admin UI for this yet (matches this project's own precedent —
seed_plans.py notes the same gap for pricing plans).

Run from apps/api:
    python -m scripts.seed_milestones
"""

from app.core.db import SessionLocal
from app.milestones.models import MilestoneConfig

MILESTONES = [
    {"sequence_order": 1, "name": "Milestone 1", "question_count": 180, "pass_threshold": 500},
    {"sequence_order": 2, "name": "Milestone 2", "question_count": 180, "pass_threshold": 500},
    {"sequence_order": 3, "name": "Milestone 3", "question_count": 180, "pass_threshold": 500},
    {"sequence_order": 4, "name": "Milestone 4", "question_count": 180, "pass_threshold": 500},
    {"sequence_order": 5, "name": "Milestone 5", "question_count": 180, "pass_threshold": 500},
]


def main() -> None:
    db = SessionLocal()
    try:
        for data in MILESTONES:
            config = db.query(MilestoneConfig).filter_by(sequence_order=data["sequence_order"]).one_or_none()
            if config is None:
                db.add(MilestoneConfig(**data, is_active=True))
                print(f"created milestone: {data['sequence_order']} — {data['name']}")
            else:
                config.name = data["name"]
                config.question_count = data["question_count"]
                config.pass_threshold = data["pass_threshold"]
                config.is_active = True
                print(f"updated milestone: {data['sequence_order']} — {data['name']}")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()
