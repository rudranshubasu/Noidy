from __future__ import annotations
import json
import re
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from core.tasks import create_task
from db.database import Task, TaskPriority

TASK_PATTERN = re.compile(r'\[\[TASK:(.*?)\]\]', re.DOTALL)
EDIT_TASK_PATTERN = re.compile(r'\[\[EDIT_TASK:(.*?)\]\]', re.DOTALL)
DELETE_TASK_PATTERN = re.compile(r'\[\[DELETE_TASK:(.*?)\]\]', re.DOTALL)
REMINDER_PATTERN = re.compile(r'\[\[REMINDER:(.*?)\]\]', re.DOTALL)
REMINDER_BODY = re.compile(
    r'task_id\s*=\s*(\d+)\s*,\s*remind_at\s*=\s*(.+)',
    re.IGNORECASE | re.DOTALL,
)


def _parse_key_value_block(content: str) -> dict | None:
    """Parse 'id=1, title=foo' style content into a dict."""
    result: dict = {}
    for part in content.split(","):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, _, value = part.partition("=")
        key = key.strip()
        value = value.strip()
        if key == "id":
            try:
                result["id"] = int(value)
            except ValueError:
                return None
        else:
            result[key] = value
    if "id" not in result:
        return None
    return result


def extract_task_block(reply: str) -> tuple[str, dict | None]:
    """
    Strips [[TASK:...]] block from reply.
    Returns (clean_reply, task_data_or_None)
    """
    match = TASK_PATTERN.search(reply)
    if not match:
        return reply.strip(), None
    clean_reply = TASK_PATTERN.sub("", reply).strip()
    try:
        task_data = json.loads(match.group(1))
        return clean_reply, task_data
    except json.JSONDecodeError:
        return clean_reply, None


def extract_task_edit_block(reply: str) -> tuple[str, dict | None]:
    """
    Strips [[EDIT_TASK:...]] block from reply.
    Returns (clean_reply, edit_data_or_None)
    """
    match = EDIT_TASK_PATTERN.search(reply)
    if not match:
        return reply.strip(), None
    clean_reply = EDIT_TASK_PATTERN.sub("", reply).strip()
    edit_data = _parse_key_value_block(match.group(1))
    return clean_reply, edit_data


def extract_task_delete_block(reply: str) -> tuple[str, dict | None]:
    """
    Strips [[DELETE_TASK:...]] block from reply.
    Returns (clean_reply, delete_data_or_None)
    """
    match = DELETE_TASK_PATTERN.search(reply)
    if not match:
        return reply.strip(), None
    clean_reply = DELETE_TASK_PATTERN.sub("", reply).strip()
    delete_data = _parse_key_value_block(match.group(1))
    if delete_data is None:
        return clean_reply, None
    return clean_reply, {"id": delete_data["id"]}


def _parse_reminder_block(content: str) -> dict | None:
    match = REMINDER_BODY.match(content.strip())
    if not match:
        return None
    return {"task_id": int(match.group(1)), "remind_at": match.group(2).strip()}


def parse_remind_at_utc(value: str) -> datetime | None:
    value = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(value, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def extract_reminder_block(reply: str) -> tuple[str, dict | None]:
    """
    Strips [[REMINDER:...]] block from reply.
    Returns (clean_reply, reminder_data_or_None)
    """
    match = REMINDER_PATTERN.search(reply)
    if not match:
        return reply.strip(), None
    clean_reply = REMINDER_PATTERN.sub("", reply).strip()
    reminder_data = _parse_reminder_block(match.group(1))
    return clean_reply, reminder_data


async def create_task_from_data(
    db: AsyncSession,
    user_id: int,
    task_data: dict,
) -> Task:
    """Creates a task from extracted task data dict."""
    priority_map = {
        "low": TaskPriority.low,
        "medium": TaskPriority.medium,
        "high": TaskPriority.high,
    }
    due_date = None
    if task_data.get("due_date") and task_data["due_date"] != "null":
        try:
            due_date = datetime.strptime(task_data["due_date"], "%Y-%m-%d %H:%M")
        except ValueError:
            pass

    return await create_task(
        db=db,
        user_id=user_id,
        title=task_data.get("title", "Untitled task"),
        category=task_data.get("category"),
        priority=priority_map.get(task_data.get("priority", "medium"), TaskPriority.medium),
        due_date=due_date,
    )