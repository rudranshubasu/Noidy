import json
import os
from collections.abc import AsyncIterator

import httpx
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1/chat/completions"
CLOUD_MODEL = os.getenv("OPENROUTER_MODEL", "google/gemma-4-31b-it")


async def chat_cloud(
    messages: list[dict],
    system_prompt: str | None = None,
    api_key: str | None = None,
    timeout: int = 120,
) -> str:
    """
    Send a message to Gemma 4 31B via OpenRouter.
    Uses BYOK key if provided, else falls back to OPENROUTER_API_KEY.
    Returns the model's reply as a plain string.
    """
    key = api_key or os.getenv("OPENROUTER_API_KEY", "")

    if not key:
        raise ValueError("NO_KEY")  # caller handles upgrade prompt

    full_messages = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    payload = {
        "model": CLOUD_MODEL,
        "messages": full_messages,
        "temperature": 0.7,
    }

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://noidy.app",
        "X-Title": "Noidy",
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(OPENROUTER_BASE_URL, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    return data["choices"][0]["message"]["content"].strip()


async def chat_cloud_stream(
    messages: list[dict],
    system_prompt: str | None = None,
    api_key: str | None = None,
    timeout: int = 120,
) -> AsyncIterator[str]:
    key = api_key or os.getenv("OPENROUTER_API_KEY", "")

    if not key:
        raise ValueError("NO_KEY")

    full_messages = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    payload = {
        "model": CLOUD_MODEL,
        "messages": full_messages,
        "temperature": 0.7,
        "stream": True,
    }

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://noidy.app",
        "X-Title": "Noidy",
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream(
            "POST", OPENROUTER_BASE_URL, json=payload, headers=headers
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:].strip()
                if data == "[DONE]":
                    break
                chunk = json.loads(data)
                delta = chunk["choices"][0].get("delta", {})
                if content := delta.get("content"):
                    yield content