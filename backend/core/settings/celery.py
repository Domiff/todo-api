from celery.schedules import crontab

from core.settings.base import TIME_ZONE
from core.settings.rabbitmq import RABBITMQ_URL

CELERY_BROKER_URL = RABBITMQ_URL
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BEAT_SCHEDULE = {
    "notify-overdue-tasks": {
        "task": "todo.tasks.notify_overdue_tasks",
        "schedule": crontab(minute=0),
    },
}
