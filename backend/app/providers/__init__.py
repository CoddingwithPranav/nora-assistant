"""Provider registry.

Each backend is registered under a name and selected by config, so switching
speech or language engines is an env-var change:

    LLM_PROVIDER=openai-compatible   # any /v1 endpoint: llama.cpp, vLLM, Ollama
    STT_PROVIDER=faster-whisper
    TTS_PROVIDER=kokoro

Adding one is two steps and touches nothing else:

1. Write a class satisfying the matching Protocol in `base.py`.
2. Register it below with its name.

Factories are imported lazily so that installing, say, a Piper TTS backend does
not force every other provider's dependencies into the image.
"""

from typing import Callable, Optional

from app.config import LLM_PROVIDER, STT_PROVIDER, TTS_PROVIDER
from app.providers.base import LLMProvider, STTProvider, TTSProvider


def _openai_llm() -> LLMProvider:
    from app.providers.llm_openai import OpenAICompatibleLLM

    return OpenAICompatibleLLM()


def _faster_whisper_stt() -> STTProvider:
    from app.providers.stt_faster_whisper import FasterWhisperSTT

    return FasterWhisperSTT()


def _kokoro_tts() -> TTSProvider:
    from app.providers.tts_kokoro import KokoroTTS

    return KokoroTTS()


LLM_PROVIDERS: dict[str, Callable[[], LLMProvider]] = {
    "openai-compatible": _openai_llm,
    # Aliases: same wire protocol, different server.
    "llama.cpp": _openai_llm,
    "ollama": _openai_llm,
    "vllm": _openai_llm,
    "openai": _openai_llm,
}

STT_PROVIDERS: dict[str, Callable[[], STTProvider]] = {
    "faster-whisper": _faster_whisper_stt,
}

TTS_PROVIDERS: dict[str, Callable[[], TTSProvider]] = {
    "kokoro": _kokoro_tts,
}

# Resolved once and reused: these own loaded model weights.
_llm: Optional[LLMProvider] = None
_stt: Optional[STTProvider] = None
_tts: Optional[TTSProvider] = None


def _resolve(kind: str, registry: dict, name: str):
    try:
        factory = registry[name]
    except KeyError:
        raise RuntimeError(
            f"Unknown {kind} provider {name!r}. "
            f"Available: {', '.join(sorted(registry))}"
        ) from None
    return factory()


def get_llm() -> LLMProvider:
    global _llm
    if _llm is None:
        _llm = _resolve("LLM", LLM_PROVIDERS, LLM_PROVIDER)
    return _llm


def get_stt() -> STTProvider:
    global _stt
    if _stt is None:
        _stt = _resolve("STT", STT_PROVIDERS, STT_PROVIDER)
    return _stt


def get_tts() -> TTSProvider:
    global _tts
    if _tts is None:
        _tts = _resolve("TTS", TTS_PROVIDERS, TTS_PROVIDER)
    return _tts


__all__ = [
    "LLMProvider",
    "STTProvider",
    "TTSProvider",
    "get_llm",
    "get_stt",
    "get_tts",
    "LLM_PROVIDERS",
    "STT_PROVIDERS",
    "TTS_PROVIDERS",
]
