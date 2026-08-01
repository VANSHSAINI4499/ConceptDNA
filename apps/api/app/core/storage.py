"""Object storage — interim: Supabase Storage. See Memory.md.

Holds source PDFs and the per-question page-image crops that Rules.md
requires be persisted alongside every extraction. Cloudflare R2 is the
documented long-term choice (Architecture.md); this module targets Supabase
Storage for now because R2 credentials aren't available yet. The public
function surface below is what the rest of the pipeline depends on — swapping
the backend again later should only mean rewriting this file.
"""

from functools import lru_cache

from supabase import create_client

from app.core.config import get_settings


@lru_cache
def _client():
    settings = get_settings()
    settings.require("supabase_url", "supabase_service_role_key", "supabase_storage_bucket")
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def _bucket():
    settings = get_settings()
    return _client().storage.from_(settings.supabase_storage_bucket)


def put_bytes(key: str, data: bytes, content_type: str) -> str:
    _bucket().upload(key, data, file_options={"content-type": content_type, "upsert": "true"})
    return key


def get_bytes(key: str) -> bytes:
    return _bucket().download(key)


def presigned_url(key: str, expires_seconds: int = 3600) -> str:
    """Time-limited read URL — question crops are internal review material,
    not public assets, so the bucket is private and every read goes through
    a signed URL."""
    return _bucket().create_signed_url(key, expires_seconds)["signedUrl"]


def upload_pdf_key(upload_id: str, filename: str) -> str:
    return f"uploads/{upload_id}/source/{filename}"


def page_image_key(upload_id: str, page_number: int) -> str:
    return f"uploads/{upload_id}/pages/page-{page_number:04d}.png"


def question_crop_key(upload_id: str, page_number: int, question_number: int) -> str:
    return f"uploads/{upload_id}/crops/p{page_number:04d}-q{question_number:04d}.png"
