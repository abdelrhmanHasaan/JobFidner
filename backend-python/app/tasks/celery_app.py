"""
Celery app configuration — optional Redis broker.

If REDIS_URL is set, Celery workers can process long-running tasks
(CV extraction, job matching) off the HTTP thread. If not set, the
app falls back to synchronous processing.
"""

from __future__ import annotations

import logging

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Celery app (only created if Redis is available)
celery_app = None

if settings.redis_url:
    try:
        from celery import Celery

        celery_app = Celery(
            "cv_job_assistant",
            broker=settings.redis_url,
            backend=settings.redis_url,
        )
        celery_app.conf.update(
            task_serializer="json",
            accept_content=["json"],
            result_serializer="json",
            timezone="UTC",
            enable_utc=True,
            task_track_started=True,
            task_time_limit=300,        # 5 min hard limit per task
            task_soft_time_limit=240,   # 4 min soft limit (allows graceful cleanup)
            worker_prefetch_multiplier=1,
            worker_max_tasks_per_child=100,
        )
        logger.info("Celery configured with Redis broker: %s", settings.redis_url)
    except ImportError:
        logger.warning("Celery not installed — background tasks disabled.")
else:
    # Fallback: use filesystem broker so Celery works without Redis
    import os
    try:
        from celery import Celery

        broker_folder = os.path.join(os.path.dirname(__file__), "..", "..", "celery_broker")
        out_folder = os.path.abspath(os.path.join(broker_folder, "out"))
        processed_folder = os.path.abspath(os.path.join(broker_folder, "processed"))
        for folder in [out_folder, processed_folder]:
            os.makedirs(folder, exist_ok=True)

        # Use SQLite for results backend (avoids Windows file:// URL parsing issues)
        results_db = os.path.abspath(os.path.join(broker_folder, "results.db"))
        celery_app = Celery(
            "cv_job_assistant",
            broker="filesystem://",
            backend=f"db+sqlite:///{results_db}",
        )
        celery_app.conf.update(
            broker_transport_options={
                "data_folder_in": out_folder,
                "data_folder_out": out_folder,
                "processed_folder": processed_folder,
            },
            task_serializer="json",
            accept_content=["json"],
            result_serializer="json",
            timezone="UTC",
            enable_utc=True,
            task_track_started=True,
            task_time_limit=300,
            task_soft_time_limit=240,
            worker_prefetch_multiplier=1,
            worker_max_tasks_per_child=100,
        )
        logger.info("Celery configured with filesystem broker (no Redis needed).")
    except ImportError:
        logger.warning("Celery not installed — background tasks disabled.")


def is_async_available() -> bool:
    """Check whether async task processing is available."""
    return celery_app is not None
