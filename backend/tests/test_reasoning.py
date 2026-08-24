"""The highest-value tests in the repo.

If ThinkFilter leaks, Nora speaks her own reasoning aloud -- and a partial-tag
bug only shows up on specific token boundaries you will never hit by hand.
"""

import pytest

from app.providers.reasoning import ThinkFilter


def run(deltas: list[str]) -> str:
    f = ThinkFilter()
    return "".join(f.push(d) for d in deltas) + f.flush()


@pytest.mark.parametrize(
    "deltas,expected",
    [
        # plain text is passed through untouched
        (["Hello ", "world."], "Hello world."),
        (["Yes."], "Yes."),
        # a complete trace is removed
        (["<think>", "reasoning", "</think>", "Hello there."], "Hello there."),
        (["Before <think>x</think> after"], "Before  after"),
        (["<think>a</think>Hi<think>b</think> there"], "Hi there"),
        # tags split across delta boundaries -- the case hand-testing misses
        (["<th", "ink>plan", "</thi", "nk>", "Hi!"], "Hi!"),
        (list("<think>zz</think>Yes"), "Yes"),
        # a pre-filled <think>: the reply starts mid-trace and the first tag
        # seen is the close, so everything before it must be dropped
        (["Let me work out ", "what they meant. ", "</think>", "It is four."], "It is four."),
        (list("thinking a lot about this here now</think>Four."), "Four."),
        # an unterminated trace yields nothing rather than leaking
        (["<think>never closed"], ""),
        # a lone angle bracket is not a tag
        (["a<", "b"], "a<b"),
        ([""], ""),
    ],
)
def test_filter(deltas, expected):
    assert run(deltas) == expected


def test_long_clean_reply_survives_probation():
    text = "The quick brown fox jumps over the lazy dog, again and again."
    assert run([text]) == text


def test_disabled_filter_is_not_used_here():
    """The filter itself never inspects config -- that is the provider's job."""
    f = ThinkFilter()
    assert f.push("<think>x</think>ok") + f.flush() == "ok"
