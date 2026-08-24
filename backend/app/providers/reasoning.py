"""Stripping reasoning traces out of a model's output stream.

Reasoning models emit <think>...</think> before answering. A voice assistant
that speaks its own scratchpad is unusable, so this is a hard requirement
rather than a nicety -- and it belongs with the providers because whether it is
needed depends entirely on which model is loaded.

This is the last line of defence. Providers should first ask their server to
separate the trace out (llama.cpp: --reasoning-format deepseek) or not to
generate one at all (--reasoning-budget 0); both are unreliable per model.
"""

THINK_OPEN = "<think>"
THINK_CLOSE = "</think>"

# How much of a reply to buffer before conceding it is not a pre-filled
# reasoning trace. Small enough not to delay speech: the sentence chunker needs
# 12 characters before it will emit anything anyway.
PROBATION_CHARS = 48


class ThinkFilter:
    """Removes <think>...</think> spans from a token stream.

    Tag boundaries can land mid-delta, so partial tags are held back rather
    than emitted, and a delta is never matched against the tags in isolation.
    """

    def __init__(self) -> None:
        self.pending = ""
        self.inside = False
        # A reply can begin *inside* a trace when the chat template pre-fills
        # <think>, in which case the first tag seen is the close. Nothing can
        # be un-emitted once yielded, so the opening of every stream is held
        # back briefly until it is clear no such trace is running.
        self.probation: str = ""
        self.armed = True

    def push(self, delta: str) -> str:
        self.pending += delta
        out: list[str] = []

        while self.pending:
            if self.inside:
                end = self.pending.find(THINK_CLOSE)
                if end == -1:
                    # Keep only enough to recognise a close tag split across
                    # deltas; the rest of the trace is discarded outright.
                    self.pending = self.pending[-(len(THINK_CLOSE) - 1):]
                    break
                self.pending = self.pending[end + len(THINK_CLOSE):]
                self.inside = False
                continue

            start = self.pending.find(THINK_OPEN)
            end = self.pending.find(THINK_CLOSE)

            # A close tag with no open tag before it means the chat template
            # pre-filled <think>, so the reply *began* mid-trace: everything up
            # to the close is reasoning, including anything already buffered.
            if end != -1 and (start == -1 or end < start):
                out.clear()
                self.probation = ""
                self.armed = False
                self.pending = self.pending[end + len(THINK_CLOSE):]
                continue

            if start != -1:
                out.append(self.pending[:start])
                self.pending = self.pending[start + len(THINK_OPEN):]
                self.inside = True
                continue

            # No complete tag. Emit everything that cannot be the start of one,
            # and hold the tail back until the next delta arrives.
            safe = len(self.pending) - max(
                _partial_tag_len(self.pending, THINK_OPEN),
                _partial_tag_len(self.pending, THINK_CLOSE),
            )
            out.append(self.pending[:safe])
            self.pending = self.pending[safe:]
            break

        return self._release("".join(out))

    def _release(self, text: str) -> str:
        """Hold the start of the stream back until a pre-filled trace is ruled out."""
        if not self.armed:
            return text

        self.probation += text
        if len(self.probation) < PROBATION_CHARS:
            return ""

        self.armed = False
        held, self.probation = self.probation, ""
        return held

    def flush(self) -> str:
        """Whatever was held back once the stream ends."""
        remainder = "" if self.inside else self.pending
        self.pending = ""
        self.armed = False
        held, self.probation = self.probation, ""
        return held + remainder


def _partial_tag_len(text: str, tag: str) -> int:
    """Length of the longest suffix of `text` that is a prefix of `tag`."""
    for size in range(min(len(tag) - 1, len(text)), 0, -1):
        if text.endswith(tag[:size]):
            return size
    return 0
