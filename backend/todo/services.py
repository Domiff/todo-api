from datetime import datetime
from typing import Any

from django.conf import settings
from django.utils import timezone

from core.rabbitmq import Event, publish
from todo.events import ChangedVia, TaskData
from todo.models import Task


def resolve_completed_at(task: Task, completed: bool) -> datetime | None:
    if completed == task.completed:
        return task.completed_at
    return timezone.now() if completed else None


class TaskService:
    @staticmethod
    def _task_data(
        task: Task, changed_via: ChangedVia, tg_id: int | None = None
    ) -> TaskData:
        return TaskData(
            task_id=task.pk,
            user_id=task.creator,
            tg_id=tg_id,
            changed_via=changed_via,
            title=task.title,
            body=task.body,
            completed=task.completed,
            priority=task.priority,
            category=task.category.slug if task.category else "",
            deadline=task.deadline,
        )

    @staticmethod
    async def _publish(event_type: str, routing_key: str, data: TaskData) -> None:
        event = Event(type=event_type, subject=f"tasks/{data.task_id}", data=data)
        await publish(event=event, routing_key=routing_key)

    async def create(
        self,
        user_id: int,
        data: dict[str, Any],
        changed_via: ChangedVia,
        tg_id: int | None = None,
    ) -> Task:
        task = await Task.objects.acreate(creator=user_id, **data)

        await self._publish(
            settings.TASK_EVENT_TYPES["created"],
            settings.TASK_ROUTING_KEYS["created"],
            self._task_data(task, changed_via, tg_id),
        )
        return task

    async def update(
        self,
        task: Task,
        data: dict[str, Any],
        changed_via: ChangedVia,
        tg_id: int | None = None,
    ) -> Task:
        if "deadline" in data and data["deadline"] != task.deadline:
            task.overdue_notified = False
        completed_at = resolve_completed_at(task, data.get("completed", task.completed))
        for field, value in data.items():
            setattr(task, field, value)
        task.completed_at = completed_at
        await task.asave()

        await self._publish(
            settings.TASK_EVENT_TYPES["updated"],
            settings.TASK_ROUTING_KEYS["updated"],
            self._task_data(task, changed_via, tg_id),
        )
        return task

    async def set_completed(
        self,
        task: Task,
        completed: bool,
        changed_via: ChangedVia,
        tg_id: int | None = None,
    ) -> Task:
        if task.completed == completed:
            return task

        task.completed_at = resolve_completed_at(task, completed)
        task.completed = completed
        await task.asave(update_fields=["completed", "completed_at", "updated_at"])

        await self._publish(
            settings.TASK_EVENT_TYPES["updated"],
            settings.TASK_ROUTING_KEYS["updated"],
            self._task_data(task, changed_via, tg_id),
        )
        return task

    async def delete(
        self, task: Task, changed_via: ChangedVia, tg_id: int | None = None
    ) -> None:
        data = self._task_data(task, changed_via, tg_id)
        await task.adelete()

        await self._publish(
            settings.TASK_EVENT_TYPES["deleted"],
            settings.TASK_ROUTING_KEYS["deleted"],
            data,
        )

    async def publish_overdue(self, task: Task) -> None:
        await self._publish(
            settings.TASK_EVENT_TYPES["overdue"],
            settings.TASK_ROUTING_KEYS["overdue"],
            self._task_data(task, ChangedVia.WEB),
        )
        await Task.objects.filter(pk=task.pk).aupdate(overdue_notified=True)


task_service = TaskService()
