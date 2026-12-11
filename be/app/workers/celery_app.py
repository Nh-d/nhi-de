from celery import Celery
from celery.signals import worker_process_shutdown

from app.core.config import get_settings
from app.core.database import dispose_worker_engine, run_in_worker_loop

settings = get_settings()

celery_app = Celery(
    "nhi_de_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Ho_Chi_Minh",
    enable_utc=True,
    task_track_started=True,
)


@worker_process_shutdown.connect
def _shutdown_worker_db_pool(**_: object) -> None:
    """Dispose pooled asyncpg connections when a Celery worker process exits."""
    run_in_worker_loop(dispose_worker_engine())
