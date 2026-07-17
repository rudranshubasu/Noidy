from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db, MoodMode, TaskPriority
from core.tasks import (
    create_reminder,
    create_task,
    get_task_by_id,
    get_tasks,
    update_task,
    delete_task,
    TaskStatus,
)
from core.scheduler import schedule_reminder
from core.mood import get_current_mood, calculate_mood_score, save_mood_score
from core.personality import build_system_prompt
from core.memory import add_memory, get_memories
from core.task_parser import (
    create_task_from_data,
    extract_task_block,
    extract_task_edit_block,
    extract_task_delete_block,
    extract_reminder_block,
    parse_remind_at_utc,
)
from router.ai_router import route_message, route_message_stream

router = APIRouter()


# --- Pydantic Schemas ---

class ChatRequest(BaseModel):
    user_id: int
    message: str
    api_key: str | None = None


class ChatResponse(BaseModel):
    reply: str
    routed_to: str
    mood: str


class TaskCreate(BaseModel):
    user_id: int
    title: str
    description: str | None = None
    category: str | None = None
    priority: str = "medium"
    due_date: str | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    category: str | None = None
    priority: str | None = None
    status: str | None = None
    due_date: str | None = None


def _format_task_list(tasks) -> str:
    if not tasks:
        return "## Current Tasks\nNone."
    lines = ["## Current Tasks"]
    for i, task in enumerate(tasks, start=1):
        due = (
            task.due_date.strftime("%Y-%m-%d %H:%M")
            if task.due_date
            else "none"
        )
        status = task.status.value if hasattr(task.status, "value") else task.status
        priority = (
            task.priority.value if hasattr(task.priority, "value") else task.priority
        )
        lines.append(
            f"{i}. [id={task.id}] {task.title} ({status}, {priority}, due: {due})"
        )
    return "\n".join(lines)


def _build_extra_context(tasks, memory_context: str | None) -> str:
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    parts = [f"## Current UTC Time\n{now_utc}", _format_task_list(tasks)]
    if memory_context:
        parts.append(f"Relevant context from memory:\n{memory_context}")
    return "\n\n".join(parts)


_STATUS_ALIASES: dict[str, TaskStatus] = {
    "completed": TaskStatus.done,
    "complete": TaskStatus.done,
    "done": TaskStatus.done,
    "pending": TaskStatus.pending,
    "in_progress": TaskStatus.in_progress,
    "in progress": TaskStatus.in_progress,
    "overdue": TaskStatus.overdue,
}


def _resolve_task_status(value: str) -> TaskStatus | None:
    key = value.strip().lower().replace(" ", "_")
    if key in _STATUS_ALIASES:
        return _STATUS_ALIASES[key]
    try:
        return TaskStatus(key)
    except ValueError:
        return None


def _edit_data_to_update_fields(edit_data: dict) -> dict:
    """Map remaining edit_data keys (after id is removed) to update_task kwargs."""
    priority_map = {
        "low": TaskPriority.low,
        "medium": TaskPriority.medium,
        "high": TaskPriority.high,
    }
    update_fields: dict = {}
    for key, value in edit_data.items():
        if key == "priority":
            update_fields["priority"] = priority_map.get(
                str(value).lower(), TaskPriority.medium
            )
        elif key == "status":
            status = _resolve_task_status(str(value))
            if status is not None:
                update_fields["status"] = status
        elif key == "due_date":
            if value and str(value) != "null":
                try:
                    update_fields["due_date"] = datetime.strptime(
                        str(value), "%Y-%m-%d %H:%M"
                    )
                except ValueError:
                    pass
        else:
            update_fields[key] = value
    return update_fields


# --- Chat ---

