import React from "react";
import {
  Award,
  BarChart3,
  Clock,
  Code2,
  History,
  PlayCircle,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

const DIFF_STYLES = {
  easy: {
    ring: "border-emerald-300 bg-emerald-50/70 text-emerald-900",
    badge: "bg-emerald-100 text-emerald-800 border-emerald-200",
  },
  medium: {
    ring: "border-amber-300 bg-amber-50/70 text-amber-900",
    badge: "bg-amber-100 text-amber-800 border-amber-200",
  },
  hard: {
    ring: "border-rose-300 bg-rose-50/70 text-rose-900",
    badge: "bg-rose-100 text-rose-800 border-rose-200",
  },
};

export function AssessmentConfigScreen({
  config,
  selectedDifficulty,
  onSelectDifficulty,
  selectedLanguage,
  onSelectLanguage,
  selectedCount,
  onSelectCount,
  reusePolicy,
  onSelectReusePolicy,
  starting,
  onStartAssessment,
  onResumeAttempt,
  onViewResult,
}) {
  if (!config) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Loading dynamic coding assessment configuration...
      </div>
    );
  }

  const availableForDiff = config.available_counts?.[selectedDifficulty] ?? 0;
  const unseenForDiff = config.unseen_counts?.[selectedDifficulty] ?? 0;
  const durationMinutes =
    config.duration_matrix?.[selectedDifficulty]?.[selectedCount] ?? selectedCount * 6;
  const topics = config.topics_by_difficulty?.[selectedDifficulty] || [];
  const engineLangs = config.engine_capabilities?.languages || {};
  const canStart = availableForDiff >= selectedCount && !starting;

  return (
    <div className="space-y-6">
      {/* Resume Active Attempt Banner */}
      {config.active_attempt && (
        <div className="rounded-2xl border border-royal-300 bg-gradient-to-r from-royal-50 via-blue-50 to-cyan-50 p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4 shadow-soft">
          <div className="flex items-start gap-3">
            <div className="rounded-xl bg-royal-600 p-2.5 text-white shrink-0">
              <RefreshCw className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-royal-700">
                Active Assessment In Progress
              </p>
              <h4 className="font-display text-sm sm:text-base font-bold text-navy-900">
                {config.active_attempt.title}
              </h4>
              <p className="text-xs text-slate-600 mt-0.5">
                Answered {config.active_attempt.answered_count}/{config.active_attempt.question_count}{" "}
                questions • Time remaining: {Math.floor(config.active_attempt.remaining_seconds / 60)}m{" "}
                {config.active_attempt.remaining_seconds % 60}s
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onResumeAttempt(config.active_attempt.id)}
            className="inline-flex items-center gap-2 rounded-xl bg-navy-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-navy-800 shadow-sm"
          >
            <PlayCircle className="h-4 w-4 text-cyan-300" />
            Resume Active Attempt
          </button>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Configuration Controls */}
        <div className="lg:col-span-8 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 space-y-6 shadow-soft">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-royal-50 px-3 py-1 text-[11px] font-bold text-royal-700">
              <Sparkles className="h-3.5 w-3.5" />
              Dynamic Multi-Question Coding Assessment
            </span>
            <h3 className="mt-2 font-display text-xl font-bold text-navy-900">
              Configure Your Coding Assessment
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Every attempt draws a fresh, non-repeating combination of published problems tailored to your chosen difficulty.
            </p>
          </div>

          {/* 1. Difficulty Selection */}
          <div className="space-y-2.5">
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600">
              1. Select Difficulty Level
            </label>
            <div className="grid gap-3 sm:grid-cols-3">
              {config.difficulties.map((d) => {
                const active = selectedDifficulty === d.id;
                const style = DIFF_STYLES[d.id] || DIFF_STYLES.easy;
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => onSelectDifficulty(d.id)}
                    className={`rounded-xl border p-4 text-left transition-all ${
                      active
                        ? `${style.ring} ring-2 ring-royal-500/40 shadow-sm`
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-display text-sm font-bold text-navy-900">
                        {d.label}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${style.badge}`}
                      >
                        {d.available_questions} Qs
                      </span>
                    </div>
                    <p className="mt-1.5 text-[11px] leading-relaxed text-slate-600">
                      {d.description}
                    </p>
                    <p className="mt-2 text-[10px] font-semibold text-royal-700">
                      {d.unseen_questions} unseen in your history
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          {/* 2. Primary Programming Language */}
          <div className="space-y-2.5">
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600">
              2. Default Programming Language (Switchable Anytime Inside IDE)
            </label>
            <div className="grid gap-3 sm:grid-cols-3">
              {config.languages.map((lang) => {
                const active = selectedLanguage === lang.id;
                const cap = engineLangs[lang.id];
                return (
                  <button
                    key={lang.id}
                    type="button"
                    onClick={() => onSelectLanguage(lang.id)}
                    className={`rounded-xl border p-3.5 text-left transition-all ${
                      active
                        ? "border-royal-500 bg-royal-50/70 ring-2 ring-royal-500/30"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-display text-sm font-bold text-navy-900">
                        {lang.label}
                      </span>
                      <span className="rounded-md bg-navy-900 px-2 py-0.5 font-mono text-[10px] font-bold text-white">
                        {lang.badge}
                      </span>
                    </div>
                    {cap && (
                      <p
                        className={`mt-1.5 text-[11px] font-medium ${
                          cap.available ? "text-emerald-700" : "text-amber-700"
                        }`}
                      >
                        {cap.available ? "Sandbox Runtime Ready" : "Compiler Not Configured"}
                      </p>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {/* 3. Question Count & Auto Duration */}
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-2.5">
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600">
                3. Number of Questions
              </label>
              <div className="grid grid-cols-3 gap-2.5">
                {config.question_count_options.map((cnt) => {
                  const active = selectedCount === cnt;
                  const enough = availableForDiff >= cnt;
                  return (
                    <button
                      key={cnt}
                      type="button"
                      disabled={!enough}
                      onClick={() => onSelectCount(cnt)}
                      className={`rounded-xl border py-3 px-2 text-center transition-all ${
                        active
                          ? "border-royal-600 bg-royal-600 text-white shadow-sm"
                          : enough
                          ? "border-slate-200 bg-slate-50 text-navy-900 hover:border-royal-400"
                          : "border-slate-200 bg-slate-100 text-slate-400 cursor-not-allowed opacity-60"
                      }`}
                    >
                      <div className="font-display text-base font-bold">{cnt}</div>
                      <div className="text-[10px]">
                        {enough
                          ? `${config.duration_matrix?.[selectedDifficulty]?.[cnt] ?? cnt * 6} min`
                          : "Bank low"}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-2.5">
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600">
                4. Question Reuse Policy
              </label>
              <select
                value={reusePolicy}
                onChange={(e) => onSelectReusePolicy(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs font-semibold text-navy-900"
              >
                {config.reuse_policies.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
              <p className="text-[11px] text-slate-500">
                {config.reuse_policies.find((p) => p.id === reusePolicy)?.description}
              </p>
            </div>
          </div>

          {topics.length > 0 && (
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                Topics in {selectedDifficulty} Bank
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {topics.map((t) => (
                  <span
                    key={t}
                    className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-navy-900"
                  >
                    {t}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right: Review Summary & Launch Card */}
        <div className="lg:col-span-4 space-y-5">
          <div className="rounded-2xl border border-slate-200 bg-gradient-to-br from-navy-900 via-navy-800 to-royal-900 p-6 text-white shadow-soft space-y-5">
            <div className="flex items-center justify-between">
              <h4 className="font-display text-base font-bold flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-cyan-300" />
                Assessment Review
              </h4>
              <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-cyan-200">
                {selectedDifficulty}
              </span>
            </div>

            <dl className="space-y-3 text-xs border-y border-white/10 py-4">
              <div className="flex items-center justify-between">
                <dt className="text-slate-300 flex items-center gap-1.5">
                  <BarChart3 className="h-3.5 w-3.5 text-cyan-300" />
                  Difficulty
                </dt>
                <dd className="font-bold capitalize">{selectedDifficulty}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-slate-300 flex items-center gap-1.5">
                  <Code2 className="h-3.5 w-3.5 text-cyan-300" />
                  Default Language
                </dt>
                <dd className="font-bold uppercase">{selectedLanguage}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-slate-300 flex items-center gap-1.5">
                  <Award className="h-3.5 w-3.5 text-cyan-300" />
                  Question Count
                </dt>
                <dd className="font-bold">{selectedCount} Unique Problems</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-slate-300 flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5 text-cyan-300" />
                  Auto Duration
                </dt>
                <dd className="font-bold">{durationMinutes} Minutes</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-slate-300">Unseen Available</dt>
                <dd className="font-bold text-emerald-300">
                  {unseenForDiff} / {availableForDiff}
                </dd>
              </div>
            </dl>

            <ul className="space-y-1.5 text-[11px] text-slate-300">
              <li>• Questions lock once started — page refresh preserves attempt</li>
              <li>• Separate C, Python &amp; Java code drafts auto-saved per question</li>
              <li>• Auto-submits cleanly when countdown timer expires</li>
            </ul>

            <button
              type="button"
              disabled={!canStart}
              onClick={onStartAssessment}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-royal-500 px-5 py-3 text-sm font-bold text-navy-950 shadow-glow hover:brightness-110 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <PlayCircle className="h-4 w-4" />
              {starting ? "Assembling Questions..." : "Start Assessment"}
            </button>
          </div>

          {/* Recent Attempts History */}
          {config.recent_attempts && config.recent_attempts.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
              <h4 className="font-display text-sm font-bold text-navy-900 flex items-center gap-2">
                <History className="h-4 w-4 text-royal-600" />
                Recent Coding Attempts
              </h4>
              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {config.recent_attempts.map((att) => (
                  <div
                    key={att.id}
                    className="rounded-xl border border-slate-100 bg-slate-50 p-3 flex items-center justify-between gap-2 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-navy-900 truncate">{att.title}</p>
                      <p className="text-[11px] text-slate-500">
                        {att.status === "in_progress"
                          ? "In Progress"
                          : `${att.obtained_marks}/${att.total_marks} marks (${att.percentage}%)`}
                      </p>
                    </div>
                    {att.status === "in_progress" ? (
                      <button
                        type="button"
                        onClick={() => onResumeAttempt(att.id)}
                        className="shrink-0 rounded-lg bg-royal-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-royal-700"
                      >
                        Resume
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => onViewResult(att.id)}
                        className="shrink-0 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-navy-900 hover:bg-slate-100"
                      >
                        Result
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
