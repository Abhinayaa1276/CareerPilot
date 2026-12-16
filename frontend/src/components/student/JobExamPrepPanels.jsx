import React, { useState } from "react";
import {
  Briefcase,
  CheckCircle2,
  ClipboardList,
  Compass,
  GraduationCap,
  HelpCircle,
  Loader2,
  Sparkles,
} from "lucide-react";
import { module2Api } from "../../services/api";

export function JobPreparationPanel({
  jobs,
  defaultRole,
  onGoalUpdated,
  onNotify,
  onError,
}) {
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [selectedJobId, setSelectedJobId] = useState(null);
  const [customFocus, setCustomFocus] = useState("");
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [plan, setPlan] = useState(null);

  const categories = ["All", ...Array.from(new Set((jobs || []).map((j) => j.category)))];
  const filteredJobs =
    categoryFilter === "All"
      ? jobs || []
      : (jobs || []).filter((j) => j.category === categoryFilter);

  const activeJob =
    filteredJobs.find((j) => j.id === selectedJobId) ||
    (jobs || []).find((j) => j.title.toLowerCase() === (defaultRole || "").toLowerCase()) ||
    filteredJobs[0] ||
    null;

  const handlePrepare = async () => {
    if (!activeJob || loadingPlan) return;
    setLoadingPlan(true);
    onError("");
    try {
      const result = await module2Api.prepareJob({
        job_role_id: activeJob.id,
        custom_focus: customFocus.trim() || undefined,
      });
      setPlan(result);
      onGoalUpdated?.(activeJob.title);
      onNotify(`Job Preparation Agent generated readiness plan for ${activeJob.title}.`);
    } catch (err) {
      onError(err.message || "Failed to run Job Preparation Agent.");
    } finally {
      setLoadingPlan(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <Briefcase className="h-5 w-5 text-royal-600" />
              Job Preparation Agent ({(jobs || []).length} Roles)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Explore Software Development, Data &amp; Analytics, and specialized tech roles with tailored interview plans.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
                  categoryFilter === cat
                    ? "bg-royal-600 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {filteredJobs.map((job) => {
            const isSelected = activeJob?.id === job.id;
            return (
              <button
                key={job.id}
                type="button"
                onClick={() => {
                  setSelectedJobId(job.id);
                  setPlan(null);
                }}
                className={`rounded-xl border p-4 text-left transition-all ${
                  isSelected
                    ? "border-royal-500 bg-royal-50/70 ring-2 ring-royal-100"
                    : "border-slate-200 bg-slate-50/60 hover:border-royal-200 hover:bg-white"
                }`}
              >
                <span className="text-[11px] font-semibold uppercase tracking-wide text-royal-700">
                  {job.category}
                </span>
                <p className="mt-1 font-display text-sm font-bold text-navy-900">{job.title}</p>
                <p className="mt-1 text-xs text-slate-500 line-clamp-2">{job.overview}</p>
              </button>
            );
          })}
        </div>
      </div>

      {activeJob && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
            <div>
              <span className="inline-flex items-center gap-1 rounded-full bg-royal-50 px-2.5 py-0.5 text-[11px] font-semibold text-royal-700">
                {activeJob.category}
              </span>
              <h3 className="mt-2 font-display text-xl font-bold text-navy-900">
                {activeJob.title}
              </h3>
              <p className="mt-1 text-sm text-slate-600">{activeJob.overview}</p>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Required Skills
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {activeJob.required_skills.map((req) => (
                  <span
                    key={req.skill}
                    className="rounded-lg border border-blue-100 bg-blue-50/60 px-2.5 py-1 text-xs font-medium text-navy-900"
                  >
                    {req.skill} (Lvl {req.required_level}/5)
                  </span>
                ))}
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 text-xs">
              <div className="rounded-xl bg-slate-50 p-3.5">
                <p className="font-semibold text-navy-900">Eligibility</p>
                <p className="mt-1 text-slate-600">{activeJob.eligibility_requirements}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <p className="font-semibold text-navy-900">Coding Requirements</p>
                <p className="mt-1 text-slate-600">{activeJob.coding_requirements}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <p className="font-semibold text-navy-900">Aptitude Topics</p>
                <p className="mt-1 text-slate-600">{activeJob.aptitude_topics.join(", ")}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <p className="font-semibold text-navy-900">Communication</p>
                <p className="mt-1 text-slate-600">{activeJob.communication_requirements}</p>
              </div>
            </div>

            <div className="space-y-3 pt-2 border-t border-slate-100">
              <input
                type="text"
                value={customFocus}
                onChange={(e) => setCustomFocus(e.target.value)}
                placeholder="Optional focus (e.g., Spring Boot interviews, system design)"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={handlePrepare}
                disabled={loadingPlan}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-5 py-3 text-sm font-semibold text-white shadow-soft hover:shadow-glow disabled:opacity-60"
              >
                {loadingPlan ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {loadingPlan ? "Generating Job Preparation Plan..." : `Generate ${activeJob.title} Prep Plan`}
              </button>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
              <Compass className="h-4 w-4 text-royal-600" />
              Tailored Preparation Plan
            </h3>
            {!plan ? (
              <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
                Select a job role and click <strong>Generate Prep Plan</strong> to run the Job Preparation Agent against your student profile.
              </div>
            ) : (
              <div className="mt-4 space-y-4">
                <div className="rounded-xl border border-blue-100 bg-royal-50/70 p-4 text-sm text-navy-900">
                  <p className="text-xs font-semibold uppercase tracking-wide text-royal-700">
                    Readiness Summary ({plan.execution_mode})
                  </p>
                  <p className="mt-1">{plan.student_readiness_note}</p>
                </div>

                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Step-by-Step Plan
                  </p>
                  <ol className="mt-2 space-y-2">
                    {plan.preparation_plan.map((step, idx) => (
                      <li
                        key={idx}
                        className="flex items-start gap-2.5 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-700"
                      >
                        <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-royal-600 text-[11px] font-bold text-white">
                          {idx + 1}
                        </span>
                        <span>{step}</span>
                      </li>
                    ))}
                  </ol>
                </div>

                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Interview Checklist
                  </p>
                  <ul className="mt-2 space-y-1.5">
                    {plan.interview_checklist.map((item, idx) => (
                      <li key={idx} className="flex items-center gap-2 text-xs text-slate-700">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export function ExamPreparationPanel({ exams, onOpenCodingIde, onNotify, onError }) {
  const [selectedExamId, setSelectedExamId] = useState(null);
  const [weakInput, setWeakInput] = useState("");
  const [hoursPerDay, setHoursPerDay] = useState("2");
  const [loading, setLoading] = useState(false);
  const [prepPlan, setPrepPlan] = useState(null);
  const [selectedAnswers, setSelectedAnswers] = useState({});

  const activeExam =
    (exams || []).find((e) => e.id === selectedExamId) || (exams || [])[0] || null;

  const handleGenerateExamPlan = async (event) => {
    event.preventDefault();
    if (!activeExam || loading) return;
    setLoading(true);
    onError("");
    try {
      const weakList = weakInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await module2Api.prepareExam({
        exam_id: activeExam.id,
        weak_subjects: weakList,
        hours_per_day: Number(hoursPerDay || 2),
      });
      setPrepPlan(res);
      setSelectedAnswers({});
      onNotify(`Exam Preparation Agent generated study plan for ${activeExam.name}.`);
    } catch (err) {
      onError(err.message || "Failed to generate exam preparation plan.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
          <GraduationCap className="h-5 w-5 text-royal-600" />
          Exam Preparation Agent (Placement &amp; Competitive Exams)
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Topic-wise preparation plans, verified syllabus breakdowns, and practice questions for Placement, GATE, GRE, and CAT.
        </p>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {(exams || []).map((ex) => {
            const active = activeExam?.id === ex.id;
            return (
              <button
                key={ex.id}
                type="button"
                onClick={() => {
                  setSelectedExamId(ex.id);
                  setPrepPlan(null);
                }}
                className={`rounded-xl border p-4 text-left transition-all ${
                  active
                    ? "border-royal-500 bg-royal-50/70 ring-2 ring-royal-100"
                    : "border-slate-200 bg-slate-50/70 hover:border-royal-200 hover:bg-white"
                }`}
              >
                <span className="text-[11px] font-semibold uppercase tracking-wide text-royal-700">
                  {ex.category}
                </span>
                <p className="mt-1 font-display text-sm font-bold text-navy-900">{ex.name}</p>
              </button>
            );
          })}
        </div>
      </div>

      {activeExam && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
            <h3 className="font-display text-base font-bold text-navy-900">
              {activeExam.name} Syllabus
            </h3>
            <p className="text-sm text-slate-600">{activeExam.description}</p>

            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {Object.entries(activeExam.syllabus || {}).map(([section, topics]) => (
                <div key={section} className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
                  <p className="text-xs font-bold text-navy-900">{section}</p>
                  <p className="mt-1 text-xs text-slate-600">{topics.join(" • ")}</p>
                </div>
              ))}
            </div>

            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              {activeExam.official_notice}
            </div>

            <form onSubmit={handleGenerateExamPlan} className="space-y-3 pt-2 border-t border-slate-100">
              <div className="grid gap-3 sm:grid-cols-3">
                <input
                  type="text"
                  value={weakInput}
                  onChange={(e) => setWeakInput(e.target.value)}
                  placeholder="Weak subjects (comma separated)"
                  className="sm:col-span-2 rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm"
                />
                <input
                  type="number"
                  min="1"
                  max="12"
                  value={hoursPerDay}
                  onChange={(e) => setHoursPerDay(e.target.value)}
                  className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm"
                  aria-label="Study hours per day"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-royal-600 px-5 py-3 text-sm font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ClipboardList className="h-4 w-4" />}
                {loading ? "Building Study Plan..." : "Generate Topic-Wise Exam Plan"}
              </button>
            </form>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
            <h3 className="font-display text-base font-bold text-navy-900">
              Study Plan &amp; Practice Questions
            </h3>
            {!prepPlan ? (
              <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
                Configure your daily hours and weak subjects to generate a custom exam schedule and practice set.
              </div>
            ) : (
              <>
                <div className="rounded-xl border border-blue-100 bg-royal-50/70 p-4 text-xs text-navy-900">
                  {prepPlan.evaluation_guidance}
                </div>

                <div className="space-y-2.5">
                  {prepPlan.topic_wise_plan.map((item, idx) => (
                    <div key={idx} className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-bold text-navy-900">{item.section}</p>
                        <span className="rounded-full bg-royal-100 px-2.5 py-0.5 text-[11px] font-semibold text-royal-700">
                          {item.weekly_hours} hrs/week
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-600">{item.focus_strategy}</p>
                    </div>
                  ))}
                </div>

                <div className="space-y-3 pt-2 border-t border-slate-100">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 flex items-center gap-1.5">
                    <HelpCircle className="h-3.5 w-3.5 text-royal-600" />
                    Practice Questions
                  </p>
                  {prepPlan.practice_questions.map((q, qIdx) => {
                    const chosen = selectedAnswers[qIdx];
                    return (
                      <div key={qIdx} className="rounded-xl border border-slate-200 p-3.5 space-y-2">
                        <p className="text-xs font-semibold text-royal-700">{q.section}</p>
                        <p className="text-sm font-medium text-navy-900">{q.question}</p>
                        <div className="grid gap-1.5 sm:grid-cols-2">
                          {(q.options || []).map((opt) => (
                            <button
                              key={opt}
                              type="button"
                              onClick={() => setSelectedAnswers((prev) => ({ ...prev, [qIdx]: opt }))}
                              className={`rounded-lg border px-3 py-1.5 text-left text-xs ${
                                chosen === opt
                                  ? opt === q.correct_answer
                                    ? "border-emerald-400 bg-emerald-50 text-emerald-800 font-semibold"
                                    : "border-rose-300 bg-rose-50 text-rose-800"
                                  : "border-slate-200 bg-white hover:bg-slate-50"
                              }`}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                        {chosen && (
                          <p className="text-xs text-slate-600 bg-slate-50 rounded-lg p-2">
                            <strong>Answer: {q.correct_answer}</strong> — {q.explanation}
                          </p>
                        )}
                      </div>
                    );
                  })}
                </div>

                {prepPlan.recommended_coding_questions?.length > 0 && (
                  <div className="rounded-xl border border-blue-100 bg-royal-50/60 p-4 space-y-2">
                    <p className="text-xs font-bold uppercase tracking-wide text-royal-700">
                      Coding Assessment Practice (Built-in IDE)
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {prepPlan.recommended_coding_questions.map((cq) => (
                        <button
                          key={cq.id}
                          type="button"
                          onClick={() => onOpenCodingIde?.(cq.id)}
                          className="rounded-lg border border-royal-200 bg-white px-3 py-1.5 text-xs font-semibold text-navy-900 hover:border-royal-500 hover:bg-royal-50"
                        >
                          Solve: {cq.title} ({cq.difficulty}) →
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
