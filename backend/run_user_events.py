import asyncio
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from core.rabbitmq import USERS_QUEUE, close, consume
from todo.handlers import handle_user_event


async def main() -> None:
    try:
        await consume(handle_user_event, USERS_QUEUE)
    finally:
        await close()


if __name__ == "__main__":
    asyncio.run(main())