"""ChatGPT-style conversation list, detail, rename and delete."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app import history
from app.db import get_session
from app.schemas import ConversationDetail, ConversationRename, ConversationSummary

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationSummary])
async def list_all(session: AsyncSession = Depends(get_session)):
    return await history.list_conversations(session)


@router.post("", response_model=ConversationSummary, status_code=201)
async def create(session: AsyncSession = Depends(get_session)):
    return await history.create_conversation(session)


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def detail(conversation_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    conversation = await history.get_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.patch("/{conversation_id}", response_model=ConversationSummary)
async def rename(
    conversation_id: uuid.UUID,
    payload: ConversationRename,
    session: AsyncSession = Depends(get_session),
):
    conversation = await history.get_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conversation.title = payload.title
    await session.commit()
    await session.refresh(conversation)
    return conversation


@router.delete("/{conversation_id}", status_code=204)
async def delete(conversation_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    conversation = await history.get_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    # Messages go with it via ON DELETE CASCADE.
    await session.delete(conversation)
    await session.commit()
