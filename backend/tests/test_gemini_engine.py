"""Dedicated independent unit tests for the CareerPilot Google Gemini Function-Calling Engine."""
from __future__ import annotations

from types import SimpleNamespace
import time

from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, Field

from app.agents.gemini_engine import (
    GeminiExecutionContext,
    GeminiToolSpec,
    generate_gemini_structured,
    is_gemini_configured,
    reset_gemini_client_cache,
    run_gemini_function_calling,
)
from app.core.config import settings


class _RoleReqIn(BaseModel):
    role: str = Field(min_length=2, max_length=80)


class _StudentSkillsIn(BaseModel):
    include_soft: bool = False


class _GoalChangeIn(BaseModel):
    new_role: str = Field(min_length=2)


class _StructuredGapOut(BaseModel):
    target_role: str
    missing_skills: list[str]


def _make_fake_response(
    *,
    text: str | None = None,
    function_calls: list[dict] | None = None,
    prompt_tokens: int = 20,
    candidates_tokens: int = 10,
    parsed: BaseModel | None = None,
):
    parts = []
    fc_objs = []
    if function_calls:
        for idx, fc in enumerate(function_calls):
            fc_ns = SimpleNamespace(
                name=fc["name"],
                args=fc.get("args", {}),
                id=fc.get("id", f"fc_{idx}"),
            )
            fc_objs.append(fc_ns)
            parts.append(SimpleNamespace(function_call=fc_ns, text=None))
    if text:
        parts.append(SimpleNamespace(function_call=None, text=text))

    content = SimpleNamespace(role="model", parts=parts)
    candidate = SimpleNamespace(content=content)
    usage = SimpleNamespace(
        prompt_token_count=prompt_tokens,
        candidates_token_count=candidates_tokens,
        total_token_count=prompt_tokens + candidates_tokens,
    )
    return SimpleNamespace(
        text=text,
        function_calls=fc_objs or None,
        candidates=[candidate],
        usage_metadata=usage,
        parsed=parsed,
    )


class _ScriptedGeminiClient:
    """Fake google.genai.Client scripting multi-turn generate_content responses & capturing inputs."""

    def __init__(self, steps):
        self._steps = list(steps)
        self.calls: list[dict] = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        nxt = self._steps.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        if callable(nxt):
            res = nxt(len(self.calls), contents, config)
            if isinstance(res, Exception):
                raise res
            return res
        return nxt


def test_gemini_config_prefers_gemini_key_and_supports_legacy_fallback(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "legacy-gemini-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", None)
    monkeypatch.setattr(settings, "LLM_MODEL", "gemini-3.5-flash-lite")
    assert is_gemini_configured() is True
    assert settings.effective_gemini_api_key == "legacy-gemini-key"
    assert settings.effective_gemini_model == "gemini-3.5-flash-lite"

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "preferred-gemini-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")
    assert settings.effective_gemini_api_key == "preferred-gemini-key"
    assert settings.effective_gemini_model == "gemini-2.5-flash"
    reset_gemini_client_cache()


def test_multi_step_function_calling_and_tool_result_inspection():
    client = _ScriptedGeminiClient(
        [
            _make_fake_response(
                function_calls=[{"name": "get_student_skills", "args": {"include_soft": False}, "id": "c1"}],
                prompt_tokens=40,
                candidates_tokens=15,
            ),
            _make_fake_response(
                function_calls=[{"name": "get_role_requirements", "args": {"role": "Java Developer"}, "id": "c2"}],
                prompt_tokens=60,
                candidates_tokens=20,
            ),
            lambda step, contents, config: _make_fake_response(
                # Verify real tool outputs were sent back to Gemini as FunctionResponse parts
                text=f"Missing Spring Boot and JDBC based on {len(contents)} turns.",
                prompt_tokens=80,
                candidates_tokens=25,
            ),
        ]
    )

    tools = [
        GeminiToolSpec(
            name="get_student_skills",
            description="Read student's recorded technical skills.",
            input_schema=_StudentSkillsIn,
            handler=lambda args, ctx: {"user_id": ctx.user_id, "skills": ["Java", "SQL"]},
        ),
        GeminiToolSpec(
            name="get_role_requirements",
            description="Fetch required skills for a job role.",
            input_schema=_RoleReqIn,
            handler=lambda args, ctx: {"role": args.role, "required": ["Java", "SQL", "Spring Boot", "JDBC"]},
        ),
    ]
    ctx = GeminiExecutionContext(user_id=7, role="student", agent_name="skill_analysis_agent")

    res = run_gemini_function_calling(
        system_instruction="Analyze skills using tools.",
        user_prompt="Analyze my skills for Java Developer.",
        tools=tools,
        context=ctx,
        client_override=client,
    )

    assert res.ok is True
    assert res.execution_mode == "gemini_agentic"
    assert res.iterations == 3
    assert res.tool_calls_count == 2
    assert res.token_usage == {"prompt_tokens": 180, "candidates_tokens": 60, "total_tokens": 240}
    assert [r.tool_name for r in res.tool_trace] == ["get_student_skills", "get_role_requirements"]
    assert all(r.status == "completed" for r in res.tool_trace)
    assert "Missing Spring Boot and JDBC" in (res.answer or "")


