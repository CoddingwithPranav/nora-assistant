"""Central place for every environment-driven setting."""

import os

APP_NAME = "Nora V2"

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://nora:nora@postgres:5432/nora",
)

# Which backends to use. See app/providers/__init__.py for the registries --
# swapping any of these is an env-var change, not a code change.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai-compatible")
STT_PROVIDER = os.getenv("STT_PROVIDER", "faster-whisper")
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "kokoro")

# llama.cpp server, OpenAI-compatible API. It runs as the `llm` service in
# compose and publishes 8080 on the host; the backend is host-networked, so
# loopback reaches it.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:8080/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "nora")
# Local servers ignore this; hosted ones do not.
LLM_API_KEY = os.getenv("LLM_API_KEY", "local")

# Nemotron's own recommendation for tool-calling use is temp 0.6 / top_p 0.95.
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.6"))
LLM_TOP_P = float(os.getenv("LLM_TOP_P", "0.95"))
# Spoken answers should be short; this is a backstop against a runaway reply
# holding the TTS queue open.
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "512"))

# How many prior messages to replay. Unbounded history makes prompt-eval time
# grow every turn, which is the main source of creeping voice latency.
LLM_HISTORY_MESSAGES = int(os.getenv("LLM_HISTORY_MESSAGES", "12"))

# Nemotron 3 is a unified reasoning model: it emits <think>...</think> before
# answering. llama.cpp is asked to suppress that (--reasoning-budget 0), but
# the flag is ignored by some builds, so the stream is filtered as well.
LLM_STRIP_THINK = os.getenv("LLM_STRIP_THINK", "1") != "0"

# "/no_think" is the Nemotron family's own convention for suppressing the
# reasoning trace. It is harmless on models that do not recognise it, and it
# is the fallback for when llama.cpp's --reasoning-budget is ignored.
SYSTEM_PROMPT = (
    "/no_think\n"
    "You are Nora, a concise friendly local voice assistant. "
    "Reply naturally and clearly. Keep answers short enough to be spoken aloud. "
    "The user may speak accented or imperfect English, and the transcript you "
    "receive may contain recognition errors -- infer what they meant and answer "
    "that, rather than remarking on the wording."
)

# Speech to text. distil-large-v3 on the GPU is far better than base.en on
# accented and disfluent speech; keep these env-driven so falling back to
# base.en on CPU stays a one-line change.
WHISPER_MODEL_NAME = os.getenv("WHISPER_MODEL", "distil-large-v3")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cuda")
WHISPER_COMPUTE = os.getenv("WHISPER_COMPUTE", "int8_float16")

# Pinning the language skips a detect pass and stops a strong accent being
# misread as another language entirely.
WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "en")
# Beam search is nearly free on the GPU and is the single biggest accuracy win
# for non-native speech.
WHISPER_BEAM_SIZE = int(os.getenv("WHISPER_BEAM_SIZE", "5"))
# Vocabulary that would otherwise be mangled by an accent.
WHISPER_HOTWORDS = os.getenv("WHISPER_HOTWORDS", "Nora")

# Speech chunking. The FIRST fragment of a reply is latency-critical -- it is
# what gates time-to-first-sound -- while later fragments are prosody-critical.
# Kokoro's cost is purely proportional to output length with no per-call
# overhead, so cutting the opener short is free.
FIRST_CHUNK_MIN_CHARS = int(os.getenv("FIRST_CHUNK_MIN_CHARS", "4"))
FIRST_CHUNK_MAX_CHARS = int(os.getenv("FIRST_CHUNK_MAX_CHARS", "40"))
MIN_SENTENCE_CHARS = int(os.getenv("MIN_SENTENCE_CHARS", "12"))
MAX_PENDING_CHARS = int(os.getenv("MAX_PENDING_CHARS", "180"))

# Thinking fillers: what Nora says while the model is still working.
# This must sit ABOVE the median time-to-first-speech, or fillers make things
# worse rather than better: the outbound audio queue is FIFO, so a filler
# played just before the real reply is ready simply delays it by the length of
# the filler. Check the `first_speech` figure in the per-turn timing log before
# lowering this.
FILLER_DELAY_SECONDS = float(os.getenv("FILLER_DELAY_SECONDS", "0.9"))
FILLER_SECOND_DELAY_SECONDS = float(os.getenv("FILLER_SECOND_DELAY_SECONDS", "2.0"))
FILLER_MAX_PER_TURN = int(os.getenv("FILLER_MAX_PER_TURN", "2"))
# How many recent fillers to avoid reusing, so a long session never loops.
FILLER_NO_REPEAT_WINDOW = int(os.getenv("FILLER_NO_REPEAT_WINDOW", "5"))

# Start transcribing this long after speech stops, in parallel with the rest of
# the VAD silence wait. Discarded if the user turns out to still be talking.
SPECULATIVE_STT_AFTER = float(os.getenv("SPECULATIVE_STT_AFTER", "0.20"))

# Kokoro text to speech.
KOKORO_VOICE = os.getenv("KOKORO_VOICE", "af_heart")
KOKORO_SPEED = float(os.getenv("KOKORO_SPEED", "1.05"))
KOKORO_LANG_CODE = os.getenv("KOKORO_LANG_CODE", "a")
# Kokoro renders ~10x faster on the GPU. Set to "cpu" to fall back.
KOKORO_DEVICE = os.getenv("KOKORO_DEVICE", "cuda")
KOKORO_SAMPLE_RATE = 24000

# Silero VAD. The model requires exactly 512-sample frames at 16 kHz.
VAD_RATE = 16000
VAD_CHUNK = 512
VAD_THRESHOLD = float(os.getenv("VAD_THRESHOLD", "0.50"))
VAD_SILENCE_SECONDS = float(os.getenv("VAD_SILENCE_SECONDS", "0.55"))
VAD_PRE_BUFFER_SECONDS = float(os.getenv("VAD_PRE_BUFFER_SECONDS", "0.30"))
VAD_MIN_UTTERANCE_SECONDS = float(os.getenv("VAD_MIN_UTTERANCE_SECONDS", "0.25"))

# WebRTC audio track.
WEBRTC_SAMPLE_RATE = 48000
WEBRTC_FRAME_SAMPLES = 960  # 20 ms at 48 kHz

# How long after Nora stops speaking before the mic is trusted again.
SPEAKING_TAIL_SECONDS = float(os.getenv("SPEAKING_TAIL_SECONDS", "0.25"))

FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")

# Barge-in. While Nora is speaking the mic also hears her, so interrupting
# needs a higher bar than normal turn detection: a louder signal sustained
# across several frames. Browser echo cancellation does the rest.
BARGE_IN_THRESHOLD = float(os.getenv("BARGE_IN_THRESHOLD", "0.85"))
BARGE_IN_FRAMES = int(os.getenv("BARGE_IN_FRAMES", "4"))
