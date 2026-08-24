"""LLM over any OpenAI-compatible /v1 endpoint.

One implementation covers llama.cpp, vLLM, Ollama, LM Studio, TGI and OpenAI
itself -- they differ only in base URL, model id and API key. Point
LLM_BASE_URL somewhere else and nothing in this file needs to change.
"""

from collections.abc import AsyncIterator

import httpx
from openai import AsyncOpenAI

from app.config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_STRIP_THINK,
    LLM_TEMPERATURE,
    LLM_TOP_P,
)
from app.providers.reasoning import ThinkFilter


class OpenAICompatibleLLM:
    """Streaming chat against an OpenAI-shaped API."""

    name = "openai-compatible"

    def __init__(self) -> None:
        # Connect fast but read slow: if the server is not up we want an error
        # in seconds, while a long answer still gets two minutes to generate.
        self.client = AsyncOpenAI(
            base_url=LLM_BASE_URL,
            api_key=LLM_API_KEY,
            timeout=httpx.Timeout(connect=5.0, read=120.0, write=10.0, pool=5.0),
        )

    async def stream_chat(
        self, messages: list[dict], *, think: bool = False
    ) -> AsyncIterator[str]:
        stream = await self.client.chat.completions.create(
            model=LLM_MODEL,
            messages=messages,
            stream=True,
            temperature=LLM_TEMPERATURE,
            top_p=LLM_TOP_P,
            max_tokens=LLM_MAX_TOKENS,
            # Per-request reasoning control. llama.cpp honours both keys and
            # other servers ignore unknown fields, so this is safe to always
            # send. Reasoning stays internal either way: with
            # --reasoning-format deepseek the trace arrives as
            # `reasoning_content`, which is never read below.
            extra_body={
                "chat_template_kwargs": {"enable_thinking": think},
                "reasoning_budget": -1 if think else 0,
            },
        )

        # Last line of defence, for models that emit the trace inline anyway.
        filter_ = ThinkFilter() if LLM_STRIP_THINK else None

        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if not delta or not delta.content:
                continue
            text = filter_.push(delta.content) if filter_ else delta.content
            if text:
                yield text

        if filter_:
            remainder = filter_.flush()
            if remainder:
                yield remainder

    async def complete_chat(self, messages: list[dict]) -> str:
        return "".join([part async for part in self.stream_chat(messages)])

    async def warm(self) -> None:
        """Force the server to load the model so the first real turn is fast."""
        try:
            await self.client.chat.completions.create(
                model=LLM_MODEL,
                messages=[{"role": "user", "content": "hi"}],
                max_tokens=1,
            )
            print("LLM warm", flush=True)
        except Exception as exc:
            print(f"LLM warm-up skipped ({exc.__class__.__name__})", flush=True)

    async def probe(self) -> dict:
        try:
            async with httpx.AsyncClient(timeout=3) as http:
                response = await http.get(f"{LLM_BASE_URL.rstrip('/')}/models")
                response.raise_for_status()
                loaded = [entry["id"] for entry in response.json().get("data", [])]
        except Exception as exc:
            # httpx connect errors frequently stringify to "", which tells the
            # user nothing about what went wrong.
            return {
                "provider": self.name,
                "reachable": False,
                "url": LLM_BASE_URL,
                "expected_model": LLM_MODEL,
                "error": str(exc) or exc.__class__.__name__,
                "hint": (
                    "The llm service is not answering yet. On first run it is "
                    "downloading the model -- check `docker compose logs -f llm`."
                ),
            }
        return {
            "provider": self.name,
            "reachable": True,
            "url": LLM_BASE_URL,
            "expected_model": LLM_MODEL,
            "loaded_models": loaded,
            # A single-model server being up is a single-model server being ready.
            "ready": bool(loaded),
        }
