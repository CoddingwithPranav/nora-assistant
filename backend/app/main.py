"""Nora V2: FastAPI app assembly."""

import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import fillers, llm, stt, tts, vad, voice
from app.config import APP_NAME, FRONTEND_ORIGIN
from app.db import SessionLocal, init_models
from app.routes import chat, conversations, webrtc


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_models()

    # Warm the models off the event loop so the first voice turn is not slow.
    # First run downloads weights -- distil-large-v3 alone is ~1.5GB -- and
    # HuggingFace gives no progress on an unauthenticated pull, so announce
    # each stage as it finishes rather than sitting silent for minutes.
    async def _load(label: str, fn) -> None:
        started = time.monotonic()
        await asyncio.to_thread(fn)
        print(f"  {label} ready in {time.monotonic() - started:.1f}s", flush=True)

    print("Loading models (first run downloads weights, this can take a while)", flush=True)
    await asyncio.gather(
        _load("STT", stt.load),
        _load("VAD", vad.load),
        _load("TTS", tts.load),
    )
    # Filler clips are rendered in the background: they are a nicety, and
    # blocking readiness on them would be backwards. Until they land, the
    # filler watchdog simply finds nothing to play.
    asyncio.create_task(asyncio.to_thread(fillers.bank.render))

    # The LLM is warmed in the background, never awaited: on a fresh stack
    # llama.cpp may still be downloading its weights, and blocking startup on
    # that would take the whole app down with it.
    asyncio.create_task(llm.warm())
    print(f"{APP_NAME} ready", flush=True)
    yield
    for session in list(voice.sessions):
        await voice.close_session(session)


app = FastAPI(title=APP_NAME, version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(conversations.router)
app.include_router(webrtc.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": APP_NAME}


@app.get("/api/v1/status")
async def status():
    db_ok = False
    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        pass

    return {
        "status": "ok",
        "service": APP_NAME,
        "db": db_ok,
        "llm": await llm.probe(),
        "stt": stt.describe(),
        "tts": tts.describe(),
        "voice_sessions": len(voice.sessions),
    }
