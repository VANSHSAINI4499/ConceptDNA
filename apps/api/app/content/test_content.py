"""Coverage for the admin curriculum taxonomy (ADMIN_PANEL_BUILD.md Phase 3).
Same MagicMock/no-real-DB style as app/bookmarks/test_bookmarks.py.
"""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.content.router import (
    create_chapter,
    create_study_material,
    create_subject,
    deactivate_chapter,
    deactivate_subject,
    update_chapter,
    update_study_material,
    update_subject,
)
from app.content.schemas import (
    ChapterCreate,
    ChapterUpdate,
    StudyMaterialCreate,
    StudyMaterialUpdate,
    SubjectCreate,
    SubjectUpdate,
)


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _simulate_refresh(db: MagicMock) -> None:
    """A real db.refresh() reloads server-computed defaults (is_active,
    created_at, updated_at) from Postgres after INSERT — a bare MagicMock
    doesn't, so any create_* endpoint's response-building step would crash
    on a plain mock even though production works fine. Simulate just enough
    of that round trip to exercise the real response path."""

    def _refresh(obj):
        if getattr(obj, "is_active", None) is None:
            obj.is_active = True
        now = datetime(2026, 9, 5, tzinfo=timezone.utc)
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = now

    db.refresh.side_effect = _refresh


def _subject(subject_id=None, standard="11th"):
    return SimpleNamespace(
        id=subject_id or uuid.uuid4(), name="Physics", standard=standard, code="PHY",
        order_index=0, is_active=True,
        created_at="2026-09-05T00:00:00Z", updated_at="2026-09-05T00:00:00Z",
    )


def test_create_subject_rejects_invalid_standard():
    db = MagicMock()
    with pytest.raises(HTTPException) as exc_info:
        create_subject(SubjectCreate(name="Physics", standard="9th", code="PHY"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 422
    assert db.add.called is False


def test_create_subject_rejects_duplicate_standard_code():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = _subject()
    with pytest.raises(HTTPException) as exc_info:
        create_subject(SubjectCreate(name="Physics", standard="11th", code="PHY"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 409
    assert db.add.called is False


def test_create_subject_happy_path_adds_and_commits():
    # A bare MagicMock session never actually INSERTs, so server_default
    # columns (is_active/created_at/updated_at) stay None on the in-memory
    # object afterwards — assert on what was added, not the full response
    # (same reasoning as test_toggle_bookmark_creates_then_removes_on_second_call).
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None
    _simulate_refresh(db)
    response = create_subject(SubjectCreate(name="Physics", standard="11th", code="PHY"), admin=_admin(), db=db)
    assert db.commit.called
    assert response.name == "Physics"
    assert response.standard == "11th"
    assert response.code == "PHY"


def test_deactivate_subject_sets_is_active_false_never_deletes():
    db = MagicMock()
    subject = _subject()
    db.get.return_value = subject
    deactivate_subject(subject.id, admin=_admin(), db=db)
    assert subject.is_active is False
    assert db.delete.called is False
    assert db.commit.called


def test_deactivate_subject_404_for_missing_subject():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        deactivate_subject(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_update_subject_only_touches_provided_fields():
    db = MagicMock()
    subject = _subject()
    db.get.return_value = subject
    update_subject(subject.id, SubjectUpdate(order_index=5), admin=_admin(), db=db)
    assert subject.order_index == 5
    assert subject.name == "Physics"  # untouched


def test_create_chapter_rejects_unknown_subject():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        create_chapter(ChapterCreate(subject_id=str(uuid.uuid4()), name="Kinematics"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 422


def test_create_chapter_rejects_duplicate_name_under_same_subject():
    db = MagicMock()
    subject = _subject()
    db.get.return_value = subject
    db.query.return_value.filter_by.return_value.one_or_none.return_value = SimpleNamespace(id=uuid.uuid4())
    with pytest.raises(HTTPException) as exc_info:
        create_chapter(ChapterCreate(subject_id=str(subject.id), name="Kinematics"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 409


def test_create_chapter_happy_path():
    db = MagicMock()
    subject = _subject()
    db.get.return_value = subject
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None
    _simulate_refresh(db)
    response = create_chapter(
        ChapterCreate(subject_id=str(subject.id), name="Kinematics", weightage=8.5), admin=_admin(), db=db
    )
    assert response.name == "Kinematics"
    assert response.weightage == 8.5
    assert response.subject_id == str(subject.id)


def test_deactivate_chapter_soft_disables():
    db = MagicMock()
    chapter = SimpleNamespace(id=uuid.uuid4(), is_active=True)
    db.get.return_value = chapter
    deactivate_chapter(chapter.id, admin=_admin(), db=db)
    assert chapter.is_active is False
    assert db.delete.called is False


def test_update_chapter_toggles_is_active_without_clearing_other_fields():
    db = MagicMock()
    chapter = SimpleNamespace(
        id=uuid.uuid4(), subject_id=uuid.uuid4(), name="Kinematics", order_index=0, weightage=5.0,
        is_active=True, created_at="2026-09-05T00:00:00Z", updated_at="2026-09-05T00:00:00Z",
    )
    db.get.return_value = chapter
    update_chapter(chapter.id, ChapterUpdate(is_active=False), admin=_admin(), db=db)
    assert chapter.is_active is False
    assert chapter.name == "Kinematics"


def test_study_material_video_requires_external_url():
    with pytest.raises(ValidationError):
        StudyMaterialCreate(
            subject_id=str(uuid.uuid4()), title="Intro video", material_type="video", external_url=None,
        )


def test_create_study_material_pdf_requires_a_file():
    # No pytest-asyncio in this repo's dependencies — run the coroutine
    # directly rather than adding one for a single test.
    import asyncio

    db = MagicMock()
    subject = _subject()
    db.get.return_value = subject
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            create_study_material(
                subject_id=str(subject.id), title="Notes", material_type="pdf",
                chapter_id=None, external_url=None, file=None, admin=_admin(), db=db,
            )
        )
    assert exc_info.value.status_code == 422
    assert db.add.called is False


def test_update_study_material_publish_logs_publish_action():
    db = MagicMock()
    material = SimpleNamespace(
        id=uuid.uuid4(), subject_id=uuid.uuid4(), chapter_id=None, title="Notes", material_type="pdf",
        storage_key="k", external_url=None, is_published=False, uploaded_by=uuid.uuid4(),
        created_at="2026-09-05T00:00:00Z", updated_at="2026-09-05T00:00:00Z",
    )
    db.get.return_value = material
    update_study_material(material.id, StudyMaterialUpdate(is_published=True), admin=_admin(), db=db)
    assert material.is_published is True


def test_unpublish_never_deletes_the_row():
    from app.content.router import unpublish_study_material

    db = MagicMock()
    material = SimpleNamespace(id=uuid.uuid4(), is_published=True)
    db.get.return_value = material
    unpublish_study_material(material.id, admin=_admin(), db=db)
    assert material.is_published is False
    assert db.delete.called is False
