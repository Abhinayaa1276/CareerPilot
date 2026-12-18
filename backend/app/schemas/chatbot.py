"""Pydantic schemas for CareerPilot Advanced AI Career Assistant Chatbot."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ChatMode = Literal["auto", "coding", "interview", "learning", "assessment", "career"]


class ConversationCreateIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)


class ChatMessageOut(BaseModel):
    id: int
    conversation_id: int | None = None
    role: str
    message: str
    agent_used: str | None = None
    intent: str | None = None
    execution_mode: str | None = None
    feedback: str | None = None
    created_at: datetime


class ConversationSummaryOut(BaseModel):
    id: int
    title: str
    topic_summary: str | None = None
    last_agent_used: str | None = None
    last_message_at: datetime
    message_count: int = 0


class ConversationDetailOut(BaseModel):
    id: int
    title: str
    topic_summary: str | None = None
    last_agent_used: str | None = None
    last_message_at: datetime
    messages: list[ChatMessageOut] = Field(default_factory=list)


class ChatbotChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: int | None = None
    mode: ChatMode = "auto"


class ChatbotChatOut(BaseModel):
    conversation_id: int
    conversation_title: str
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    status: str = "completed"
    orchestration_id: str | None = None
    selected_agents: list[str] = Field(default_factory=list)
    pending_approval: dict[str, Any] | None = None
    missing_info: list[str] = Field(default_factory=list)


class ChatbotRegenerateIn(BaseModel):
    conversation_id: int
    mode: ChatMode = "auto"


class ChatbotRegenerateOut(BaseModel):
    conversation_id: int
    conversation_title: str
    assistant_message: ChatMessageOut
    status: str = "completed"
    orchestration_id: str | None = None
    selected_agents: list[str] = Field(default_factory=list)
    pending_approval: dict[str, Any] | None = None
    missing_info: list[str] = Field(default_factory=list)


class ChatbotFeedbackIn(BaseModel):
    message_id: int
    feedback: Literal["up", "down"]
