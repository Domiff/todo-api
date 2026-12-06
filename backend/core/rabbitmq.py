import asyncio
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from aio_pika import connect_robust, DeliveryMode, Message
from aio_pika.abc import AbstractChannel, AbstractRobustConnection
from django.conf import settings

TASKS_EXCHANGE = "todo.tasks"

_connection: AbstractRobustConnection | None = None
_channel: AbstractChannel | None = None
_lock = asyncio.Lock()


def to_json_value(value: object):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"{type(value).__name__} is not JSON serializable")


@dataclass(frozen=True, kw_only=True)
class Event:
    specversion: str = "1.0"
    id: UUID = field(default_factory=uuid4)
    source: str = "todo-api"
    type: str
    time: datetime = field(default_factory=lambda: datetime.now(UTC))
    subject: str
    datacontenttype: str = "application/json"
    data: Any

    def to_bytes(self) -> bytes:
        return json.dumps(asdict(self), default=to_json_value).encode()


class TaskRoutingKey(StrEnum):
    CREATED = "tasks.created"
    UPDATED = "tasks.updated"
    DELETED = "tasks.deleted"


async def publish(event: Event, routing_key: TaskRoutingKey) -> None:
    channel = await get_channel()
    exchange = await channel.get_exchange(name=TASKS_EXCHANGE, ensure=False)

    await exchange.publish(
        routing_key=routing_key,
        message=Message(body=event.to_bytes(), delivery_mode=DeliveryMode.PERSISTENT),
    )


async def get_channel() -> AbstractChannel:
    global _connection, _channel

    if _channel is not None and not _channel.is_closed:
        return _channel

    async with _lock:
        if _channel is not None and not _channel.is_closed:
            return _channel

        if _connection is None or _connection.is_closed:
            _connection = await connect_robust(url=settings.RABBITMQ_URL)

        _channel = await _connection.channel()

        return _channel


async def close() -> None:
    global _connection, _channel

    if _connection is not None and not _connection.is_closed:
        await _connection.close()
    _connection = _channel = None
