from __future__ import annotations
import os
from dotenv import load_dotenv
from mem0 import AsyncMemory

load_dotenv()

config = {
    "vector_store": {
        "provider": "qdrant",
        "config": {
            "host": os.getenv("QDRANT_HOST", "localhost"),
            "port": int(os.getenv("QDRANT_PORT", 6333)),
        },
    },
    "embedder": {
        "provider": "ollama",
        "config": {
            "model": os.getenv("EMBEDDING_MODEL", "nomic-embed-text"),
        },
    },
    "llm": {
        "provider": "ollama",
        "config": {
            "model": os.getenv("LOCAL_MODEL", "gemma4:e2b"),
        },
    },
}

memory = AsyncMemory.from_config(config)

async def add_memory(user_id: int, content: str) -> None:
    await memory.add(content, user_id=str(user_id))

async def get_memories(user_id: int, query: str) -> str:
    results = await memory.search(query, filters={"user_id": str(user_id)}, limit=5)
    if not results:
        return ""
    items = results if isinstance(results, list) else results.get("results", [])
    lines = [f"- {r['memory']}" for r in items if "memory" in r]
    return "\n".join(lines)

async def delete_memory(user_id: int, memory_id: str) -> None:
    await memory.delete(memory_id)

async def clear_all_memories(user_id: int) -> None:
    await memory.delete_all(filters={"user_id": str(user_id)})