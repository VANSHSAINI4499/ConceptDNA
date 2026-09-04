"""One-off: manually activate a plan for an existing student test account,
requested directly by the project owner for testing (not a real purchase).

Creates a real `Payment` row (gateway="manual", status="successful") so the
payments ledger stays an honest audit trail — distinguishable from a real
Razorpay transaction — then reuses app.billing.service._activate_plan for
the actual activation, the same function a real webhook calls, rather than
hand-setting profile fields and risking drift from that logic.

Deliberately does NOT send the payment-confirmation email (that would mail
a real inbox about a payment that didn't happen).

Throwaway — not meant to be a permanent script. Same pattern as the
existing _reset_student_test_password.py.
"""

import uuid

from app.auth.models import Profile
from app.billing.models import Payment
from app.billing.service import _activate_plan, get_active_plan_by_code
from app.core.db import SessionLocal

EMAIL = "tanishqs481@gmail.com"
PLAN_CODE = "pro"


def grant_access() -> None:
    db = SessionLocal()
    try:
        student = db.query(Profile).filter_by(email=EMAIL).one_or_none()
        if student is None:
            print(f"No profile found for {EMAIL}")
            return

        plan = get_active_plan_by_code(db, PLAN_CODE)

        payment = Payment(
            student_id=student.id,
            plan_id=plan.id,
            gateway="manual",
            gateway_order_id=f"manual_test_{uuid.uuid4()}",
            status="successful",
            amount_inr=plan.price_inr,
        )
        db.add(payment)
        db.flush()

        _activate_plan(db, payment)
        db.commit()

        db.refresh(student)
        print(f"Activated {plan.code!r} for {student.email}: plan_status={student.plan_status}, "
              f"expires_at={student.plan_expires_at}")
    finally:
        db.close()


if __name__ == "__main__":
    grant_access()
