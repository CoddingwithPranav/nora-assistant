"""Text to speech with Kokoro.

Runs on the GPU by default. Synthesis is the dominant term in how long it
takes Nora to start speaking -- roughly 0.55x realtime on CPU, so a long first
sentence costs seconds -- and the card has room alongside llama.cpp and
Whisper. Set KOKORO_DEVICE=cpu to fall back.
"""

import numpy as np

from app.config import (
    KOKORO_DEVICE,
    KOKORO_LANG_CODE,
    KOKORO_SAMPLE_RATE,
    KOKORO_SPEED,
    KOKORO_VOICE,
)


class KokoroTTS:
    """Streaming synthesis: one PCM chunk per rendered segment."""

    name = "kokoro"

    def __init__(self) -> None:
        self._pipeline = None

    @property
    def sample_rate(self) -> int:
        return KOKORO_SAMPLE_RATE

    def load(self) -> None:
        if self._pipeline is None:
            from kokoro import KPipeline

            print(
                f"Loading Kokoro (voice={KOKORO_VOICE}, device={KOKORO_DEVICE})",
                flush=True,
            )
            # Passed explicitly rather than relying on KPipeline's auto-detect,
            # so a missing CUDA build fails loudly here instead of silently
            # halving the speed of every reply.
            self._pipeline = KPipeline(
                lang_code=KOKORO_LANG_CODE, device=KOKORO_DEVICE
            )

    def synthesize(self, text: str):
        text = text.strip()
        if not text:
            return
        self.load()

        for _graphemes, _phonemes, audio in self._pipeline(
            text, voice=KOKORO_VOICE, speed=KOKORO_SPEED
        ):
            if audio is None:
                continue
            samples = (
                audio.detach().cpu().numpy()
                if hasattr(audio, "detach")
                else np.asarray(audio)
            )
            waveform = np.clip(samples.reshape(-1).astype(np.float32), -1.0, 1.0)
            yield (waveform * 32767.0).astype(np.int16).tobytes()

    def describe(self) -> dict:
        return {
            "provider": self.name,
            "voice": KOKORO_VOICE,
            "speed": KOKORO_SPEED,
            "device": KOKORO_DEVICE,
            "sample_rate": self.sample_rate,
            "loaded": self._pipeline is not None,
        }
