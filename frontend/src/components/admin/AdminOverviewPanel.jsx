import React from "react";
import {
  Activity,
  Award,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  GraduationCap,
  LifeBuoy,
  Map,
  Target,
  UserCheck,
  Users,
  UserX,
} from "lucide-react";

function BarDistribution({ title, subtitle, items, emptyText, colorClass = "bg-royal-600" }) {
  const maxCount = Math.max(...(items || []).map((i) => Number(i.count || 0)), 1);
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5">
      <div className="mb-4">
        <h3 className="font-display text-sm font-bold text-navy-900">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
      </div>
      {!items || items.length === 0 ? (
        <p className="text-xs text-slate-500 py-4">{emptyText}</p>
      ) : (
        <ul className="space-y-3">
          {items.map((item) => (
            <li key={item.label} className="space-y-1">
              <div className="flex items-center justify-between text-xs font-semibold text-navy-900">
                <span className="truncate pr-2">{item.label}</span>
                <span className="shrink-0 text-slate-600">{item.count}</span>
              </div>
              <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-2 rounded-full ${colorClass} transition-all`}
                  style={{ width: `${Math.min(100, (Number(item.count || 0) / maxCount) * 100)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function AdminOverviewPanel({ stats, analytics, students = [], canViewStudents = false, onNavigateTab }) {
  const kpiCards = [
    {
      label: "Total Registered Students",
      value: stats?.total_registered_students ?? 0,
      icon: Users,
      tone: "text-royal-600 bg-royal-50",
    },
    {
      label: "Active Students",
      value: stats?.active_students ?? 0,
      icon: UserCheck,
      tone: "text-emerald-600 bg-emerald-50",
    },
    {
      label: "Inactive Students",
      value: stats?.inactive_students ?? 0,
      icon: UserX,
      tone: "text-slate-600 bg-slate-100",
    },
    {
      label: "Total Career Goals",
      value: stats?.total_career_goals ?? 0,
      icon: Target,
      tone: "text-indigo-600 bg-indigo-50",
    },
    {
      label: "Total Assessments",
      value: stats?.total_assessments ?? 0,
      icon: ClipboardCheck,
      tone: "text-purple-600 bg-purple-50",
    },
    {
      label: "Completed Roadmaps",
      value: stats?.completed_learning_roadmaps ?? stats?.completed_roadmaps ?? 0,
      icon: Map,
      tone: "text-cyan-600 bg-cyan-50",
    },
    {
      label: "Daily Assessment Completions",
      value: stats?.daily_assessment_completions ?? 0,
      icon: CheckCircle2,
      tone: "text-emerald-700 bg-emerald-50",
    },
    {
      label: "Coding Attempts",
      value: stats?.coding_assessment_attempts ?? 0,
      icon: Code2,
      tone: "text-navy-900 bg-slate-100",
    },
    {
      label: "Coding Pass Rate",
      value: `${stats?.coding_pass_rate ?? 0}%`,
      icon: Award,
      tone: "text-amber-600 bg-amber-50",
    },
    {
      label: "Open Support Tickets",
      value: stats?.open_support_tickets ?? 0,
      icon: LifeBuoy,
      tone: "text-rose-600 bg-rose-50",
    },
    {
      label: "AI Agent Executions",
      value: stats?.ai_agent_executions ?? 0,
      icon: Bot,
      tone: "text-royal-700 bg-royal-50",
    },
    {
      label: "AI Fallback Rate",
      value: `${stats?.ai_fallback_rate ?? 0}%`,
      icon: Activity,
      tone: "text-amber-700 bg-amber-50",
    },
  ];

  const codingPerf = analytics?.coding_performance || {};
  const roadmapStats = analytics?.roadmap_completion_stats || {};
  const aiStats = analytics?.ai_execution_stats || {};

  return (
    <div className="space-y-6">
      {/* 12 Live KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-soft flex items-start justify-between gap-3"
            >
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  {card.label}
                </p>
                <p className="mt-1.5 font-display text-2xl font-bold text-navy-900">
                  {card.value}
                </p>
              </div>
              <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${card.tone}`}>
                <Icon className="h-4 w-4" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Live Analytics Charts Grid */}
      <div className="grid gap-5 lg:grid-cols-2">
        <BarDistribution
          title="Student Registration Trends"
          subtitle="Monthly student sign-ups recorded in database"
          items={analytics?.registration_trends || []}
          emptyText="No student registration timestamps recorded yet."
          colorClass="bg-royal-600"
        />

        <BarDistribution
          title="Assessment Completion Trends"
          subtitle="Written, AI daily, quiz, and coding submissions per month"
          items={analytics?.assessment_completion_trends || []}
          emptyText="No assessment completions recorded yet."
          colorClass="bg-indigo-600"
        />

        <BarDistribution
          title="Department / Branch Distribution"
          subtitle="Registered students grouped by academic branch"
          items={stats?.department_breakdown || []}
          emptyText="No department records yet."
          colorClass="bg-cyan-600"
        />

        <BarDistribution
          title="Graduation Year Distribution"
          subtitle="Registered students by target graduation year"
          items={(stats?.graduation_year_breakdown || []).map((g) => ({
            label: `Class of ${g.label}`,
            count: g.count,
          }))}
          emptyText="No graduation year records yet."
          colorClass="bg-purple-600"
        />
      </div>

      {/* Coding, Roadmap & AI Execution Summaries */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-navy-900">
              Coding Assessment Performance
            </h3>
            <Code2 className="h-4 w-4 text-royal-600" />
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Total Attempts</p>
              <p className="mt-1 text-lg font-bold text-navy-900">{codingPerf.total_attempts ?? 0}</p>
            </div>
            <div className="rounded-xl bg-emerald-50 p-3">
              <p className="text-emerald-700">Pass Rate</p>
              <p className="mt-1 text-lg font-bold text-emerald-700">{codingPerf.pass_rate ?? 0}%</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Submitted</p>
              <p className="mt-1 font-bold text-navy-900">{codingPerf.submitted_count ?? 0}</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Passed ({"\u2265"}50%)</p>
              <p className="mt-1 font-bold text-navy-900">{codingPerf.passed_count ?? 0}</p>
            </div>
          </div>
          {(codingPerf.by_difficulty || []).length > 0 && (
            <div className="pt-2 border-t border-slate-100 space-y-1.5">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                By Difficulty
              </p>
              {codingPerf.by_difficulty.map((d) => (
                <div key={d.label} className="flex justify-between text-xs text-slate-600">
                  <span className="capitalize font-medium">{d.label}</span>
                  <span className="font-semibold text-navy-900">{d.count}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-navy-900">
              Learning Roadmap Statistics
            </h3>
            <GraduationCap className="h-4 w-4 text-cyan-600" />
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Total Roadmaps</p>
              <p className="mt-1 text-lg font-bold text-navy-900">{roadmapStats.total_roadmaps ?? 0}</p>
            </div>
            <div className="rounded-xl bg-cyan-50 p-3">
              <p className="text-cyan-800">Completed</p>
              <p className="mt-1 text-lg font-bold text-cyan-800">{roadmapStats.completed_roadmaps ?? 0}</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Active</p>
              <p className="mt-1 font-bold text-navy-900">{roadmapStats.active_roadmaps ?? 0}</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Tasks Done</p>
              <p className="mt-1 font-bold text-navy-900">
                {roadmapStats.completed_tasks ?? 0}/{roadmapStats.total_tasks ?? 0}
              </p>
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-navy-900">
              AI Agent Executions
            </h3>
            <Bot className="h-4 w-4 text-royal-600" />
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Total Runs</p>
              <p className="mt-1 text-lg font-bold text-navy-900">{aiStats.total_executions ?? 0}</p>
            </div>
            <div className="rounded-xl bg-amber-50 p-3">
              <p className="text-amber-800">Fallback Rate</p>
              <p className="mt-1 text-lg font-bold text-amber-800">{aiStats.fallback_rate ?? 0}%</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">LLM Runs</p>
              <p className="mt-1 font-bold text-navy-900">{aiStats.llm_count ?? 0}</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-slate-500">Structured Fallback</p>
              <p className="mt-1 font-bold text-navy-900">{aiStats.fallback_count ?? 0}</p>
            </div>
          </div>
          {(aiStats.by_agent || []).length > 0 && (
            <div className="pt-2 border-t border-slate-100 space-y-1.5">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Top Agents
              </p>
              {aiStats.by_agent.slice(0, 4).map((a) => (
                <div key={a.label} className="flex justify-between text-xs text-slate-600">
                  <span className="truncate pr-2 font-medium">{a.label}</span>
                  <span className="font-semibold text-navy-900">{a.count}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {canViewStudents && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-base font-bold text-navy-900">
              Recent Registered Students
            </h2>
            {onNavigateTab && (
              <button
                type="button"
                onClick={() => onNavigateTab("students")}
                className="text-xs font-semibold text-royal-600 hover:underline"
              >
                Manage All Students
              </button>
            )}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">Email</th>
                  <th className="py-2 pr-4">Department</th>
                  <th className="py-2 pr-4">Grad Year</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {students.slice(0, 6).map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 pr-4 font-semibold text-navy-900">{s.full_name}</td>
                    <td className="py-2.5 pr-4 text-slate-600">{s.email}</td>
                    <td className="py-2.5 pr-4 text-slate-600">{s.profile?.department || "-"}</td>
                    <td className="py-2.5 pr-4 text-slate-600">{s.profile?.graduation_year || "-"}</td>
                    <td className="py-2.5">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          s.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-rose-50 text-rose-700"
                        }`}
                      >
                        {s.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                  </tr>
                ))}
                {students.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-xs text-slate-500">
                      No registered students yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
