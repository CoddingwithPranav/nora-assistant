"""Thinking noises.

When the model takes a moment, silence reads as "it broke". A short "mm" or
"let me see" reads as thinking. The two rules that make this work rather than
grate:

* **Zero latency.** Clips are rendered once at startup and held as ready-to-play
  PCM. Synthesising one on demand would add exactly the delay it exists to hide.
* **Never repetitive.** The same filler twice in a row is worse than none at
  all, so recent picks are excluded rather than merely shuffled.
"""

import random
from collections import deque
from typing import Optional

import numpy as np

from app.config import FILLER_NO_REPEAT_WINDOW, WEBRTC_SAMPLE_RATE

# Tiered by length, because a filler costs its own duration: the outbound
# queue is FIFO, so whatever plays here delays the real reply behind it. The
# first slot covers a short wait and gets a short non-word; the second only
# fires on a genuinely long wait, where a phrase sounds better than a grunt.
SHORT_FILLERS: tuple[str, ...] = (
    "Mm.",
    "Hmm.",
    "Uh.",
    "Mhm.",
    "Well.",
    "Right.",
    "Okay.",
)

LONG_FILLERS: tuple[str, ...] = (
    "Let me see.",
    "One sec.",
    "Just a moment.",
    "Let me think.",
    "Good question.",
    "Hmm, let me see.",
    "Sure, one moment.",
)


class FillerBank:
    """Pre-rendered filler clips plus non-repeating selection."""

    def __init__(
        self,
        short: tuple[str, ...] = SHORT_FILLERS,
        long: tuple[str, ...] = LONG_FILLERS,
    ) -> None:
        self.texts = {"short": short, "long": long}
        self.clips: dict[str, list[np.ndarray]] = {"short": [], "long": []}
        self._recent: dict[str, deque[int]] = {
            tier: deque(maxlen=max(0, FILLER_NO_REPEAT_WINDOW))
            for tier in self.texts
        }

    @property
    def ready(self) -> bool:
        return any(self.clips.values())

    def render(self) -> None:
        """Synthesize every filler once. Blocking -- run via asyncio.to_thread.

        Imported lazily so this module stays importable (and unit-testable)
        without a TTS engine present.
        """
        from app import tts
        from app.voice import resample_to_track

        rendered = {"short": [], "long": []}
        try:
            for tier, texts in self.texts.items():
                for text in texts:
                    pcm = tts.synthesize(text)
                    if pcm:
                        rendered[tier].append(resample_to_track(pcm, tts.sample_rate()))
        except Exception as exc:
            # Fillers are a nicety. A synthesis hiccup at boot must not take
            # the app down; `ready` simply stays False and nothing plays.
            print(f"  fillers unavailable ({exc.__class__.__name__})", flush=True)
            return
        self.clips = rendered
        total = sum(len(v) for v in rendered.values())
        print(f"  fillers ready ({total} clips)", flush=True)

    def take(self, tier: str = "short") -> Optional[np.ndarray]:
        """A clip that has not been used recently, or None if none are ready."""
        clips = self.clips.get(tier) or []
        if not clips:
            return None

        recent = self._recent[tier]
        choices = [i for i in range(len(clips)) if i not in recent]
        # With a small pool and a large window every clip can be excluded;
        # falling back still avoids an immediate repeat, which is the part
        # that actually grates.
        if not choices:
            last = recent[-1] if recent else None
            choices = [i for i in range(len(clips)) if i != last] or [0]

        index = random.choice(choices)
        recent.append(index)
        return clips[index]

    def duration(self, clip: np.ndarray) -> float:
        return len(clip) / WEBRTC_SAMPLE_RATE


bank = FillerBank()
