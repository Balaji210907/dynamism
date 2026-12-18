"""Conversation and message persistence plus the assistant turn.

Phase 02 stores every turn, labels mock replies, and exposes the interfaces later
phases fill in: context providers, knowledge retrieval, navigation and actions.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.models import Conversation, Message
from ...errors import DynamismError, ErrorCode
from ...ids import new_id
from ..assistant.provider import MOCK_BANNER, get_provider
from ..assistant.registries import Registries
from ..events.service import EventType, emit

MAX_MESSAGE_CHARS = 8000


class NullKnowledgeRetriever:
    """Placeholder for the Phase 05 product-knowledge index (FTS5 + sqlite-vec)."""

    name = "none"

    def retrieve(self, query: str, limit: int = 8) -> list[dict[str, object]]:
        return []


class ConversationContextProvider:
    """Builds the context the assistant may see. Content-free in Phase 02."""

    def build(self, session: Session, conversation_id: str) -> dict[str, object]:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            return {}
        return {
            "conversation_id": conversation.id,
            "title": conversation.title,
            "message_count": len(conversation.messages),
        }


def create_conversation(session: Session, title: str | None = None) -> Conversation:
    conversation = Conversation(id=new_id("cnv"), title=(title or "New conversation")[:200])
    session.add(conversation)
    session.flush()
    return conversation


def list_conversations(session: Session, limit: int = 50) -> list[Conversation]:
    return list(
        session.execute(
            select(Conversation).where(Conversation.status == "active").order_by(Conversation.updated_at.desc()).limit(limit)
        )
        .scalars()
        .all()
    )


def get_conversation(session: Session, conversation_id: str) -> Conversation:
    conversation = session.get(Conversation, conversation_id)
    if conversation is None or conversation.status != "active":
        raise DynamismError(ErrorCode.NOT_FOUND, 404, "Conversation not found", "No such conversation.")
    return conversation


def begin_turn(session: Session, *, conversation_id: str, user_message: str) -> Message:
    """Validate and persist the user turn. Returns the stored message."""
    conversation = get_conversation(session, conversation_id)
    text = (user_message or "").strip()
    if not text:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED, 422, "Empty message", "The message must not be empty."
        )
    if len(text) > MAX_MESSAGE_CHARS:
        raise DynamismError(
            ErrorCode.VALIDATION_FAILED,
            422,
            "Message too long",
            f"Messages are limited to {MAX_MESSAGE_CHARS} characters.",
        )
    next_seq = (conversation.messages[-1].seq + 1) if conversation.messages else 1
    user_record = Message(
        id=new_id("msg"),
        conversation_id=conversation.id,
        seq=next_seq,
        role="user",
        content=text,
        provider="user",
        is_mock=False,
    )
    session.add(user_record)
    if conversation.title == "New conversation":
        conversation.title = text[:80]
    session.flush()
    return user_record


def history_for(session: Session, conversation_id: str, *, exclude_message_id: str | None = None) -> list[tuple[str, str]]:
    conversation = get_conversation(session, conversation_id)
    return [
        (message.role, message.content)
        for message in conversation.messages
        if message.id != exclude_message_id
    ]


def finish_turn(
    session: Session,
    *,
    conversation_id: str,
    content: str,
    provider: str,
    is_mock: bool,
    model: dict[str, object] | None = None,
    suggested_actions: list[dict[str, str]] | None = None,
    message_id: str | None = None,
) -> Message:
    """Persist the assistant turn and emit the event the UI listens to."""
    conversation = get_conversation(session, conversation_id)
    next_seq = (conversation.messages[-1].seq + 1) if conversation.messages else 1
    assistant_record = Message(
        id=message_id or new_id("msg"),
        conversation_id=conversation.id,
        seq=next_seq,
        role="assistant",
        content=content,
        provider=provider,
        is_mock=is_mock,
    )
    session.add(assistant_record)
    session.flush()
    payload: dict[str, object] = {
        "message_id": assistant_record.id,
        "role": "assistant",
        "content": assistant_record.content,
        "is_mock": assistant_record.is_mock,
        "provider": assistant_record.provider,
        "suggested_actions": suggested_actions or [],
        "seq": assistant_record.seq,
    }
    if model:
        payload["model"] = model
    emit(session, EventType.CONVERSATION_MESSAGE, conversation_id=conversation.id, payload=payload)
    return assistant_record


def post_message(
    session: Session,
    *,
    conversation_id: str,
    user_message: str,
    provider_name: str,
    registries: Registries,
) -> tuple[Message, Message]:
    user_record = begin_turn(session, conversation_id=conversation_id, user_message=user_message)
    provider = get_provider(provider_name)
    history = history_for(session, conversation_id, exclude_message_id=user_record.id)
    reply = provider.reply(user_message=user_record.content, history=history, registries=registries)
    assistant_record = finish_turn(
        session,
        conversation_id=conversation_id,
        content=reply.content,
        provider=reply.provider,
        is_mock=reply.is_mock,
        model=reply.model,
        suggested_actions=reply.suggested_actions,
    )
    return user_record, assistant_record


def message_to_dict(message: Message) -> dict[str, object]:
    return {
        "id": message.id,
        "seq": message.seq,
        "role": message.role,
        "content": message.content,
        "provider": message.provider,
        "is_mock": message.is_mock,
        "created_at": message.created_at.isoformat().replace("+00:00", "Z"),
    }


def suggested_actions_for(session: Session, message_id: str) -> list[dict[str, str]]:
    """Actions are emitted once; re-read them from the event log for replay."""
    from ...db.models import EventRecord

    rows = (
        session.execute(select(EventRecord).where(EventRecord.type == EventType.CONVERSATION_MESSAGE))
        .scalars()
        .all()
    )
    for row in rows:
        payload = json.loads(row.payload_json or "{}")
        if payload.get("message_id") == message_id:
            return list(payload.get("suggested_actions", []))
    return []


def mock_notice() -> str:
    return MOCK_BANNER
