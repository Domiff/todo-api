from asgiref.sync import async_to_sync
from celery import shared_task
from django.utils import timezone

from core.rabbitmq import close
from todo.models import Task
from todo.services import task_service


@shared_task
def notify_overdue_tasks() -> None:
    publish_overdue = async_to_sync(task_service.publish_overdue)
    try:
        for task in Task.objects.filter(
            completed=False,
            overdue_notified=False,
            deadline__lt=timezone.now(),
        ).select_related("category"):
            publish_overdue(task)
    finally:
        async_to_sync(close)()
