"""Application-facing speech-to-text API.

A facade over the configured provider (see `app.providers`).
"""

from app.config import VAD_RATE
from app.providers import get_stt


def load() -> None:
    """Preload weights. Blocking -- called via asyncio.to_thread at startup."""
    get_stt().load()


def transcribe_pcm(
    pcm: bytes, sample_rate: int = VAD_RATE, generation: int = -1
) -> str:
    """Transcribe mono s16 PCM. Blocking -- call via asyncio.to_thread."""
    return get_stt().transcribe(pcm, sample_rate, generation)


def generation() -> int:
    """Current decode token, for abandoning superseded speculative work."""
    return get_stt().current_generation()


def describe() -> dict:
    return get_stt().describe()
