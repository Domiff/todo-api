from core.settings.env import env

RABBITMQ = {
    "USER": env("RABBITMQ_USER"),
    "PASSWORD": env("RABBITMQ_PASSWORD"),
    "HOST": env("RABBITMQ_HOST"),
    "PORT": env("RABBITMQ_PORT"),
}

RABBITMQ_URL = (
    f"amqp://{RABBITMQ['USER']}:{RABBITMQ['PASSWORD']}"
    f"@{RABBITMQ['HOST']}:{RABBITMQ['PORT']}//"
)

TASKS_EXCHANGE = "todo.tasks"
USERS_QUEUE = "todo-api.users"

TASK_ROUTING_KEYS = {
    "created": "tasks.created",
    "updated": "tasks.updated",
    "deleted": "tasks.deleted",
    "overdue": "tasks.overdue",
}

TASK_EVENT_TYPES = {
    "created": "todo.task.created.v1",
    "updated": "todo.task.updated.v1",
    "deleted": "todo.task.deleted.v1",
    "overdue": "todo.task.overdue.v1",
}

USER_EVENT_TYPES = {
    "deleted": "todo.user.deleted.v1",
}
