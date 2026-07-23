from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "conceptdna",
    broker=settings.celery_broker_url or None,
    backend=settings.celery_result_backend or settings.celery_broker_url or None,
    include=["workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    # Extraction is long and costs money per call; losing an ack mid-flight and
    # silently re-running the whole paper would double the bill.
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    # A full 180-question paper at ~10-20s per page needs generous headroom.
    task_soft_time_limit=45 * 60,
    task_time_limit=50 * 60,
    broker_connection_retry_on_startup=True,
    # --- hosted-Redis quota hygiene ---
    # Upstash bills per command, so an idle worker must stay quiet. Task events
    # and result keys are the two things that accumulate silently.
    worker_send_task_events=False,
    result_expires=3600,
    broker_transport_options={
        # Must exceed task_time_limit, or a still-running extraction gets
        # redelivered to a second worker and the paper is processed twice.
        "visibility_timeout": 3600,
    },
)

