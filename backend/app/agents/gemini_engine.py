"""Reusable Google Gemini native function-calling & structured reasoning engine."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import dataclass, field
import hashlib
import json
import logging
import threading
import time
from typing import Any, Literal
import uuid

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, ValidationError

from app.core.config import settings

logger = logging.getLogger("careerpilot.gemini_engine")

PermissionLevel = Literal["read_only", "student_confirm", "admin_only"]
ExecutionMode = Literal[
    "gemini_agentic",
    "gemini_single_shot",
    "deterministic_fallback",
    "approval_required",
    "error",
]

_CLIENT_LOCK = threading.Lock()
_CLIENT_CACHE: dict[tuple[str, int], genai.Client] = {}
_TRANSIENT_HTTP_CODES = {408, 429, 500, 502, 503, 504}
_TRANSIENT_EXC_NAMES = {
    "TimeoutError",
    "ReadTimeout",
    "ConnectTimeout",
    "ConnectError",
    "ConnectionError",
    "APIConnectionError",
    "APITimeoutError",
    "RemoteProtocolError",
}


@dataclass(frozen=True)
class GeminiToolSpec:
    """Validated Python tool contract registered for Gemini function calling."""

    name: str
    description: str
    input_schema: type[BaseModel]
    handler: Callable[[BaseModel, "GeminiExecutionContext"], Any]
    permission_level: PermissionLevel = "read_only"
    allowed_roles: tuple[str, ...] = ("student", "admin")
    timeout_seconds: float | None = 10.0


@dataclass
class GeminiExecutionContext:
    """Authenticated per-request execution boundary passed to every tool."""

    user_id: int
    role: str
    admin_role: str | None = None
    execution_id: str = field(default_factory=lambda: f"gem-{uuid.uuid4().hex[:12]}")
    agent_name: str = "gemini_agent"
    approved_actions: set[str] = field(default_factory=set)
    cancelled_check: Callable[[], bool] | None = None


@dataclass
class ToolInvocationRecord:
    """Audit record for a single tool invocation requested by Gemini."""

    iteration: int
    call_index: int
    tool_name: str
    arguments: dict[str, Any]
    status: Literal[
        "completed",
        "validation_error",
        "permission_denied",
        "duplicate_blocked",
        "approval_required",
        "timeout",
        "execution_error",
        "tool_limit_blocked",
    ]
    duration_ms: int
    result_preview: str | None = None
    error_message: str | None = None


@dataclass
class GeminiEngineResult:
    """Controlled output from a Gemini reasoning or function-calling run."""

    ok: bool
    answer: str | None
    structured_output: dict[str, Any] | None
    execution_mode: ExecutionMode
    model: str
    iterations: int
    tool_calls_count: int
    retry_count: int
    duration_ms: int
    token_usage: dict[str, int]
    tool_trace: list[ToolInvocationRecord] = field(default_factory=list)
    pending_approval: dict[str, Any] | None = None
    paused_state: dict[str, Any] | None = None
    error_reason: str | None = None


def is_gemini_configured() -> bool:
    """Return True if a Gemini API key is configured (GEMINI_API_KEY or legacy OPENAI_API_KEY)."""
    return bool(settings.effective_gemini_api_key)


def get_gemini_client(
    *,
    api_key: str | None = None,
    request_timeout_seconds: float | None = None,
) -> genai.Client:
    """Return a cached thread-safe google.genai.Client keyed by key digest (never raw secret)."""
    resolved_key = (api_key or settings.effective_gemini_api_key or "").strip()
    if not resolved_key:
        raise RuntimeError("Gemini API key is not configured.")

    timeout_sec = request_timeout_seconds or settings.AGENT_REQUEST_TIMEOUT_SECONDS
    timeout_ms = max(1000, int(timeout_sec * 1000))
    digest = hashlib.sha256(resolved_key.encode("utf-8")).hexdigest()[:16]
    cache_key = (digest, timeout_ms)

    with _CLIENT_LOCK:
        client = _CLIENT_CACHE.get(cache_key)
        if client is None:
            client = genai.Client(
                api_key=resolved_key,
                http_options=genai_types.HttpOptions(timeout=timeout_ms),
            )
            _CLIENT_CACHE[cache_key] = client
        return client


def reset_gemini_client_cache() -> None:
    """Clear cached client instances (useful in tests)."""
    with _CLIENT_LOCK:
        _CLIENT_CACHE.clear()


def _to_json_safe(value: Any) -> Any:
    """Normalize arbitrary Python / Pydantic objects into JSON-serializable payloads."""
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {str(k): _to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_json_safe(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _canonical_call_signature(tool_name: str, args: dict[str, Any]) -> str:
    return f"{tool_name}:{json.dumps(_to_json_safe(args), sort_keys=True)}"


def canonicalize_tool_arguments(args: dict[str, Any]) -> tuple[str, str]:
    """Return deterministic canonical JSON string and SHA-256 hex digest for tool arguments."""
    canonical_json = json.dumps(_to_json_safe(args), sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
    return canonical_json, digest


def _serialize_part(part: Any) -> dict[str, Any]:
    fc = getattr(part, "function_call", None)
    if fc is not None:
        return {
            "kind": "function_call",
            "name": str(getattr(fc, "name", "") or ""),
            "args": _to_json_safe(getattr(fc, "args", None) or {}),
            "id": getattr(fc, "id", None),
        }
    fr = getattr(part, "function_response", None)
    if fr is not None:
        return {
            "kind": "function_response",
            "name": str(getattr(fr, "name", "") or ""),
            "response": _to_json_safe(getattr(fr, "response", None) or {}),
            "id": getattr(fr, "id", None),
        }
    text = getattr(part, "text", None)
    return {"kind": "text", "text": str(text or "")}


def _deserialize_part(item: dict[str, Any]) -> genai_types.Part:
    kind = item.get("kind")
    if kind == "function_call":
        return genai_types.Part(
            function_call=genai_types.FunctionCall(
                name=str(item.get("name") or ""),
                args=item.get("args") or {},
                id=item.get("id"),
            )
        )
    if kind == "function_response":
        return genai_types.Part.from_function_response(
            name=str(item.get("name") or ""),
            response=item.get("response") or {},
            id=item.get("id"),
        )
    return genai_types.Part.from_text(text=str(item.get("text") or ""))


def serialize_contents(contents: list[Any]) -> list[dict[str, Any]]:
    """Convert Gemini Content or duck-typed mock turns into JSON-serializable dictionaries."""
    out: list[dict[str, Any]] = []
    for content in contents:
        role = str(getattr(content, "role", None) or "user")
        parts = [_serialize_part(p) for p in (getattr(content, "parts", None) or [])]
        out.append({"role": role, "parts": parts})
    return out


def serialize_parts(parts: list[Any]) -> list[dict[str, Any]]:
    """Convert a list of Gemini Part objects into JSON-serializable dictionaries."""
    return [_serialize_part(p) for p in parts]


def deserialize_contents(items: list[dict[str, Any]]) -> list[genai_types.Content]:
    """Restore `genai_types.Content` objects from JSON-serializable checkpoint state."""
    restored: list[genai_types.Content] = []
    for item in items:
        role = str(item.get("role") or "user")
        parts = [_deserialize_part(p) for p in (item.get("parts") or [])]
        restored.append(genai_types.Content(role=role, parts=parts))
    return restored


def _serialize_tool_trace(trace: list[ToolInvocationRecord]) -> list[dict[str, Any]]:
    return [
        {
            "iteration": rec.iteration,
            "call_index": rec.call_index,
            "tool_name": rec.tool_name,
            "arguments": _to_json_safe(rec.arguments),
            "status": rec.status,
            "duration_ms": rec.duration_ms,
            "result_preview": rec.result_preview,
            "error_message": rec.error_message,
        }
        for rec in trace
    ]


def _deserialize_tool_trace(items: list[dict[str, Any]] | None) -> list[ToolInvocationRecord]:
    out: list[ToolInvocationRecord] = []
    for item in items or []:
        out.append(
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
        )
    return out


def _accumulate_usage(usage_totals: dict[str, int], response: Any) -> None:
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return
    usage_totals["prompt_tokens"] += int(getattr(meta, "prompt_token_count", 0) or 0)
    usage_totals["candidates_tokens"] += int(getattr(meta, "candidates_token_count", 0) or 0)
    usage_totals["total_tokens"] += int(getattr(meta, "total_token_count", 0) or 0)


def _extract_response_text(response: Any) -> str:
    direct = getattr(response, "text", None)
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    candidates = getattr(response, "candidates", None) or []
    parts_text: list[str] = []
    for cand in candidates:
        content = getattr(cand, "content", None)
        for part in (getattr(content, "parts", None) or []):
            t = getattr(part, "text", None)
            if isinstance(t, str) and t.strip():
                parts_text.append(t.strip())
    return "\n".join(parts_text).strip()


def _extract_function_calls(response: Any) -> list[Any]:
    direct = getattr(response, "function_calls", None)
    if direct:
        return list(direct)
    calls: list[Any] = []
    for cand in (getattr(response, "candidates", None) or []):
        content = getattr(cand, "content", None)
        for part in (getattr(content, "parts", None) or []):
            fc = getattr(part, "function_call", None)
            if fc is not None:
                calls.append(fc)
    return calls


def _is_transient_gemini_error(exc: Exception) -> bool:
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        return code in _TRANSIENT_HTTP_CODES
    return exc.__class__.__name__ in _TRANSIENT_EXC_NAMES


def _safe_error_label(exc: Exception) -> str:
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", "unknown")
        return f"GeminiAPIError({code})"
    return exc.__class__.__name__


def _build_gemini_tools(tool_specs: list[GeminiToolSpec]) -> list[genai_types.Tool]:
    if not tool_specs:
        return []
    declarations = [
        genai_types.FunctionDeclaration(
            name=spec.name,
            description=spec.description,
            parameters_json_schema=spec.input_schema.model_json_schema(),
        )
        for spec in tool_specs
    ]
    return [genai_types.Tool(function_declarations=declarations)]


def _build_initial_contents(
    history: list[dict[str, str]] | None,
    user_prompt: str,
) -> list[genai_types.Content]:
    contents: list[genai_types.Content] = []
    for turn in (history or [])[-12:]:
        msg = (turn.get("message") or "").strip()
        if not msg:
            continue
        gem_role = "model" if turn.get("role") in {"assistant", "model"} else "user"
        contents.append(
            genai_types.Content(role=gem_role, parts=[genai_types.Part.from_text(text=msg)])
        )
    contents.append(
        genai_types.Content(role="user", parts=[genai_types.Part.from_text(text=user_prompt)])
    )
    return contents


def _invoke_generate_with_retry(
    client: genai.Client,
    *,
    model: str,
    contents: Any,
    config: genai_types.GenerateContentConfig,
    retry_limit: int,
    deadline_monotonic: float,
    backoff_base_seconds: float = 0.25,
) -> tuple[Any, int]:
    """Call client.models.generate_content with bounded retries for transient errors."""
    retries_used = 0
    for attempt in range(retry_limit + 1):
        if time.monotonic() >= deadline_monotonic:
            raise TimeoutError("Agent execution deadline exceeded prior to Gemini request.")
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
            return response, retries_used
        except Exception as exc:
            if attempt < retry_limit and _is_transient_gemini_error(exc):
                retries_used += 1
                remaining = deadline_monotonic - time.monotonic()
                sleep_for = min(backoff_base_seconds * (2**attempt), max(0.0, remaining - 0.05))
                if sleep_for > 0:
                    time.sleep(sleep_for)
                continue
            raise
    raise RuntimeError("Unreachable Gemini retry termination.")


def _execute_handler_with_timeout(
    spec: GeminiToolSpec,
    validated_args: BaseModel,
    context: GeminiExecutionContext,
    timeout_seconds: float | None,
) -> Any:
    # SQLAlchemy sessions are bound to the request thread; execute DB tools inline unless a tool
    # explicitly configures its own per-tool timeout.
    if spec.timeout_seconds is None or not timeout_seconds or timeout_seconds <= 0:
        return spec.handler(validated_args, context)
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(spec.handler, validated_args, context)
    try:
        return future.result(timeout=timeout_seconds)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def run_gemini_function_calling(
    *,
    system_instruction: str,
    user_prompt: str,
    tools: list[GeminiToolSpec],
    context: GeminiExecutionContext,
    history: list[dict[str, str]] | None = None,
    model: str | None = None,
    temperature: float = 0.2,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    max_output_tokens: int | None = None,
    retry_limit: int | None = None,
    client_override: Any | None = None,
    retry_backoff_seconds: float = 0.25,
    initial_contents_dicts: list[dict[str, Any]] | None = None,
    initial_completed_signatures: list[str] | None = None,
    initial_tool_trace: list[dict[str, Any]] | None = None,
    initial_iterations: int = 0,
    initial_tool_calls: int = 0,
    initial_retry_count: int = 0,
    initial_usage: dict[str, int] | None = None,
) -> GeminiEngineResult:
    """Execute a bounded, permission-checked Gemini function-calling reasoning loop."""
    started = time.monotonic()
    resolved_model = (model or settings.effective_gemini_model).strip()
    iter_limit = max(1, max_iterations if max_iterations is not None else settings.AGENT_MAX_ITERATIONS)
    call_limit = max(1, max_tool_calls if max_tool_calls is not None else settings.AGENT_MAX_TOOL_CALLS)
    duration_limit = float(
        max_duration_seconds if max_duration_seconds is not None else settings.AGENT_EXECUTION_TIMEOUT_SECONDS
    )
    token_limit = int(max_output_tokens if max_output_tokens is not None else settings.AGENT_MAX_OUTPUT_TOKENS)
    max_retries = max(0, retry_limit if retry_limit is not None else settings.AGENT_API_RETRY_LIMIT)
    deadline = started + duration_limit

    usage_totals = dict(
        initial_usage
        if initial_usage is not None
        else {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0}
    )
    tool_trace: list[ToolInvocationRecord] = _deserialize_tool_trace(initial_tool_trace)
    total_retries = int(initial_retry_count)

    if client_override is None and not is_gemini_configured():
        return GeminiEngineResult(
            ok=False,
            answer=None,
            structured_output=None,
            execution_mode="deterministic_fallback",
            model=resolved_model,
            iterations=0,
            tool_calls_count=0,
            retry_count=0,
            duration_ms=int((time.monotonic() - started) * 1000),
            token_usage=usage_totals,
            tool_trace=[],
            error_reason="Gemini API key is not configured.",
        )

    try:
        client = client_override or get_gemini_client()
    except Exception as exc:
        return GeminiEngineResult(
            ok=False,
            answer=None,
            structured_output=None,
            execution_mode="deterministic_fallback",
            model=resolved_model,
            iterations=0,
            tool_calls_count=0,
            retry_count=0,
            duration_ms=int((time.monotonic() - started) * 1000),
            token_usage=usage_totals,
            tool_trace=[],
            error_reason=_safe_error_label(exc),
        )

    tool_map: dict[str, GeminiToolSpec] = {spec.name: spec for spec in tools}
    gemini_tools = _build_gemini_tools(tools)
    contents = (
        deserialize_contents(initial_contents_dicts)
        if initial_contents_dicts is not None
        else _build_initial_contents(history, user_prompt)
    )
    completed_signatures: set[str] = set(initial_completed_signatures or [])
    failed_sig_counts: dict[str, int] = {}
    executed_tool_calls = int(initial_tool_calls)
    iterations_done = int(initial_iterations)

    gen_config = genai_types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=token_limit,
        tools=gemini_tools or None,
    )

    for iteration in range(iterations_done + 1, iter_limit + 1):
        if context.cancelled_check and context.cancelled_check():
            return GeminiEngineResult(
                ok=False,
                answer=None,
                structured_output=None,
                execution_mode="error",
                model=resolved_model,
                iterations=iterations_done,
                tool_calls_count=executed_tool_calls,
                retry_count=total_retries,
                duration_ms=int((time.monotonic() - started) * 1000),
                token_usage=usage_totals,
                tool_trace=tool_trace,
                error_reason="Execution cancelled by caller.",
            )

        if time.monotonic() >= deadline:
            return GeminiEngineResult(
                ok=False,
                answer=None,
                structured_output=None,
                execution_mode="error",
                model=resolved_model,
                iterations=iterations_done,
                tool_calls_count=executed_tool_calls,
                retry_count=total_retries,
                duration_ms=int((time.monotonic() - started) * 1000),
                token_usage=usage_totals,
                tool_trace=tool_trace,
                error_reason="Agent execution timeout exceeded.",
            )

        iterations_done = iteration
        try:
            response, step_retries = _invoke_generate_with_retry(
                client,
                model=resolved_model,
                contents=contents,
                config=gen_config,
                retry_limit=max_retries,
                deadline_monotonic=deadline,
                backoff_base_seconds=retry_backoff_seconds,
            )
            total_retries += step_retries
            _accumulate_usage(usage_totals, response)
        except TimeoutError as exc:
            return GeminiEngineResult(
                ok=False,
                answer=None,
                structured_output=None,
                execution_mode="error",
                model=resolved_model,
                iterations=iterations_done,
                tool_calls_count=executed_tool_calls,
                retry_count=total_retries,
                duration_ms=int((time.monotonic() - started) * 1000),
                token_usage=usage_totals,
                tool_trace=tool_trace,
                error_reason=str(exc),
            )
        except Exception as exc:
            label = _safe_error_label(exc)
            logger.warning(
                "gemini_engine_api_failure agent=%s exec_id=%s error=%s",
                context.agent_name,
                context.execution_id,
                label,
            )
            return GeminiEngineResult(
                ok=False,
                answer=None,
                structured_output=None,
                execution_mode="deterministic_fallback",
                model=resolved_model,
                iterations=iterations_done,
                tool_calls_count=executed_tool_calls,
                retry_count=total_retries,
                duration_ms=int((time.monotonic() - started) * 1000),
                token_usage=usage_totals,
                tool_trace=tool_trace,
                error_reason=label,
            )

        candidates = getattr(response, "candidates", None) or []
        if candidates and getattr(candidates[0], "content", None) is not None:
            contents.append(candidates[0].content)

        func_calls = _extract_function_calls(response)
        if not func_calls:
            text = _extract_response_text(response)
            if not text:
                return GeminiEngineResult(
                    ok=False,
                    answer=None,
                    structured_output=None,
                    execution_mode="deterministic_fallback",
                    model=resolved_model,
                    iterations=iterations_done,
                    tool_calls_count=executed_tool_calls,
                    retry_count=total_retries,
                    duration_ms=int((time.monotonic() - started) * 1000),
                    token_usage=usage_totals,
                    tool_trace=tool_trace,
                    error_reason="Empty text response from Gemini.",
                )
            used_tools = any(r.status == "completed" for r in tool_trace)
            return GeminiEngineResult(
                ok=True,
                answer=text,
                structured_output=None,
                execution_mode="gemini_agentic" if used_tools else "gemini_single_shot",
                model=resolved_model,
                iterations=iterations_done,
                tool_calls_count=executed_tool_calls,
                retry_count=total_retries,
                duration_ms=int((time.monotonic() - started) * 1000),
                token_usage=usage_totals,
                tool_trace=tool_trace,
            )

        response_parts: list[genai_types.Part] = []
        for fc in func_calls:
            fc_name = str(getattr(fc, "name", "") or "").strip()
            raw_args = getattr(fc, "args", None) or {}
            if not isinstance(raw_args, dict):
                raw_args = {}
            fc_id = getattr(fc, "id", None)
            t_started = time.monotonic()

            if executed_tool_calls >= call_limit:
                msg = f"Maximum tool call limit ({call_limit}) reached for this execution."
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls + 1,
                        tool_name=fc_name,
                        arguments=_to_json_safe(raw_args),
                        status="tool_limit_blocked",
                        duration_ms=0,
                        error_message=msg,
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name or "unknown_tool",
                        response={"ok": False, "error": msg},
                        id=fc_id,
                    )
                )
                continue

            executed_tool_calls += 1
            spec = tool_map.get(fc_name)
            if spec is None:
                err_msg = f"Tool '{fc_name}' is not in this agent's allowlist."
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=_to_json_safe(raw_args),
                        status="permission_denied",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                        error_message=err_msg,
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name or "unknown_tool",
                        response={"ok": False, "error": err_msg},
                        id=fc_id,
                    )
                )
                continue

            # Role & level authorization checks BEFORE executing handler
            if context.role not in spec.allowed_roles or (
                spec.permission_level == "admin_only" and context.role != "admin"
            ):
                err_msg = f"Authorization denied: role '{context.role}' cannot invoke '{fc_name}'."
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=_to_json_safe(raw_args),
                        status="permission_denied",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                        error_message=err_msg,
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name,
                        response={"ok": False, "error": err_msg},
                        id=fc_id,
                    )
                )
                continue

            # Schema validation BEFORE duplicate check or approval check
            try:
                validated_args = spec.input_schema.model_validate(raw_args)
            except ValidationError as val_exc:
                err_msg = f"Invalid arguments for '{fc_name}': {val_exc.errors()[0].get('msg', 'validation error')}"
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=_to_json_safe(raw_args),
                        status="validation_error",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                        error_message=err_msg,
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name,
                        response={"ok": False, "error": err_msg},
                        id=fc_id,
                    )
                )
                continue

            canonical_args = validated_args.model_dump(mode="json")
            sig = _canonical_call_signature(fc_name, canonical_args)
            if sig in completed_signatures or failed_sig_counts.get(sig, 0) >= 2:
                err_msg = f"Duplicate tool call '{fc_name}' with identical arguments blocked; use prior result."
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=canonical_args,
                        status="duplicate_blocked",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                        error_message=err_msg,
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name,
                        response={"ok": False, "error": err_msg},
                        id=fc_id,
                    )
                )
                continue

            # Level 2 human-approval pause check
            if spec.permission_level == "student_confirm" and fc_name not in context.approved_actions:
                canonical_args_json, args_hash = canonicalize_tool_arguments(canonical_args)
                approval_payload = {
                    "tool_name": fc_name,
                    "arguments": canonical_args,
                    "canonical_args_json": canonical_args_json,
                    "args_hash": args_hash,
                    "call_id": fc_id,
                    "permission_level": spec.permission_level,
                    "user_id": context.user_id,
                    "execution_id": context.execution_id,
                }
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=canonical_args,
                        status="approval_required",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                    )
                )
                paused_state = {
                    "contents_dicts": serialize_contents(contents),
                    "pending_response_parts_dicts": serialize_parts(response_parts),
                    "pending_tool_name": fc_name,
                    "pending_call_id": fc_id,
                    "pending_canonical_args": canonical_args,
                    "pending_canonical_args_json": canonical_args_json,
                    "pending_args_hash": args_hash,
                    "completed_signatures": sorted(completed_signatures),
                    "tool_trace": _serialize_tool_trace(tool_trace),
                    "iterations_done": iterations_done,
                    "executed_tool_calls": executed_tool_calls,
                    "retry_count": total_retries,
                    "usage_totals": dict(usage_totals),
                }
                return GeminiEngineResult(
                    ok=False,
                    answer=None,
                    structured_output=None,
                    execution_mode="approval_required",
                    model=resolved_model,
                    iterations=iterations_done,
                    tool_calls_count=executed_tool_calls,
                    retry_count=total_retries,
                    duration_ms=int((time.monotonic() - started) * 1000),
                    token_usage=usage_totals,
                    tool_trace=tool_trace,
                    pending_approval=approval_payload,
                    paused_state=paused_state,
                    error_reason=f"Student confirmation required before executing '{fc_name}'.",
                )

            remaining_sec = max(0.1, deadline - time.monotonic())
            effective_tool_timeout = (
                min(spec.timeout_seconds, remaining_sec) if spec.timeout_seconds is not None else None
            )
            try:
                raw_result = _execute_handler_with_timeout(
                    spec, validated_args, context, effective_tool_timeout
                )
                completed_signatures.add(sig)
                safe_result = _to_json_safe(raw_result)
                preview = json.dumps(safe_result, default=str)[:300]
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=canonical_args,
                        status="completed",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                        result_preview=preview,
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name,
                        response={"ok": True, "result": safe_result},
                        id=fc_id,
                    )
                )
            except FutureTimeoutError:
                failed_sig_counts[sig] = failed_sig_counts.get(sig, 0) + 1
                err_msg = f"Tool '{fc_name}' timed out after {effective_tool_timeout:.1f}s."
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=canonical_args,
                        status="timeout",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                        error_message=err_msg,
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name,
                        response={"ok": False, "error": err_msg},
                        id=fc_id,
                    )
                )
            except Exception as tool_exc:
                failed_sig_counts[sig] = failed_sig_counts.get(sig, 0) + 1
                err_msg = f"Tool '{fc_name}' failed: {tool_exc.__class__.__name__}: {tool_exc}"
                tool_trace.append(
                    ToolInvocationRecord(
                        iteration=iteration,
                        call_index=executed_tool_calls,
                        tool_name=fc_name,
                        arguments=canonical_args,
                        status="execution_error",
                        duration_ms=int((time.monotonic() - t_started) * 1000),
                        error_message=err_msg[:300],
                    )
                )
                response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc_name,
                        response={"ok": False, "error": err_msg[:300]},
                        id=fc_id,
                    )
                )

        contents.append(genai_types.Content(role="user", parts=response_parts))

    # Max iterations reached while Gemini kept requesting tools -> bounded stop
    return GeminiEngineResult(
        ok=False,
        answer=None,
        structured_output=None,
        execution_mode="error",
        model=resolved_model,
        iterations=iterations_done,
        tool_calls_count=executed_tool_calls,
        retry_count=total_retries,
        duration_ms=int((time.monotonic() - started) * 1000),
        token_usage=usage_totals,
        tool_trace=tool_trace,
        error_reason=f"Maximum reasoning iterations ({iter_limit}) reached before completion.",
    )


def generate_gemini_structured(
    *,
    system_instruction: str,
    user_prompt: str,
    schema_model: type[BaseModel],
    model: str | None = None,
    temperature: float = 0.2,
    max_output_tokens: int | None = None,
    retry_limit: int | None = None,
    client_override: Any | None = None,
    retry_backoff_seconds: float = 0.25,
) -> GeminiEngineResult:
    """Invoke Gemini expecting JSON matching a Pydantic schema with retry and fallback tracking."""
    started = time.monotonic()
    resolved_model = (model or settings.effective_gemini_model).strip()
    token_limit = int(max_output_tokens if max_output_tokens is not None else settings.AGENT_MAX_OUTPUT_TOKENS)
    max_retries = max(0, retry_limit if retry_limit is not None else settings.AGENT_API_RETRY_LIMIT)
    deadline = started + float(settings.AGENT_EXECUTION_TIMEOUT_SECONDS)
    usage_totals = {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0}

    if client_override is None and not is_gemini_configured():
        return GeminiEngineResult(
            ok=False,
            answer=None,
            structured_output=None,
            execution_mode="deterministic_fallback",
            model=resolved_model,
            iterations=0,
            tool_calls_count=0,
            retry_count=0,
            duration_ms=int((time.monotonic() - started) * 1000),
            token_usage=usage_totals,
            error_reason="Gemini API key is not configured.",
        )

    try:
        client = client_override or get_gemini_client()
        cfg = genai_types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=token_limit,
            response_mime_type="application/json",
            response_schema=schema_model,
        )
        response, retries_used = _invoke_generate_with_retry(
            client,
            model=resolved_model,
            contents=user_prompt,
            config=cfg,
            retry_limit=max_retries,
            deadline_monotonic=deadline,
            backoff_base_seconds=retry_backoff_seconds,
        )
        _accumulate_usage(usage_totals, response)

        parsed_obj = getattr(response, "parsed", None)
        if isinstance(parsed_obj, BaseModel):
            validated = schema_model.model_validate(parsed_obj.model_dump())
        else:
            raw_text = _extract_response_text(response)
            validated = schema_model.model_validate_json(raw_text)

        return GeminiEngineResult(
            ok=True,
            answer=None,
            structured_output=validated.model_dump(mode="json"),
            execution_mode="gemini_single_shot",
            model=resolved_model,
            iterations=1,
            tool_calls_count=0,
            retry_count=retries_used,
            duration_ms=int((time.monotonic() - started) * 1000),
            token_usage=usage_totals,
        )
    except Exception as exc:
        return GeminiEngineResult(
            ok=False,
            answer=None,
            structured_output=None,
            execution_mode="deterministic_fallback",
            model=resolved_model,
            iterations=1,
            tool_calls_count=0,
            retry_count=0,
            duration_ms=int((time.monotonic() - started) * 1000),
            token_usage=usage_totals,
            error_reason=_safe_error_label(exc),
        )
