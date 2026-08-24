"""WebRTC voice session: hands-free capture, STT, LLM and streaming TTS."""

import asyncio
import json
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

import av
import numpy as np
from aiortc import MediaStreamTrack, RTCPeerConnection

from app import fillers, history, llm, stt, tts, vad
from app.config import (
    BARGE_IN_FRAMES,
    BARGE_IN_THRESHOLD,
    FILLER_DELAY_SECONDS,
    FILLER_MAX_PER_TURN,
    FILLER_SECOND_DELAY_SECONDS,
    SPECULATIVE_STT_AFTER,
    SPEAKING_TAIL_SECONDS,
    VAD_CHUNK,
    VAD_RATE,
    VAD_SILENCE_SECONDS,
    WEBRTC_FRAME_SAMPLES,
    WEBRTC_SAMPLE_RATE,
)
from app.db import SessionLocal

FRAME_SECONDS = WEBRTC_FRAME_SAMPLES / WEBRTC_SAMPLE_RATE
VAD_FRAME_BYTES = VAD_CHUNK * 2  # 512 s16 samples
SILENT_FRAME = np.zeros(WEBRTC_FRAME_SAMPLES, dtype=np.int16)


class QueueAudioTrack(MediaStreamTrack):
    """A live outbound audio track paced by the wall clock.

    The previous implementation blocked on an empty queue, so while idle it
    emitted no frames at all and its pts drifted away from real time. A live
    track has to keep producing: when there is nothing to say we send silence.
    """

    kind = "audio"

    def __init__(self, sample_rate: int = WEBRTC_SAMPLE_RATE):
        super().__init__()
        self.sample_rate = sample_rate
        self.samples_per_frame = WEBRTC_FRAME_SAMPLES
        self.queue: asyncio.Queue[np.ndarray] = asyncio.Queue()
        self.pts = 0
        self._start = None
        self._pending = np.empty(0, dtype=np.int16)
        # Samples still to be played. Tracked explicitly because entries are
        # whole utterance chunks of arbitrary length, not single frames.
        self._queued_samples = 0

    async def recv(self):
        if self._start is None:
            self._start = time.monotonic()

        # Pace to the clock rather than sleeping a fixed interval, so encoding
        # and synthesis time do not accumulate as drift.
        target = self._start + (self.pts + self.samples_per_frame) / self.sample_rate
        delay = target - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)

        samples = self._next_chunk()
        frame = av.AudioFrame.from_ndarray(
            samples.reshape(1, -1), format="s16", layout="mono"
        )
        frame.sample_rate = self.sample_rate
        frame.pts = self.pts
        frame.time_base = Fraction(1, self.sample_rate)
        self.pts += self.samples_per_frame
        return frame

    def _next_chunk(self) -> np.ndarray:
        """One frame of audio, drawing from the queue and padding with silence."""
        while len(self._pending) < self.samples_per_frame:
            try:
                chunk = self.queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            self._pending = np.concatenate([self._pending, chunk])

        if len(self._pending) == 0:
            return SILENT_FRAME

        if len(self._pending) < self.samples_per_frame:
            taken = len(self._pending)
            chunk = np.pad(self._pending, (0, self.samples_per_frame - taken))
            self._pending = np.empty(0, dtype=np.int16)
            self._queued_samples -= taken
            return chunk.astype(np.int16)

        chunk = self._pending[: self.samples_per_frame]
        self._pending = self._pending[self.samples_per_frame :]
        self._queued_samples -= self.samples_per_frame
        return chunk.astype(np.int16)

    def push_pcm(self, pcm: np.ndarray) -> None:
        samples = np.asarray(pcm, dtype=np.int16)
        self._queued_samples += len(samples)
        self.queue.put_nowait(samples)

    def clear(self) -> None:
        """Drop everything queued -- used when the user interrupts."""
        while True:
            try:
                self.queue.get_nowait()
            except asyncio.QueueEmpty:
                break
        self._pending = np.empty(0, dtype=np.int16)
        self._queued_samples = 0

    def queued_seconds(self) -> float:
        """Seconds of speech still to play.

        Counts real samples: queue entries are whole synthesis chunks, so the
        old `qsize() * samples_per_frame` under-reported a 0.6s utterance as
        0.12s and let wait_for_playback reopen the mic mid-sentence.
        """
        return max(0, self._queued_samples) / self.sample_rate


