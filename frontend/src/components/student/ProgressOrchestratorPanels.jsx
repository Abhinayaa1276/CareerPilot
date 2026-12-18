import React, { useEffect, useState } from "react";
import {
  Activity,
  Bot,
  CheckCircle2,
  Cpu,
  Loader2,
  Send,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { module2Api } from "../../services/api";

export function ProgressTrackingPanel({ onError }) {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadAnalytics = async () => {
    setLoading(true);
    try {
      const res = await module2Api.getProgressAnalytics();
      setAnalytics(res);
    } catch (err) {
      onError(err.message || "Unable to load progress analytics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Computing real-time progress analytics from SQLite...
      </div>
    );
  }

  if (!analytics) return null;
  const s = analytics.summary;

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-gradient-to-r from-navy-900 via-navy-800 to-royal-700 p-6 text-white shadow-soft">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
              Progress Tracking Agent ({analytics.execution_mode})
            </p>
            <h2 className="mt-1 font-display text-xl font-bold">
              Overall Preparation Progress: {s.overall_progress_percent}%
            </h2>
            <p className="mt-1 text-sm text-blue-100">{s.recommendation_summary}</p>
          </div>
          <button
            type="button"
            onClick={loadAnalytics}
            className="rounded-xl bg-white/15 px-4 py-2 text-xs font-semibold text-white hover:bg-white/25"
          >
            Refresh Analytics
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-xs text-slate-500">Skills Learned / Remaining</p>
          <p className="mt-2 font-display text-2xl font-bold text-royal-600">
            {s.skills_learned_count} / {s.skills_remaining_count}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-xs text-slate-500">Assessments ({s.assessments_completed})</p>
          <p className="mt-2 font-display text-2xl font-bold text-navy-900">
            {s.avg_assessment_score}% avg
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-xs text-slate-500">Daily Quizzes ({s.quizzes_completed})</p>
          <p className="mt-2 font-display text-2xl font-bold text-purple-600">
            {s.avg_quiz_score}% avg
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-xs text-slate-500">Weekly Activity / Roadmap</p>
          <p className="mt-2 font-display text-2xl font-bold text-cyan-600">
            {s.weekly_activity_count} • {s.roadmap_completion_percent}%
          </p>
        </div>
      </div>

      {/* Separated Practical Assessment vs Daily Quiz Performance */}
      {(s.practical_analytics || s.quiz_analytics) && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
            <h3 className="font-display text-sm font-bold text-navy-900">
              Practical Assessment Breakdown
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-slate-500">Coding Avg / Pass</p>
                <p className="mt-1 font-bold text-navy-900">
                  {s.practical_analytics?.coding_score_avg ?? 0}% ({s.practical_analytics?.coding_pass_rate ?? 0}%)
                </p>
              </div>
              <div className="rounded-xl bg-blue-50/70 p-3">
                <p className="text-slate-600">Numerical Avg</p>
                <p className="mt-1 font-bold text-royal-700">
                  {s.practical_analytics?.numerical_score_avg ?? 0}% ({s.practical_analytics?.numerical_count ?? 0})
                </p>
              </div>
              <div className="rounded-xl bg-indigo-50/70 p-3">
                <p className="text-slate-600">Written Avg</p>
                <p className="mt-1 font-bold text-indigo-700">
                  {s.practical_analytics?.written_score_avg ?? 0}% ({s.practical_analytics?.written_count ?? 0})
                </p>
              </div>
              <div className="rounded-xl bg-emerald-50/70 p-3">
                <p className="text-slate-600">Completion Rate</p>
                <p className="mt-1 font-bold text-emerald-700">
                  {s.practical_analytics?.completion_rate ?? 0}%
                </p>
              </div>
            </div>
            {(s.practical_analytics?.by_subject || []).length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {s.practical_analytics.by_subject.map((item) => (
                  <span key={item.label} className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-navy-900">
                    {item.label}: {item.avg_score}%
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
            <h3 className="font-display text-sm font-bold text-navy-900">
              Daily Quiz MCQ Breakdown
            </h3>
            <div className="grid grid-cols-3 gap-2.5 text-xs">
              <div className="rounded-xl bg-purple-50/70 p-3">
                <p className="text-slate-600">MCQ Accuracy</p>
                <p className="mt-1 font-bold text-purple-700">
                  {s.quiz_analytics?.accuracy_percent ?? 0}%
                </p>
              </div>
              <div className="rounded-xl bg-emerald-50/70 p-3">
                <p className="text-slate-600">Correct Answers</p>
                <p className="mt-1 font-bold text-emerald-700">
                  {s.quiz_analytics?.correct_answers ?? 0}
                </p>
              </div>
              <div className="rounded-xl bg-rose-50/70 p-3">
                <p className="text-slate-600">Incorrect Answers</p>
                <p className="mt-1 font-bold text-rose-700">
                  {s.quiz_analytics?.incorrect_answers ?? 0}
                </p>
              </div>
            </div>
            {(s.quiz_analytics?.by_subject || []).length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {s.quiz_analytics.by_subject.map((item) => (
                  <span key={item.label} className="rounded-full bg-purple-50 px-2.5 py-0.5 text-[11px] font-medium text-purple-800">
                    {item.label}: {item.avg_score}%
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-royal-600" />
            Strong &amp; Weak Topics
          </h3>
          <div className="space-y-3">
            <div>
              <p className="text-xs font-semibold text-emerald-700">Strong Topics</p>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {s.strong_topics.length === 0 ? (
                  <span className="text-xs text-slate-500">Complete assessments or rate skills 4–5/5 to surface strong topics.</span>
                ) : (
                  s.strong_topics.map((t) => (
                    <span key={t} className="rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-semibold text-emerald-700">
                      {t}
                    </span>
                  ))
                )}
              </div>
            </div>
            <div>
              <p className="text-xs font-semibold text-amber-700">Weak / Focus Topics</p>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {s.weak_topics.length === 0 ? (
                  <span className="text-xs text-slate-500">No weak topics flagged yet.</span>
                ) : (
                  s.weak_topics.map((t) => (
                    <span key={t} className="rounded-full bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-semibold text-amber-800">
                      {t}
                    </span>
                  ))
                )}
              </div>
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Agent Recommendations
            </p>
            <ul className="mt-2 space-y-1.5">
              {analytics.recommendations.map((rec, idx) => (
                <li key={idx} className="flex items-start gap-2 text-xs text-slate-700">
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-royal-600 mt-0.5" />
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <h3 className="font-display text-base font-bold text-navy-900">
            Roadmap Completion Breakdown
          </h3>
          {analytics.roadmap_progress.length === 0 ? (
            <p className="text-sm text-slate-500">No roadmaps tracked yet.</p>
          ) : (
            <div className="space-y-3">
              {analytics.roadmap_progress.map((rm) => (
                <div key={rm.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3.5 space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-bold text-navy-900">{rm.title}</span>
                    <span className="font-semibold text-royal-600">
                      {rm.completed_tasks}/{rm.total_tasks} tasks ({rm.completion_percent}%)
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-slate-200 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-royal-600 to-cyan-500"
                      style={{ width: `${rm.completion_percent}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function MultiAgentOrchestratorPanel({
  defaultRole,
  onWorkspaceRefresh,
  onError,
}) {
  const [query, setQuery] = useState("");
  const [goalType, setGoalType] = useState("auto");
  const [running, setRunning] = useState(false);
  const [response, setResponse] = useState(null);
  const [statusInfo, setStatusInfo] = useState(null);
  const [confirmingDecision, setConfirmingDecision] = useState("");
  const [approvalNotice, setApprovalNotice] = useState("");

  const loadStatus = async () => {
    try {
      const st = await module2Api.getAgentStatus();
      setStatusInfo(st);
    } catch {
      // Ignore silent status error
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const handleOrchestrate = async (event) => {
    event.preventDefault();
    if (!query.trim() || running) return;
    setRunning(true);
    setApprovalNotice("");
    onError("");
    try {
      const res = await module2Api.orchestrate({
        query: query.trim(),
        goal_type: goalType,
        target_role: defaultRole || undefined,
      });
      setResponse(res);
      await loadStatus();
      await onWorkspaceRefresh?.();
    } catch (err) {
      onError(err.message || "Orchestration request failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleOrchestratorApproval = async (decision) => {
    const token = response?.pending_approval?.approval_token;
    if (!token || confirmingDecision) return;
    setConfirmingDecision(decision);
    onError("");
    try {
      const outcome = await module2Api.confirmAgentApproval({
        approval_token: token,
        decision,
      });
      setResponse((prev) =>
        prev
          ? {
              ...prev,
              status: outcome.approval_status === "completed" ? "completed" : "cancelled",
              pending_approval: null,
            }
          : prev
      );
      setApprovalNotice(
        outcome.approval_status === "completed"
          ? "Approved action completed and profile updated."
          : "Pending action cancelled; saved records were preserved."
      );
      await loadStatus();
      await onWorkspaceRefresh?.();
    } catch (err) {
      onError(err.message || "Failed to process approval confirmation.");
    } finally {
      setConfirmingDecision("");
    }
  };

  return (
    <div className="rounded-2xl border border-blue-100 bg-white p-6 space-y-5 shadow-soft">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <Cpu className="h-5 w-5 text-royal-600" />
            CareerPilot Multi-Agent Orchestrator (LangGraph)
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Selectively routes your request across our 8 specialized agents and combines personalized guidance.
          </p>
        </div>
        {statusInfo && (
          <div className="flex items-center gap-2 text-[11px]">
            <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 font-semibold text-emerald-700">
              {statusInfo.registered_agents.length} Agents Ready
            </span>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-600">
              LangSmith: {statusInfo.langsmith_enabled ? "On" : "Env Ready"}
            </span>
          </div>
        )}
      </div>

      <form onSubmit={handleOrchestrate} className="grid gap-3 sm:grid-cols-4">
        <select
          value={goalType}
          onChange={(e) => setGoalType(e.target.value)}
          className="rounded-xl border border-slate-200 px-3 py-2.5 text-xs font-medium"
        >
          <option value="auto">Auto-Route Agents</option>
          <option value="job_preparation">Job Preparation Path</option>
          <option value="exam_preparation">Exam Preparation Path</option>
          <option value="skill_analysis">Skill Gap Analysis</option>
          <option value="skill_development">Skill Development</option>
          <option value="roadmap_generation">Generate Roadmap</option>
          <option value="daily_assessment">Generate Assessment</option>
          <option value="daily_quiz">Generate Daily Quiz</option>
          <option value="progress_tracking">Progress Analytics</option>
        </select>

        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask the Orchestrator (e.g., Prepare me for Java Developer interviews)"
          className="sm:col-span-2 rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none"
        />

        <button
          type="submit"
          disabled={running}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-4 py-2.5 text-xs font-semibold text-white hover:shadow-glow disabled:opacity-60"
        >
          {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
          Run Orchestrator
        </button>
      </form>

      {response && (
        <div className="space-y-4 rounded-2xl border border-blue-100 bg-royal-50/40 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-royal-700">
              <Bot className="h-4 w-4" />
              Intent: {response.intent}
              {response.status && (
                <span className="ml-2 rounded-full bg-white border border-slate-200 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                  {response.status}
                </span>
              )}
            </span>
            <div className="flex flex-wrap gap-1.5">
              {response.selected_agents.map((a) => (
                <span
                  key={a}
                  className="rounded-full bg-white border border-blue-200 px-2.5 py-0.5 text-[10px] font-semibold text-navy-900"
                >
                  {a}
                </span>
              ))}
            </div>
          </div>

          <p className="text-sm leading-relaxed text-navy-900">{response.guidance_summary}</p>

          {response.pending_approval?.approval_token && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-3.5 space-y-2">
              <p className="text-xs font-bold text-amber-900">
                Confirmation Required ({response.pending_approval.action_name})
              </p>
              <p className="text-xs text-amber-800">
                {response.pending_approval.proposed_summary || "Approve this CareerPilot action before applying changes."}
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={Boolean(confirmingDecision)}
                  onClick={() => handleOrchestratorApproval("approve")}
                  className="rounded-lg bg-amber-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-800 disabled:opacity-50"
                >
                  {confirmingDecision === "approve" ? "Confirming..." : "Confirm Change"}
                </button>
                <button
                  type="button"
                  disabled={Boolean(confirmingDecision)}
                  onClick={() => handleOrchestratorApproval("reject")}
                  className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {approvalNotice && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
              {approvalNotice}
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl bg-white border border-slate-200 p-3.5">
              <p className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                <Sparkles className="h-3.5 w-3.5 text-royal-600" />
                Recommended Next Actions
              </p>
              <ul className="mt-2 space-y-1 text-xs text-slate-700">
                {response.recommended_next_actions.map((act, idx) => (
                  <li key={idx}>• {act}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl bg-white border border-slate-200 p-3.5">
              <p className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                <Activity className="h-3.5 w-3.5 text-royal-600" />
                Execution Trace
              </p>
              <ul className="mt-2 space-y-1 text-xs text-slate-600">
                {response.execution_trace.map((tr, idx) => (
                  <li key={idx} className="flex items-center justify-between">
                    <span>{tr.agent_name}</span>
                    <span className="font-semibold text-navy-900">
                      {tr.status} ({tr.latency_ms}ms)
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
