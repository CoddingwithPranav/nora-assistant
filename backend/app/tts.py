"""Application-facing text-to-speech API.

A facade over the configured provider (see `app.providers`), plus SentenceBuffer,
which is engine-independent: it decides *what* to speak and when, so that
speech can start before the model has finished writing.
"""

import re
from typing import Iterator, Optional

from app.config import (
    FIRST_CHUNK_MAX_CHARS,
    FIRST_CHUNK_MIN_CHARS,
    MAX_PENDING_CHARS,
    MIN_SENTENCE_CHARS,
)
from app.providers import get_tts

# Split on sentence enders so we can start speaking before the LLM finishes.
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+|(?<=[.!?…])$")
# Long clause breaks, used when a sentence runs on for a while.
_CLAUSE_END = re.compile(r"(?<=[,;:])\s+")

# Words whose trailing period is not a sentence end. Without this, releasing
# the opener at four characters cuts "It costs 3." and speaks it as a
# sentence, then follows it with "5 dollars."
_ABBREVIATIONS = frozenset(
    "dr mr mrs ms st vs etc e.g i.e no fig prof sr jr approx dept inc vol"
    .split()
)
_TRAILING_WORD = re.compile(r"([A-Za-z.]+)\.$")


def _is_real_boundary(text: str, end: int) -> bool:
    """Whether a regex match is a genuine sentence end.

    Mid-stream, any buffer that momentarily ends in a period matches -- so a
    decimal that has not finished arriving, or an abbreviation, both look like
    complete sentences.
    """
    index = end - 1
    while index >= 0 and text[index].isspace():
        index -= 1
    if index < 0 or text[index] != ".":
        # "!", "?" and "…" are unambiguous; a clause comma is not our problem.
        return True

    # Whitespace already followed the period, so more text has been seen and
    # the boundary is real. Without it, the number may still be arriving.
    followed_by_space = end > index + 1
    if not followed_by_space and index > 0 and text[index - 1].isdigit():
        return False

    match = _TRAILING_WORD.search(text[: index + 1])
    if match:
        token = match.group(1).rstrip(".").lower()
        if token in _ABBREVIATIONS:
            return False
        # A lone capitalised letter is an initial, not a sentence: "J."
        if len(token) == 1 and match.group(1)[0].isupper():
            return False
    return True


def continuation_text(chunk: str) -> str:
    """Give an unterminated fragment a continuation contour.

    Kokoro reads a fragment with no terminator using a falling, sentence-final
    contour, so an aggressively cut opener sounds like a full stop mid-clause.
    A trailing comma fixes the prosody and is never spoken.
    """
    return chunk if chunk[-1:] in ".!?…,;:-—" else chunk + ","


def load() -> None:
    """Preload weights. Blocking -- called via asyncio.to_thread at startup."""
    get_tts().load()


def sample_rate() -> int:
    """Rate of the PCM `synthesize_stream` yields, set by the active provider."""
    return get_tts().sample_rate


def synthesize_stream(text: str) -> Iterator[bytes]:
    """Yield mono s16 PCM per rendered segment. Blocking -- drive from a thread."""
    return get_tts().synthesize(text)


def synthesize(text: str) -> Optional[bytes]:
    """Render text to PCM in one blocking call."""
    chunks = list(synthesize_stream(text))
    return b"".join(chunks) if chunks else None


def describe() -> dict:
    return get_tts().describe()


class SentenceBuffer:
    """Accumulates LLM deltas and releases speakable chunks as they complete.

    The first fragment of a reply is treated differently from the rest. It is
    what gates time-to-first-sound, so it is released as early as any boundary
    allows -- while later fragments wait for a full sentence, because by then
    the audio queue has a head start and prosody matters more than latency.

    Synthesis cost is proportional to output length with no per-call overhead,
    so releasing a short opener is free rather than a trade.
    """

    def __init__(self) -> None:
        self.pending = ""
        self.spoke = False

    def push(self, delta: str) -> Iterator[str]:
        self.pending += delta

        while True:
            chunk = self._take()
            if chunk is None:
                return
            self.spoke = True
            yield chunk

    def _take(self) -> Optional[str]:
        return self._take_first() if not self.spoke else self._take_next()

    def _take_first(self) -> Optional[str]:
        """The opener: any boundary will do, and a word break if none comes.

        This is what fixes the short-opener problem. Under the normal rules
        "Sure." is six characters and never releases on its own, so it waits
        for the whole next sentence to finish generating before Nora makes a
        sound.
        """
        # Any sentence *or* clause boundary, whichever lands first.
        candidates = [
            match
            for pattern in (_SENTENCE_END, _CLAUSE_END)
            for match in pattern.finditer(self.pending)
            if match.end() >= FIRST_CHUNK_MIN_CHARS
            and _is_real_boundary(self.pending, match.end())
        ]
        if candidates:
            cut = min(match.end() for match in candidates)
            return self._cut(cut)

        # No boundary in sight and the opener is getting long: break on the
        # last whole word, so Kokoro is never handed a half-word.
        if len(self.pending) >= FIRST_CHUNK_MAX_CHARS:
            space = self.pending.rfind(" ", 0, FIRST_CHUNK_MAX_CHARS)
            if space > 0:
                return self._cut(space)

        return None

    def _take_next(self) -> Optional[str]:
        # Take the first sentence boundary at or past the minimum length.
        # Scanning past short boundaries matters: a leading "Sure." must not
        # block every later sentence from ever being released.
        for candidate in _SENTENCE_END.finditer(self.pending):
            if candidate.end() >= MIN_SENTENCE_CHARS and _is_real_boundary(
                self.pending, candidate.end()
            ):
                return self._cut(candidate.end())

        # No usable sentence end but the buffer is getting long: break on the
        # last clause boundary so speech still starts promptly.
        if len(self.pending) >= MAX_PENDING_CHARS:
            clause = None
            for candidate in _CLAUSE_END.finditer(self.pending):
                clause = candidate
            if clause:
                return self._cut(clause.end())

        return None

    def _cut(self, index: int) -> Optional[str]:
        chunk, self.pending = self.pending[:index], self.pending[index:]
        chunk = chunk.strip()
        return chunk or None

    def flush(self) -> Optional[str]:
        """Whatever is left once the stream ends."""
        remainder, self.pending = self.pending.strip(), ""
        return remainder or None