def resample_to_track(pcm_bytes: bytes, source_rate: int) -> np.ndarray:
    """Resample a complete clip up to the WebRTC track's rate.

    For one-shot audio that is not part of a stream -- pre-rendered fillers --
    so it builds and flushes its own resampler rather than sharing a session's,
    whose continuity belongs to the live reply.
    """
    resampler = av.AudioResampler(
        format="s16", layout="mono", rate=WEBRTC_SAMPLE_RATE
    )
    samples = np.frombuffer(pcm_bytes, dtype=np.int16).reshape(1, -1)
    frame = av.AudioFrame.from_ndarray(samples, format="s16", layout="mono")
    frame.sample_rate = source_rate
    frame.pts = 0
    frame.time_base = Fraction(1, source_rate)

    out = [
        resampled.to_ndarray().reshape(-1).astype(np.int16)
        for resampled in (*resampler.resample(frame), *resampler.resample(None))
    ]
    return np.concatenate(out) if out else np.empty(0, dtype=np.int16)


class TurnTimer:
    """Per-stage timings for one voice turn.

    There was no instrumentation at all before this, so latency work was guesswork.
    Marks are monotonic offsets in milliseconds from the moment the utterance closed.
    """

    STAGES = ("stt", "history", "first_token", "first_speech", "playback")

    def __init__(self) -> None:
        self.start = time.monotonic()
        self.marks: dict[str, float] = {}

    def mark(self, stage: str) -> None:
        self.marks.setdefault(stage, (time.monotonic() - self.start) * 1000)

    def as_event(self) -> dict:
        return {"type": "timing", "ms": {k: round(v) for k, v in self.marks.items()}}

    def __str__(self) -> str:
        return "  ".join(
            f"{stage}={self.marks[stage]:.0f}ms"
            for stage in self.STAGES
            if stage in self.marks
        )