def test_direct_zero_tool_answer_reports_single_shot_mode():
    client = _ScriptedGeminiClient([_make_fake_response(text="Direct explanation without tools.")])
    ctx = GeminiExecutionContext(user_id=1, role="student")

    res = run_gemini_function_calling(
        system_instruction="Be concise.",
        user_prompt="Explain polymorphism.",
        tools=[],
        context=ctx,
        client_override=client,
    )

    assert res.ok is True
    assert res.execution_mode == "gemini_single_shot"
    assert res.iterations == 1
    assert res.tool_calls_count == 0


def test_validation_allowlist_and_duplicate_call_protection():
    calls_executed = []

    def _role_handler(args: _RoleReqIn, ctx: GeminiExecutionContext):
        calls_executed.append(args.role)
        return {"role": args.role, "required": ["Python", "SQL"]}

    client = _ScriptedGeminiClient(
        [
            # 1. Unlisted tool + invalid arguments on valid tool
            _make_fake_response(
                function_calls=[
                    {"name": "delete_all_users", "args": {}, "id": "bad1"},
                    {"name": "get_role_requirements", "args": {"role": ""}, "id": "bad2"},
                ]
            ),
            # 2. Gemini corrects arguments -> succeeds
            _make_fake_response(
                function_calls=[{"name": "get_role_requirements", "args": {"role": "Data Analyst"}, "id": "ok1"}]
            ),
            # 3. Gemini attempts identical duplicate call -> blocked cleanly without executing handler twice
            _make_fake_response(
                function_calls=[{"name": "get_role_requirements", "args": {"role": "Data Analyst"}, "id": "dup1"}]
            ),
            _make_fake_response(text="Completed Data Analyst check safely."),
        ]
    )

    tools = [
        GeminiToolSpec(
            name="get_role_requirements",
            description="Get job requirements",
            input_schema=_RoleReqIn,
            handler=_role_handler,
        )
    ]
    ctx = GeminiExecutionContext(user_id=3, role="student")

    res = run_gemini_function_calling(
        system_instruction="Analyze safely.",
        user_prompt="Check Data Analyst.",
        tools=tools,
        context=ctx,
        client_override=client,
    )

    assert res.ok is True
    assert calls_executed == ["Data Analyst"]
    statuses = [t.status for t in res.tool_trace]
    assert statuses == ["permission_denied", "validation_error", "completed", "duplicate_blocked"]


def test_permission_levels_and_human_approval_gate():
    mutated = []

    tools = [
        GeminiToolSpec(
            name="admin_purge_logs",
            description="Admin-only operation",
            input_schema=_StudentSkillsIn,
            handler=lambda args, ctx: mutated.append("admin"),
            permission_level="admin_only",
            allowed_roles=("admin",),
        ),
        GeminiToolSpec(
            name="update_career_goal",
            description="Change student saved career goal",
            input_schema=_GoalChangeIn,
            handler=lambda args, ctx: mutated.append(args.new_role) or {"updated": args.new_role},
            permission_level="student_confirm",
            allowed_roles=("student",),
        ),
    ]

    # 1. Student calls admin tool -> denied, then calls confirm tool -> pauses for approval
    c1 = _ScriptedGeminiClient(
        [
            _make_fake_response(function_calls=[{"name": "admin_purge_logs", "args": {}}]),
            _make_fake_response(function_calls=[{"name": "update_career_goal", "args": {"new_role": "AI Engineer"}}]),
        ]
    )
    res_paused = run_gemini_function_calling(
        system_instruction="Act carefully.",
        user_prompt="Change my goal to AI Engineer.",
        tools=tools,
        context=GeminiExecutionContext(user_id=9, role="student"),
        client_override=c1,
    )
    assert res_paused.ok is False
    assert res_paused.execution_mode == "approval_required"
    assert res_paused.pending_approval["tool_name"] == "update_career_goal"
    assert mutated == []

    # 2. Resumed with explicit student approval -> executes cleanly
    c2 = _ScriptedGeminiClient(
        [
            _make_fake_response(function_calls=[{"name": "update_career_goal", "args": {"new_role": "AI Engineer"}}]),
            _make_fake_response(text="Updated career goal to AI Engineer."),
        ]
    )
    res_ok = run_gemini_function_calling(
        system_instruction="Act carefully.",
        user_prompt="Change my goal to AI Engineer.",
        tools=tools,
        context=GeminiExecutionContext(user_id=9, role="student", approved_actions={"update_career_goal"}),
        client_override=c2,
    )
    assert res_ok.ok is True
    assert res_ok.execution_mode == "gemini_agentic"
    assert mutated == ["AI Engineer"]


