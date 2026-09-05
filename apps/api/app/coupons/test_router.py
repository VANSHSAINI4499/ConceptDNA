"""Coverage for the Coupons admin router (ADMIN_PANEL_BUILD.md Phase 9).
Same MagicMock/no-real-DB style as app/students/test_students.py.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.coupons.router import create_coupon, list_coupon_redemptions, list_coupons, update_coupon
from app.coupons.schemas import CouponCreate, CouponUpdate
from app.core.pagination import PageParams


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _simulate_refresh(db: MagicMock) -> None:
    def _refresh(obj):
        now = datetime(2026, 9, 5, tzinfo=timezone.utc)
        if getattr(obj, "is_active", None) is None:
            obj.is_active = True
        if getattr(obj, "valid_from", None) is None:
            obj.valid_from = now
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = now

    db.refresh.side_effect = _refresh


def _coupon(**overrides):
    defaults = dict(
        id=uuid.uuid4(), code="SAVE20", discount_type="percent", discount_value=20,
        valid_from=datetime(2026, 1, 1, tzinfo=timezone.utc), valid_until=None,
        usage_limit=None, per_student_limit=1, plan_id=None, is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc), updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_create_coupon_adds_and_commits():
    db = MagicMock()
    _simulate_refresh(db)
    db.query.return_value.filter.return_value.one_or_none.return_value = None  # no existing coupon with this code

    response = create_coupon(
        CouponCreate(code="WELCOME10", discount_type="flat", discount_value=100), admin=_admin(), db=db,
    )

    assert db.add.called
    assert response.code == "WELCOME10"
    assert response.redemption_count == 0


def test_create_coupon_rejects_duplicate_code():
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = _coupon(code="SAVE20")

    with pytest.raises(HTTPException) as exc_info:
        create_coupon(CouponCreate(code="SAVE20", discount_type="percent", discount_value=20), admin=_admin(), db=db)
    assert exc_info.value.status_code == 422
    db.add.assert_not_called()


def test_create_coupon_rejects_unknown_plan_code():
    db = MagicMock()
    # Same chain answers both the duplicate-code check and the plan lookup
    # by code — both must miss for this test.
    db.query.return_value.filter.return_value.one_or_none.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        create_coupon(
            CouponCreate(code="X", discount_type="flat", discount_value=100, plan_code="nonexistent"),
            admin=_admin(), db=db,
        )
    assert exc_info.value.status_code == 422


def test_update_coupon_deactivate_never_deletes():
    db = MagicMock()
    coupon = _coupon(is_active=True)
    db.get.return_value = coupon
    db.query.return_value.filter.return_value.count.return_value = 3

    response = update_coupon(coupon.id, CouponUpdate(is_active=False), admin=_admin(), db=db)

    assert coupon.is_active is False
    assert db.delete.called is False
    assert response.redemption_count == 3


def test_update_coupon_404_for_missing_coupon():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        update_coupon(uuid.uuid4(), CouponUpdate(is_active=False), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_list_coupons_returns_redemption_counts():
    db = MagicMock()
    coupon = _coupon()
    db.query.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [coupon]
    db.query.return_value.count.return_value = 1
    db.query.return_value.filter.return_value.group_by.return_value.all.return_value = [(coupon.id, 4)]

    page = list_coupons(is_active=None, params=PageParams(page=1, page_size=20), admin=_admin(), db=db)

    assert page.total == 1
    assert page.items[0].redemption_count == 4


def test_list_coupon_redemptions_404_for_missing_coupon():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        list_coupon_redemptions(uuid.uuid4(), params=PageParams(page=1, page_size=20), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_list_coupon_redemptions_maps_student_names():
    db = MagicMock()
    coupon = _coupon()
    db.get.return_value = coupon
    student_id = uuid.uuid4()
    redemption = SimpleNamespace(
        id=uuid.uuid4(), student_id=student_id, payment_id=None,
        redeemed_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
    )
    db.query.return_value.filter.return_value.count.return_value = 1
    db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [
        redemption
    ]
    db.query.return_value.filter.return_value.all.return_value = [SimpleNamespace(id=student_id, full_name="Ananya R.")]

    page = list_coupon_redemptions(coupon.id, params=PageParams(page=1, page_size=20), admin=_admin(), db=db)

    assert page.items[0].student_name == "Ananya R."
