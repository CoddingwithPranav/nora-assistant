"""Text chat: a blocking endpoint plus the SSE stream the UI uses."""

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app import history, llm
from app.db import SessionLocal, get_session
from app.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/v1", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, session: AsyncSession = Depends(get_session)):
    conversation = await history.resolve_conversation(session, payload.conversation_id)
    messages = llm.build_messages(
        await history.load_history(session, conversation.id), payload.message
    )
    await history.add_message(session, conversation, "user", payload.message)

    try:
        reply = await llm.complete_chat(messages)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM error: {exc}") from exc

    if reply:
        await history.add_message(session, conversation, "assistant", reply)
    return ChatResponse(conversation_id=conversation.id, reply=reply)


@router.post("/chat/stream")
async def chat_stream(payload: ChatRequest):
    """Server-sent events: token deltas, then a final `done` frame."""

    async def events():
        async with SessionLocal() as session:
            conversation = await history.resolve_conversation(
                session, payload.conversation_id
            )
            messages = llm.build_messages(
                await history.load_history(session, conversation.id), payload.message
            )
            await history.add_message(session, conversation, "user", payload.message)
            conversation_id = str(conversation.id)
            title = conversation.title

        yield _sse({"type": "conversation", "id": conversation_id, "title": title})

        parts: list[str] = []
        try:
            async for delta in llm.stream_chat(messages):
                parts.append(delta)
                yield _sse({"type": "delta", "text": delta})
        except Exception as exc:
            yield _sse({"type": "error", "message": f"LLM error: {exc}"})
            return

        reply = "".join(parts).strip()
        if reply:
            async with SessionLocal() as session:
                conversation = await history.get_conversation(
                    session, uuid.UUID(conversation_id)
                )
                if conversation is not None:
                    await history.add_message(session, conversation, "assistant", reply)

        yield _sse({"type": "done", "conversation_id": conversation_id, "reply": reply})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"
