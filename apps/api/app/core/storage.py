"""Object storage — interim: Supabase Storage. See Memory.md.

Holds source PDFs and the per-question page-image crops that Rules.md
requires be persisted alongside every extraction. Cloudflare R2 is the
documented long-term choice (Architecture.md); this module targets Supabase
Storage for now because R2 credentials aren't available yet. The public
function surface below is what the rest of the pipeline depends on — swapping
the backend again later should only mean rewriting this file.
"""

import logging
import time
from functools import lru_cache
from typing import Callable, TypeVar

import httpx
from supabase import create_client

from app.core.config import get_settings

logger = logging.getLogger("conceptdna.storage")

T = TypeVar("T")

# Real, live-observed failure mode (2026-08-02): a kept-alive HTTP/2
# connection to Supabase Storage gets closed server-side during the long
# idle gaps this pipeline creates between storage calls (a Gemini call for
# the next page/question can take minutes) — the client's next request on
# that connection then fails with exactly this error. Transient and
# connection-level only; a real 4xx/5xx from Supabase itself (bad key, auth
# failure, quota) is not in this list and still raises immediately, same as
# the Gemini 429-only fallback elsewhere in this pipeline.
_TRANSIENT_ERRORS = (httpx.RemoteProtocolError, httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout)
_MAX_ATTEMPTS = 3
_BACKOFF_SECONDS = 1.0


def _with_retry(fn: Callable[[], T], *, op: str, key: str) -> T:
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            return fn()
        except _TRANSIENT_ERRORS as exc:
            if attempt == _MAX_ATTEMPTS:
                raise
            logger.warning(
                "Storage %s transient failure (attempt %s/%s) for %s: %s",
                op, attempt, _MAX_ATTEMPTS, key, exc,
            )
            time.sleep(_BACKOFF_SECONDS * attempt)
    raise AssertionError("unreachable")  # loop always returns or raises


@lru_cache
def _client():
    settings = get_settings()
    settings.require("supabase_url", "supabase_service_role_key", "supabase_storage_bucket")
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def _bucket():
    settings = get_settings()
    return _client().storage.from_(settings.supabase_storage_bucket)


def put_bytes(key: str, data: bytes, content_type: str) -> str:
    _with_retry(
        lambda: _bucket().upload(key, data, file_options={"content-type": content_type, "upsert": "true"}),
        op="upload", key=key,
    )
    return key


def get_bytes(key: str) -> bytes:
    return _with_retry(lambda: _bucket().download(key), op="download", key=key)


def presigned_url(key: str, expires_seconds: int = 3600) -> str:
    """Time-limited read URL — question crops are internal review material,
    not public assets, so the bucket is private and every read goes through
    a signed URL."""
    return _with_retry(
        lambda: _bucket().create_signed_url(key, expires_seconds)["signedUrl"],
        op="sign", key=key,
    )


def upload_pdf_key(upload_id: str, filename: str) -> str:
    return f"uploads/{upload_id}/source/{filename}"


def page_image_key(upload_id: str, page_number: int) -> str:
    return f"uploads/{upload_id}/pages/page-{page_number:04d}.png"


def question_crop_key(upload_id: str, page_number: int, question_number: int) -> str:
    return f"uploads/{upload_id}/crops/p{page_number:04d}-q{question_number:04d}.png"


def study_material_key(material_id: str, filename: str) -> str:
    return f"study-materials/{material_id}/{filename}"


def ai_question_studio_placeholder_key(question_id: str) -> str:
    return f"ai-question-studio/{question_id}/placeholder.png"


def option_image_key(question_id: str, option_id: str) -> str:
    """Admin-cropped option image (app/admin/router.py's crop-image
    endpoint) — keyed by question/option id rather than upload/page like
    the other crop keys above, since it's cropped from an already-stored
    question crop, not freshly extracted from a PDF page."""
    return f"questions/{question_id}/options/{option_id}.png"


def diagram_asset_key(job_id: str, page_number: int, block_id: str) -> str:
    """LOCAL_EXTRACTION_PIPELINE.md Phase 5 — a diagram/figure image
    extracted from a question-paper page by the local pipeline (never a
    fabricated description; the pixels themselves, always retrievable)."""
    return f"local-extraction/{job_id}/pages/p{page_number:04d}/{block_id}.png"
