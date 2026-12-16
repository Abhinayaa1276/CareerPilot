import React from "react";

const DIFFICULTY_BADGE = {
  easy: "bg-emerald-50 text-emerald-700 border-emerald-200",
  medium: "bg-amber-50 text-amber-800 border-amber-200",
  hard: "bg-rose-50 text-rose-700 border-rose-200",
};

export function QuestionDescriptionPanel({ question, indexLabel }) {
  if (!question) return null;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 space-y-4 lg:max-h-[820px] lg:overflow-y-auto shadow-soft">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {indexLabel && (
            <span className="rounded-full bg-navy-900 px-2.5 py-0.5 text-[11px] font-bold text-white">
              {indexLabel}
            </span>
          )}
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase ${
              DIFFICULTY_BADGE[question.difficulty] || DIFFICULTY_BADGE.easy
            }`}
          >
            {question.difficulty}
          </span>
          <span className="rounded-full bg-royal-50 px-2.5 py-0.5 text-[11px] font-semibold text-royal-700">
            {question.category}
          </span>
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
            {question.marks} Marks
          </span>
        </div>
        <span className="text-[11px] font-medium text-slate-500">
          {question.time_limit_seconds}s / {question.memory_limit_mb}MB
        </span>
      </div>

      <div>
        <h2 className="font-display text-lg font-bold text-navy-900">{question.title}</h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-700 whitespace-pre-wrap">
          {question.description}
        </p>
      </div>

      <div className="space-y-3 text-xs">
        <div className="rounded-xl bg-slate-50 border border-slate-100 p-3.5">
          <p className="font-bold uppercase tracking-wide text-slate-500">Input Format</p>
          <p className="mt-1 text-slate-700 whitespace-pre-wrap">{question.input_format}</p>
        </div>

        <div className="rounded-xl bg-slate-50 border border-slate-100 p-3.5">
          <p className="font-bold uppercase tracking-wide text-slate-500">Output Format</p>
          <p className="mt-1 text-slate-700 whitespace-pre-wrap">{question.output_format}</p>
        </div>

        <div className="rounded-xl bg-slate-50 border border-slate-100 p-3.5">
          <p className="font-bold uppercase tracking-wide text-slate-500">Constraints</p>
          <p className="mt-1 font-mono text-slate-700 whitespace-pre-wrap">{question.constraints}</p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl bg-slate-900 p-3.5 text-slate-100">
            <p className="text-[11px] font-semibold uppercase text-cyan-300">Sample Input</p>
            <pre className="mt-1.5 font-mono text-xs whitespace-pre-wrap">
              {question.sample_input || "(empty)"}
            </pre>
          </div>
          <div className="rounded-xl bg-slate-900 p-3.5 text-slate-100">
            <p className="text-[11px] font-semibold uppercase text-emerald-300">Sample Output</p>
            <pre className="mt-1.5 font-mono text-xs whitespace-pre-wrap">
              {question.sample_output || "(empty)"}
            </pre>
          </div>
        </div>

        {question.sample_explanation && (
          <div className="rounded-xl border border-blue-100 bg-royal-50/60 p-3.5 text-navy-900">
            <p className="font-bold text-[11px] uppercase text-royal-700">Explanation</p>
            <p className="mt-1">{question.sample_explanation}</p>
          </div>
        )}

        <p className="text-[11px] text-slate-500">
          Public samples: {question.sample_test_cases?.length || 0} • Hidden test cases:{" "}
          {question.hidden_test_cases_count}
        </p>
      </div>
    </div>
  );
}
