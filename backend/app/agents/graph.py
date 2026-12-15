"""Optional LangGraph entry point. Configure OPENAI_API_KEY before enabling LLM calls."""
from app.core.config import settings

def build_career_graph():
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("Set OPENAI_API_KEY in .env to enable the AI agent graph.")
    from typing import TypedDict
    from langgraph.graph import StateGraph, END
    from langchain_openai import ChatOpenAI

    class CareerState(TypedDict):
        question: str
        answer: str

    llm = ChatOpenAI(model=settings.LLM_MODEL, api_key=settings.OPENAI_API_KEY)

    def career_guidance(state: CareerState):
        prompt = ("You are CareerPilot, a cautious career guidance assistant. "
                  "Give practical, structured guidance and state assumptions. User: " + state["question"])
        response = llm.invoke(prompt)
        return {"answer": response.content}

    graph = StateGraph(CareerState)
    graph.add_node("career_guidance", career_guidance)
    graph.set_entry_point("career_guidance")
    graph.add_edge("career_guidance", END)
    return graph.compile()
