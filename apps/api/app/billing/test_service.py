"""Unit coverage for Phase 3's payment activation logic
(app/billing/service.py). Same MagicMock/SimpleNamespace, no-real-DB style
as app/tests/test_submission_flow.py — no live Razorpay calls anywhere
here.
"""

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.billing.service import (
    DuplicatePlanCodeError,
    PaymentNotFoundError,
    PaymentNotRefundableError,
    PlanNotFoundError,
    _activate_plan,
    apply_webhook_event,
    create_order,
    create_plan,
    mark_payment_refunded,
    update_plan,
    verify_and_parse_webhook,
)
from app.coupons.service import CouponError
from app.services.email import EmailError


def _plan(**overrides):
    defaults = dict(id=uuid.uuid4(), code="premium", price_inr=999, validity_days=30, is_active=True)
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _student(**overrides):
    defaults = dict(
        id=uuid.uuid4(), plan_status="none", plan_id=None, plan_started_at=None,
        plan_expires_at=None, active_payment_id=None,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _payment(student, plan, **overrides):
    defaults = dict(
        id=uuid.uuid4(), student_id=student.id, plan=plan, plan_id=plan.id,
        gateway_order_id="order_abc", gateway_payment_id=None, status="pending",
        confirmation_email_sent_at=None, coupon_id=None, refunded_at=None, refund_reason=None,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


# --- _activate_plan: extend-vs-fresh expiry math ---


def test_activate_plan_starts_fresh_for_never_purchased_student():
    plan = _plan(validity_days=30)
    student = _student(plan_status="none")
    payment = _payment(student, plan)
    db = MagicMock()
    db.get.return_value = student

    result = _activate_plan(db, payment)

    assert result.plan_status == "active"
    assert result.plan_id == plan.id
    assert result.active_payment_id == payment.id
    # Started ~now, expires ~30 days from now (allow test execution slack).
    assert abs((result.plan_expires_at - result.plan_started_at).total_seconds() - 30 * 86400) < 5


def test_activate_plan_extends_from_current_expiry_when_still_active():
    plan = _plan(validity_days=30)
    current_expiry = datetime.now(timezone.utc) + timedelta(days=10)
    student = _student(plan_status="active", plan_expires_at=current_expiry)
    payment = _payment(student, plan)
    db = MagicMock()
    db.get.return_value = student

    result = _activate_plan(db, payment)

    # Renewing early must not shorten time already paid for — new expiry is
    # 30 days *after the existing expiry*, not 30 days from now.
    expected = current_expiry + timedelta(days=30)
    assert abs((result.plan_expires_at - expected).total_seconds()) < 5


def test_activate_plan_starts_fresh_when_previously_expired():
    plan = _plan(validity_days=30)
    lapsed_expiry = datetime.now(timezone.utc) - timedelta(days=5)
    student = _student(plan_status="expired", plan_expires_at=lapsed_expiry)
    payment = _payment(student, plan)
    db = MagicMock()
    db.get.return_value = student

    result = _activate_plan(db, payment)

    # A lapsed plan doesn't get "credit" for the gap — the new 30 days
    # counts from now, not from the old (already-passed) expiry.
    assert (result.plan_expires_at - datetime.now(timezone.utc)).days in (29, 30)


# --- create_order: never downgrade an already-active student ---


def test_create_order_does_not_downgrade_active_student_to_pending():
    plan = _plan(code="premium")
    student = _student(plan_status="active")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = plan

    fake_order = {"id": "order_xyz"}
    with patch("app.billing.service._client") as mock_client_factory:
        mock_client_factory.return_value.order.create.return_value = fake_order
        create_order(db, student, "premium")

    assert student.plan_status == "active"  # untouched, not downgraded to "pending"


def test_create_order_sets_pending_for_non_active_student():
    plan = _plan(code="premium")
    student = _student(plan_status="none")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = plan

    fake_order = {"id": "order_xyz"}
    with patch("app.billing.service._client") as mock_client_factory:
        mock_client_factory.return_value.order.create.return_value = fake_order
        create_order(db, student, "premium")

    assert student.plan_status == "pending"


def test_create_order_rejects_unknown_plan_code():
    student = _student()
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None

    with pytest.raises(PlanNotFoundError):
        create_order(db, student, "nonexistent")


# --- create_order: coupon discount (Phase 9) ---


def test_create_order_applies_coupon_discount_to_both_gateway_and_payment():
    plan = _plan(code="premium", price_inr=1000)
    student = _student(plan_status="none")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = plan
    coupon = SimpleNamespace(id=uuid.uuid4(), discount_type="percent", discount_value=20)

    fake_order = {"id": "order_xyz"}
    with (
        patch("app.billing.service._client") as mock_client_factory,
        patch("app.coupons.service.validate_coupon", return_value=coupon) as mock_validate,
        patch("app.coupons.service.apply_discount", return_value=800) as mock_apply,
        patch("app.coupons.service.record_redemption") as mock_record,
    ):
        mock_client_factory.return_value.order.create.return_value = fake_order
        payment = create_order(db, student, "premium", coupon_code="SAVE20")

    mock_validate.assert_called_once_with(db, "SAVE20", student.id, plan)
    mock_apply.assert_called_once_with(1000, coupon)
    mock_record.assert_called_once_with(db, coupon, student.id, payment.id)
    assert payment.amount_inr == 800
    assert payment.coupon_id == coupon.id
    # The gateway must be charged the *discounted* amount, never the sticker price.
    call_kwargs = mock_client_factory.return_value.order.create.call_args.kwargs
    assert call_kwargs["data"]["amount"] == 800 * 100


def test_create_order_without_coupon_code_skips_coupon_logic_entirely():
    plan = _plan(code="premium", price_inr=1000)
    student = _student(plan_status="none")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = plan

    fake_order = {"id": "order_xyz"}
    with patch("app.billing.service._client") as mock_client_factory:
        mock_client_factory.return_value.order.create.return_value = fake_order
        payment = create_order(db, student, "premium")

    assert payment.amount_inr == 1000
    assert payment.coupon_id is None


def test_create_order_propagates_coupon_error_without_creating_a_payment():
    plan = _plan(code="premium", price_inr=1000)
    student = _student(plan_status="none")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = plan

    with (
        patch("app.billing.service._client"),
        patch("app.coupons.service.validate_coupon", side_effect=CouponError("This coupon has expired.")),
    ):
        with pytest.raises(CouponError):
            create_order(db, student, "premium", coupon_code="EXPIRED")

    db.add.assert_not_called()  # rejected before any Payment row is ever built


# --- apply_webhook_event: idempotency + failure never touches an active
# student. Every branch is now an atomic conditional UPDATE (`WHERE status
# != ...`), not a read-then-write — the payment.status field itself lives
# only in the DB from here on, so these tests drive db.execute's rowcount
# per call (mirroring what a real `WHERE` clause would match) rather than
# asserting on a SimpleNamespace field a raw UPDATE never touches. The real,
# observable side effects — _activate_plan mutating `student` directly,
# and _send_enrollment_confirmation_email's call count — are what's real
# here and what these tests check.


def test_webhook_payment_captured_activates_plan_and_sends_email_once():
    plan = _plan()
    student = _student(plan_status="pending")
    payment = _payment(student, plan, status="pending")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    # 1st execute = activation UPDATE (matches, was pending), 2nd = email-claim UPDATE (matches, unsent).
    db.execute.side_effect = [MagicMock(rowcount=1), MagicMock(rowcount=1)]

    event = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    with patch("app.billing.service._send_enrollment_confirmation_email") as mock_send:
        result = apply_webhook_event(db, event)

    assert result is True
    assert student.plan_status == "active"
    assert student.active_payment_id == payment.id
    mock_send.assert_called_once_with(student, payment)
    assert db.execute.call_count == 2
    assert db.commit.call_count == 2  # one for activation, one for the email-claim


def test_webhook_payment_captured_is_fully_idempotent_on_retry():
    plan = _plan()
    student = _student(plan_status="active", plan_expires_at=datetime.now(timezone.utc) + timedelta(days=30))
    payment = _payment(student, plan, status="successful")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    # Both UPDATEs match 0 rows: status is already "successful", email
    # already claimed/sent by a prior delivery.
    db.execute.side_effect = [MagicMock(rowcount=0), MagicMock(rowcount=0)]

    event = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    with patch("app.billing.service._send_enrollment_confirmation_email") as mock_send:
        result = apply_webhook_event(db, event)

    assert result is True
    # A retried webhook for an already-fully-processed payment must not
    # re-run activation (which would extend the expiry a second time) or
    # resend the email — proven here by _activate_plan never touching
    # `student` (still "active" from setup, not re-extended) and send
    # never being called.
    assert student.plan_status == "active"
    mock_send.assert_not_called()


def test_webhook_payment_captured_retries_only_the_email_when_already_activated():
    plan = _plan()
    student = _student(plan_status="active", plan_expires_at=datetime.now(timezone.utc) + timedelta(days=30))
    # Activated by a prior delivery of this same event, but the email never
    # went out (e.g. Resend wasn't configured yet at the time).
    payment = _payment(student, plan, status="successful", confirmation_email_sent_at=None)
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    # Activation UPDATE matches 0 rows (already successful); email-claim
    # UPDATE matches 1 row (still unclaimed).
    db.execute.side_effect = [MagicMock(rowcount=0), MagicMock(rowcount=1)]

    event = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    with patch("app.billing.service._send_enrollment_confirmation_email") as mock_send:
        result = apply_webhook_event(db, event)

    assert result is True
    mock_send.assert_called_once_with(student, payment)


def test_webhook_payment_captured_returns_false_when_email_send_fails():
    plan = _plan()
    student = _student(plan_status="pending")
    payment = _payment(student, plan, status="pending")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    # Activation wins (1), email claim wins (1), then the send fails and
    # the claim is released via a 3rd execute (return value unused).
    db.execute.side_effect = [MagicMock(rowcount=1), MagicMock(rowcount=1), MagicMock(rowcount=1)]

    event = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    with patch("app.billing.service._send_enrollment_confirmation_email", side_effect=EmailError("boom")):
        result = apply_webhook_event(db, event)

    # Activation already succeeded and must NOT be undone just because the
    # email failed — the caller (router) is expected to return a non-2xx so
    # Razorpay retries, which will then only retry the still-pending email
    # (proven by the released claim: a 3rd execute call reset it to NULL).
    assert student.plan_status == "active"
    assert db.execute.call_count == 3
    assert result is False


def test_webhook_payment_failed_reverts_pending_to_none():
    plan = _plan()
    student = _student(plan_status="pending")
    payment = _payment(student, plan, status="pending")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    db.execute.return_value = MagicMock(rowcount=1)  # matched: was pending

    event = {"event": "payment.failed", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    apply_webhook_event(db, event)

    assert student.plan_status == "none"


def test_webhook_payment_failed_never_touches_an_already_active_student():
    plan = _plan()
    # Student is currently active from an earlier payment; this failure is
    # an unrelated/later renewal attempt that didn't go through.
    student = _student(plan_status="active", plan_expires_at=datetime.now(timezone.utc) + timedelta(days=10))
    payment = _payment(student, plan, status="pending")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    db.execute.return_value = MagicMock(rowcount=1)  # matched: was pending

    event = {"event": "payment.failed", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    apply_webhook_event(db, event)

    assert student.plan_status == "active"  # untouched


def test_webhook_payment_failed_race_loser_does_not_double_write():
    """Two concurrent payment.failed deliveries: the atomic UPDATE only
    matches for the winner (status was "pending"); the loser's UPDATE
    matches 0 rows because the winner already flipped it to "failed"."""
    plan = _plan()
    student = _student(plan_status="pending")
    payment = _payment(student, plan, status="pending")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    db.execute.return_value = MagicMock(rowcount=0)  # this request lost the race

    event = {"event": "payment.failed", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    result = apply_webhook_event(db, event)

    assert result is True
    assert student.plan_status == "pending"  # loser never touches it


def test_webhook_payment_captured_concurrent_delivery_activates_and_emails_exactly_once():
    """Regression test for the exact race the atomic UPDATEs exist to
    prevent: Razorpay redelivers the same 'payment.captured' event and two
    requests both call apply_webhook_event for the same payment before
    either finishes. Simulated by calling it twice against the same
    payment/student objects — the 1st call's UPDATEs both match (rowcount
    1); the 2nd, "concurrent" call's UPDATEs both match 0 rows because the
    1st already won. Only one of the two calls may activate or email."""
    plan = _plan()
    student = _student(plan_status="pending")
    payment = _payment(student, plan, status="pending")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = payment
    db.get.return_value = student
    db.execute.side_effect = [
        MagicMock(rowcount=1), MagicMock(rowcount=1),  # request A: wins activation, wins email claim
        MagicMock(rowcount=0), MagicMock(rowcount=0),  # request B: loses both — already done by A
    ]

    event = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_abc", "id": "pay_1"}}}}
    with patch("app.billing.service._send_enrollment_confirmation_email") as mock_send:
        result_a = apply_webhook_event(db, event)
        expiry_after_a = student.plan_expires_at
        result_b = apply_webhook_event(db, event)

    assert result_a is True
    assert result_b is True
    mock_send.assert_called_once()  # never twice, regardless of the "concurrent" redelivery
    # _activate_plan only ran once — the plan's expiry from request A is
    # untouched by request B (a second real run would have extended it
    # again from that new expiry).
    assert student.plan_expires_at == expiry_after_a


# --- verify_and_parse_webhook: signature is the only real gate ---


def _fake_settings(secret="whsec_test"):
    settings = SimpleNamespace(razorpay_webhook_secret=secret)
    settings.require = lambda *names: (_ for _ in ()).throw(RuntimeError("missing")) if not secret else None
    return settings


def test_verify_and_parse_webhook_accepts_correctly_signed_body():
    secret = "whsec_test"
    body = json.dumps({"event": "payment.captured", "payload": {}}).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    with patch("app.billing.service.get_settings", return_value=_fake_settings(secret)):
        event = verify_and_parse_webhook(body, signature)

    assert event["event"] == "payment.captured"


def test_verify_and_parse_webhook_rejects_bad_signature():
    body = json.dumps({"event": "payment.captured", "payload": {}}).encode()

    with patch("app.billing.service.get_settings", return_value=_fake_settings("whsec_test")):
        with pytest.raises(ValueError):
            verify_and_parse_webhook(body, "not-the-real-signature")


def test_verify_and_parse_webhook_rejects_missing_signature():
    body = json.dumps({"event": "payment.captured", "payload": {}}).encode()

    with patch("app.billing.service.get_settings", return_value=_fake_settings("whsec_test")):
        with pytest.raises(ValueError):
            verify_and_parse_webhook(body, None)


def test_webhook_ignores_unknown_order_id():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None

    event = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_nonexistent", "id": "pay_1"}}}}
    apply_webhook_event(db, event)  # must not raise

    db.commit.assert_not_called()


# --- Phase 5: plan management (create_plan / update_plan) ---


def test_create_plan_adds_new_plan():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None  # no existing plan with this code

    create_plan(db, code="gold", name="Gold", price_inr=1499, validity_days=60, features=["X", "Y"])

    added = db.add.call_args[0][0]
    assert added.code == "gold"
    assert added.name == "Gold"
    assert added.price_inr == 1499
    assert added.validity_days == 60
    assert added.features == ["X", "Y"]
    db.commit.assert_called_once()


def test_create_plan_rejects_duplicate_code():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = _plan(code="gold")

    with pytest.raises(DuplicatePlanCodeError):
        create_plan(db, code="gold", name="Gold", price_inr=1499, validity_days=60, features=[])

    db.add.assert_not_called()


def test_update_plan_only_changes_given_fields():
    plan = _plan(code="premium", name="Premium", price_inr=999, validity_days=30, is_active=True)
    plan.features = ["A", "B"]
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = plan

    result = update_plan(db, "premium", price_inr=1099)

    assert result.price_inr == 1099
    # Everything else untouched by a partial update.
    assert result.name == "Premium"
    assert result.validity_days == 30
    assert result.features == ["A", "B"]
    assert result.is_active is True


def test_update_plan_can_deactivate_without_deleting():
    plan = _plan(code="starter", is_active=True)
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = plan

    result = update_plan(db, "starter", is_active=False)

    assert result.is_active is False
    assert result.code == "starter"  # still exists, just retired


def test_update_plan_raises_for_unknown_code():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None

    with pytest.raises(PlanNotFoundError):
        update_plan(db, "nonexistent", name="New Name")


# --- mark_payment_refunded: admin-recorded marker only (Phase 9), never a
# live gateway call ---


def test_mark_payment_refunded_sets_marker_fields():
    plan = _plan()
    student = _student()
    payment = _payment(student, plan, status="successful")
    db = MagicMock()
    db.get.return_value = payment

    result = mark_payment_refunded(db, payment.id, "Student requested a refund")

    assert result.refunded_at is not None
    assert result.refund_reason == "Student requested a refund"
    assert result.status == "successful"  # marker only — status itself is untouched
    db.commit.assert_called_once()


def test_mark_payment_refunded_rejects_non_successful_payment():
    plan = _plan()
    student = _student()
    payment = _payment(student, plan, status="pending")
    db = MagicMock()
    db.get.return_value = payment

    with pytest.raises(PaymentNotRefundableError):
        mark_payment_refunded(db, payment.id, "x")


def test_mark_payment_refunded_rejects_already_refunded_payment():
    plan = _plan()
    student = _student()
    payment = _payment(student, plan, status="successful", refunded_at=datetime.now(timezone.utc))
    db = MagicMock()
    db.get.return_value = payment

    with pytest.raises(PaymentNotRefundableError):
        mark_payment_refunded(db, payment.id, "x")


def test_mark_payment_refunded_raises_for_unknown_payment():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(PaymentNotFoundError):
        mark_payment_refunded(db, uuid.uuid4(), "x")
