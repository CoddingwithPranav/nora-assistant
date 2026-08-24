"""The speculative-transcription decision, as a pure function.

A speculative decode is started mid-silence, before the VAD has committed to
the turn being over. This decides whether its result still describes the
utterance that actually closed.
"""

import pytest

from app.config import SPECULATIVE_STT_AFTER, VAD_RATE, VAD_SILENCE_SECONDS
from app.voice import use_speculative

SECOND = VAD_RATE * 2  # bytes per second of 16kHz s16
# How much the utterance grows if only the rest of the silence window is added.
SILENCE_ONLY = int((VAD_SILENCE_SECONDS - SPECULATIVE_STT_AFTER) * SECOND)


def test_uses_it_when_only_silence_was_appended():
    assert use_speculative(10 * SECOND, 10 * SECOND + SILENCE_ONLY, True)


def test_uses_it_when_nothing_at_all_was_appended():
    assert use_speculative(10 * SECOND, 10 * SECOND, True)


def test_discards_it_when_the_user_kept_talking():
    """Regression: checking the segmenter's in_speech flag was not enough --
    a speaker who pauses, resumes and stops again leaves it reset to False by
    the time the turn starts, so the stale transcript would be missing
    everything said after the snapshot."""
    assert not use_speculative(10 * SECOND, 12 * SECOND, True)


def test_discards_it_when_the_decode_has_not_finished():
    assert not use_speculative(10 * SECOND, 10 * SECOND, False)


def test_discards_a_nonsensical_shrink():
    assert not use_speculative(10 * SECOND, 9 * SECOND, True)


@pytest.mark.parametrize("extra_seconds", [0.0, 0.1, 0.2, 0.3])
def test_silence_within_the_window_is_accepted(extra_seconds):
    grown = 10 * SECOND + int(extra_seconds * SECOND)
    assert use_speculative(10 * SECOND, grown, True)
