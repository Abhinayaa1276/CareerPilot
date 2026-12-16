import React from "react";
import {
  Award,
  BarChart3,
  CheckCircle2,
  Clock,
  RefreshCw,
  Target,
  TrendingUp,
} from "lucide-react";

const LABEL_BADGE = {
  solved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  partial: "bg-amber-50 text-amber-800 border-amber-200",
  unsolved: "bg-rose-50 text-rose-700 border-rose-200",
};

export function AssessmentResultsView({ result, onStartNewAssessment }) {
  if (!result) return null;

  const mins = Math.floor((result.time_taken_seconds || 0) / 60);
  const secs = (result.time_taken_seconds || 0) % 60;

  return (
    <div className="space-y-6">
      {/* Hero Summary Card */}
      <div className="rounded-2xl border border-slate-200 bg-gradient-to-br from-navy-900 via-navy-800 to-royal-900 p-6 sm:p-8 text-white shadow-soft">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-[11px] font-bold uppercase text-cyan-200">
              <Award className="h-3.5 w-3.5" />
              {result.status === "auto_submitted" ? "Auto-Submitted on Timeout" : "Assessment Completed"}
            </span>
            <h2 className="mt-2 font-display text-2xl font-bold">{result.title}</h2>
            <p className="mt-1 text-xs text-slate-300 flex flex-wrap items-center gap-3">
              <span className="capitalize">Difficulty: {result.difficulty}</span>
              <span>•</span>
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5 text-cyan-300" />
                Time taken: {mins}m {secs}s
              </span>
              {result.progress_updated && (
                <>
                  <span>•</span>
                  <span className="inline-flex items-center gap-1 text-emerald-300 font-semibold">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Synced to Progress Tracking Agent
                  </span>
                </>
              )}
            </p>
          </div>

          <div className="rounded-2xl bg-white/10 border border-white/15 px-6 py-4 text-center">
            <p className="text-[11px] uppercase tracking-wider text-cyan-200">Final Score</p>
            <p className="font-display text-3xl font-extrabold">
              {result.obtained_marks} <span className="text-lg font-normal text-slate-300">/ {result.total_marks}</span>
            </p>
            <p className="text-xs font-bold text-emerald-300">{result.overall_percentage}% Overall</p>
          </div>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-4">
          <div className="rounded-xl bg-white/10 p-3.5">
            <p className="text-[11px] text-slate-300">Correctly Solved</p>
            <p className="font-display text-xl font-bold text-emerald-300">{result.solved_count}</p>
          </div>
          <div className="rounded-xl bg-white/10 p-3.5">
            <p className="text-[11px] text-slate-300">Partially Solved</p>
            <p className="font-display text-xl font-bold text-amber-300">{result.partial_count}</p>
          </div>
          <div className="rounded-xl bg-white/10 p-3.5">
            <p className="text-[11px] text-slate-300">Unsolved</p>
            <p className="font-display text-xl font-bold text-rose-300">{result.unsolved_count}</p>
          </div>
          <div className="rounded-xl bg-white/10 p-3.5">
            <p className="text-[11px] text-slate-300">Test Cases Passed</p>
            <p className="font-display text-xl font-bold text-cyan-200">
              {result.passed_test_cases} / {result.total_test_cases}
            </p>
          </div>
        </div>
      </div>

      {/* Topic-wise Analytics + Strong/Weak Diagnostics */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-royal-600" />
            Topic-Wise Performance
          </h3>
          <div className="space-y-3">
            {result.topic_performance.map((tp) => (
              <div key={tp.topic} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-navy-900">
                    {tp.topic} ({tp.solved_count}/{tp.questions_count} solved)
                  </span>
                  <span className="font-bold text-royal-700">
                    {tp.obtained_marks}/{tp.total_marks} ({tp.percentage}%)
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      tp.percentage >= 70
                        ? "bg-emerald-500"
                        : tp.percentage >= 40
                        ? "bg-amber-500"
                        : "bg-rose-500"
                    }`}
                    style={{ width: `${Math.min(100, tp.percentage)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <Target className="h-4 w-4 text-royal-600" />
            Insights &amp; Next Focus
          </h3>

          <div>
            <p className="text-[11px] font-bold uppercase text-emerald-700">Strong Topics</p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {result.strong_topics.length === 0 ? (
                <span className="text-xs text-slate-500">Keep practicing to build strong topics.</span>
              ) : (
                result.strong_topics.map((t) => (
                  <span key={t} className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                    {t}
                  </span>
                ))
              )}
            </div>
          </div>

          <div>
            <p className="text-[11px] font-bold uppercase text-rose-700">Weak Topics</p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {result.weak_topics.length === 0 ? (
                <span className="text-xs text-slate-500">No weak topics detected in this set!</span>
              ) : (
                result.weak_topics.map((t) => (
                  <span key={t} className="rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-xs font-semibold text-rose-700">
                    {t}
                  </span>
                ))
              )}
            </div>
          </div>

          <div className="rounded-xl border border-royal-100 bg-royal-50/70 p-3.5 text-xs text-navy-900">
            <p className="font-bold flex items-center gap-1.5 text-royal-800">
              <TrendingUp className="h-3.5 w-3.5" />
              Suggested Improvement Topics
            </p>
            <p className="mt-1 text-slate-700">{result.suggested_topics.join(", ")}</p>
          </div>
        </div>
      </div>

      {/* Question-Wise Results Table */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 overflow-x-auto">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-display text-base font-bold text-navy-900">
            Question-Wise Evaluation
          </h3>
          <button
            type="button"
            onClick={onStartNewAssessment}
            className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Take Another Fresh Assessment
          </button>
        </div>

        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 uppercase text-[11px]">
              <th className="py-2.5 pr-3">#</th>
              <th className="py-2.5 pr-3">Problem</th>
              <th className="py-2.5 pr-3">Topic</th>
              <th className="py-2.5 pr-3">Language</th>
              <th className="py-2.5 pr-3">Status</th>
              <th className="py-2.5 pr-3">Test Cases</th>
              <th className="py-2.5 text-right">Score</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {result.question_results.map((qr) => (
              <tr key={qr.question_id} className="hover:bg-slate-50/70">
                <td className="py-3 pr-3 font-bold text-navy-900">Q{qr.order_index}</td>
                <td className="py-3 pr-3 font-semibold text-navy-900">{qr.title}</td>
                <td className="py-3 pr-3 text-slate-600">{qr.topic}</td>
                <td className="py-3 pr-3 uppercase font-mono text-slate-700">{qr.language}</td>
                <td className="py-3 pr-3">
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${
                      LABEL_BADGE[qr.status_label] || LABEL_BADGE.unsolved
                    }`}
                  >
                    {qr.status_label}
                  </span>
                </td>
                <td className="py-3 pr-3 text-slate-700">
                  {qr.passed_test_cases} / {qr.total_test_cases}
                </td>
                <td className="py-3 text-right font-bold text-royal-700">
                  {qr.obtained_marks} / {qr.max_score}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