@dataclass(eq=False)
class VoiceSession:
    pc: RTCPeerConnection
    tts_track: QueueAudioTrack
    conversation_id: uuid.UUID
    # Declared as a real field rather than setattr-ed on at runtime.
    data_channel: Optional[object] = None
    segmenter: Optional[vad.VadSegmenter] = None
    state: str = "connecting"
    audio_task: Optional[asyncio.Task] = None
    turn_task: Optional[asyncio.Task] = None
    speaking_until: float = 0.0
    barge_frames: int = 0
    recent_frames: deque = field(default_factory=lambda: deque(maxlen=BARGE_IN_FRAMES))
    # Sentences waiting to be synthesized. Kokoro runs on its own worker so
    # that synthesis never blocks consumption of LLM tokens.
    tts_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    tts_task: Optional[asyncio.Task] = None
    # Silero needs exactly 512 samples at 16 kHz. A 20 ms Opus frame decodes to
    # only 320, so the barge-in path has to reframe before probing -- without
    # this, speech_probability short-circuits to 0.0 and interrupting never
    # fires at all.
    barge_buffer: bytes = b""
    # Mic frames waiting to make up a full 512-sample Silero frame. Batching
    # here avoids a thread hop per 20ms frame that half the time does no work.
    vad_buffer: bytes = b""
    # Plays a thinking noise if the model is slow. Cancelled the moment real
    # speech is queued.
    filler_task: Optional[asyncio.Task] = None
    # Speculative transcription started at silence onset, before the VAD has
    # committed to the turn being over.
    speculative_task: Optional[asyncio.Task] = None
    speculative_pending: bool = False
    # Length of the audio the speculative decode was given, so its result can
    # be checked against the utterance that actually closed.
    speculative_len: int = 0
    _resampler: Optional[av.AudioResampler] = None
    _resample_pts: int = 0

    def resample_out(self, pcm_bytes: bytes) -> np.ndarray:
        """Resample provider PCM up to the WebRTC track's rate.

        The resampler is kept for the life of the session -- building one per
        sentence was measurable overhead -- and deliberately never flushed, so
        pts stays monotonic across sentences. At an exact 2x ratio the samples
        it holds back are a negligible fraction of a frame.
        """
        source_rate = tts.sample_rate()
        if self._resampler is None:
            self._resampler = av.AudioResampler(
                format="s16", layout="mono", rate=WEBRTC_SAMPLE_RATE
            )
            self._resample_pts = 0

        samples = np.frombuffer(pcm_bytes, dtype=np.int16).reshape(1, -1)
        frame = av.AudioFrame.from_ndarray(samples, format="s16", layout="mono")
        frame.sample_rate = source_rate
        frame.pts = self._resample_pts
        frame.time_base = Fraction(1, source_rate)
        self._resample_pts += samples.shape[1]

        out = [
            resampled.to_ndarray().reshape(-1).astype(np.int16)
            for resampled in self._resampler.resample(frame)
        ]
        return np.concatenate(out) if out else np.empty(0, dtype=np.int16)

    def play_clip(self, clip: np.ndarray) -> None:
        """Queue already-rendered audio, e.g. a filler.

        Keeps the mic distrusted for the clip's duration by pushing
        `speaking_until` forward, which is what routes incoming audio to
        barge-in detection -- so the user can talk over a filler -- without
        introducing a new voice state the frontend does not know about.
        """
        self.tts_track.push_pcm(clip)
        until = time.monotonic() + len(clip) / WEBRTC_SAMPLE_RATE + SPEAKING_TAIL_SECONDS
        self.speaking_until = max(self.speaking_until, until)

    def reset_audio_out(self) -> None:
        """Drop queued speech and the resampler's continuity, after an interrupt."""
        self.tts_track.clear()
        self._resampler = None
        while True:
            try:
                self.tts_queue.get_nowait()
            except asyncio.QueueEmpty:
                break

    def send_event(self, payload: dict) -> None:
        channel = self.data_channel
        if channel is not None and channel.readyState == "open":
            try:
                channel.send(json.dumps(payload))
            except Exception:
                pass

    def set_state(self, state: str) -> None:
        self.state = state
        self.send_event({"type": "status", "state": state})


sessions: set[VoiceSession] = set()