@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    # Get current mood
    mode = await get_current_mood(db, request.user_id)

    # Fetch relevant memories and current tasks
    memory_context = await get_memories(request.user_id, request.message)
    tasks = await get_tasks(db, request.user_id)
    extra_context = _build_extra_context(tasks, memory_context or None)

    # Build system prompt
    system_prompt = build_system_prompt(mode, extra_context=extra_context)

    # Build message history (single turn for now)
    messages = [{"role": "user", "content": request.message}]

    # Route to local or cloud
    result = await route_message(
        messages=messages,
        system_prompt=system_prompt,
        api_key=request.api_key,
    )

    # Save message + reply to memory
    background_tasks.add_task(add_memory, request.user_id, f"User: {request.message}")
    background_tasks.add_task(add_memory, request.user_id, f"Noidy: {result['reply']}")

    # Recalculate and save mood after interaction
    score, new_mode = await calculate_mood_score(db, request.user_id)
    await save_mood_score(db, request.user_id, score, new_mode)

    return ChatResponse(
        reply=result["reply"],
        routed_to=result["routed_to"],
        mood=new_mode.value,
    )


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    mode = await get_current_mood(db, request.user_id)
    memory_context = await get_memories(request.user_id, request.message)
    tasks = await get_tasks(db, request.user_id)
    extra_context = _build_extra_context(tasks, memory_context or None)
    system_prompt = build_system_prompt(mode, extra_context=extra_context)
    messages = [{"role": "user", "content": request.message}]

    stream, routed_to = await route_message_stream(
        messages=messages,
        system_prompt=system_prompt,
        api_key=request.api_key,
    )

    async def generate():
        full_reply: list[str] = []
        async for token in stream:
            full_reply.append(token)
            yield json.dumps({"token": token}) + "\n"

        assembled = "".join(full_reply)
        print("[chat/stream] assembled reply (pre-extraction):", repr(assembled))
        clean_reply, task_data = extract_task_block(assembled)

        created_task = None
        if task_data:
            created_task = await create_task_from_data(db, request.user_id, task_data)
            yield f"data: {json.dumps({'task_created': True})}\n\n"

        clean_reply, reminder_data = extract_reminder_block(clean_reply)
        if reminder_data:
            task_id = created_task.id if created_task else reminder_data["task_id"]
            remind_at = parse_remind_at_utc(reminder_data["remind_at"])
            if remind_at:
                task = await get_task_by_id(db, task_id, request.user_id)
                if task:
                    message = f"Reminder: {task.title}"
                    reminder = await create_reminder(
                        db, request.user_id, task_id, remind_at
                    )
                    await schedule_reminder(reminder.id, remind_at, message)

        clean_reply, edit_data = extract_task_edit_block(clean_reply)
        print(
            "[chat/stream] extract_task_edit_block:",
            "found" if edit_data else "not found",
            edit_data,
        )
        if edit_data:
            task_id = edit_data.pop("id")
            update_fields = _edit_data_to_update_fields(edit_data)
            updated_task = await update_task(db, task_id, request.user_id, **update_fields)
            print(
                "[chat/stream] update_task called:",
                f"task_id={task_id}",
                f"fields={update_fields}",
                f"returned={updated_task!r}",
            )
            yield f"data: {json.dumps({'task_updated': True})}\n\n"

        clean_reply, delete_data = extract_task_delete_block(clean_reply)
        if delete_data:
            await delete_task(db, delete_data["id"], request.user_id)
            yield f"data: {json.dumps({'task_deleted': True})}\n\n"

        background_tasks.add_task(add_memory, request.user_id, f"User: {request.message}")
        background_tasks.add_task(add_memory, request.user_id, f"Noidy: {clean_reply}")

        score, new_mode = await calculate_mood_score(db, request.user_id)
        await save_mood_score(db, request.user_id, score, new_mode)

        yield f"data: {json.dumps({'done': True, 'mood': new_mode.value})}\n\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


# --- Tasks ---

@router.post("/tasks")
async def create_new_task(
    payload: TaskCreate,
    db: AsyncSession = Depends(get_db),
):
    task = await create_task(
        db=db,
        user_id=payload.user_id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
    )
    return {"id": task.id, "title": task.title, "status": task.status}


@router.get("/tasks/{user_id}")
async def list_tasks(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    tasks = await get_tasks(db, user_id)
    return [
        {
            "id": t.id,
            "title": t.title,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "due_date": t.due_date,
        }
        for t in tasks
    ]


@router.patch("/tasks/{task_id}")
async def edit_task(
    task_id: int,
    payload: TaskUpdate,
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    task = await update_task(
        db, task_id, user_id,
        **payload.model_dump(exclude_none=True)
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"id": task.id, "title": task.title, "status": task.status}


@router.delete("/tasks/{task_id}")
async def remove_task(
    task_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    deleted = await delete_task(db, task_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"deleted": True}


# --- Mood ---

@router.get("/mood/{user_id}")
async def current_mood(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    mode = await get_current_mood(db, user_id)
    return {"mood": mode.value}