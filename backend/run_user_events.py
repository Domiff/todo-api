import asyncio
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from django.conf import settings

from core.rabbitmq import close, consume
from todo.handlers import handle_user_event


async def main() -> None:
    try:
        await consume(handle_user_event, settings.USERS_QUEUE)
    finally:
        await close()


if __name__ == "__main__":
    asyncio.run(main())
