"""LangGraph AI career guidance workflow supporting OpenAI and OpenAI-compatible free providers."""
from __future__ import annotations

from typing import Any, NotRequired, TypedDict

from app.core.config import settings


class CareerState(TypedDict):
    question: str
    answer: str
    context: NotRequired[str]
    history: NotRequired[list[dict[str, str]]]


def build_career_graph():
    if not settings.OPENAI_API_KEY and not settings.LLM_BASE_URL:
        raise RuntimeError(
            "Set OPENAI_API_KEY (or LLM_BASE_URL for local Ollama) in .env to enable the AI agent graph."
        )

    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI
    from langgraph.graph import END, StateGraph

    llm_kwargs: dict[str, Any] = {
        "model": settings.LLM_MODEL,
        "api_key": settings.OPENAI_API_KEY or "ollama",
        "temperature": 0.4,
        "timeout": 30,
    }
    if settings.LLM_BASE_URL:
        llm_kwargs["base_url"] = settings.LLM_BASE_URL.strip().rstrip("/")

    llm = ChatOpenAI(**llm_kwargs)

    def career_guidance(state: CareerState) -> dict[str, str]:
        context_block = state.get("context") or "No student profile details recorded yet."
        system_prompt = (
            "You are CareerPilot, an expert AI career guidance and skill-roadmap advisor for students.\n"
            "Use the student context below to give practical, structured, actionable next steps.\n"
            "Never fabricate completed assessments, progress percentages, or skills not present in the context; "
            "if data is missing, say so clearly and recommend how to fill it in.\n\n"
            f"Student Context:\n{context_block}"
        )

        messages: list[SystemMessage | HumanMessage | AIMessage] = [
            SystemMessage(content=system_prompt)
        ]
        for turn in state.get("history") or []:
            role = turn.get("role")
            content = turn.get("message", "")
            if not content:
                continue
            if role == "assistant":
                messages.append(AIMessage(content=content))
            else:
                messages.append(HumanMessage(content=content))

        messages.append(HumanMessage(content=state["question"]))
        response = llm.invoke(messages)
        content = response.content if isinstance(response.content, str) else str(response.content)
        return {"answer": content}

    graph = StateGraph(CareerState)
    graph.add_node("career_guidance", career_guidance)
    graph.set_entry_point("career_guidance")
    graph.add_edge("career_guidance", END)
    return graph.compile()
