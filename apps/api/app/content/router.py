import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.content.models import Chapter, StudyMaterial, Subject
from app.content.schemas import (
    ChapterCreate,
    ChapterResponse,
    ChapterUpdate,
    StudyMaterialCreate,
    StudyMaterialResponse,
    StudyMaterialUpdate,
    SubjectCreate,
    SubjectResponse,
    SubjectUpdate,
)
from app.core import storage
from app.core.config import get_settings
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin

router = APIRouter(prefix="/admin", tags=["content"])

PDF_MAGIC = b"%PDF-"


def _subject_response(s: Subject) -> SubjectResponse:
    return SubjectResponse(
        id=str(s.id), name=s.name, standard=s.standard, code=s.code,
        order_index=s.order_index, is_active=s.is_active, created_at=s.created_at, updated_at=s.updated_at,
    )


def _chapter_response(c: Chapter) -> ChapterResponse:
    return ChapterResponse(
        id=str(c.id), subject_id=str(c.subject_id), name=c.name, order_index=c.order_index,
        weightage=c.weightage, is_active=c.is_active, created_at=c.created_at, updated_at=c.updated_at,
    )


def _material_response(m: StudyMaterial) -> StudyMaterialResponse:
    return StudyMaterialResponse(
        id=str(m.id), subject_id=str(m.subject_id), chapter_id=str(m.chapter_id) if m.chapter_id else None,
        title=m.title, material_type=m.material_type, storage_key=m.storage_key, external_url=m.external_url,
        is_published=m.is_published, uploaded_by=str(m.uploaded_by), created_at=m.created_at, updated_at=m.updated_at,
    )


# --- Subjects ---


@router.get("/subjects", response_model=Page[SubjectResponse])
def list_subjects(
    standard: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[SubjectResponse]:
    query = db.query(Subject)
    if standard is not None:
        query = query.filter(Subject.standard == standard)
    if is_active is not None:
        query = query.filter(Subject.is_active == is_active)
    total = query.count()
    rows = (
        query.order_by(Subject.standard, Subject.order_index)
        .offset(params.offset)
        .limit(params.page_size)
        .all()
    )
    return Page(items=[_subject_response(s) for s in rows], total=total, page=params.page, page_size=params.page_size)


@router.post("/subjects", response_model=SubjectResponse, status_code=201)
def create_subject(
    body: SubjectCreate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SubjectResponse:
    if body.standard not in ("11th", "12th", "dropper"):
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_standard", "message": "standard must be 11th, 12th, or dropper.", "field": "standard"},
        )
    existing = db.query(Subject).filter_by(standard=body.standard, code=body.code).one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "duplicate_subject_code",
                "message": f"A {body.standard} subject with code '{body.code}' already exists.",
                "field": "code",
            },
        )
    subject = Subject(
        id=uuid.uuid4(), name=body.name, standard=body.standard, code=body.code, order_index=body.order_index,
    )
    db.add(subject)
    db.flush()
    log_admin_action(db, admin.id, "subject.create", "subject", str(subject.id), {"name": subject.name})
    db.commit()
    db.refresh(subject)
    return _subject_response(subject)


