"""Provider contracts.

Everything Nora needs from a speech or language backend is expressed here, so
swapping llama.cpp for Ollama, Kokoro for Piper, or faster-whisper for a hosted
API is a config change plus one new module -- never an edit to the voice loop.

Implementations live alongside this file and register themselves in
`app.providers`. The application talks to them only through `app.llm`,
`app.stt` and `app.tts`, which resolve the configured provider once.
"""

from collections.abc import AsyncIterator, Iterator
from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    """A chat model that streams text back token by token."""

    name: str

    async def stream_chat(
        self, messages: list[dict], *, think: bool = False
    ) -> AsyncIterator[str]:
        """Yield reply text as it is generated.

        Implementations MUST NOT yield reasoning traces: a voice assistant
        speaks whatever it yields. `think` asks the model to reason internally
        (useful for tool decisions); it never changes what is yielded.
        """
        ...

    async def complete_chat(self, messages: list[dict]) -> str:
        """The whole reply, for callers that cannot stream."""
        ...

    async def warm(self) -> None:
        """Best-effort preload. Must never raise, and must never block startup."""
        ...

    async def probe(self) -> dict:
        """Health for /api/v1/status. Must never raise."""
        ...


@runtime_checkable
class STTProvider(Protocol):
    """Speech to text over a complete utterance."""

    name: str

    def load(self) -> None:
        """Preload weights. Blocking -- called via asyncio.to_thread at startup."""
        ...

    def transcribe(self, pcm: bytes, sample_rate: int, generation: int = -1) -> str:
        """Transcribe mono s16 PCM. Blocking -- call via asyncio.to_thread.

        `generation` supports speculative decoding: a caller may start a decode
        it might later abandon. Passing the generation observed when the job
        was queued lets an implementation drop it if it has since been
        superseded, instead of occupying the device for a result nobody wants.
        Implementations must also be safe to call from several threads.
        """
        ...

    def current_generation(self) -> int:
        """Token identifying the most recent decode, for the above."""
        ...

    def describe(self) -> dict:
        """What is running, for /api/v1/status."""
        ...


@runtime_checkable
class TTSProvider(Protocol):
    """Text to speech, streamed so playback can start before rendering ends."""

    name: str

    @property
    def sample_rate(self) -> int:
        """Rate of the PCM yielded by `synthesize`. The voice session resamples
        from this to the WebRTC rate, so a provider is free to pick its own."""
        ...

    def load(self) -> None:
        """Preload weights. Blocking -- called via asyncio.to_thread at startup."""
        ...

    def synthesize(self, text: str) -> Iterator[bytes]:
        """Yield mono s16 PCM at `sample_rate`, one chunk per rendered segment.

        Yielding rather than returning is what lets speech start at the first
        segment. Blocking generator -- driven from a worker thread.
        """
        ...

    def describe(self) -> dict:
        """What is running, for /api/v1/status."""
        ...
