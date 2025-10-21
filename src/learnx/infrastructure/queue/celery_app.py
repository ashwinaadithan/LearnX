from celery import Celery, Task
from celery.signals import task_prerun, task_postrun, task_failure
import structlog

from learnx.config import settings

logger = structlog.get_logger(__name__)


# Create Celery app
celery_app = Celery(
    'learnx',
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend
)

# Configure Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # Task execution
    task_acks_late=settings.celery_task_acks_late,
    task_reject_on_worker_lost=True,
    task_time_limit=settings.celery_task_time_limit,
    task_soft_time_limit=settings.celery_task_soft_time_limit,
    
    # Worker configuration
    worker_prefetch_multiplier=settings.celery_worker_prefetch_multiplier,
    worker_max_tasks_per_child=1000,
    worker_disable_rate_limits=False,
    
    # Result backend
    result_expires=3600,
    result_persistent=True,
    
    # Task routes
    task_routes={
        'learnx.workers.tasks.generate_lesson_task': {'queue': 'generation'},
        'learnx.workers.tasks.embed_and_index_chunks_task': {'queue': 'embedding'},
        'learnx.workers.tasks.generate_assessments_task': {'queue': 'assessment'},
        'learnx.workers.tasks.validate_lesson_task': {'queue': 'validation'},
    },
    
    # Beat schedule (periodic tasks)
    beat_schedule={
        'cleanup-expired-locks': {
            'task': 'learnx.workers.tasks.cleanup_expired_locks',
            'schedule': 300.0,  # Every 5 minutes
        },
        'aggregate-model-usage': {
            'task': 'learnx.workers.tasks.aggregate_model_usage',
            'schedule': 3600.0,  # Every hour
        },
    }
)


class LoggingTask(Task):
    """Base task class with logging."""
    
    def __call__(self, *args, **kwargs):
        logger.info(
            "task_started",
            task_name=self.name,
            task_id=self.request.id,
            args=args[:3] if args else None,  # Log first 3 args only
        )
        return super().__call__(*args, **kwargs)
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure."""
        logger.error(
            "task_failed",
            task_name=self.name,
            task_id=task_id,
            error=str(exc),
            exc_info=einfo
        )
        super().on_failure(exc, task_id, args, kwargs, einfo)
    
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Handle task retry."""
        logger.warning(
            "task_retry",
            task_name=self.name,
            task_id=task_id,
            retry_count=self.request.retries,
            error=str(exc)
        )
        super().on_retry(exc, task_id, args, kwargs, einfo)
    
    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success."""
        logger.info(
            "task_completed",
            task_name=self.name,
            task_id=task_id
        )
        super().on_success(retval, task_id, args, kwargs)


# Set default task base class
celery_app.Task = LoggingTask


# Signal handlers
@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, **kwargs):
    """Log before task execution."""
    logger.debug("task_prerun", task_name=task.name, task_id=task_id)


@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, **kwargs):
    """Log after task execution."""
    logger.debug("task_postrun", task_name=task.name, task_id=task_id)


@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, **kwargs):
    """Log task failures."""
    logger.error(
        "task_failure_signal",
        task_name=sender.name if sender else "unknown",
        task_id=task_id,
        error=str(exception)
    )