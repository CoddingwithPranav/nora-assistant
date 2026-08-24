# Nora

A local, hands-free voice assistant with ChatGPT-style chat history.
Everything runs on your machine.

## Architecture

```
                    ┌─────────────────────────────────────────┐
Browser  ──WebRTC──▶│ FastAPI                                 │
(mic)               │   Silero VAD ─▶ faster-whisper (STT)    │──▶ llama.cpp
                    │        │                                │◀──   (LLM)
Browser ◀──WebRTC───│   Kokoro (TTS)                          │
(speaker)           └────────────┬────────────────────────────┘
                                 │
                            Postgres (history)
```

- **Everything is in the stack.** `docker compose up` brings up the model too —
  nothing to start by hand.
- **Turn detection** is server-side: Silero VAD decides when you stopped
  talking. No push-to-talk. Talking over Nora interrupts her (barge-in).
- **The GPU is shared** by llama.cpp and Whisper. Kokoro stays on CPU. See the
  VRAM budget below — 6GB is enough, but not by much.
- **Every stage is swappable** by env var. See [Swapping engines](#swapping-engines).
- **History lives in Postgres** and survives restarts.

## Prerequisites

- Docker + Docker Compose
- **NVIDIA Container Toolkit** — required; containers need the GPU:
  ```bash
  sudo pacman -S --needed nvidia-container-toolkit
  sudo nvidia-ctk runtime configure --runtime=docker
  sudo systemctl restart docker
  # must print your GPU:
  docker run --rm --gpus all nvidia/cuda:12.6.0-base-ubuntu24.04 nvidia-smi
  ```
- A browser with microphone permission (Chrome or Firefox)

> Do **not** run LM Studio (or anything else GPU-hungry) alongside the stack.
> It will take the VRAM and llama.cpp will fail to offload.

## 1. Networking, and why the backend uses host mode

The backend runs with `network_mode: host`. This is **for the WebRTC media
path**, not for the LLM: on a bridge network aiortc would advertise only its
container IP as an ICE candidate, and with `ufw` active on this machine that
path fails intermittently — the worst possible property for audio.

Consequences: the backend reaches Postgres at `localhost:5432` rather than
through compose DNS, and llama.cpp at `127.0.0.1:8080` (published on loopback
only). If you ever move the backend onto the bridge network, `DATABASE_URL` and
`LLM_BASE_URL` must change together.

## 2. Start the stack

```bash
cp .env.example .env     # first time only
docker compose up -d --build
```

First boot downloads the Whisper and Kokoro weights into `hf_cache`, and the
GGUF model (~3GB) into `llm_models`, so it takes a while. Watch both:

```bash
docker compose logs -f llm      # model download, then "server is listening"
docker compose logs -f backend  # wait for "Nora V2 ready"
```

The backend deliberately does not wait for the model, so the UI comes up first
and shows the model as still loading until llama.cpp answers.

Open **http://localhost:3001**.

> The frontend is on **3001**, not 3000, because port 3000 was already taken on
> this machine. Change the `ports` mapping and `FRONTEND_ORIGIN` in
> `docker-compose.yml` together if you move it — they must agree or CORS breaks.

| Service       | URL                            |
| ------------- | ------------------------------ |
| Frontend      | http://localhost:3001          |
| Backend       | http://localhost:8000          |
| Status        | http://localhost:8000/api/v1/status |
| API docs      | http://localhost:8000/docs     |
| Postgres      | `localhost:5432` (`nora`/`nora`) |

## 3. Use it

**Type** in the composer — replies stream in token by token.

**Talk**: pick your microphone, click **Start voice**, allow permission, and
speak. The status indicator walks `Listening → Transcribing → Thinking →
Speaking`. Just start talking again to interrupt her.

Conversations appear in the sidebar, auto-titled from your first message.
Hover to rename or delete.

## Checking it works

```bash
curl -s http://localhost:8000/api/v1/status | jq '{llm, stt, tts}'
```

`llm.reachable: true` and `llm.ready: true` means the model is serving. If
`reachable` is false it is usually still downloading — check
`docker compose logs -f llm`.

Confirm both models are actually on the GPU, and that they fit:

```bash
nvidia-smi          # two processes, total well under 6144 MiB
```

Confirm no reasoning traces leak into replies (they would be spoken aloud):

```bash
curl -s localhost:8080/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model":"nora","messages":[{"role":"user","content":"Why is the sky blue?"}]}' \
  | jq -r '.choices[0].message.content' | grep -c '<think>'   # must print 0
```

Run the test suite:

```bash
docker compose exec backend sh -c "pip install -q pytest pytest-asyncio && python -m pytest -q"
```

Inspect stored history directly:

```bash
docker exec nora-postgres psql -U nora -d nora \
  -c "SELECT role, source, left(content,60) FROM messages ORDER BY created_at;"
```

## Configuration

All tunables live in `.env` (see `.env.example`). The ones worth knowing:

| Variable | Default | Notes |
| --- | --- | --- |
| `LLM_GGUF` | `unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF:Q4_K_M` | Any GGUF repo:quant |
| `LLM_CTX_SIZE` | `8192` | Drop to 4096 if VRAM is tight |
| `LLM_HISTORY_MESSAGES` | `12` | Prior turns replayed; higher = slower every turn |
| `WHISPER_MODEL` | `distil-large-v3` | `base.en` is much weaker on accents |
| `WHISPER_BEAM_SIZE` | `5` | Set to `1` if you move Whisper back to CPU |
| `KOKORO_DEVICE` | `cuda` | `cpu` costs roughly 700 ms per reply |
| `FIRST_CHUNK_MAX_CHARS` | `40` | Lower = faster first word, choppier seam |
| `FILLER_DELAY_SECONDS` | `0.9` | Must exceed your median `first_speech` |
| `SPECULATIVE_STT_AFTER` | `0.20` | Raise to `0.30` if you pause mid-sentence a lot |
| `KOKORO_VOICE` | `af_heart` | Any Kokoro voice id |
| `VAD_SILENCE_SECONDS` | `0.55` | Raise if she cuts you off mid-sentence |
| `VAD_THRESHOLD` | `0.50` | Raise in a noisy room |
| `BARGE_IN_THRESHOLD` | `0.85` | Lower to interrupt more easily |

## Swapping engines

Each stage resolves its backend from a registry at startup, so changing one is
an env var plus (for a genuinely new engine) a single module. The contracts are
in `backend/app/providers/base.py`.

```bash
LLM_PROVIDER=openai-compatible   # llama.cpp, vLLM, Ollama, OpenAI — all one impl
STT_PROVIDER=faster-whisper
TTS_PROVIDER=kokoro
```

**Pointing the LLM somewhere else needs no code at all** — any OpenAI-compatible
server works:

```bash
# Ollama on the host
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=llama3.2

# a hosted API
LLM_BASE_URL=https://api.example.com/v1
LLM_API_KEY=sk-...
```

**Adding a new engine** (say Piper for TTS) is two steps:

1. Write a class satisfying `TTSProvider` in `backend/app/providers/`. For TTS
   that means `load()`, a `sample_rate` property, `synthesize(text)` yielding
   PCM chunks, and `describe()`. Yield per segment rather than returning one
   blob — that is what lets speech start before synthesis finishes.
2. Register it in `backend/app/providers/__init__.py` and set `TTS_PROVIDER`.

Nothing in the voice loop changes: it resamples from whatever `sample_rate` the
provider reports, and it never imports an engine directly.

## Latency

Voice turns are instrumented. Every turn logs one line, and the same numbers go
to the browser as a `timing` event:

```bash
docker compose logs -f backend | grep '^turn '
# turn: stt=180ms  history=4ms  first_token=310ms  first_speech=470ms  playback=1900ms
```

Marks are milliseconds from the moment the utterance closed. Where the time goes,
and what is done about it:

| Stage | Approach |
| --- | --- |
| VAD silence wait (~576 ms) | Transcription starts **during** it, at `SPECULATIVE_STT_AFTER`, and is discarded if you resume talking |
| STT (~480 ms) | Overlapped with the above. Beam size stays at 5 — beam 1 saves only 36 ms and costs accent accuracy |
| DB | Off the critical path: the user message is persisted concurrently with the model call |
| First token (~150-430 ms) | Bounded history keeps prompt-eval flat |
| **Synthesis** | The dominant term. Kokoro is on the GPU, and the **first** fragment is cut short (`FIRST_CHUNK_MAX_CHARS`) because synthesis cost is proportional to output length |

If the model still takes a moment, Nora makes a thinking noise rather than sitting
silent — pre-rendered at startup so it costs nothing, tiered short/long by how
long the wait is, and never repeating a recent one.

> `FILLER_DELAY_SECONDS` must sit **above** your median `first_speech`. The audio
> queue is FIFO, so a filler played just before the reply is ready delays it by
> the filler's own length. Check the timing log before lowering it.

## VRAM budget

The 6GB card is shared. Measured against the defaults:

| Consumer | Setting | Approx. VRAM |
| --- | --- | --- |
| llama.cpp (Nemotron 3 Nano 4B) | `Q4_K_M`, `--ctx-size 8192` | ~2.9 GB |
| faster-whisper (distil-large-v3) | `int8_float16` | ~1.1 GB |
| Kokoro (82M) | `KOKORO_DEVICE=cuda` | ~0.7 GB |
| **Total** | | **~4.7 / 6.0 GB** |

If it OOMs, in order: `KOKORO_DEVICE=cpu` (costs ~700 ms per reply, nothing else)
→ drop `LLM_CTX_SIZE` to 4096 → `LLM_GGUF` to an `IQ4_XS` quant →
`WHISPER_COMPUTE=int8` → Whisper back to CPU (`WHISPER_DEVICE=cpu`,
`WHISPER_BEAM_SIZE=1`).

## Troubleshooting

**Voice connects but nothing is transcribed.** Check `docker compose logs -f
backend` while speaking — every stage prints. If VAD never fires, lower
`VAD_THRESHOLD`.

**Nora interrupts herself.** Browser echo cancellation is doing the heavy
lifting here; make sure you are not on speakers at high volume, or raise
`BARGE_IN_THRESHOLD`.

**CUDA out of memory on startup.** Something else is holding VRAM (LM Studio,
another model) or the budget above is too tight. `nvidia-smi` first, then walk
the fallback ladder.

**`libcudnn` errors from the backend.** CTranslate2 and the `nvidia-cudnn-cu12`
wheel have drifted apart; pin the wheel in `backend/Dockerfile` to the major
version your `ctranslate2` expects. Quick workaround: `WHISPER_DEVICE=cpu`.

**Port already in use.** Something else on the host owns that port. Change the
host side of the mapping in `docker-compose.yml`.
# nora-assistant
