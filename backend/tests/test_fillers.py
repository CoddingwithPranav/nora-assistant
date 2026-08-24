"""Filler selection. The whole point is that it never sounds looped."""

import numpy as np

from app.fillers import FillerBank


def bank_with(n: int, tier: str = "short") -> FillerBank:
    bank = FillerBank()
    bank.clips = {"short": [], "long": []}
    bank.clips[tier] = [np.zeros(100, dtype=np.int16) + i for i in range(n)]
    return bank


def ids(bank: FillerBank, draws: int, tier: str = "short") -> list[int]:
    return [int(bank.take(tier)[0]) for _ in range(draws)]


def test_no_clip_before_rendering():
    assert FillerBank().take() is None


def test_never_repeats_immediately():
    picks = ids(bank_with(14), 200)
    assert all(a != b for a, b in zip(picks, picks[1:]))


def test_no_repeat_within_the_no_repeat_window():
    from app.config import FILLER_NO_REPEAT_WINDOW

    picks = ids(bank_with(14), 200)
    window = FILLER_NO_REPEAT_WINDOW
    for i in range(window, len(picks)):
        assert picks[i] not in picks[i - window : i]


def test_uses_the_whole_pool():
    picks = set(ids(bank_with(14), 300))
    assert len(picks) == 14


def test_degrades_gracefully_when_the_pool_is_smaller_than_the_window():
    """Every clip can be excluded by the window; it must still not repeat back to back."""
    picks = ids(bank_with(2), 50)
    assert all(a != b for a, b in zip(picks, picks[1:]))


def test_tiers_do_not_bleed_into_each_other():
    bank = bank_with(5, tier="short")
    assert bank.take("short") is not None
    assert bank.take("long") is None


def test_real_pool_has_both_tiers_and_no_overlap():
    from app.fillers import LONG_FILLERS, SHORT_FILLERS

    assert SHORT_FILLERS and LONG_FILLERS
    assert not set(SHORT_FILLERS) & set(LONG_FILLERS)
    # short fillers really are short -- they cost their own duration
    assert all(len(t) <= 8 for t in SHORT_FILLERS)
