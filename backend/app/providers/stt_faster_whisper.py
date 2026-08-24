"""Speech to text with faster-whisper (CTranslate2).

Runs on the GPU alongside the llama.cpp server. faster-whisper uses CTranslate2
rather than torch, so GPU support needs only the cuBLAS and cuDNN wheels
installed in the Dockerfile -- not a CUDA torch build.
"""

import threading
from typing import Optional

import numpy as np
from faster_whisper import WhisperModel

from app.config import (
    WHISPER_BEAM_SIZE,
    WHISPER_COMPUTE,
    WHISPER_DEVICE,
    WHISPER_HOTWORDS,
    WHISPER_LANGUAGE,
    WHISPER_MODEL_NAME,
)


class FasterWhisperSTT:
    """Whisper transcription tuned for accented, disfluent conversational speech."""

    name = "faster-whisper"

    def __init__(self) -> None:
        self._model: Optional[WhisperModel] = None
        # Speculative transcription means two decodes can be in flight at once.
        # CTranslate2 is built with num_workers=1 and concurrent calls into one
        # model are not safe to assume, so they are serialized here.
        self._lock = threading.Lock()
        # Bumped whenever a decode starts. A speculative job that has been
        # overtaken returns empty rather than burning GPU time the caller has
        # already stopped waiting for.
        self._generation = 0

    def load(self) -> None:
        if self._model is None:
            print(
                f"Loading Whisper: {WHISPER_MODEL_NAME} "
                f"({WHISPER_DEVICE}/{WHISPER_COMPUTE})",
                flush=True,
            )
            self._model = WhisperModel(
                WHISPER_MODEL_NAME,
                device=WHISPER_DEVICE,
                compute_type=WHISPER_COMPUTE,
            )

    def transcribe(self, pcm: bytes, sample_rate: int, generation: int = -1) -> str:
        if not pcm:
            return ""
        self.load()

        with self._lock:
            if generation >= 0 and generation < self._generation:
                # Superseded while queued behind another decode.
                return ""
            self._generation += 1
            return self._decode(pcm)

    def current_generation(self) -> int:
        return self._generation

    def _decode(self, pcm: bytes) -> str:

        # faster-whisper takes a float32 array directly; the old temp-WAV round
        # trip through the filesystem was pure overhead on every turn.
        audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0

        segments, _ = self._model.transcribe(
            audio,
            # The caller already segmented this utterance with Silero VAD, so
            # vad_filter here would run the same model a second time for free.
            vad_filter=False,
            # Pinning the language skips a detect pass and stops a strong
            # accent being misread as another language entirely.
            language=WHISPER_LANGUAGE or None,
            # Beam search is nearly free on the GPU and is the single biggest
            # accuracy win for non-native speech.
            beam_size=WHISPER_BEAM_SIZE,
            # Each call is stateless, and leaving this on invites repetition
            # loops on exactly the difficult audio this model was chosen for.
            condition_on_previous_text=False,
            # A fixed temperature instead of the default 0.0->1.0 fallback
            # ladder, which silently costs extra decode passes on hard audio.
            temperature=0.0,
            hotwords=WHISPER_HOTWORDS or None,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()

    def describe(self) -> dict:
        return {
            "provider": self.name,
            "model": WHISPER_MODEL_NAME,
            "device": WHISPER_DEVICE,
            "compute": WHISPER_COMPUTE,
            "language": WHISPER_LANGUAGE,
            "beam_size": WHISPER_BEAM_SIZE,
            "loaded": self._model is not None,
        }
