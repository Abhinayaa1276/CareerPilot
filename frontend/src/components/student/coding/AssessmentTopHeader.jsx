import React from "react";
import { CheckCircle2, Clock, Save, Send } from "lucide-react";
import { Logo } from "../../Logo";

function formatCountdown(totalSeconds) {
  const s = Math.max(0, Number(totalSeconds || 0));
  const hrs = Math.floor(s / 3600);
  const mins = Math.floor((s % 3600) / 60);
  const secs = s % 60;
  const pad = (v) => String(v).padStart(2, "0");
  if (hrs > 0) return `${pad(hrs)}:${pad(mins)}:${pad(secs)}`;
  return `${pad(mins)}:${pad(secs)}`;
}

const DIFF_PILL = {
  easy: "bg-emerald-100 text-emerald-800 border-emerald-200",
  medium: "bg-amber-100 text-amber-800 border-amber-200",
  hard: "bg-rose-100 text-rose-800 border-rose-200",
};

export function AssessmentTopHeader({
  attempt,
  remainingSeconds,
  answeredCount,
  autosaveState,
  submittingFinal,
  onRequestFinalSubmit,
}) {
  const isCritical = remainingSeconds <= 60;
  const isWarning = !isCritical && remainingSeconds <= 300;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 sm:px-5 flex flex-wrap items-center justify-between gap-3 shadow-soft">
      <div className="flex items-center gap-3 min-w-0">
        <Logo size="sm" />
        <div className="h-6 w-px bg-slate-200 hidden sm:block" />
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-display text-sm sm:text-base font-bold text-navy-900 truncate">
              {attempt.title}
            </h3>
            <span
              className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${
                DIFF_PILL[attempt.difficulty] || DIFF_PILL.easy
              }`}
            >
              {attempt.difficulty}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500 mt-0.5">
            <span className="inline-flex items-center gap-1 font-medium text-navy-800">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
              Attempted: {answeredCount} / {attempt.question_count}
            </span>
            <span className="inline-flex items-center gap-1 text-slate-500">
              <Save className="h-3.5 w-3.5 text-royal-600" />
              {autosaveState === "saving"
                ? "Saving draft..."
                : autosaveState === "saved"
                ? "Draft autosaved"
                : "Autosave ready"}
            </span>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2.5 sm:gap-3">
        <div
          className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 font-mono text-sm font-bold transition-colors ${
            isCritical
              ? "border-rose-300 bg-rose-50 text-rose-700 animate-pulse"
              : isWarning
              ? "border-amber-300 bg-amber-50 text-amber-800"
              : "border-slate-200 bg-navy-900 text-white"
          }`}
          aria-live="polite"
          title="Remaining assessment time"
        >
          <Clock className={`h-4 w-4 ${isCritical ? "text-rose-600" : isWarning ? "text-amber-600" : "text-cyan-300"}`} />
          <span>{formatCountdown(remainingSeconds)}</span>
        </div>

        <button
          type="button"
          disabled={submittingFinal}
          onClick={onRequestFinalSubmit}
          className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-4 py-2 text-xs font-bold text-white shadow-soft hover:shadow-glow disabled:opacity-60"
        >
          <Send className="h-3.5 w-3.5" />
          {submittingFinal ? "Finalizing..." : "Submit Assessment"}
        </button>
      </div>
    </div>
  );
}
