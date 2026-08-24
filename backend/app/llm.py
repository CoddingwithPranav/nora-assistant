"""Application-facing LLM API.

A facade over the configured provider (see `app.providers`), so call sites do
not care whether the model is served by llama.cpp, Ollama or a hosted API.
Prompt construction lives here because it is Nora's, not the provider's.
"""

from collections.abc import AsyncIterator

from app.config import SYSTEM_PROMPT
from app.providers import get_llm


def build_messages(history: list[dict], user_message: str) -> list[dict]:
    """Prefix the Nora persona onto prior turns plus the new user message."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        *history,
        {"role": "user", "content": user_message},
    ]


async def stream_chat(
    messages: list[dict], *, think: bool = False
) -> AsyncIterator[str]:
    """Yield reply text as it is generated. Never yields reasoning traces."""
    async for delta in get_llm().stream_chat(messages, think=think):
        yield delta


async def complete_chat(messages: list[dict]) -> str:
    return await get_llm().complete_chat(messages)


async def warm() -> None:
    await get_llm().warm()


async def probe() -> dict:
    return await get_llm().probe()
