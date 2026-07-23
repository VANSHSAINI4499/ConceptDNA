"""Cloudflare R2 object storage (S3-compatible).

Holds source PDFs and the per-question page-image crops that Rules.md
requires be persisted alongside every extraction.
"""

from functools import lru_cache
from typing import BinaryIO

import boto3
from botocore.config import Config

from app.core.config import get_settings

_R2_SETTINGS = ("r2_account_id", "r2_access_key_id", "r2_secret_access_key", "r2_bucket")


@lru_cache
def get_client():
    settings = get_settings()
    settings.require(*_R2_SETTINGS)
    return boto3.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        # R2 ignores regions but boto3 requires one; "auto" is R2's convention.
        region_name="auto",
        config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
    )


def put_bytes(key: str, data: bytes, content_type: str) -> str:
    settings = get_settings()
    get_client().put_object(
        Bucket=settings.r2_bucket, Key=key, Body=data, ContentType=content_type
    )
    return key


def put_fileobj(key: str, fileobj: BinaryIO, content_type: str) -> str:
    settings = get_settings()
    get_client().upload_fileobj(
        fileobj, settings.r2_bucket, key, ExtraArgs={"ContentType": content_type}
    )
    return key


def get_bytes(key: str) -> bytes:
    settings = get_settings()
    return get_client().get_object(Bucket=settings.r2_bucket, Key=key)["Body"].read()


def presigned_url(key: str, expires_seconds: int = 3600) -> str:
    """Time-limited read URL. Used when no public base URL is configured —
    question crops are internal review material, not public assets."""
    settings = get_settings()
    if settings.r2_public_base_url:
        return f"{settings.r2_public_base_url.rstrip('/')}/{key}"
    return get_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.r2_bucket, "Key": key},
        ExpiresIn=expires_seconds,
    )


def upload_pdf_key(upload_id: str, filename: str) -> str:
    return f"uploads/{upload_id}/source/{filename}"


def page_image_key(upload_id: str, page_number: int) -> str:
    return f"uploads/{upload_id}/pages/page-{page_number:04d}.png"


def question_crop_key(upload_id: str, page_number: int, question_number: int) -> str:
    return f"uploads/{upload_id}/crops/p{page_number:04d}-q{question_number:04d}.png"
