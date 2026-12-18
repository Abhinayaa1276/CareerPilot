"""Authenticated /api/chatbot FastAPI endpoints supporting multi-turn conversations, streaming, regeneration, and feedback."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.chat import Conversation
from app.models.user import User
from app.schemas.chatbot import (
    ChatbotChatIn,
    ChatbotChatOut,
    ChatbotFeedbackIn,
    ChatbotRegenerateIn,
    ChatbotRegenerateOut,
    ChatMessageOut,
    ConversationCreateIn,
    ConversationDetailOut,
    ConversationSummaryOut,
)
from app.services.chatbot_service import (
    process_chat_message,
    regenerate_last_assistant_message,
    stream_chat_message_events,
)
from app.services.conversation_service import (
    create_conversation,
    delete_owned_conversation,
    get_owned_conversation,
    list_user_conversations,
    set_message_feedback,
)

router = APIRouter(tags=["Advanced AI Chatbot"])


def _serialize_message(m) -> ChatMessageOut:
    return ChatMessageOut(
        id=m.id,
        conversation_id=m.conversation_id,
        role=m.role,
        message=m.message,
        agent_used=m.agent_used,
        intent=m.intent,
        execution_mode=m.execution_mode,
        feedback=m.feedback,
        created_at=m.created_at,
    )


def _serialize_conv_summary(conv: Conversation) -> ConversationSummaryOut:
    return ConversationSummaryOut(
        id=conv.id,
        title=conv.title,
        topic_summary=conv.topic_summary,
        last_agent_used=conv.last_agent_used,
        last_message_at=conv.last_message_at,
        message_count=len(conv.messages),
    )


@router.post("/conversations", response_model=ConversationSummaryOut, status_code=201)
def new_conversation(
    data: ConversationCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = create_conversation(db, user, title=data.title)
    return _serialize_conv_summary(conv)


@router.get("/conversations", response_model=list[ConversationSummaryOut])
def get_conversations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = list_user_conversations(db, user)
    return [_serialize_conv_summary(c) for c in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation_detail(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = get_owned_conversation(db, user, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationDetailOut(
        id=conv.id,
        title=conv.title,
        topic_summary=conv.topic_summary,
        last_agent_used=conv.last_agent_used,
        last_message_at=conv.last_message_at,
        messages=[_serialize_message(m) for m in conv.messages],
    )


@router.delete("/conversations/{conversation_id}")
def remove_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = delete_owned_conversation(db, user, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"message": "Conversation deleted"}


@router.post("/chat", response_model=ChatbotChatOut)
def chat_endpoint(
    data: ChatbotChatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        res = process_chat_message(
            db,
            user,
            raw_message=data.message,
            conversation_id=data.conversation_id,
            mode=data.mode,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return ChatbotChatOut(
        conversation_id=res["conversation"].id,
        conversation_title=res["conversation"].title,
        user_message=_serialize_message(res["user_message"]),
        assistant_message=_serialize_message(res["assistant_message"]),
        status=res.get("status", "completed"),
        orchestration_id=res.get("orchestration_id"),
        selected_agents=res.get("selected_agents") or [],
        pending_approval=res.get("pending_approval"),
        missing_info=res.get("missing_info") or [],
    )


@router.post("/chat/stream")
def chat_stream_endpoint(
    data: ChatbotChatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def event_generator():
        try:
            for ev in stream_chat_message_events(
                db,
                user,
                raw_message=data.message,
                conversation_id=data.conversation_id,
                mode=data.mode,
            ):
                yield f"data: {json.dumps(ev)}\n\n"
        except PermissionError as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(exc), 'status': 429})}\n\n"
        except LookupError as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(exc), 'status': 404})}\n\n"
        except ValueError as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(exc), 'status': 422})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': exc.__class__.__name__, 'status': 500})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/regenerate", response_model=ChatbotRegenerateOut)
def regenerate_endpoint(
    data: ChatbotRegenerateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        res = regenerate_last_assistant_message(
            db,
            user,
            conversation_id=data.conversation_id,
            mode=data.mode,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ChatbotRegenerateOut(
        conversation_id=res["conversation"].id,
        conversation_title=res["conversation"].title,
        assistant_message=_serialize_message(res["assistant_message"]),
        status=res.get("status", "completed"),
        orchestration_id=res.get("orchestration_id"),
        selected_agents=res.get("selected_agents") or [],
        pending_approval=res.get("pending_approval"),
        missing_info=res.get("missing_info") or [],
    )


@router.post("/feedback", response_model=ChatMessageOut)
def submit_feedback(
    data: ChatbotFeedbackIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msg = set_message_feedback(db, user=user, message_id=data.message_id, feedback=data.feedback)
    if not msg:
        raise HTTPException(status_code=404, detail="Assistant message not found")
    return _serialize_message(msg)
