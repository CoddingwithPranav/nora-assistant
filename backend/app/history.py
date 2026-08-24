"""Persistence helpers shared by the HTTP chat routes and the voice loop."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import LLM_HISTORY_MESSAGES
from app.models import Conversation, Message, derive_title


async def get_conversation(
    session: AsyncSession, conversation_id: uuid.UUID
) -> Optional[Conversation]:
    return await session.get(Conversation, conversation_id)


async def create_conversation(session: AsyncSession, title: str = "New chat") -> Conversation:
    conversation = Conversation(title=title)
    session.add(conversation)
    await session.commit()
    await session.refresh(conversation)
    return conversation


async def resolve_conversation(
    session: AsyncSession, conversation_id: Optional[uuid.UUID]
) -> Conversation:
    """Fetch the named conversation, or start a new one when none is given."""
    if conversation_id is not None:
        conversation = await get_conversation(session, conversation_id)
        if conversation is not None:
            return conversation
    return await create_conversation(session)


async def load_history(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    limit: int = LLM_HISTORY_MESSAGES,
) -> list[dict]:
    """The most recent prior turns, oldest first, in OpenAI message form.

    Bounded on purpose: replaying an entire conversation makes prompt-eval time
    grow with every turn, which is what makes a long voice session feel slower
    and slower. The newest `limit` messages are selected in the database, then
    flipped back into chronological order for the prompt.
    """
    result = await session.execute(
        select(Message.role, Message.content)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
    )
    return [
        {"role": role, "content": content} for role, content in reversed(result.all())
    ]


async def add_message(
    session: AsyncSession,
    conversation: Conversation,
    role: str,
    content: str,
    source: str = "text",
) -> Message:
    """Append a message, auto-titling the conversation from its first user turn."""
    message = Message(
        conversation_id=conversation.id, role=role, content=content, source=source
    )
    session.add(message)

    if role == "user" and conversation.title == "New chat":
        conversation.title = derive_title(content)

    # Touch the conversation so the sidebar reorders by recency. Read the
    # clock directly: `message.created_at` is still None until the INSERT is
    # flushed, and assigning that would violate the NOT NULL constraint.
    conversation.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return message


async def list_conversations(session: AsyncSession) -> list[Conversation]:
    result = await session.execute(
        select(Conversation).order_by(Conversation.updated_at.desc())
    )
    return list(result.scalars().all())
