from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from core.settings_store import (
    get_openrouter_api_key_masked,
    save_openrouter_api_key,
)

router = APIRouter()


class SettingsUpdate(BaseModel):
    openrouter_api_key: str


class SettingsResponse(BaseModel):
    openrouter_api_key: str


@router.get("/settings", response_model=SettingsResponse)
async def get_settings(user_id: int = 1) -> SettingsResponse:
    return SettingsResponse(openrouter_api_key=get_openrouter_api_key_masked(user_id))


@router.post("/settings", response_model=SettingsResponse)
async def update_settings(
    payload: SettingsUpdate,
    user_id: int = 1,
) -> SettingsResponse:
    key = payload.openrouter_api_key.strip()
    masked = get_openrouter_api_key_masked(user_id)
    if key and key != masked:
        save_openrouter_api_key(user_id, key)
    return SettingsResponse(openrouter_api_key=get_openrouter_api_key_masked(user_id))
