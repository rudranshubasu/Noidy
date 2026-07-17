from __future__ import annotations

import json
from pathlib import Path

_SETTINGS_PATH = Path(__file__).resolve().parent.parent / "data" / "settings.json"


def _load_all() -> dict[str, dict[str, str]]:
    if not _SETTINGS_PATH.exists():
        return {}
    with _SETTINGS_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def _save_all(data: dict[str, dict[str, str]]) -> None:
    _SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _SETTINGS_PATH.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def mask_api_key(key: str) -> str:
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}{'*' * (len(key) - 8)}{key[-4:]}"


def get_openrouter_api_key(user_id: int = 1) -> str | None:
    data = _load_all()
    user_settings = data.get(str(user_id), {})
    key = user_settings.get("openrouter_api_key")
    return key if key else None


def get_openrouter_api_key_masked(user_id: int = 1) -> str:
    key = get_openrouter_api_key(user_id)
    return mask_api_key(key) if key else ""


def save_openrouter_api_key(user_id: int, api_key: str) -> None:
    data = _load_all()
    user_key = str(user_id)
    if user_key not in data:
        data[user_key] = {}
    data[user_key]["openrouter_api_key"] = api_key.strip()
    _save_all(data)