async def consume_audio(session: VoiceSession, track: MediaStreamTrack) -> None:
    """Continuously feed mic audio to the VAD. No push-to-talk gating."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=VAD_RATE)
    session.segmenter = vad.VadSegmenter()
    session.set_state("listening")

    try:
        while True:
            frame = await track.recv()
            for out in resampler.resample(frame):
                pcm = out.to_ndarray().reshape(-1).astype(np.int16).tobytes()
                await route_audio(session, pcm)
    except asyncio.CancelledError:
        raise
    except Exception:
        return


async def route_audio(session: VoiceSession, pcm: bytes) -> None:
    """Send mic PCM either to the segmenter or to barge-in detection."""
    now = time.monotonic()

    # While Nora speaks, the mic hears her too. Watch for a genuine
    # interruption instead of segmenting our own output.
    if session.state == "speaking" or now < session.speaking_until:
        session.recent_frames.append(pcm)

        session.barge_buffer += pcm
        while len(session.barge_buffer) >= VAD_FRAME_BYTES:
            frame, session.barge_buffer = (
                session.barge_buffer[:VAD_FRAME_BYTES],
                session.barge_buffer[VAD_FRAME_BYTES:],
            )
            if await asyncio.to_thread(_loud_speech, frame):
                session.barge_frames += 1
            else:
                session.barge_frames = 0

            if session.barge_frames >= BARGE_IN_FRAMES:
                await barge_in(session)
                return
        return

    session.barge_frames = 0
    session.barge_buffer = b""

    # Batch up to a full Silero frame before crossing into a worker thread:
    # a 20ms mic frame is 320 samples and Silero needs 512, so dispatching per
    # mic frame meant half the thread hops did no work at all.
    session.vad_buffer += pcm
    if len(session.vad_buffer) < VAD_FRAME_BYTES:
        return
    batch, session.vad_buffer = session.vad_buffer, b""

    utterances = await asyncio.to_thread(session.segmenter.feed, batch)

    _maybe_speculate(session)

    for utterance in utterances:
        if session.turn_task and not session.turn_task.done():
            continue
        session.speculative_pending = False
        session.turn_task = asyncio.create_task(handle_turn(session, utterance))


def _maybe_speculate(session: VoiceSession) -> None:
    """Start transcribing during the VAD's silence wait, not after it.

    The segmenter holds ~0.58s of trailing silence open before it will admit
    the turn is over. By then the speech is all in `utterance` and unchanging,
    so it can be decoded in parallel -- turning most of that wait into useful
    work. If the user turns out to be mid-thought and starts talking again, the
    result is thrown away.
    """
    segmenter = session.segmenter
    if segmenter is None or session.speculative_pending:
        return
    if not segmenter.in_speech or segmenter.silence_seconds < SPECULATIVE_STT_AFTER:
        return

    snapshot = bytes(segmenter.utterance)
    if not snapshot:
        return

    session.speculative_pending = True
    session.speculative_len = len(snapshot)
    # Tagged with the current generation so that if the real decode overtakes
    # it, this one is dropped rather than holding the GPU for a dead result.
    tag = stt.generation()
    task = asyncio.create_task(
        asyncio.to_thread(stt.transcribe_pcm, snapshot, VAD_RATE, tag)
    )
    # A discarded task must not surface as an unretrieved exception.
    task.add_done_callback(lambda t: t.cancelled() or t.exception())
    session.speculative_task = task


def _loud_speech(pcm: bytes) -> bool:
    """Higher-confidence speech probe, for interrupting mid-answer."""
    return vad.speech_probability(pcm) >= BARGE_IN_THRESHOLD


async def barge_in(session: VoiceSession) -> None:
    """User talked over Nora: stop speaking and start a fresh turn."""
    session.barge_frames = 0
    session.barge_buffer = b""
    session.vad_buffer = b""
    session.speaking_until = 0.0
    stop_filler(session)
    _drop_speculative(session)
    session.reset_audio_out()

    # Both the turn and its synthesis worker have to go: cancelling only the
    # turn would leave the worker speaking sentences already queued.
    if session.turn_task and not session.turn_task.done():
        session.turn_task.cancel()
    if session.tts_task and not session.tts_task.done():
        session.tts_task.cancel()

    session.send_event({"type": "barge_in"})
    if session.segmenter:
        session.segmenter.reset()
    session.set_state("listening")

    # Replay the frames that triggered the interruption so the first word
    # is not lost.
    buffered, session.recent_frames = list(session.recent_frames), deque(
        maxlen=BARGE_IN_FRAMES
    )
    for pcm in buffered:
        if session.segmenter:
            await asyncio.to_thread(session.segmenter.feed, pcm)


async def filler_watchdog(session: VoiceSession) -> None:
    """Say something human-sounding if the model keeps us waiting.

    Only fires when the wait actually exceeds the threshold, so on a fast reply
    it never speaks at all. Capped per turn -- a string of "umm"s is worse than
    silence.
    """
    schedule = (
        (FILLER_DELAY_SECONDS, "short"),
        (FILLER_SECOND_DELAY_SECONDS, "long"),
    )
    for delay, tier in schedule[: max(0, FILLER_MAX_PER_TURN)]:
        await asyncio.sleep(delay)
        # Real speech got there first, or is already playing out. There is
        # deliberately no await between this check and play_clip below, so the
        # loop cannot interleave a push_pcm in between and a filler can never
        # land after the reply has started.
        if session.tts_track.queued_seconds() > 0:
            return
        clip = fillers.bank.take(tier)
        if clip is None:
            return
        session.play_clip(clip)
        session.send_event({"type": "filler"})


def stop_filler(session: VoiceSession) -> None:
    if session.filler_task and not session.filler_task.done():
        session.filler_task.cancel()
    session.filler_task = None


# The most the utterance can grow after the snapshot if nothing but silence
# was appended, plus a couple of frames of slack.
_MAX_SILENCE_GROWTH_BYTES = int(
    (VAD_SILENCE_SECONDS - SPECULATIVE_STT_AFTER + 0.10) * VAD_RATE * 2
)


def use_speculative(snapshot_len: int, final_len: int, task_done: bool) -> bool:
    """Whether a speculative transcript still describes the closed utterance.

    Checking the segmenter's `in_speech` flag is not enough: by the time the
    turn starts, a speaker who paused, resumed and stopped again has left it
    reset to False, and the stale transcript would be missing everything they
    said after the snapshot. Length is the honest test -- if only silence was
    appended the utterance can only have grown by the remainder of the silence
    window.
    """
    if not task_done or final_len < snapshot_len:
        return False
    return final_len - snapshot_len <= _MAX_SILENCE_GROWTH_BYTES


async def handle_turn(session: VoiceSession, utterance: bytes) -> None:
    """One full voice turn: STT, persist, stream the LLM, speak each sentence."""
    timer = TurnTimer()
    reply_parts: list[str] = []
    persist_user: Optional[asyncio.Task] = None
    try:
        session.set_state("transcribing")
        text = await _transcribe(session, utterance)
        timer.mark("stt")
        session.send_event({"type": "transcript", "text": text})

        if not text:
            session.set_state("listening")
            return

        async with SessionLocal() as db:
            conversation = await history.get_conversation(db, session.conversation_id)
            if conversation is None:
                conversation = await history.create_conversation(db)
                session.conversation_id = conversation.id
                session.send_event(
                    {"type": "conversation", "id": str(conversation.id)}
                )
            conversation_id = conversation.id
            title = conversation.title
            messages = llm.build_messages(
                await history.load_history(db, conversation_id), text
            )

        # The INSERT and its commit are not on the critical path: start them,
        # then get straight on with the model. Awaited before the assistant
        # write so created_at ordering still holds.
        persist_user = asyncio.create_task(
            _persist_message(conversation_id, "user", text)
        )
        session.send_event(
            {"type": "conversation_updated", "id": str(conversation_id), "title": title}
        )
        timer.mark("history")

        session.set_state("thinking")
        buffer = tts.SentenceBuffer()
        spoke = False

        session.tts_task = asyncio.create_task(tts_worker(session))
        session.filler_task = asyncio.create_task(filler_watchdog(session))

        async for delta in llm.stream_chat(messages):
            timer.mark("first_token")
            reply_parts.append(delta)
            session.send_event({"type": "delta", "text": delta})
            for sentence in buffer.push(delta):
                if not spoke:
                    stop_filler(session)
                    session.set_state("speaking")
                    spoke = True
                    timer.mark("first_speech")
                session.tts_queue.put_nowait(sentence)

        remainder = buffer.flush()
        if remainder:
            if not spoke:
                stop_filler(session)
                session.set_state("speaking")
                spoke = True
                timer.mark("first_speech")
            session.tts_queue.put_nowait(remainder)

        stop_filler(session)
        # Sentinel: the worker returns once everything queued is synthesized.
        session.tts_queue.put_nowait(None)

        reply = "".join(reply_parts).strip()
        session.send_event({"type": "assistant", "text": reply})

        # Let queued audio drain, then keep the mic distrusted a moment longer.
        await wait_for_playback(session)
        session.speaking_until = max(
            session.speaking_until, time.monotonic() + SPEAKING_TAIL_SECONDS
        )
        session.set_state("listening")

        timer.mark("playback")
        print(f"turn: {timer}", flush=True)
        session.send_event(timer.as_event())

        if persist_user is not None:
            await persist_user
        await _persist_message(session.conversation_id, "assistant", reply)

    except asyncio.CancelledError:
        # Interrupted mid-answer. Persist what was already said in a task of
        # its own, so it survives this one being cancelled -- otherwise the
        # user's message stays in history while Nora's half of it vanishes.
        partial = "".join(reply_parts).strip() if reply_parts else ""
        if partial:
            asyncio.create_task(
                _persist_message(session.conversation_id, "assistant", partial)
            )
        raise
    except Exception as exc:
        session.send_event({"type": "error", "message": str(exc)})
        session.speaking_until = 0.0
        stop_filler(session)
        session.set_state("listening")
    finally:
        stop_filler(session)
        # Without the sentinel the worker blocks on an empty queue forever and
        # leaks until the next turn overwrites the field.
        if session.tts_task and not session.tts_task.done():
            session.tts_queue.put_nowait(None)


async def _transcribe(session: VoiceSession, utterance: bytes) -> str:
    """Use the speculative transcript when it is still valid, else decode now."""
    task = session.speculative_task
    session.speculative_task = None
    session.speculative_pending = False

    if task is not None:
        snapshot_len, session.speculative_len = session.speculative_len, 0
        if use_speculative(snapshot_len, len(utterance), task.done()):
            try:
                speculative = await task
                if speculative:
                    return speculative
            except Exception:
                pass

    return await asyncio.to_thread(stt.transcribe_pcm, utterance)


def _drop_speculative(session: VoiceSession) -> None:
    if session.speculative_task and not session.speculative_task.done():
        session.speculative_task.cancel()
    session.speculative_task = None
    session.speculative_pending = False


async def _persist_message(conversation_id: uuid.UUID, role: str, content: str) -> None:
    if not content:
        return
    async with SessionLocal() as db:
        conversation = await history.get_conversation(db, conversation_id)
        if conversation is not None:
            await history.add_message(
                db, conversation, role, content, source="voice"
            )


async def _synthesize_chunks(text: str):
    """Async view over Kokoro's blocking generator.

    Each `next()` runs in a worker thread, so the event loop keeps servicing
    the outbound audio track while a segment renders.
    """
    generator = tts.synthesize_stream(text)
    done = object()
    while True:
        chunk = await asyncio.to_thread(next, generator, done)
        if chunk is done:
            return
        yield chunk


async def tts_worker(session: VoiceSession) -> None:
    """Speak queued sentences until the end-of-turn sentinel arrives.

    This runs concurrently with the LLM stream. Previously synthesis was
    awaited inline in the token loop, so generation stalled for the whole
    duration of every sentence's synthesis.
    """
    while True:
        sentence = await session.tts_queue.get()
        if sentence is None:
            return
        async for pcm in _synthesize_chunks(tts.continuation_text(sentence)):
            session.tts_track.push_pcm(session.resample_out(pcm))


async def speak(session: VoiceSession, text: str) -> None:
    """Synthesize and queue one chunk of speech, blocking until it is rendered."""
    async for pcm in _synthesize_chunks(text):
        session.tts_track.push_pcm(session.resample_out(pcm))


async def wait_for_playback(session: VoiceSession) -> None:
    """Block until everything queued has been synthesized and played out."""
    if session.tts_task is not None:
        try:
            await session.tts_task
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
    while session.tts_track.queued_seconds() > 0:
        await asyncio.sleep(FRAME_SECONDS)


async def close_session(session: VoiceSession) -> None:
    sessions.discard(session)
    for task in (session.audio_task, session.turn_task):
        if task and not task.done():
            task.cancel()
    await session.pc.close()
