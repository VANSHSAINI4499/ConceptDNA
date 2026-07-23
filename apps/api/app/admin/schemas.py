from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ExtractionJobResponse(BaseModel):
    id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    pages_total: int | None
    pages_done: int
    questions_extracted: int
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class UploadResponse(BaseModel):
    id: str
    filename: str
    file_size_bytes: int
    page_count: int | None
    status: Literal["uploaded", "processing", "extracted", "failed"]
    created_at: datetime
    jobs: list[ExtractionJobResponse] = []
