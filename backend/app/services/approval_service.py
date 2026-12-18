"""Server-controlled single-use approval, crash-safe state machine, and LangGraph SQLite resume service."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
from typing import Any, Callable, TypedDict
import uuid

from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.agents.checkpointing import (
    assert_thread_belongs_to_user,
    make_isolated_thread_id,
    open_sqlite_checkpointer,
)
from app.agents.gemini_engine import (
    GeminiEngineResult,
    GeminiExecutionContext,
    ToolInvocationRecord,
    canonicalize_tool_arguments,
    run_gemini_function_calling,
)
from app.core.config import settings
from app.core.security import generate_reset_token, hash_reset_token
from app.models.agent_approval import AgentPendingApproval
from app.models.module2 import CareerGoal
from app.models.user import StudentProfile, User

logger = logging.getLogger("careerpilot.approvals")

_ACTION_LABELS: dict[str, str] = {
    "update_student_career_goal": "Update Saved Target Job Role",
    "generate_learning_roadmap": "Generate New Learning Roadmap",
}

_TERMINAL_OR_BLOCKED_STATUSES = {"completed", "rejected", "cancelled", "failed", "expired"}


class ApprovalNotFoundError(LookupError):
    """Raised when an approval token hash does not exist."""


class ApprovalForbiddenError(PermissionError):
    """Raised when ownership, role, or account status validation fails."""


class ApprovalConflictError(RuntimeError):
    """Raised on replay, concurrent claim, invalid state, or tampered/missing checkpoint."""


class ApprovalGoneError(RuntimeError):
    """Raised when an approval token has expired."""


class JobPrepApprovalState(TypedDict, total=False):
    user_id: int
    execution_id: str
    thread_id: str
    agent_name: str
    system_instruction: str
    user_prompt: str
    job_role_id: int | None
    job_title: str | None
    custom_focus: str | None
    max_iterations: int | None
    max_tool_calls: int | None
    max_duration_seconds: float | None
    paused: bool
    paused_state: dict[str, Any] | None
    pending_approval_raw: dict[str, Any] | None
    goal_updated: bool
    engine_result: dict[str, Any] | None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _engine_result_to_dict(res: GeminiEngineResult) -> dict[str, Any]:
    return {
        "ok": res.ok,
        "answer": res.answer,
        "structured_output": res.structured_output,
        "execution_mode": res.execution_mode,
        "model": res.model,
        "iterations": res.iterations,
        "tool_calls_count": res.tool_calls_count,
        "retry_count": res.retry_count,
        "duration_ms": res.duration_ms,
        "token_usage": dict(res.token_usage),
        "tool_trace": [
            {
                "iteration": item.iteration,
                "call_index": item.call_index,
                "tool_name": item.tool_name,
                "arguments": item.arguments,
                "status": item.status,
                "duration_ms": item.duration_ms,
                "result_preview": item.result_preview,
                "error_message": item.error_message,
            }
            for item in res.tool_trace
        ],
        "error_reason": res.error_reason,
    }


def _dict_to_engine_result(data: dict[str, Any]) -> GeminiEngineResult:
    trace = [
        ToolInvocationRecord(
            iteration=int(item.get("iteration", 0)),
            call_index=int(item.get("call_index", 0)),
            tool_name=str(item.get("tool_name") or ""),
            arguments=dict(item.get("arguments") or {}),
            status=item["status"],
            duration_ms=int(item.get("duration_ms", 0)),
            result_preview=item.get("result_preview"),
            error_message=item.get("error_message"),
        )
        for item in (data.get("tool_trace") or [])
    ]
    return GeminiEngineResult(
        ok=bool(data.get("ok")),
        answer=data.get("answer"),
        structured_output=data.get("structured_output"),
        execution_mode=data["execution_mode"],
        model=str(data.get("model") or settings.effective_gemini_model),
        iterations=int(data.get("iterations", 0)),
        tool_calls_count=int(data.get("tool_calls_count", 0)),
        retry_count=int(data.get("retry_count", 0)),
        duration_ms=int(data.get("duration_ms", 0)),
        token_usage=dict(data.get("token_usage") or {}),
        tool_trace=trace,
        error_reason=data.get("error_reason"),
    )


def _snapshot_current_student_goal(db: Session, user_id: int) -> dict[str, Any]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    active_goal = (
        db.query(CareerGoal)
        .filter(
            CareerGoal.user_id == user_id,
            CareerGoal.goal_type == "job_preparation",
            CareerGoal.status == "active",
        )
        .order_by(CareerGoal.id.desc())
        .first()
    )
    return {
        "target_role": (profile.target_job_role if profile else None)
        or (active_goal.target_role if active_goal else None),
        "career_goal": profile.career_goal if profile else None,
        "preferred_domain": profile.preferred_domain if profile else None,
        "skill_level": profile.skill_level if profile else None,
    }


def _canonical_call_sig(tool_name: str, args: dict[str, Any]) -> str:
    return f"{tool_name}:{json.dumps(args, sort_keys=True)}"


def _append_locked_tool_response_turn(
    contents_dicts: list[dict[str, Any]],
    pending_response_parts_dicts: list[dict[str, Any]],
    *,
    tool_name: str,
    call_id: str | None,
    safe_result: Any,
) -> list[dict[str, Any]]:
    updated_contents = list(contents_dicts)
    parts = list(pending_response_parts_dicts)
    parts.append(
        {
            "kind": "function_response",
            "name": tool_name,
            "response": {"ok": True, "result": safe_result},
            "id": call_id,
        }
    )

    # Ensure every function_call in the last model turn has a paired function_response
    if updated_contents and updated_contents[-1].get("role") == "model":
        model_calls = [
            p for p in (updated_contents[-1].get("parts") or []) if p.get("kind") == "function_call"
        ]
        covered_ids = {p.get("id") for p in parts if p.get("id") is not None}
        covered_names = {p.get("name") for p in parts}
        for mc in model_calls:
            mc_id = mc.get("id")
            mc_name = mc.get("name")
            if (mc_id is not None and mc_id not in covered_ids) or (
                mc_id is None and mc_name not in covered_names
            ):
                parts.append(
                    {
                        "kind": "function_response",
                        "name": mc_name,
                        "response": {
                            "ok": False,
                            "error": "Deferred until student confirmation completed.",
                        },
                        "id": mc_id,
                    }
                )

    updated_contents.append({"role": "user", "parts": parts})
    return updated_contents


def _build_job_prep_graph(
    *,
    db: Session,
    user: User,
    tools: list[Any],
    checkpointer: Any,
    client_override: Any | None = None,
    cancelled_check: Callable[[], bool] | None = None,
    approval_row_provider: Callable[[], AgentPendingApproval] | None = None,
):
    """Build a LangGraph StateGraph with SQLite checkpointing and human confirmation interrupt."""
    tool_map = {spec.name: spec for spec in tools}

    def reason_node(state: JobPrepApprovalState) -> dict[str, Any]:
        exec_ctx = GeminiExecutionContext(
            user_id=int(state["user_id"]),
            role=user.role,
            execution_id=str(state["execution_id"]),
            agent_name=str(state["agent_name"]),
            approved_actions=set(),  # Always empty on initial reasoning; never trust client flags
            cancelled_check=cancelled_check,
        )
        engine_res = run_gemini_function_calling(
            system_instruction=str(state["system_instruction"]),
            user_prompt=str(state["user_prompt"]),
            tools=tools,
            context=exec_ctx,
            max_iterations=state.get("max_iterations"),
            max_tool_calls=state.get("max_tool_calls"),
            max_duration_seconds=state.get("max_duration_seconds"),
            client_override=client_override,
        )
        if engine_res.execution_mode == "approval_required" and engine_res.paused_state:
            return {
                "paused": True,
                "paused_state": engine_res.paused_state,
                "pending_approval_raw": engine_res.pending_approval,
                "goal_updated": False,
                "engine_result": _engine_result_to_dict(engine_res),
            }
        return {
            "paused": False,
            "paused_state": None,
            "pending_approval_raw": None,
            "goal_updated": False,
            "engine_result": _engine_result_to_dict(engine_res),
        }

    def approval_gate_node(state: JobPrepApprovalState) -> dict[str, Any]:
        paused = state.get("paused_state") or {}
        pending_tool_name = str(paused.get("pending_tool_name") or "")
        pending_args_hash = str(paused.get("pending_args_hash") or "")
        pending_call_id = paused.get("pending_call_id")

        resume_payload = interrupt(
            {
                "execution_id": state["execution_id"],
                "thread_id": state["thread_id"],
                "user_id": state["user_id"],
                "tool_name": pending_tool_name,
                "args_hash": pending_args_hash,
            }
        )

        if not isinstance(resume_payload, dict):
            raise ApprovalConflictError("Invalid resume payload supplied to approval gate.")
        if resume_payload.get("decision") != "approve":
            raise ApprovalConflictError("Only explicitly approved executions may resume the approval gate.")
        if int(resume_payload.get("user_id", -1)) != int(state["user_id"]):
            raise ApprovalForbiddenError("Cross-student resume payload rejected.")
        if str(resume_payload.get("tool_name") or "") != pending_tool_name:
            raise ApprovalConflictError("Approved tool does not match paused checkpoint tool.")
        if str(resume_payload.get("args_hash") or "") != pending_args_hash:
            raise ApprovalConflictError("Approved arguments hash does not match checkpoint.")

        canonical_args_json = str(resume_payload.get("canonical_args_json") or "")
        recomputed_hash = hashlib.sha256(canonical_args_json.encode("utf-8")).hexdigest()
        if recomputed_hash != pending_args_hash:
            raise ApprovalConflictError("Argument hash tamper check failed during resume.")

        spec = tool_map.get(pending_tool_name)
        if spec is None:
            raise ApprovalForbiddenError(f"Tool '{pending_tool_name}' is not in agent allowlist.")

        exec_ctx = GeminiExecutionContext(
            user_id=user.id,
            role=user.role,
            execution_id=str(state["execution_id"]),
            agent_name=str(state["agent_name"]),
            approved_actions={pending_tool_name},
            cancelled_check=cancelled_check,
        )
        # Revalidate active user, student role, and permission immediately before executing action
        from app.agents.tools._common import resolve_authenticated_user

        db_user = resolve_authenticated_user(db, exec_ctx)
        if db_user.role not in spec.allowed_roles or (
            spec.permission_level == "student_confirm" and db_user.role != "student"
        ):
            raise ApprovalForbiddenError("Role permission check failed immediately prior to execution.")

        locked_args = json.loads(canonical_args_json)
        validated_args = spec.input_schema.model_validate(locked_args)

        approval_row = approval_row_provider() if approval_row_provider else None
        # Idempotency guard: if business_applied_at is already stamped, NEVER execute the mutation twice
        if approval_row is not None and approval_row.business_applied_at is not None:
            safe_result = json.loads(approval_row.tool_result_json or "{}")
            logger.info(
                "approval_idempotent_reuse approval_id=%s execution_id=%s user_id=%s",
                approval_row.id,
                approval_row.execution_id,
                db_user.id,
            )
        else:
            raw_result = spec.handler(validated_args, exec_ctx)
            safe_result = json.loads(json.dumps(raw_result, default=str))
            if approval_row is not None:
                approval_row.tool_result_json = json.dumps(safe_result)
                approval_row.business_applied_at = _utcnow()
                db.commit()

        # Reconstruct exact Gemini conversation turn with locked tool output
        new_contents = _append_locked_tool_response_turn(
            paused.get("contents_dicts") or [],
            paused.get("pending_response_parts_dicts") or [],
            tool_name=pending_tool_name,
            call_id=pending_call_id,
            safe_result=safe_result,
        )
        completed_sigs = list(paused.get("completed_signatures") or [])
        sig = _canonical_call_sig(pending_tool_name, locked_args)
        if sig not in completed_sigs:
            completed_sigs.append(sig)

        updated_trace = [
            rec
            for rec in (paused.get("tool_trace") or [])
            if not (
                rec.get("tool_name") == pending_tool_name and rec.get("status") == "approval_required"
            )
        ]
        updated_trace.append(
            {
                "iteration": int(paused.get("iterations_done", 0)),
                "call_index": int(paused.get("executed_tool_calls", 0)),
                "tool_name": pending_tool_name,
                "arguments": locked_args,
                "status": "completed",
                "duration_ms": 0,
                "result_preview": json.dumps(safe_result, default=str)[:300],
                "error_message": None,
            }
        )

        new_paused = dict(paused)
        new_paused["contents_dicts"] = new_contents
        new_paused["completed_signatures"] = completed_sigs
        new_paused["tool_trace"] = updated_trace

        return {
            "paused": False,
            "paused_state": new_paused,
            "goal_updated": True,
        }

    def resume_reason_node(state: JobPrepApprovalState) -> dict[str, Any]:
        paused = state.get("paused_state") or {}
        exec_ctx = GeminiExecutionContext(
            user_id=user.id,
            role=user.role,
            execution_id=str(state["execution_id"]),
            agent_name=str(state["agent_name"]),
            approved_actions=set(),  # Prevent Gemini from modifying args or triggering another unapproved mutation
            cancelled_check=cancelled_check,
        )
        engine_res = run_gemini_function_calling(
            system_instruction=str(state["system_instruction"]),
            user_prompt=str(state["user_prompt"]),
            tools=tools,
            context=exec_ctx,
            max_iterations=state.get("max_iterations"),
            max_tool_calls=state.get("max_tool_calls"),
            max_duration_seconds=state.get("max_duration_seconds"),
            client_override=client_override,
            initial_contents_dicts=paused.get("contents_dicts"),
            initial_completed_signatures=paused.get("completed_signatures"),
            initial_tool_trace=paused.get("tool_trace"),
            initial_iterations=int(paused.get("iterations_done", 0)),
            initial_tool_calls=int(paused.get("executed_tool_calls", 0)),
            initial_retry_count=int(paused.get("retry_count", 0)),
            initial_usage=paused.get("usage_totals"),
        )
        return {
            "paused": False,
            "engine_result": _engine_result_to_dict(engine_res),
            "goal_updated": True,
        }

    graph = StateGraph(JobPrepApprovalState)
    graph.add_node("reason", reason_node)
    graph.add_node("approval_gate", approval_gate_node)
    graph.add_node("resume_reason", resume_reason_node)

    graph.set_entry_point("reason")
    graph.add_conditional_edges(
        "reason",
        lambda s: "approval_gate" if s.get("paused") else END,
        {"approval_gate": "approval_gate", END: END},
    )
    graph.add_edge("approval_gate", "resume_reason")
    graph.add_edge("resume_reason", END)
    return graph.compile(checkpointer=checkpointer)


def _snapshot_current_state(db: Session, user_id: int, agent_name: str = "job_preparation_agent") -> dict[str, Any]:
    if agent_name == "roadmap_generation_agent":
        from app.models.module2 import LearningRoadmap

        count = db.query(LearningRoadmap).filter(LearningRoadmap.user_id == user_id).count()
        latest = (
            db.query(LearningRoadmap)
            .filter(LearningRoadmap.user_id == user_id)
            .order_by(LearningRoadmap.id.desc())
            .first()
        )
        return {
            "roadmap_count": count,
            "latest_roadmap_id": latest.id if latest else None,
            "latest_target": latest.target_job_or_skill if latest else None,
        }
    return _snapshot_current_student_goal(db, user_id)


def start_agent_checkpointed(
    *,
    db: Session,
    user: User,
    agent_name: str,
    tools: list[Any],
    execution_id: str,
    system_instruction: str,
    user_prompt: str,
    context_args: dict[str, Any] | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    client_override: Any | None = None,
    cancelled_check: Callable[[], bool] | None = None,
    checkpoint_db_path: str | None = None,
) -> tuple[GeminiEngineResult, dict[str, Any] | None]:
    """Execute any tool-confirming LangGraph workflow with SQLite checkpointing and interrupt creation."""
    thread_id = make_isolated_thread_id(user.id, execution_id)
    config = {"configurable": {"thread_id": thread_id}}
    extra = context_args or {}

    with open_sqlite_checkpointer(checkpoint_db_path) as saver:
        compiled = _build_job_prep_graph(
            db=db,
            user=user,
            tools=tools,
            checkpointer=saver,
            client_override=client_override,
            cancelled_check=cancelled_check,
        )
        initial_state: JobPrepApprovalState = {
            "user_id": user.id,
            "execution_id": execution_id,
            "thread_id": thread_id,
            "agent_name": agent_name,
            "system_instruction": system_instruction,
            "user_prompt": user_prompt,
            "job_role_id": extra.get("job_role_id"),
            "job_title": extra.get("job_title") or extra.get("target"),
            "custom_focus": extra.get("custom_focus") or extra.get("roadmap_type"),
            "max_iterations": max_iterations,
            "max_tool_calls": max_tool_calls,
            "max_duration_seconds": max_duration_seconds,
        }
        out = compiled.invoke(initial_state, config=config)

        if "__interrupt__" not in out:
            eng_dict = out.get("engine_result") or {}
            return _dict_to_engine_result(eng_dict), None

        saved_tuple = saver.get_tuple(config)
        if saved_tuple is None:
            raise RuntimeError("LangGraph checkpoint persistence could not be verified.")

    paused_state = out.get("paused_state") or {}
    pending_raw = out.get("pending_approval_raw") or {}
    tool_name = str(pending_raw.get("tool_name") or paused_state.get("pending_tool_name") or "")
    canonical_args = dict(
        pending_raw.get("arguments") or paused_state.get("pending_canonical_args") or {}
    )
    canonical_args_json, args_hash = canonicalize_tool_arguments(canonical_args)

    current_summary = _snapshot_current_state(db, user.id, agent_name=agent_name)
    raw_token = generate_reset_token()
    token_hash = hash_reset_token(raw_token)
    expires_at = _utcnow() + timedelta(minutes=settings.AGENT_APPROVAL_TTL_MINUTES)

    approval_row = AgentPendingApproval(
        user_id=user.id,
        execution_id=execution_id,
        thread_id=thread_id,
        agent_name=agent_name,
        tool_name=tool_name,
        permission_level="student_confirm",
        pending_call_id=pending_raw.get("call_id") or paused_state.get("pending_call_id"),
        canonical_args_json=canonical_args_json,
        args_hash=args_hash,
        current_state_summary_json=json.dumps(current_summary),
        token_hash=token_hash,
        idempotency_key=f"idem-{uuid.uuid4().hex}",
        status="pending",
        expires_at=expires_at,
    )
    db.add(approval_row)
    db.commit()
    db.refresh(approval_row)

    engine_res = _dict_to_engine_result(out.get("engine_result") or {})
    public_pending = {
        "approval_token": raw_token,
        "execution_id": execution_id,
        "agent_name": agent_name,
        "tool_name": tool_name,
        "permission_level": "student_confirm",
        "action_label": _ACTION_LABELS.get(tool_name, tool_name.replace("_", " ").title()),
        "current_arguments": current_summary,
        "proposed_arguments": canonical_args,
        "expires_at": expires_at.isoformat(),
    }
    engine_res.pending_approval = public_pending

    logger.info(
        "agent_approval_issued approval_id=%s user_id=%s agent=%s execution_id=%s tool_name=%s",
        approval_row.id,
        user.id,
        agent_name,
        execution_id,
        tool_name,
    )
    return engine_res, public_pending


def start_job_prep_checkpointed(
    *,
    db: Session,
    user: User,
    tools: list[Any],
    execution_id: str,
    system_instruction: str,
    user_prompt: str,
    job_role_id: int | None,
    job_title: str | None,
    custom_focus: str | None,
    max_iterations: int | None,
    max_tool_calls: int | None,
    max_duration_seconds: float | None,
    client_override: Any | None = None,
    cancelled_check: Callable[[], bool] | None = None,
    checkpoint_db_path: str | None = None,
) -> tuple[GeminiEngineResult, dict[str, Any] | None]:
    """Execute Job Prep LangGraph workflow with persistent SQLite checkpointing and interrupt creation."""
    thread_id = make_isolated_thread_id(user.id, execution_id)
    config = {"configurable": {"thread_id": thread_id}}

    with open_sqlite_checkpointer(checkpoint_db_path) as saver:
        compiled = _build_job_prep_graph(
            db=db,
            user=user,
            tools=tools,
            checkpointer=saver,
            client_override=client_override,
            cancelled_check=cancelled_check,
        )
        initial_state: JobPrepApprovalState = {
            "user_id": user.id,
            "execution_id": execution_id,
            "thread_id": thread_id,
            "agent_name": "job_preparation_agent",
            "system_instruction": system_instruction,
            "user_prompt": user_prompt,
            "job_role_id": job_role_id,
            "job_title": job_title,
            "custom_focus": custom_focus,
            "max_iterations": max_iterations,
            "max_tool_calls": max_tool_calls,
            "max_duration_seconds": max_duration_seconds,
        }
        out = compiled.invoke(initial_state, config=config)

        if "__interrupt__" not in out:
            eng_dict = out.get("engine_result") or {}
            return _dict_to_engine_result(eng_dict), None

        # Verify LangGraph checkpoint was durably written BEFORE issuing approval record/token
        saved_tuple = saver.get_tuple(config)
        if saved_tuple is None:
            raise RuntimeError("LangGraph checkpoint persistence could not be verified.")

    paused_state = out.get("paused_state") or {}
    pending_raw = out.get("pending_approval_raw") or {}
    tool_name = str(pending_raw.get("tool_name") or paused_state.get("pending_tool_name") or "")
    canonical_args = dict(
        pending_raw.get("arguments") or paused_state.get("pending_canonical_args") or {}
    )
    canonical_args_json, args_hash = canonicalize_tool_arguments(canonical_args)

    current_summary = _snapshot_current_student_goal(db, user.id)
    raw_token = generate_reset_token()
    token_hash = hash_reset_token(raw_token)
    expires_at = _utcnow() + timedelta(minutes=settings.AGENT_APPROVAL_TTL_MINUTES)

    approval_row = AgentPendingApproval(
        user_id=user.id,
        execution_id=execution_id,
        thread_id=thread_id,
        agent_name="job_preparation_agent",
        tool_name=tool_name,
        permission_level="student_confirm",
        pending_call_id=pending_raw.get("call_id") or paused_state.get("pending_call_id"),
        canonical_args_json=canonical_args_json,
        args_hash=args_hash,
        current_state_summary_json=json.dumps(current_summary),
        token_hash=token_hash,
        idempotency_key=f"idem-{uuid.uuid4().hex}",
        status="pending",
        expires_at=expires_at,
    )
    db.add(approval_row)
    db.commit()
    db.refresh(approval_row)

    engine_res = _dict_to_engine_result(out.get("engine_result") or {})
    # Public initial-issuance descriptor (raw approval_token returned ONLY here, never stored or logged)
    public_pending = {
        "approval_token": raw_token,
        "execution_id": execution_id,
        "agent_name": "job_preparation_agent",
        "tool_name": tool_name,
        "permission_level": "student_confirm",
        "action_label": _ACTION_LABELS.get(tool_name, tool_name.replace("_", " ").title()),
        "current_arguments": current_summary,
        "proposed_arguments": canonical_args,
        "expires_at": expires_at.isoformat(),
    }
    engine_res.pending_approval = public_pending

    logger.info(
        "agent_approval_issued approval_id=%s user_id=%s execution_id=%s tool_name=%s",
        approval_row.id,
        user.id,
        execution_id,
        tool_name,
    )
    return engine_res, public_pending


def list_pending_approvals_for_user(db: Session, user: User) -> list[dict[str, Any]]:
    """Return active non-expired pending approvals owned by the authenticated user (no token exposed)."""
    now = _utcnow()
    rows = (
        db.query(AgentPendingApproval)
        .filter(
            AgentPendingApproval.user_id == user.id,
            AgentPendingApproval.status == "pending",
        )
        .order_by(AgentPendingApproval.id.desc())
        .all()
    )
    items: list[dict[str, Any]] = []
    dirty = False
    for row in rows:
        if _as_utc(row.expires_at) <= now:
            row.status = "expired"
            dirty = True
            continue
        items.append(
            {
                "id": row.id,
                "execution_id": row.execution_id,
                "agent_name": row.agent_name,
                "tool_name": row.tool_name,
                "action_label": _ACTION_LABELS.get(row.tool_name, row.tool_name.replace("_", " ").title()),
                "current_arguments": json.loads(row.current_state_summary_json or "{}"),
                "proposed_arguments": json.loads(row.canonical_args_json),
                "status": row.status,
                "expires_at": _as_utc(row.expires_at).isoformat(),
                "created_at": _as_utc(row.created_at).isoformat() if row.created_at else None,
            }
        )
    if dirty:
        db.commit()
    return items


def cancel_user_pending_approvals(db: Session, user_id: int, reason: str = "Session ended") -> int:
    """Invalidate any open pending approvals for a user (e.g. upon logout)."""
    now = _utcnow()
    res = db.execute(
        update(AgentPendingApproval)
        .where(
            AgentPendingApproval.user_id == user_id,
            AgentPendingApproval.status == "pending",
        )
        .values(status="cancelled", decided_at=now, error_message=reason[:200])
        .execution_options(synchronize_session=False)
    )
    if res.rowcount:
        db.commit()
    return int(res.rowcount or 0)


def _reconcile_business_state_before_recovery(
    db: Session,
    approval: AgentPendingApproval,
    user: User,
) -> bool:
    """Inspect business records during stale-lease crash recovery without ever resetting executing->pending.

    Returns True if business mutation is already confirmed applied; False if incomplete/never applied.
    """
    if approval.business_applied_at is not None:
        return True

    proposed = json.loads(approval.canonical_args_json)
    before = json.loads(approval.current_state_summary_json or "{}")
    if approval.tool_name == "update_student_career_goal":
        proposed_role = str(proposed.get("target_role") or "").strip().lower()
        before_role = str(before.get("target_role") or "").strip().lower()
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        current_role = str(profile.target_job_role if profile else "").strip().lower()
        if proposed_role and current_role == proposed_role and before_role != proposed_role:
            approval.business_applied_at = _utcnow()
            if not approval.tool_result_json:
                approval.tool_result_json = json.dumps({"updated": True, "reconciled": True, "target_role": proposed.get("target_role")})
            db.commit()
            return True
    elif approval.tool_name == "generate_learning_roadmap":
        from app.models.module2 import LearningRoadmap

        prev_count = int(before.get("roadmap_count") or 0)
        cur_count = db.query(LearningRoadmap).filter(LearningRoadmap.user_id == user.id).count()
        if cur_count > prev_count:
            approval.business_applied_at = _utcnow()
            if not approval.tool_result_json:
                approval.tool_result_json = json.dumps({"reconciled": True, "roadmap_count": cur_count})
            db.commit()
            return True

    return False


def confirm_agent_approval(
    db: Session,
    user: User,
    *,
    approval_token: str,
    decision: str,
    client_override: Any | None = None,
    checkpoint_db_path: str | None = None,
    cancelled_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Verify single-use approval token, enforce ownership/expiry/concurrency, and resume LangGraph."""
    if not user.is_active:
        raise ApprovalForbiddenError("Inactive accounts cannot confirm agent actions.")

    token_hash = hash_reset_token(approval_token.strip())
    approval = (
        db.query(AgentPendingApproval)
        .filter(AgentPendingApproval.token_hash == token_hash)
        .first()
    )
    if approval is None:
        raise ApprovalNotFoundError("Approval request not found.")
    if approval.user_id != user.id:
        raise ApprovalForbiddenError("Cross-student approval is prohibited.")
    if approval.permission_level == "student_confirm" and user.role != "student":
        raise ApprovalForbiddenError("Only an authenticated student can confirm this action.")

    assert_thread_belongs_to_user(approval.thread_id, user.id)
    now = _utcnow()

    if approval.status == "expired":
        raise ApprovalGoneError("Approval token has expired.")

    if approval.status == "pending" and _as_utc(approval.expires_at) <= now:
        db.execute(
            update(AgentPendingApproval)
            .where(
                AgentPendingApproval.id == approval.id,
                AgentPendingApproval.status == "pending",
            )
            .values(status="expired", decided_at=now)
            .execution_options(synchronize_session=False)
        )
        db.commit()
        raise ApprovalGoneError("Approval token has expired.")

    if approval.status in _TERMINAL_OR_BLOCKED_STATUSES:
        raise ApprovalConflictError(
            f"Approval token cannot be reused (current status: {approval.status})."
        )

    # Rejection flow: atomic claim from pending -> rejected (no mutation)
    if decision == "reject":
        rej = db.execute(
            update(AgentPendingApproval)
            .where(
                AgentPendingApproval.id == approval.id,
                AgentPendingApproval.user_id == user.id,
                AgentPendingApproval.token_hash == token_hash,
                AgentPendingApproval.status == "pending",
                AgentPendingApproval.expires_at > now,
            )
            .values(status="rejected", decided_at=now, completed_at=now)
            .execution_options(synchronize_session=False)
        )
        db.commit()
        if rej.rowcount != 1:
            raise ApprovalConflictError("Approval could not be rejected because its state changed concurrently.")
        logger.info(
            "agent_approval_rejected approval_id=%s user_id=%s execution_id=%s",
            approval.id,
            user.id,
            approval.execution_id,
        )
        return {
            "approval_status": "rejected",
            "execution_id": approval.execution_id,
            "agent_name": approval.agent_name,
            "goal_updated": False,
            "result": None,
        }

    if decision != "approve":
        raise ApprovalConflictError("Unsupported approval decision.")

    lease_until = now + timedelta(seconds=settings.AGENT_APPROVAL_LEASE_SECONDS)
    recovering_stale = False

    if approval.status == "pending":
        claim = db.execute(
            update(AgentPendingApproval)
            .where(
                AgentPendingApproval.id == approval.id,
                AgentPendingApproval.user_id == user.id,
                AgentPendingApproval.token_hash == token_hash,
                AgentPendingApproval.status == "pending",
                AgentPendingApproval.expires_at > now,
            )
            .values(
                status="executing",
                execution_attempt=AgentPendingApproval.execution_attempt + 1,
                claimed_at=now,
                lease_expires_at=lease_until,
                decided_at=now,
            )
            .execution_options(synchronize_session=False)
        )
        db.commit()
        if claim.rowcount != 1:
            db.refresh(approval)
            if approval.status == "expired" or _as_utc(approval.expires_at) <= now:
                raise ApprovalGoneError("Approval token has expired.")
            raise ApprovalConflictError(
                f"Concurrent or duplicate confirmation blocked (status: {approval.status})."
            )
        db.refresh(approval)
    elif approval.status == "executing":
        lease_exp = _as_utc(approval.lease_expires_at) if approval.lease_expires_at else now
        if lease_exp > now:
            raise ApprovalConflictError("Approval execution is currently in progress.")

        # Stale lease crash recovery (NEVER reset executing -> pending)
        prev_attempt = approval.execution_attempt
        rec_claim = db.execute(
            update(AgentPendingApproval)
            .where(
                AgentPendingApproval.id == approval.id,
                AgentPendingApproval.user_id == user.id,
                AgentPendingApproval.token_hash == token_hash,
                AgentPendingApproval.status == "executing",
                AgentPendingApproval.execution_attempt == prev_attempt,
            )
            .values(
                execution_attempt=prev_attempt + 1,
                claimed_at=now,
                lease_expires_at=lease_until,
            )
            .execution_options(synchronize_session=False)
        )
        db.commit()
        if rec_claim.rowcount != 1:
            raise ApprovalConflictError("Concurrent recovery attempt blocked.")
        db.refresh(approval)
        recovering_stale = True
    else:
        raise ApprovalConflictError(f"Approval cannot be confirmed (status: {approval.status}).")

    # Verify stored argument hash integrity before touching LangGraph or business data
    computed_hash = hashlib.sha256(approval.canonical_args_json.encode("utf-8")).hexdigest()
    if computed_hash != approval.args_hash:
        approval.status = "failed"
        approval.error_message = "Stored canonical arguments failed integrity verification."
        approval.lease_expires_at = None
        db.commit()
        raise ApprovalConflictError("Stored approval arguments failed hash verification.")

    if recovering_stale:
        already_applied = _reconcile_business_state_before_recovery(db, approval, user)
        if not already_applied:
            approval.status = "failed"
            approval.error_message = (
                "Previous execution was interrupted before completing; please request a new action confirmation."
            )
            approval.lease_expires_at = None
            db.commit()
            raise ApprovalConflictError(approval.error_message)

    from app.agents.specialized.job_prep_agent import finalize_resumed_job_prep_plan
    from app.agents.tools.registry import get_tools_for_agent

    tools = get_tools_for_agent(approval.agent_name, db=db, role=user.role)
    config = {"configurable": {"thread_id": approval.thread_id}}

    try:
        with open_sqlite_checkpointer(checkpoint_db_path) as saver:
            saved_tuple = saver.get_tuple(config)
            if saved_tuple is None:
                raise ApprovalConflictError("Pending checkpoint state was not found for this execution.")

            compiled = _build_job_prep_graph(
                db=db,
                user=user,
                tools=tools,
                checkpointer=saver,
                client_override=client_override,
                cancelled_check=cancelled_check,
                approval_row_provider=lambda: approval,
            )
            graph_state = compiled.get_state(config)
            has_interrupt = bool(
                graph_state
                and any(getattr(t, "interrupts", None) for t in (getattr(graph_state, "tasks", None) or []))
            )
            if has_interrupt:
                resumed_out = compiled.invoke(
                    Command(
                        resume={
                            "decision": "approve",
                            "approval_id": approval.id,
                            "user_id": user.id,
                            "execution_id": approval.execution_id,
                            "tool_name": approval.tool_name,
                            "canonical_args_json": approval.canonical_args_json,
                            "args_hash": approval.args_hash,
                        }
                    ),
                    config=config,
                )
            elif graph_state and getattr(graph_state, "next", None):
                resumed_out = compiled.invoke(None, config=config)
            elif graph_state and getattr(graph_state, "values", None):
                resumed_out = dict(graph_state.values)
            else:
                raise ApprovalConflictError("Checkpoint state was empty or corrupted during recovery.")

        resumed_engine = _dict_to_engine_result(resumed_out.get("engine_result") or {})
        proposed_args = json.loads(approval.canonical_args_json)
        if approval.agent_name == "roadmap_generation_agent" or approval.tool_name == "generate_learning_roadmap":
            from app.agents.specialized.roadmap_agent import finalize_resumed_roadmap_plan

            final_plan = finalize_resumed_roadmap_plan(
                db=db,
                user=user,
                engine_res=resumed_engine,
                execution_id=approval.execution_id,
                roadmap_type=proposed_args.get("roadmap_type", "job_preparation"),
                target=proposed_args.get("target"),
                duration_weeks=int(proposed_args.get("duration_weeks") or 8),
            )
        else:
            final_plan = finalize_resumed_job_prep_plan(
                db=db,
                user=user,
                engine_res=resumed_engine,
                execution_id=approval.execution_id,
                job_title=proposed_args.get("target_role"),
                goal_updated=bool(resumed_out.get("goal_updated", True)),
            )

        approval.status = "completed"
        approval.completed_at = _utcnow()
        approval.lease_expires_at = None
        approval.error_message = None
        approval.result_snapshot_json = json.dumps(final_plan, default=str)
        db.commit()
    except ApprovalForbiddenError:
        approval.status = "failed"
        approval.error_message = "Authorization check failed during resume."
        approval.lease_expires_at = None
        db.commit()
        raise
    except ApprovalConflictError as exc:
        approval.status = "failed"
        approval.error_message = str(exc)[:300]
        approval.lease_expires_at = None
        db.commit()
        raise
    except Exception as exc:
        # Preserve executing state if business_applied_at is already stamped so recovery can finalize without re-running
        if approval.business_applied_at is None:
            approval.status = "failed"
            approval.lease_expires_at = None
        approval.error_message = f"{exc.__class__.__name__}"
        db.commit()
        logger.warning(
            "agent_approval_resume_error approval_id=%s execution_id=%s err=%s business_applied=%s",
            approval.id,
            approval.execution_id,
            exc.__class__.__name__,
            approval.business_applied_at is not None,
        )
        raise ApprovalConflictError(f"Approval resume failed ({exc.__class__.__name__}).") from exc

    logger.info(
        "agent_approval_completed approval_id=%s user_id=%s execution_id=%s mode=%s",
        approval.id,
        user.id,
        approval.execution_id,
        final_plan.get("execution_mode"),
    )
    return {
        "approval_status": "completed",
        "execution_id": approval.execution_id,
        "agent_name": approval.agent_name,
        "goal_updated": True,
        "result": final_plan,
    }
