"""Audio plumbing in the voice session, with synthesis stubbed out.

These cover the two bugs that were invisible from the UI: speech being cut off
because queued audio was under-counted, and barge-in never firing because
Silero was handed frames that were too short.
"""

import asyncio
import uuid

import numpy as np
import pytest

from app import voice
import app.providers as providers


class FakeTTS:
    """Three 100ms chunks per sentence, at Kokoro's rate."""

    name = "fake"
    sample_rate = 24000

    def load(self):
        pass

    def synthesize(self, text):
        for _ in range(3):
            yield (np.zeros(2400, dtype=np.int16) + 1000).tobytes()

    def describe(self):
        return {"provider": self.name}


@pytest.fixture
def session(monkeypatch):
    monkeypatch.setattr(providers, "_tts", FakeTTS())
    track = voice.QueueAudioTrack()
    return voice.VoiceSession(
        pc=None, tts_track=track, conversation_id=uuid.uuid4()
    )


def test_resample_doubles_24k_to_48k(session):
    out = session.resample_out(np.zeros(2400, dtype=np.int16).tobytes())
    assert 4000 < len(out) <= 4800


def test_resampler_is_reused_between_sentences(session):
    session.resample_out(np.zeros(2400, dtype=np.int16).tobytes())
    first = session._resampler
    session.resample_out(np.zeros(2400, dtype=np.int16).tobytes())
    assert session._resampler is first


def test_queued_seconds_counts_real_samples(session):
    """Regression: entries are whole chunks, not single frames.

    Counting queue length instead of samples reported a 0.6s utterance as
    0.12s, so wait_for_playback returned early and reopened the mic while
    Nora was still speaking.
    """
    session.tts_track.push_pcm(np.zeros(48000, dtype=np.int16))
    assert session.tts_track.queued_seconds() == pytest.approx(1.0)


async def test_tts_worker_drains_queue_and_stops_on_sentinel(session):
    session.tts_queue.put_nowait("One sentence.")
    session.tts_queue.put_nowait("Two sentence.")
    session.tts_queue.put_nowait(None)

    session.tts_task = asyncio.create_task(voice.tts_worker(session))
    await asyncio.wait_for(session.tts_task, timeout=10)

    # 2 sentences x 3 chunks x 0.1s
    assert session.tts_track.queued_seconds() == pytest.approx(0.6, abs=0.05)


async def test_reset_clears_track_queue_and_resampler(session):
    session.tts_track.push_pcm(np.zeros(48000, dtype=np.int16))
    session.tts_queue.put_nowait("leftover")
    session.resample_out(np.zeros(2400, dtype=np.int16).tobytes())

    session.reset_audio_out()

    assert session.tts_track.queued_seconds() == 0
    assert session.tts_queue.empty()
    assert session._resampler is None


async def test_barge_in_probes_full_silero_frames(session, monkeypatch):
    """Regression: a 20ms Opus frame is 320 samples at 16kHz, and
    speech_probability short-circuits to 0.0 below 512 -- so barge-in could
    never fire. The speaking path must reframe to 512 before probing."""
    probed: list[int] = []
    monkeypatch.setattr(
        voice, "_loud_speech", lambda pcm: probed.append(len(pcm)) or False
    )
    session.state = "speaking"

    for _ in range(5):  # 5 x 320 samples -> three complete 512-sample frames
        await voice.route_audio(session, np.zeros(320, dtype=np.int16).tobytes())

    assert probed, "barge-in never probed"
    assert all(size == voice.VAD_FRAME_BYTES for size in probed)
