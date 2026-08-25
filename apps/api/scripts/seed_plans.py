"""Seeds/updates the initial plan catalog (Phase 3 per Phase-Prompts.md).

Idempotent — upserts by `code`, so it's safe to re-run after editing the
PLANS list below to change a price/name/feature list. Useful for
first-time bootstrap (a fresh DB has no plans at all) and local/CI setup.

For ongoing changes after that — editing a price, adding a brand-new plan,
retiring one — prefer the Phase 5 admin API instead of editing this file:
GET/POST /admin/plans, PATCH /admin/plans/{code} (app/admin/router.py). No
admin UI is built on top of it yet (Phase-Prompts.md's Phase 5 didn't ask
for one), so today that means calling it directly (curl/Postman) as an
admin. Run from apps/api:

    python -m scripts.seed_plans
"""

from app.billing.models import Plan
from app.core.db import SessionLocal

PLANS = [
    {
        "code": "starter",
        "name": "Starter",
        "price_inr": 499,
        "validity_days": 30,
        "features": ["5 Full Mock Tests", "Basic performance summary", "Chapter-wise practice"],
    },
    {
        "code": "premium",
        "name": "Premium",
        "price_inr": 999,
        "validity_days": 30,
        "features": [
            "Unlimited Mock & Practice Tests",
            "Full Learning DNA analysis",
            "Recovery plan & weak-topic drills",
            "AIR Prediction with confidence range",
        ],
    },
    {
        "code": "pro",
        "name": "Pro",
        "price_inr": 1799,
        "validity_days": 30,
        "features": ["Everything in Premium", "AI Mentor Q&A", "Priority doubt support", "Downloadable reports"],
    },
]


def main() -> None:
    db = SessionLocal()
    try:
        for data in PLANS:
            plan = db.query(Plan).filter_by(code=data["code"]).one_or_none()
            if plan is None:
                db.add(Plan(**data, is_active=True))
                print(f"created plan: {data['code']}")
            else:
                plan.name = data["name"]
                plan.price_inr = data["price_inr"]
                plan.validity_days = data["validity_days"]
                plan.features = data["features"]
                plan.is_active = True
                print(f"updated plan: {data['code']}")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()
