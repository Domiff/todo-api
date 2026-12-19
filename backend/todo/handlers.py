import json
import logging

from django.conf import settings

from core.rabbitmq import Handler, get_event_type
from todo.models import Task

logger = logging.getLogger(__name__)


async def _handle_user_deleted(body: bytes) -> None:
    user_id = json.loads(body)["data"]["id"]
    deleted, _ = await Task.objects.filter(creator=user_id).adelete()
    logger.info(
        "Deleted tasks for user",
        extra={"user_id": user_id, "count": deleted},
    )


_HANDLERS: dict[str, Handler] = {
    settings.USER_EVENT_TYPES["deleted"]: _handle_user_deleted,
}


async def handle_user_event(body: bytes) -> None:
    event_type = get_event_type(body)
    handler = _HANDLERS.get(event_type)
    if handler is None:
        raise ValueError(f"Unexpected event type: {event_type}")
    await handler(body)
