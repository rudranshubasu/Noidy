from __future__ import annotations

from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import AsyncSessionLocal, Reminder, Task, TaskStatus
from sqlalchemy import select

scheduler = AsyncIOScheduler()


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.start()
        scheduler.add_job(
            _send_morning_briefing,
            trigger=CronTrigger(hour=8, minute=0),
            id="morning_briefing",
            replace_existing=True,
        )
        scheduler.add_job(
            _send_evening_wrapup,
            trigger=CronTrigger(hour=21, minute=0),
            id="evening_wrapup",
            replace_existing=True,
        )


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown()


async def _send_reminder(reminder_id: int, message: str) -> None:
    """Called by scheduler when a reminder fires. Marks it as sent."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Reminder).where(Reminder.id == reminder_id)
        )
        reminder = result.scalar_one_or_none()
        if reminder and not reminder.is_sent:
            reminder.is_sent = True
            await db.commit()
            from main import manager

            await manager.broadcast(
                {
                    "type": "reminder",
                    "message": message,
                    "reminder_id": reminder_id,
                }
            )


async def schedule_reminder(
    reminder_id: int,
    remind_at: datetime,
    message: str,
) -> None:
    """Schedule a one-off reminder at a specific datetime."""
    scheduler.add_job(
        _send_reminder,
        trigger=DateTrigger(run_date=remind_at),
        args=[reminder_id, message],
        id=f"reminder_{reminder_id}",
        replace_existing=True,
    )


async def cancel_reminder(reminder_id: int) -> None:
    """Cancel a scheduled reminder if it exists."""
    job_id = f"reminder_{reminder_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)


async def load_pending_reminders(db: AsyncSession) -> None:
    """
    On startup, reload all unsent future reminders from DB
    so they survive a server restart.
    """
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Reminder, Task)
        .join(Task, Reminder.task_id == Task.id)
        .where(
            Reminder.is_sent == False,  # noqa: E712
            Reminder.remind_at > now,
        )
    )
    rows = result.all()
    for reminder, task in rows:
        await schedule_reminder(
            reminder_id=reminder.id,
            remind_at=reminder.remind_at,
            message=f"Reminder: {task.title}",
        )


def _utc_day_bounds() -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


def _group_tasks_by_user(tasks: list[Task]) -> dict[int, list[Task]]:
    grouped: dict[int, list[Task]] = {}
    for task in tasks:
        grouped.setdefault(task.user_id, []).append(task)
    return grouped


def _format_morning_briefing(due_today: list[Task], overdue: list[Task]) -> str:
    lines = ["Good morning! ☀️ Here's what's on your plate today:"]
    if overdue:
        lines.append(f"\nOverdue ({len(overdue)}):")
        for task in overdue:
            lines.append(f"• {task.title}")
    if due_today:
        lines.append(f"\nDue today ({len(due_today)}):")
        for task in due_today:
            lines.append(f"• {task.title}")
    if not overdue and not due_today:
        lines.append("\nYou're all clear for today — nothing due. Enjoy it!")
    return "\n".join(lines)


def _format_evening_wrapup(completed_today: list[Task], still_open: list[Task]) -> str:
    lines = ["Evening check-in 🌙 Here's how your day went:"]
    if completed_today:
        lines.append(f"\nCompleted today ({len(completed_today)}):")
        for task in completed_today:
            lines.append(f"• {task.title}")
    else:
        lines.append("\nNo tasks marked done today yet.")
    if still_open:
        lines.append(f"\nStill on your list ({len(still_open)}):")
        for task in still_open:
            lines.append(f"• {task.title}")
    else:
        lines.append("\nNothing left pending — you closed out your list!")
    return "\n".join(lines)


async def _send_morning_briefing() -> None:
    from main import manager

    day_start, day_end = _utc_day_bounds()
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Task))
        all_tasks = list(result.scalars().all())

    for user_id, tasks in _group_tasks_by_user(all_tasks).items():
        overdue = [
            t
            for t in tasks
            if t.status == TaskStatus.overdue
            or (
                t.status in (TaskStatus.pending, TaskStatus.in_progress)
                and t.due_date is not None
                and t.due_date < day_start
            )
        ]
        due_today = [
            t
            for t in tasks
            if t.due_date is not None
            and day_start <= t.due_date < day_end
            and t.status not in (TaskStatus.done,)
        ]
        message = _format_morning_briefing(due_today, overdue)
        await manager.broadcast(
            {
                "type": "morning_briefing",
                "message": message,
                "user_id": user_id,
            }
        )


async def _send_evening_wrapup() -> None:
    from main import manager

    day_start, day_end = _utc_day_bounds()
    open_statuses = (TaskStatus.pending, TaskStatus.in_progress, TaskStatus.overdue)
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Task))
        all_tasks = list(result.scalars().all())

    for user_id, tasks in _group_tasks_by_user(all_tasks).items():
        completed_today = [
            t
            for t in tasks
            if t.status == TaskStatus.done
            and day_start <= t.updated_at < day_end
        ]
        still_open = [t for t in tasks if t.status in open_statuses]
        message = _format_evening_wrapup(completed_today, still_open)
        await manager.broadcast(
            {
                "type": "evening_wrapup",
                "message": message,
                "user_id": user_id,
            }
        )