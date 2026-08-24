"""SentenceBuffer decides when speech can start, so it gates first-audio latency.

The first fragment is released aggressively and later fragments conservatively;
these tests pin both halves of that split.
"""

from app.tts import SentenceBuffer


def drain(text: str) -> list[str]:
    buffer = SentenceBuffer()
    out = list(buffer.push(text))
    remainder = buffer.flush()
    if remainder:
        out.append(remainder)
    return out


# --- the opener ------------------------------------------------------------

def test_short_opener_is_released_alone():
    """Regression: under the old rules "Sure." (6 chars) was below
    MIN_SENTENCE_CHARS, so it waited for the entire next sentence to finish
    generating before any audio was produced."""
    buffer = SentenceBuffer()
    assert list(buffer.push("Sure.")) == ["Sure."]


def test_opener_releases_on_a_clause_boundary():
    buffer = SentenceBuffer()
    assert list(buffer.push("Well, ")) == ["Well,"]


def test_opener_breaks_on_a_word_when_no_boundary_arrives():
    buffer = SentenceBuffer()
    text = "The weather tomorrow is going to be really quite pleasant indeed"
    first = next(iter(buffer.push(text)))
    assert len(first) <= 40
    # never a half word
    assert text.startswith(first)
    assert text[len(first)] == " "


def test_opener_waits_rather_than_emitting_a_fragment_too_short():
    buffer = SentenceBuffer()
    assert list(buffer.push("The")) == []


# --- everything after the opener -------------------------------------------

def test_later_chunks_use_the_conservative_threshold():
    buffer = SentenceBuffer()
    list(buffer.push("Sure."))          # consume the opener
    assert buffer.spoke
    # "Ok." would have been fine as an opener, but not now.
    assert list(buffer.push(" Ok.")) == []
    assert list(buffer.push(" That is a full sentence.")) == ["Ok. That is a full sentence."]


def test_later_chunks_break_on_a_clause_when_a_sentence_runs_long():
    buffer = SentenceBuffer()
    list(buffer.push("Right."))
    assert list(buffer.push(" " + "so " * 70 + "and then, ")), \
        "a runaway sentence must still start speaking"


# --- general ---------------------------------------------------------------

def test_flush_returns_the_remainder():
    buffer = SentenceBuffer()
    list(buffer.push("Yes."))
    list(buffer.push(" No terminator here"))
    assert buffer.flush() == "No terminator here"
    assert buffer.flush() is None


def test_nothing_is_lost_across_a_whole_reply():
    text = "Sure. The sky is blue because of Rayleigh scattering. Shorter wavelengths scatter more."
    assert "".join(drain(text)).replace(" ", "") == text.replace(" ", "")


# --- false sentence boundaries ---------------------------------------------

def test_a_decimal_still_arriving_is_not_a_boundary():
    """Regression: "It costs 3." was cut and spoken as a sentence, with
    "5 dollars." following as a separate one."""
    buffer = SentenceBuffer()
    assert list(buffer.push("It costs 3.")) == []
    assert list(buffer.push("5 dollars.")) == ["It costs 3.5 dollars."]


def test_abbreviations_are_not_boundaries():
    for text in ("I read Mr.", "See e.g.", "That's No.", "Ask Dr."):
        buffer = SentenceBuffer()
        assert list(buffer.push(text)) == [], text


def test_an_initial_is_not_a_boundary():
    buffer = SentenceBuffer()
    assert list(buffer.push("It was J.")) == []


def test_real_sentence_ends_still_work():
    for text in ("Sure.", "Really?", "Wow!", "Yes indeed."):
        buffer = SentenceBuffer()
        assert list(buffer.push(text)) == [text], text


def test_a_period_followed_by_a_space_is_a_boundary():
    buffer = SentenceBuffer()
    assert list(buffer.push("It costs 3. ")) == ["It costs 3."]


# --- prosody ---------------------------------------------------------------

def test_continuation_comma_only_on_unterminated_fragments():
    from app.tts import continuation_text

    assert continuation_text("The weather tomorrow") == "The weather tomorrow,"
    assert continuation_text("Sure.") == "Sure."
    assert continuation_text("Well,") == "Well,"
    assert continuation_text("Really?") == "Really?"
