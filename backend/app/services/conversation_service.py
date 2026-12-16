"""Conversation & chat message persistence service with strict student ownership checks."""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models.chat import ChatMessage, Conversation
from app.models.user import User


def derive_conversation_title(first_message: str) -> str:
    cleaned = " ".join((first_message or "").strip().split())
    if not cleaned:
        return "New Career Chat"
    if len(cleaned) <= 58:
        return cleaned
    return cleaned[:55].rstrip() + "..."


def create_conversation(db: Session, user: User, title: str | None = None) -> Conversation:
    conv = Conversation(
        user_id=user.id,
        title=(title or "New Career Chat").strip()[:200] or "New Career Chat",
        last_message_at=datetime.now(timezone.utc),
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def list_user_conversations(db: Session, user: User, limit: int = 40) -> list[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == user.id)
        .order_by(Conversation.last_message_at.desc(), Conversation.id.desc())
        .limit(limit)
        .all()
    )


def get_owned_conversation(db: Session, user: User, conversation_id: int) -> Conversation | None:
    return (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == user.id)
        .first()
    )


def delete_owned_conversation(db: Session, user: User, conversation_id: int) -> bool:
    conv = get_owned_conversation(db, user, conversation_id)
    if not conv:
        return False
    db.delete(conv)
    db.commit()
    return True


def get_conversation_history_dicts(
    db: Session,
    conversation_id: int,
    *,
    limit: int = 12,
) -> list[dict[str, str]]:
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "role": row.role,
            "message": row.message,
            "agent_used": row.agent_used or "",
            "intent": row.intent or "",
        }
        for row in reversed(rows)
    ]


def append_chat_turn(
    db: Session,
    *,
    user: User,
    conversation: Conversation,
    user_message: str,
    assistant_message: str,
    agent_used: str,
    intent: str,
    execution_mode: str,
) -> tuple[ChatMessage, ChatMessage]:
    now = datetime.now(timezone.utc)
    if conversation.title in {"New Career Chat", ""} and len(conversation.messages) == 0:
        conversation.title = derive_conversation_title(user_message)
    conversation.last_agent_used = agent_used
    conversation.last_message_at = now
    conversation.topic_summary = derive_conversation_title(user_message)

    u_msg = ChatMessage(
        user_id=user.id,
        conversation_id=conversation.id,
        role="user",
        message=user_message,
        intent=intent,
    )
    a_msg = ChatMessage(
        user_id=user.id,
        conversation_id=conversation.id,
        role="assistant",
        message=assistant_message,
        agent_used=agent_used,
        intent=intent,
        execution_mode=execution_mode,
    )
    db.add(u_msg)
    db.add(a_msg)
    db.commit()
    db.refresh(u_msg)
    db.refresh(a_msg)
    return u_msg, a_msg


def set_message_feedback(
    db: Session,
    *,
    user: User,
    message_id: int,
    feedback: str,
) -> ChatMessage | None:
    msg = (
        db.query(ChatMessage)
        .filter(ChatMessage.id == message_id, ChatMessage.user_id == user.id, ChatMessage.role == "assistant")
        .first()
    )
    if not msg:
        return None
    msg.feedback = feedback
    db.commit()
    db.refresh(msg)
    return msg
