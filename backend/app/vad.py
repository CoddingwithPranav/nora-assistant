"""Hands-free turn detection with Silero VAD.

Ported from the reference pw-record script: a pre-roll buffer keeps the first
syllable, and a run of silence closes the utterance. This replaces the old
push-to-talk start_recording/stop_recording data-channel messages.
"""

from collections import deque
import numpy as np
import torch
from silero_vad import load_silero_vad

from app.config import (
    VAD_CHUNK,
    VAD_MIN_UTTERANCE_SECONDS,
    VAD_PRE_BUFFER_SECONDS,
    VAD_RATE,
    VAD_SILENCE_SECONDS,
    VAD_THRESHOLD,
)

_model = None


def load():
    global _model
    if _model is None:
        print("Loading Silero VAD", flush=True)
        _model = load_silero_vad()
    return _model


SECONDS_PER_CHUNK = VAD_CHUNK / VAD_RATE


class VadSegmenter:
    """Feed it 16 kHz mono s16 PCM; get back complete utterances.

    Synchronous and self-contained so it stays testable. The torch call is
    cheap per 32 ms frame but still runs off the event loop via to_thread.
    """

    def __init__(self) -> None:
        self.model = load()
        self.buffer = bytearray()
        self.pre_roll: deque[bytes] = deque(
            maxlen=max(1, int(VAD_PRE_BUFFER_SECONDS / SECONDS_PER_CHUNK))
        )
        self.utterance = bytearray()
        self.in_speech = False
        self.silence_seconds = 0.0
        self.last_probability = 0.0

    def reset(self) -> None:
        """Drop in-flight state, e.g. after a barge-in or a finished turn."""
        self.utterance.clear()
        self.pre_roll.clear()
        self.in_speech = False
        self.silence_seconds = 0.0
        self.model.reset_states()

    def feed(self, pcm: bytes) -> list[bytes]:
        """Return zero or more finished utterances as 16 kHz s16 PCM."""
        self.buffer.extend(pcm)
        finished: list[bytes] = []
        frame_bytes = VAD_CHUNK * 2

        while len(self.buffer) >= frame_bytes:
            frame = bytes(self.buffer[:frame_bytes])
            del self.buffer[:frame_bytes]

            samples = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
            with torch.no_grad():
                probability = float(self.model(torch.from_numpy(samples), VAD_RATE).item())
            self.last_probability = probability

            if probability >= VAD_THRESHOLD:
                if not self.in_speech:
                    self.in_speech = True
                    # Flush the pre-roll so the utterance is not clipped.
                    for earlier in self.pre_roll:
                        self.utterance.extend(earlier)
                    self.pre_roll.clear()
                self.silence_seconds = 0.0
                self.utterance.extend(frame)
            elif self.in_speech:
                # Keep trailing silence: whisper transcribes word endings better.
                self.utterance.extend(frame)
                self.silence_seconds += SECONDS_PER_CHUNK
                if self.silence_seconds >= VAD_SILENCE_SECONDS:
                    utterance = bytes(self.utterance)
                    self.reset()
                    if self._long_enough(utterance):
                        finished.append(utterance)
            else:
                self.pre_roll.append(frame)

        return finished

    @staticmethod
    def _long_enough(utterance: bytes) -> bool:
        seconds = len(utterance) / 2 / VAD_RATE
        return seconds >= VAD_MIN_UTTERANCE_SECONDS

    def speech_detected(self) -> bool:
        """True while the current frame looks like speech -- used for barge-in."""
        return self.last_probability >= VAD_THRESHOLD


def speech_probability(pcm: bytes) -> float:
    """Silero's speech probability for a single 512-sample frame."""
    model = load()
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    if len(samples) < VAD_CHUNK:
        return 0.0
    with torch.no_grad():
        return float(model(torch.from_numpy(samples[:VAD_CHUNK]), VAD_RATE).item())
