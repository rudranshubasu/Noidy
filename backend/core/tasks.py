from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import Reminder, Task, TaskPriority, TaskStatus


async def create_task(
    db: AsyncSession,
    user_id: int,
    title: str,
    description: str | None = None,
    category: str | None = None,
    priority: TaskPriority = TaskPriority.medium,
    due_date: datetime | None = None,
    recurrence: str | None = None,
) -> Task:
    task = Task(
        user_id=user_id,
        title=title,
        description=description,
        category=category,
        priority=priority,
        status=TaskStatus.pending,
        due_date=due_date,
        recurrence=recurrence,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def get_tasks(
    db: AsyncSession,
    user_id: int,
    status: TaskStatus | None = None,
) -> list[Task]:
    query = select(Task).where(Task.user_id == user_id)
    if status:
        query = query.where(Task.status == status)
    query = query.order_by(Task.due_date.asc().nullslast(), Task.created_at.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_task_by_id(
    db: AsyncSession,
    task_id: int,
    user_id: int,
) -> Task | None:
    result = await db.execute(
        select(Task).where(Task.id == task_id, Task.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def update_task(
    db: AsyncSession,
    task_id: int,
    user_id: int,
    **fields,
) -> Task | None:
    task = await get_task_by_id(db, task_id, user_id)
    if not task:
        return None
    for key, value in fields.items():
        if hasattr(task, key) and value is not None:
            setattr(task, key, value)
    task.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(task)
    return task


async def create_reminder(
    db: AsyncSession,
    user_id: int,
    task_id: int,
    remind_at: datetime,
) -> Reminder:
    reminder = Reminder(
        user_id=user_id,
        task_id=task_id,
        remind_at=remind_at,
    )
    db.add(reminder)
    await db.commit()
    await db.refresh(reminder)
    return reminder


async def delete_task(
    db: AsyncSession,
    task_id: int,
    user_id: int,
) -> bool:
    task = await get_task_by_id(db, task_id, user_id)
    if not task:
        return False
    await db.delete(task)
    await db.commit()
    return True


async def mark_overdue_tasks(
    db: AsyncSession,
    user_id: int,
) -> int:
    """Mark all past-due pending tasks as overdue. Returns count updated."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        update(Task)
        .where(
            Task.user_id == user_id,
            Task.status == TaskStatus.pending,
            Task.due_date < now,
            Task.due_date.is_not(None),
        )
        .values(status=TaskStatus.overdue)
    )
    await db.commit()
    return result.rowcount # type: ignore