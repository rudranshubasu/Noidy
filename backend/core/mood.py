from __future__ import annotations

from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import Task, TaskStatus, MoodScore, MoodMode


# --- Thresholds ---
HYPE_THRESHOLD = 0.65
BOSS_THRESHOLD = 0.30


async def calculate_mood_score(
    db: AsyncSession,
    user_id: int,
) -> tuple[float, MoodMode]:
    """
    Calculate a mood score (0.0 - 1.0) based on task activity.
    Returns (score, mode).
    """
    now = datetime.now(timezone.utc)
    window = now - timedelta(days=7)  # look at last 7 days

    # Tasks completed in last 7 days
    completed = await db.execute(
        select(func.count()).where(
            Task.user_id == user_id,
            Task.status == TaskStatus.done,
            Task.updated_at >= window,
        )
    )
    completed_count = completed.scalar_one()

    # Overdue tasks
    overdue = await db.execute(
        select(func.count()).where(
            Task.user_id == user_id,
            Task.status == TaskStatus.overdue,
        )
    )
    overdue_count = overdue.scalar_one()

    # Pending tasks older than 3 days (stale)
    stale_cutoff = now - timedelta(days=3)
    stale = await db.execute(
        select(func.count()).where(
            Task.user_id == user_id,
            Task.status == TaskStatus.pending,
            Task.created_at <= stale_cutoff,
        )
    )
    stale_count = stale.scalar_one()

    # Score formula
    total_negative = overdue_count + stale_count
    if completed_count == 0 and total_negative == 0:
        score = 0.5  # neutral — no data yet
    else:
        total = completed_count + total_negative
        score = completed_count / total if total > 0 else 0.5

    # Clamp between 0 and 1
    score = max(0.0, min(1.0, score))

    # Determine mode
    if score >= HYPE_THRESHOLD:
        mode = MoodMode.hype
    elif score <= BOSS_THRESHOLD:
        mode = MoodMode.boss
    else:
        mode = MoodMode.sass

    return score, mode


async def save_mood_score(
    db: AsyncSession,
    user_id: int,
    score: float,
    mode: MoodMode,
) -> MoodScore:
    """Persist the calculated mood score."""
    entry = MoodScore(
        user_id=user_id,
        score=score,
        mode=mode,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def get_current_mood(
    db: AsyncSession,
    user_id: int,
) -> MoodMode:
    """
    Get the most recent mood mode for a user.
    Recalculates and saves if none exists.
    """
    result = await db.execute(
        select(MoodScore)
        .where(MoodScore.user_id == user_id)
        .order_by(MoodScore.calculated_at.desc())
        .limit(1)
    )
    latest = result.scalar_one_or_none()

    if not latest:
        score, mode = await calculate_mood_score(db, user_id)
        await save_mood_score(db, user_id, score, mode)
        return mode

    return latest.mode