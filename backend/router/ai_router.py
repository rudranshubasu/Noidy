from collections.abc import AsyncIterator
from typing import cast

from agents.local_model import chat_local, get_complexity_verdict
from agents.cloud_model import chat_cloud, chat_cloud_stream


async def route_message(
    messages: list[dict],
    system_prompt: str,
    api_key: str | None = None,
) -> dict:
    """
    Routes a message to local or cloud model based on complexity.
    Returns a dict with:
      - reply: the final response string
      - routed_to: "local" | "cloud" | "upgrade_prompt"
    """
    # Step 1 — ask local Gemma for complexity verdict
    last_user_message = next(
        (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
    )
    verdict = await get_complexity_verdict(last_user_message)

    # Step 2 — simple? local handles it
    if verdict == "simple":
        reply = await chat_local(messages, system_prompt=system_prompt)
        return {"reply": reply, "routed_to": "local"}

    # Step 3 — complex? try cloud
    try:
        reply = await chat_cloud(messages, system_prompt=system_prompt, api_key=api_key)
        return {"reply": reply, "routed_to": "cloud"}

    except ValueError as e:
        if str(e) == "NO_KEY":
            upgrade_msg = (
                "Hey, this one needs my full brain 🧠 "
                "You can add your own API key in Settings, "
                "or unlock Noidy Pro to get the full me."
            )
            return {"reply": upgrade_msg, "routed_to": "upgrade_prompt"}
        raise


_UPGRADE_MSG = (
    "Hey, this one needs my full brain 🧠 "
    "You can add your own API key in Settings, "
    "or unlock Noidy Pro to get the full me."
)


async def _single_chunk_stream(text: str) -> AsyncIterator[str]:
    yield text


async def route_message_stream(
    messages: list[dict],
    system_prompt: str,
    api_key: str | None = None,
) -> tuple[AsyncIterator[str], str]:
    last_user_message = next(
        (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
    )
    verdict = await get_complexity_verdict(last_user_message)

    if verdict == "simple":
        stream = cast(
            AsyncIterator[str],
            await chat_local(messages, stream=True, system_prompt=system_prompt),
        )
        return stream, "local"

    try:
        return chat_cloud_stream(
            messages, system_prompt=system_prompt, api_key=api_key
        ), "cloud"
    except ValueError as e:
        if str(e) == "NO_KEY":
            return _single_chunk_stream(_UPGRADE_MSG), "upgrade_prompt"
        raise