def test_iteration_limit_tool_limit_timeout_and_cancellation():
    tools = [
        GeminiToolSpec(
            name="get_role_requirements",
            description="Role check",
            input_schema=_RoleReqIn,
            handler=lambda args, ctx: {"role": args.role},
            timeout_seconds=0.1,
        ),
        GeminiToolSpec(
            name="slow_tool",
            description="Slow tool",
            input_schema=_StudentSkillsIn,
            handler=lambda args, ctx: time.sleep(0.3),
            timeout_seconds=0.05,
        ),
    ]

    # 1. Max iterations stop
    infinite_client = _ScriptedGeminiClient(
        [
            _make_fake_response(function_calls=[{"name": "get_role_requirements", "args": {"role": "Role1"}}]),
            _make_fake_response(function_calls=[{"name": "get_role_requirements", "args": {"role": "Role2"}}]),
            _make_fake_response(function_calls=[{"name": "get_role_requirements", "args": {"role": "Role3"}}]),
        ]
    )
    res_iter = run_gemini_function_calling(
        system_instruction="Test",
        user_prompt="Loop",
        tools=tools,
        context=GeminiExecutionContext(user_id=1, role="student"),
        max_iterations=2,
        client_override=infinite_client,
    )
    assert res_iter.ok is False
    assert res_iter.execution_mode == "error"
    assert "Maximum reasoning iterations (2)" in (res_iter.error_reason or "")

    # 2. Tool timeout + max_tool_calls enforcement
    timeout_client = _ScriptedGeminiClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "slow_tool", "args": {}, "id": "t1"},
                    {"name": "get_role_requirements", "args": {"role": "Java"}, "id": "t2"},
                ]
            ),
            _make_fake_response(text="Recovered after timeout/limit."),
        ]
    )
    res_lim = run_gemini_function_calling(
        system_instruction="Test",
        user_prompt="Run slow",
        tools=tools,
        context=GeminiExecutionContext(user_id=1, role="student"),
        max_tool_calls=1,
        client_override=timeout_client,
    )
    assert res_lim.ok is True
    assert [t.status for t in res_lim.tool_trace] == ["timeout", "tool_limit_blocked"]

    # 3. Cancelled execution
    res_cancel = run_gemini_function_calling(
        system_instruction="Test",
        user_prompt="Cancel me",
        tools=tools,
        context=GeminiExecutionContext(user_id=1, role="student", cancelled_check=lambda: True),
        client_override=_ScriptedGeminiClient([]),
    )
    assert res_cancel.ok is False
    assert res_cancel.execution_mode == "error"
    assert "cancelled" in (res_cancel.error_reason or "").lower()


def test_transient_retry_and_api_failure_fallback(monkeypatch):
    # 1. Transient 429 succeeds on retry 2
    transient_err = genai_errors.APIError(429, {"error": {"message": "rate limit"}})
    retry_client = _ScriptedGeminiClient(
        [
            transient_err,
            _make_fake_response(text="Succeeded after transient backoff."),
        ]
    )
    res_retry = run_gemini_function_calling(
        system_instruction="Test",
        user_prompt="Hi",
        tools=[],
        context=GeminiExecutionContext(user_id=1, role="student"),
        retry_limit=2,
        retry_backoff_seconds=0.01,
        client_override=retry_client,
    )
    assert res_retry.ok is True
    assert res_retry.retry_count == 1
    assert res_retry.execution_mode == "gemini_single_shot"

    # 2. Persistent 503 returns deterministic_fallback cleanly without inventing answer
    down_err = genai_errors.APIError(503, {"error": {"message": "unavailable"}})
    down_client = _ScriptedGeminiClient([down_err, down_err])
    res_down = run_gemini_function_calling(
        system_instruction="Test",
        user_prompt="Hi",
        tools=[],
        context=GeminiExecutionContext(user_id=1, role="student"),
        retry_limit=1,
        retry_backoff_seconds=0.01,
        client_override=down_client,
    )
    assert res_down.ok is False
    assert res_down.answer is None
    assert res_down.execution_mode == "deterministic_fallback"
    assert "GeminiAPIError(503)" in (res_down.error_reason or "")

    # 3. Unconfigured key returns deterministic_fallback cleanly
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(settings, "OPENAI_API_KEY", None)
    res_unconf = run_gemini_function_calling(
        system_instruction="Test",
        user_prompt="Hi",
        tools=[],
        context=GeminiExecutionContext(user_id=1, role="student"),
    )
    assert res_unconf.ok is False
    assert res_unconf.execution_mode == "deterministic_fallback"


def test_structured_gemini_output():
    client = _ScriptedGeminiClient(
        [
            _make_fake_response(
                parsed=_StructuredGapOut(target_role="Java Developer", missing_skills=["Spring Boot", "JDBC"]),
                prompt_tokens=30,
                candidates_tokens=12,
            )
        ]
    )
    res = generate_gemini_structured(
        system_instruction="Return structured gap JSON.",
        user_prompt="Analyze Java Developer.",
        schema_model=_StructuredGapOut,
        client_override=client,
    )
    assert res.ok is True
    assert res.execution_mode == "gemini_single_shot"
    assert res.structured_output == {"target_role": "Java Developer", "missing_skills": ["Spring Boot", "JDBC"]}
