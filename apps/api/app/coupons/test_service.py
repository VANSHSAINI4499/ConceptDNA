"""Unit coverage for Phase 9's coupon validation/discount logic
(app/coupons/service.py). Same MagicMock/SimpleNamespace, no-real-DB style
as app/billing/test_service.py.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.coupons.service import CouponError, apply_discount, record_redemption, validate_coupon


def _coupon(**overrides):
    defaults = dict(
        id=uuid.uuid4(), code="SAVE20", discount_type="percent", discount_value=20,
        valid_from=datetime.now(timezone.utc) - timedelta(days=1),
        valid_until=datetime.now(timezone.utc) + timedelta(days=30),
        usage_limit=None, per_student_limit=1, plan_id=None, is_active=True,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _plan(**overrides):
    defaults = dict(id=uuid.uuid4(), name="Premium")
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


# --- validate_coupon ---


def test_validate_coupon_accepts_valid_active_coupon():
    coupon = _coupon()
    plan = _plan()
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = coupon
    db.query.return_value.filter.return_value.count.return_value = 0

    result = validate_coupon(db, "SAVE20", uuid.uuid4(), plan)

    assert result is coupon


def test_validate_coupon_rejects_unknown_code():
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = None

    with pytest.raises(CouponError, match="No such coupon"):
        validate_coupon(db, "NOPE", uuid.uuid4(), _plan())


def test_validate_coupon_rejects_inactive_coupon():
    coupon = _coupon(is_active=False)
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = coupon

    with pytest.raises(CouponError, match="no longer active"):
        validate_coupon(db, "SAVE20", uuid.uuid4(), _plan())


def test_validate_coupon_rejects_not_yet_valid():
    coupon = _coupon(valid_from=datetime.now(timezone.utc) + timedelta(days=1))
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = coupon

    with pytest.raises(CouponError, match="isn't valid yet"):
        validate_coupon(db, "SAVE20", uuid.uuid4(), _plan())


def test_validate_coupon_rejects_expired():
    coupon = _coupon(valid_until=datetime.now(timezone.utc) - timedelta(days=1))
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = coupon

    with pytest.raises(CouponError, match="expired"):
        validate_coupon(db, "SAVE20", uuid.uuid4(), _plan())


def test_validate_coupon_rejects_mismatched_plan():
    other_plan_id = uuid.uuid4()
    coupon = _coupon(plan_id=other_plan_id)
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = coupon
    plan = _plan(id=uuid.uuid4(), name="Gold")

    with pytest.raises(CouponError, match="doesn't apply to the Gold plan"):
        validate_coupon(db, "SAVE20", uuid.uuid4(), plan)


def test_validate_coupon_rejects_when_usage_limit_reached():
    coupon = _coupon(usage_limit=5)
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = coupon
    db.query.return_value.filter.return_value.count.return_value = 5

    with pytest.raises(CouponError, match="usage limit"):
        validate_coupon(db, "SAVE20", uuid.uuid4(), _plan())


def test_validate_coupon_rejects_when_student_already_used_it():
    coupon = _coupon(per_student_limit=1)
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = coupon
    # Both the usage_limit check (skipped, None) and per-student check use
    # the same .filter().count() chain — student's own count is what's
    # returned here since usage_limit is None (that branch is skipped).
    db.query.return_value.filter.return_value.count.return_value = 1

    with pytest.raises(CouponError, match="already used this coupon"):
        validate_coupon(db, "SAVE20", uuid.uuid4(), _plan())


# --- apply_discount ---


def test_apply_discount_percent():
    coupon = _coupon(discount_type="percent", discount_value=20)
    assert apply_discount(1000, coupon) == 800


def test_apply_discount_flat():
    coupon = _coupon(discount_type="flat", discount_value=150)
    assert apply_discount(1000, coupon) == 850


def test_apply_discount_never_goes_negative():
    coupon = _coupon(discount_type="flat", discount_value=5000)
    assert apply_discount(1000, coupon) == 0


def test_apply_discount_never_exceeds_original_amount():
    coupon = _coupon(discount_type="percent", discount_value=1)  # tiny discount
    assert apply_discount(1000, coupon) <= 1000


# --- record_redemption ---


def test_record_redemption_adds_without_committing():
    coupon = _coupon()
    db = MagicMock()
    student_id = uuid.uuid4()
    payment_id = uuid.uuid4()

    redemption = record_redemption(db, coupon, student_id, payment_id)

    assert redemption.coupon_id == coupon.id
    assert redemption.student_id == student_id
    assert redemption.payment_id == payment_id
    db.add.assert_called_once_with(redemption)
    db.commit.assert_not_called()  # caller's transaction, per its docstring
