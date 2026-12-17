"""Unified OpenAI / OpenAI-compatible LLM & LangSmith client with Pydantic structured output."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, TypeVar
import uuid

from pydantic import BaseModel

from app.core.config import settings

logger = logging.getLogger("careerpilot.llm")
T = TypeVar("T", bound=BaseModel)
_CHAT_MODEL_CACHE: dict[tuple[str, str, str, float, int], Any] = {}
_NON_RETRYABLE_STRUCTURED_EXC = {
    "APIConnectionError",
    "APITimeoutError",
    "AuthenticationError",
    "PermissionDeniedError",
    "RateLimitError",
    "ConnectError",
    "TimeoutError",
    "ReadTimeout",
}


def configure_langsmith_env() -> bool:
    """Propagate LangSmith tracing env vars when configured so LangGraph/LangChain emit traces."""
    enabled = bool(settings.LANGSMITH_TRACING and settings.LANGSMITH_API_KEY)
    if enabled:
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.LANGSMITH_API_KEY or ""
        os.environ["LANGSMITH_PROJECT"] = settings.LANGSMITH_PROJECT
        os.environ["LANGSMITH_ENDPOINT"] = settings.LANGSMITH_ENDPOINT
    return enabled


def is_llm_configured() -> bool:
    return bool(settings.OPENAI_API_KEY or settings.LLM_BASE_URL)


def _build_chat_model(temperature: float = 0.2):
    from langchain_openai import ChatOpenAI

    base_url = (settings.LLM_BASE_URL or "").strip().rstrip("/")
    api_key = settings.OPENAI_API_KEY or "ollama"
    cache_key = (settings.LLM_MODEL, base_url, api_key, float(temperature), id(ChatOpenAI))
    cached = _CHAT_MODEL_CACHE.get(cache_key)
    if cached is not None:
        return cached

    kwargs: dict[str, Any] = {
        "model": settings.LLM_MODEL,
        "api_key": api_key,
        "temperature": temperature,
        "timeout": 12,
        "max_retries": 0,
    }
    if base_url:
        kwargs["base_url"] = base_url
    client = ChatOpenAI(**kwargs)
    _CHAT_MODEL_CACHE[cache_key] = client
    return client


def _extract_json_block(raw: str) -> str:
    cleaned = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        return fence.group(1).strip()
    return cleaned


def invoke_structured_llm(
    *,
    system_prompt: str,
    user_prompt: str,
    schema_model: type[T],
    run_name: str,
    temperature: float = 0.2,
) -> tuple[T | None, str, str | None]:
    """Invoke configured LLM expecting a validated Pydantic model; gracefully return None on error/quota."""
    langsmith_on = configure_langsmith_env()
    run_id = str(uuid.uuid4()) if langsmith_on else None

    if not is_llm_configured():
        return None, "structured_fallback", run_id

    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = _build_chat_model(temperature=temperature)
        config: dict[str, Any] = {"run_name": run_name}
        if run_id:
            config["run_id"] = run_id

        try:
            structured = llm.with_structured_output(schema_model)
            result = structured.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)],
                config=config,
            )
            if isinstance(result, schema_model):
                return result, "llm", run_id
            if isinstance(result, dict):
                return schema_model.model_validate(result), "llm", run_id
        except Exception as inner_exc:
            if inner_exc.__class__.__name__ in _NON_RETRYABLE_STRUCTURED_EXC:
                raise
            # Fallback to explicit JSON prompt if provider ignores tool/json schema binding
            json_prompt = (
                f"{user_prompt}\n\nRespond ONLY with valid JSON matching this schema keys: "
                f"{list(schema_model.model_fields.keys())}."
            )
            raw_msg = llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=json_prompt)],
                config=config,
            )
            content = raw_msg.content if isinstance(raw_msg.content, str) else str(raw_msg.content)
            parsed = json.loads(_extract_json_block(content))
            return schema_model.model_validate(parsed), "llm", run_id
    except Exception as exc:
        logger.info("llm_structured_fallback run=%s reason=%s", run_name, exc.__class__.__name__)
        return None, "structured_fallback", run_id

    return None, "structured_fallback", run_id


def invoke_text_llm(
    *,
    system_prompt: str,
    user_prompt: str,
    run_name: str,
    temperature: float = 0.3,
) -> tuple[str | None, str, str | None]:
    """Invoke configured LLM for free-form guidance text with safe fallback."""
    langsmith_on = configure_langsmith_env()
    run_id = str(uuid.uuid4()) if langsmith_on else None

    if not is_llm_configured():
        return None, "structured_fallback", run_id

    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = _build_chat_model(temperature=temperature)
        config: dict[str, Any] = {"run_name": run_name}
        if run_id:
            config["run_id"] = run_id
        msg = llm.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)],
            config=config,
        )
        text = msg.content if isinstance(msg.content, str) else str(msg.content)
        text = text.strip()
        if text:
            return text, "llm", run_id
    except Exception as exc:
        logger.info("llm_text_fallback run=%s reason=%s", run_name, exc.__class__.__name__)

    return None, "structured_fallback", run_id


def _build_lc_messages(
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
):
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

    messages: list[SystemMessage | HumanMessage | AIMessage] = [SystemMessage(content=system_prompt)]
    for turn in history[-12:]:
        role = turn.get("role")
        content = (turn.get("message") or "").strip()
        if not content:
            continue
        if role == "assistant":
            messages.append(AIMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))
    messages.append(HumanMessage(content=user_message))
    return messages


def invoke_conversation_llm(
    *,
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
    run_name: str = "careerpilot_chat",
    temperature: float = 0.4,
) -> tuple[str | None, str, str | None, str | None]:
    """Invoke LLM with full multi-turn conversation history. Returns (text, mode, run_id, error_reason)."""
    langsmith_on = configure_langsmith_env()
    run_id = str(uuid.uuid4()) if langsmith_on else None

    if not is_llm_configured():
        return None, "offline_fallback", run_id, "LLM API key is not configured."

    try:
        llm = _build_chat_model(temperature=temperature)
        config: dict[str, Any] = {"run_name": run_name}
        if run_id:
            config["run_id"] = run_id
        messages = _build_lc_messages(system_prompt, history, user_message)
        msg = llm.invoke(messages, config=config)
        text = msg.content if isinstance(msg.content, str) else str(msg.content)
        text = text.strip()
        if text:
            return text, "llm", run_id, None
        return None, "offline_fallback", run_id, "Empty response from LLM."
    except Exception as exc:
        reason = exc.__class__.__name__
        logger.warning("llm_conversation_fallback run=%s reason=%s", run_name, reason)
        return None, "offline_fallback", run_id, reason


def stream_conversation_llm(
    *,
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
    run_name: str = "careerpilot_chat_stream",
    temperature: float = 0.4,
):
    """Yield live token chunks from LLM; raises on failure so caller can fall back gracefully."""
    langsmith_on = configure_langsmith_env()
    run_id = str(uuid.uuid4()) if langsmith_on else None
    if not is_llm_configured():
        raise RuntimeError("LLM API key is not configured.")

    llm = _build_chat_model(temperature=temperature)
    config: dict[str, Any] = {"run_name": run_name}
    if run_id:
        config["run_id"] = run_id
    messages = _build_lc_messages(system_prompt, history, user_message)
    for chunk in llm.stream(messages, config=config):
        piece = chunk.content if isinstance(chunk.content, str) else ""
        if piece:
            yield piece
