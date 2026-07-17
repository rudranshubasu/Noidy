import httpx
import json
from typing import AsyncGenerator

OLLAMA_BASE_URL = "http://localhost:11434"
LOCAL_MODEL = "gemma4:e2b"  # swap to e4b if needed


async def chat_local(
    messages: list[dict],
    stream: bool = False,
    system_prompt: str | None = None,
) -> str | AsyncGenerator[str, None]:
    """
    Send a chat request to the local Ollama model.
    Returns full response string, or async generator if streaming.
    """
    full_messages = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    payload = {
        "model": LOCAL_MODEL,
        "messages": full_messages,
        "stream": stream,
    }

    if not stream:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return data["message"]["content"]

    async def stream_generator() -> AsyncGenerator[str, None]:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.strip():
                        chunk = json.loads(line)
                        if content := chunk.get("message", {}).get("content"):
                            yield content
                        if chunk.get("done"):
                            break

    return stream_generator()


async def get_complexity_verdict(user_message: str) -> str:
    """
    Ask local Gemma to classify message complexity.
    Returns: 'simple' or 'complex'
    """
    payload = {
        "model": LOCAL_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Routing classifier only. "
                    "Reply with exactly one word: 'simple' or 'complex'. "
                    "Simple: tasks, reminders, short chat. "
                    "Complex: planning, emotional support, pattern analysis."
                ),
            },
            {"role": "user", "content": user_message},
        ],
        "stream": False,
        "options": {
            "num_predict": 3,
            "temperature": 0.0,
        },
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload)
        response.raise_for_status()
        verdict = response.json()["message"]["content"].strip().lower()
        return verdict if verdict in ("simple", "complex") else "simple"