@router.patch("/subjects/{subject_id}", response_model=SubjectResponse)
def update_subject(
    subject_id: uuid.UUID,
    body: SubjectUpdate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SubjectResponse:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such subject."})
    if body.name is not None:
        subject.name = body.name
    if body.code is not None:
        subject.code = body.code
    if body.order_index is not None:
        subject.order_index = body.order_index
    if body.is_active is not None:
        subject.is_active = body.is_active
    log_admin_action(db, admin.id, "subject.update", "subject", str(subject.id))
    db.commit()
    db.refresh(subject)
    return _subject_response(subject)


@router.delete("/subjects/{subject_id}", status_code=204)
def deactivate_subject(
    subject_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    """Soft-disable only — no subject is ever hard-deleted (Rules.md). A
    deactivated subject drops out of active dropdowns but its chapters and
    study material are untouched."""
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such subject."})
    subject.is_active = False
    log_admin_action(db, admin.id, "subject.deactivate", "subject", str(subject.id))
    db.commit()


# --- Chapters ---


@router.get("/chapters", response_model=Page[ChapterResponse])
def list_chapters(
    subject_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[ChapterResponse]:
    query = db.query(Chapter)
    if subject_id is not None:
        query = query.filter(Chapter.subject_id == subject_id)
    if is_active is not None:
        query = query.filter(Chapter.is_active == is_active)
    total = query.count()
    rows = query.order_by(Chapter.order_index).offset(params.offset).limit(params.page_size).all()
    return Page(items=[_chapter_response(c) for c in rows], total=total, page=params.page, page_size=params.page_size)


@router.post("/chapters", response_model=ChapterResponse, status_code=201)
def create_chapter(
    body: ChapterCreate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ChapterResponse:
    subject = db.get(Subject, uuid.UUID(body.subject_id))
    if subject is None:
        raise HTTPException(
            status_code=422, detail={"code": "invalid_subject", "message": "No such subject.", "field": "subject_id"}
        )
    existing = db.query(Chapter).filter_by(subject_id=subject.id, name=body.name).one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail={"code": "duplicate_chapter_name", "message": f"'{body.name}' already exists under this subject.", "field": "name"},
        )
    chapter = Chapter(
        id=uuid.uuid4(), subject_id=subject.id, name=body.name, order_index=body.order_index, weightage=body.weightage,
    )
    db.add(chapter)
    db.flush()
    log_admin_action(db, admin.id, "chapter.create", "chapter", str(chapter.id), {"name": chapter.name})
    db.commit()
    db.refresh(chapter)
    return _chapter_response(chapter)


@router.patch("/chapters/{chapter_id}", response_model=ChapterResponse)
def update_chapter(
    chapter_id: uuid.UUID,
    body: ChapterUpdate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ChapterResponse:
    chapter = db.get(Chapter, chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such chapter."})
    if body.name is not None:
        chapter.name = body.name
    if body.order_index is not None:
        chapter.order_index = body.order_index
    if body.weightage is not None:
        chapter.weightage = body.weightage
    if body.is_active is not None:
        chapter.is_active = body.is_active
    log_admin_action(db, admin.id, "chapter.update", "chapter", str(chapter.id))
    db.commit()
    db.refresh(chapter)
    return _chapter_response(chapter)


@router.delete("/chapters/{chapter_id}", status_code=204)
def deactivate_chapter(
    chapter_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    """Soft-disable only, same reasoning as deactivate_subject."""
    chapter = db.get(Chapter, chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such chapter."})
    chapter.is_active = False
    log_admin_action(db, admin.id, "chapter.deactivate", "chapter", str(chapter.id))
    db.commit()


# --- Study Material ---


@router.get("/study-material", response_model=Page[StudyMaterialResponse])
def list_study_material(
    subject_id: uuid.UUID | None = Query(default=None),
    chapter_id: uuid.UUID | None = Query(default=None),
    material_type: str | None = Query(default=None),
    is_published: bool | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[StudyMaterialResponse]:
    query = db.query(StudyMaterial)
    if subject_id is not None:
        query = query.filter(StudyMaterial.subject_id == subject_id)
    if chapter_id is not None:
        query = query.filter(StudyMaterial.chapter_id == chapter_id)
    if material_type is not None:
        query = query.filter(StudyMaterial.material_type == material_type)
    if is_published is not None:
        query = query.filter(StudyMaterial.is_published == is_published)
    total = query.count()
    rows = (
        query.order_by(StudyMaterial.created_at.desc()).offset(params.offset).limit(params.page_size).all()
    )
    return Page(
        items=[_material_response(m) for m in rows], total=total, page=params.page, page_size=params.page_size
    )


@router.post("/study-material", response_model=StudyMaterialResponse, status_code=201)
async def create_study_material(
    subject_id: str = Form(...),
    title: str = Form(...),
    material_type: str = Form(...),
    chapter_id: str | None = Form(default=None),
    external_url: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudyMaterialResponse:
    """Multipart form (matches admin/router.py's create_upload convention):
    `file` for material_type pdf/note, `external_url` for material_type
    video — never both, never neither."""
    body = StudyMaterialCreate(
        subject_id=subject_id, chapter_id=chapter_id, title=title, material_type=material_type,
        external_url=external_url,
    )
    subject = db.get(Subject, uuid.UUID(body.subject_id))
    if subject is None:
        raise HTTPException(
            status_code=422, detail={"code": "invalid_subject", "message": "No such subject.", "field": "subject_id"}
        )
    chapter = None
    if body.chapter_id is not None:
        chapter = db.get(Chapter, uuid.UUID(body.chapter_id))
        if chapter is None or chapter.subject_id != subject.id:
            raise HTTPException(
                status_code=422,
                detail={"code": "invalid_chapter", "message": "No such chapter under this subject.", "field": "chapter_id"},
            )

    storage_key: str | None = None
    if body.material_type == "video":
        if file is not None:
            raise HTTPException(
                status_code=422,
                detail={"code": "unexpected_file", "message": "material_type=video takes external_url, not a file.", "field": "file"},
            )
    else:
        if file is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "file_required", "message": f"material_type={body.material_type} requires a file.", "field": "file"},
            )
        contents = await file.read()
        if not contents:
            raise HTTPException(status_code=400, detail={"code": "empty_file", "message": "The uploaded file is empty.", "field": "file"})
        settings = get_settings()
        max_bytes = settings.max_upload_mb * 1024 * 1024
        if len(contents) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail={"code": "file_too_large", "message": f"File exceeds the {settings.max_upload_mb} MB limit.", "field": "file"},
            )
        material_id = uuid.uuid4()
        storage_key = storage.study_material_key(str(material_id), file.filename or "material")
        storage.put_bytes(storage_key, contents, file.content_type or "application/octet-stream")

    material = StudyMaterial(
        id=material_id if storage_key else uuid.uuid4(),
        subject_id=subject.id,
        chapter_id=chapter.id if chapter else None,
        title=body.title,
        material_type=body.material_type,
        storage_key=storage_key,
        external_url=body.external_url,
        uploaded_by=admin.id,
    )
    db.add(material)
    db.flush()
    log_admin_action(db, admin.id, "study_material.create", "study_material", str(material.id), {"title": material.title})
    db.commit()
    db.refresh(material)
    return _material_response(material)


@router.patch("/study-material/{material_id}", response_model=StudyMaterialResponse)
def update_study_material(
    material_id: uuid.UUID,
    body: StudyMaterialUpdate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudyMaterialResponse:
    material = db.get(StudyMaterial, material_id)
    if material is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such study material."})
    if body.title is not None:
        material.title = body.title
    if body.chapter_id is not None:
        chapter = db.get(Chapter, uuid.UUID(body.chapter_id))
        if chapter is None or chapter.subject_id != material.subject_id:
            raise HTTPException(
                status_code=422,
                detail={"code": "invalid_chapter", "message": "No such chapter under this material's subject.", "field": "chapter_id"},
            )
        material.chapter_id = chapter.id
    if body.external_url is not None:
        material.external_url = body.external_url
    if body.is_published is not None:
        material.is_published = body.is_published
    action = "study_material.publish" if body.is_published else "study_material.update"
    log_admin_action(db, admin.id, action, "study_material", str(material.id))
    db.commit()
    db.refresh(material)
    return _material_response(material)


@router.delete("/study-material/{material_id}", status_code=204)
def unpublish_study_material(
    material_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    """Unpublishes rather than deletes — once material has been visible to
    students, the file/link must stay auditable (Rules.md: never delete
    student-facing data)."""
    material = db.get(StudyMaterial, material_id)
    if material is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such study material."})
    material.is_published = False
    log_admin_action(db, admin.id, "study_material.unpublish", "study_material", str(material.id))
    db.commit()
