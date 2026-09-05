from datetime import datetime

from pydantic import BaseModel, model_validator

STANDARDS = ("11th", "12th", "dropper")
MATERIAL_TYPES = ("pdf", "video", "note")


# --- Subjects ---


class SubjectCreate(BaseModel):
    name: str
    standard: str
    code: str
    order_index: int = 0


class SubjectUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    order_index: int | None = None
    is_active: bool | None = None


class SubjectResponse(BaseModel):
    id: str
    name: str
    standard: str
    code: str
    order_index: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Chapters ---


class ChapterCreate(BaseModel):
    subject_id: str
    name: str
    order_index: int = 0
    weightage: float = 0


class ChapterUpdate(BaseModel):
    name: str | None = None
    order_index: int | None = None
    weightage: float | None = None
    is_active: bool | None = None


class ChapterResponse(BaseModel):
    id: str
    subject_id: str
    name: str
    order_index: int
    weightage: float
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Study Material ---


class StudyMaterialCreate(BaseModel):
    subject_id: str
    chapter_id: str | None = None
    title: str
    material_type: str
    # Exactly one of these, checked below — storage_key is set by the
    # multipart upload endpoint itself (see router.py), not passed by the
    # caller; external_url is caller-supplied for a video link.
    external_url: str | None = None

    @model_validator(mode="after")
    def _check_material_type(self) -> "StudyMaterialCreate":
        if self.material_type not in MATERIAL_TYPES:
            raise ValueError(f"material_type must be one of {MATERIAL_TYPES}")
        if self.material_type == "video" and not self.external_url:
            raise ValueError("external_url is required for material_type=video")
        return self


class StudyMaterialUpdate(BaseModel):
    title: str | None = None
    chapter_id: str | None = None
    external_url: str | None = None
    is_published: bool | None = None


class StudyMaterialResponse(BaseModel):
    id: str
    subject_id: str
    chapter_id: str | None
    title: str
    material_type: str
    storage_key: str | None
    external_url: str | None
    is_published: bool
    uploaded_by: str
    created_at: datetime
    updated_at: datetime
