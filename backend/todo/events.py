from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class ChangedVia(StrEnum):
    WEB = "web"
    TELEGRAM = "telegram"


@dataclass(frozen=True, kw_only=True)
class TaskData:
    task_id: int
    user_id: int
    tg_id: int | None
    changed_via: ChangedVia
    title: str
    body: str
    completed: bool
    deadline: datetime
    priority: int
    category: str
