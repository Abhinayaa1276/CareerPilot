import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Code2,
  HelpCircle,
  Loader2,
  Map,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { module2Api } from "../../services/api";
import { SearchFilterInput } from "../SearchFilterInput";
import { CodingAssessmentIDE } from "./CodingAssessmentIDE";
import { MultiQuestionAssessmentWorkspace } from "./coding/MultiQuestionAssessmentWorkspace";

export function PersonalizedRoadmapPanel({
  jobs,
  skillsCatalog,
  defaultRole,
  careerGoal,
  onStatsRefresh,
  onNotify,
  onError,
}) {
  const [roadmaps, setRoadmaps] = useState([]);
  const [loadingList, setLoadingList] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [roadmapType, setRoadmapType] = useState("job_preparation");
  const [target, setTarget] = useState(defaultRole || careerGoal || "Java Developer");
  const [durationWeeks, setDurationWeeks] = useState("8");
  const [selectedId, setSelectedId] = useState(null);
  const [roadmapSearch, setRoadmapSearch] = useState("");
  const [taskSearch, setTaskSearch] = useState("");

  const loadRoadmaps = async () => {
    setLoadingList(true);
    try {
      const list = await module2Api.listRoadmaps();
      setRoadmaps(list || []);
      if (list?.length) {
        setSelectedId((prev) => prev || list[0].id);
      }
    } catch (err) {
      onError(err.message || "Failed to load roadmaps.");
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    loadRoadmaps();
  }, [defaultRole, careerGoal]);

  useEffect(() => {
    if (roadmapType === "job_preparation" && (defaultRole || careerGoal)) {
      setTarget(defaultRole || careerGoal);
    }
  }, [defaultRole, careerGoal, roadmapType]);

  const handleGenerate = async (event) => {
    event.preventDefault();
    if (generating) return;
    setGenerating(true);
    onError("");
    try {
      const created = await module2Api.generateRoadmap({
        roadmap_type: roadmapType,
        target: target.trim() || undefined,
        duration_weeks: Number(durationWeeks || 8),
      });
      setRoadmaps((prev) => [created, ...prev]);
      setSelectedId(created.id);
      await onStatsRefresh?.();
      onNotify(`Roadmap Agent generated '${created.title}'.`);
    } catch (err) {
      onError(err.message || "Failed to generate roadmap.");
    } finally {
      setGenerating(false);
    }
  };

  const handleToggleTask = async (task) => {
    try {
      const updated = await module2Api.updateRoadmapTask(task.id, {
        completed: !task.completed,
      });
      setRoadmaps((prev) => prev.map((rm) => (rm.id === updated.id ? updated : rm)));
      await onStatsRefresh?.();
    } catch (err) {
      onError(err.message || "Failed to update task.");
    }
  };

  const activeRoadmap = roadmaps.find((r) => r.id === selectedId) || roadmaps[0] || null;

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <Map className="h-5 w-5 text-royal-600" />
              Roadmap Generation Agent
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Automatically creates personalized 8-phase Job Preparation Roadmaps from your Target Job and Career Goal, or 6-week Skill Development Roadmaps.
            </p>
          </div>
        </div>

        {(defaultRole || careerGoal) && (
          <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-royal-100 bg-royal-50/60 px-4 py-2.5 text-xs">
            {defaultRole && (
              <span className="font-medium text-navy-900">
                Target Job: <strong className="text-royal-700">{defaultRole}</strong>
              </span>
            )}
            {careerGoal && (
              <span className="font-medium text-navy-900">
                Career Goal: <strong className="text-cyan-700">{careerGoal}</strong>
              </span>
            )}
          </div>
        )}

        <form onSubmit={handleGenerate} className="mt-5 grid gap-3 sm:grid-cols-4">
          <select
            value={roadmapType}
            onChange={(e) => {
              const nextType = e.target.value;
              setRoadmapType(nextType);
              if (nextType === "skill_development") {
                setTarget(skillsCatalog?.[0]?.name || "Python");
                setDurationWeeks("6");
              } else {
                setTarget(defaultRole || jobs?.[0]?.title || "Java Developer");
                setDurationWeeks("8");
              }
            }}
            className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
          >
            <option value="job_preparation">Job Preparation Roadmap</option>
            <option value="skill_development">Skill Development Roadmap</option>
          </select>

          {roadmapType === "job_preparation" ? (
            <select
              value={target}
              onChange={(e) => setTarget(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
            >
              {(jobs || []).map((j) => (
                <option key={j.id} value={j.title}>
                  {j.title}
                </option>
              ))}
              {defaultRole && !(jobs || []).some((j) => j.title === defaultRole) && (
                <option value={defaultRole}>{defaultRole} (Target Job)</option>
              )}
              {careerGoal &&
                careerGoal !== defaultRole &&
                !(jobs || []).some((j) => j.title === careerGoal) && (
                  <option value={careerGoal}>{careerGoal} (Career Goal)</option>
                )}
            </select>
          ) : (
            <select
              value={target}
              onChange={(e) => setTarget(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
            >
              {(skillsCatalog || []).map((s) => (
                <option key={s.id} value={s.name}>
                  {s.name}
                </option>
              ))}
            </select>
          )}

          <input
            type="number"
            min="1"
            max="24"
            value={durationWeeks}
            onChange={(e) => setDurationWeeks(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
            aria-label="Duration weeks"
          />

          <button
            type="submit"
            disabled={generating}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-4 py-2.5 text-xs font-semibold text-white shadow-soft hover:shadow-glow disabled:opacity-60"
          >
            {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            Generate Roadmap
          </button>
        </form>
      </div>

      {loadingList ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading personalized roadmaps...
        </div>
      ) : roadmaps.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No personalized roadmaps generated yet. Choose a Job or Skill roadmap above to start tracking phases and daily tasks.
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2.5">
            <h3 className="font-display text-sm font-bold text-navy-900">
              Saved Roadmaps ({roadmaps.length})
            </h3>
            <SearchFilterInput
              value={roadmapSearch}
              onChange={setRoadmapSearch}
              placeholder="Search roadmaps..."
            />
            <div className="space-y-2 max-h-[28rem] overflow-y-auto pr-1">
            {roadmaps
              .filter((rm) => {
                const q = roadmapSearch.trim().toLowerCase();
                return (
                  !q ||
                  rm.title.toLowerCase().includes(q) ||
                  (rm.target_job_or_skill || "").toLowerCase().includes(q)
                );
              })
              .map((rm) => (
              <button
                key={rm.id}
                type="button"
                onClick={() => setSelectedId(rm.id)}
                className={`w-full rounded-xl border p-3.5 text-left transition-all ${
                  activeRoadmap?.id === rm.id
                    ? "border-royal-500 bg-royal-50/70"
                    : "border-slate-100 bg-slate-50 hover:bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[10px] font-semibold uppercase text-royal-700">
                    {rm.roadmap_type.replace("_", " ")}
                  </span>
                  <span className="text-xs font-bold text-navy-900">{rm.completion_percent}%</span>
                </div>
                <p className="mt-1 text-sm font-bold text-navy-900">{rm.title}</p>
                <p className="mt-1 text-[11px] text-slate-500">
                  {rm.start_date} → {rm.target_completion_date}
                </p>
              </button>
            ))}
            </div>
          </div>

          {activeRoadmap && (
            <div className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <h3 className="font-display text-lg font-bold text-navy-900">
                    {activeRoadmap.title}
                  </h3>
                  <p className="text-xs text-slate-500">
                    Current: {activeRoadmap.learning_phase} • {activeRoadmap.estimated_duration} • Priority: {activeRoadmap.priority}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <SearchFilterInput
                    value={taskSearch}
                    onChange={setTaskSearch}
                    placeholder="Filter phases or tasks..."
                    className="w-52"
                  />
                  <span className="rounded-full bg-royal-50 px-3 py-1 text-xs font-bold text-royal-700 shrink-0">
                    {activeRoadmap.completion_percent}% Complete
                  </span>
                </div>
              </div>

              <div className="space-y-4">
                {activeRoadmap.phases
                  .map((phase) => {
                    const q = taskSearch.trim().toLowerCase();
                    if (!q) return phase;
                    const phaseHit = phase.phase_name.toLowerCase().includes(q);
                    const matchingTasks = phase.tasks.filter(
                      (t) =>
                        t.learning_topic.toLowerCase().includes(q) ||
                        (t.daily_task_description || "").toLowerCase().includes(q)
                    );
                    if (!phaseHit && matchingTasks.length === 0) return null;
                    return { ...phase, tasks: phaseHit ? phase.tasks : matchingTasks };
                  })
                  .filter(Boolean)
                  .map((phase) => (
                  <div key={phase.id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-display text-sm font-bold text-navy-900">
                          {phase.phase_name}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          Duration: {phase.estimated_duration} • Priority: {phase.priority}
                        </p>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          phase.completion_status === "completed"
                            ? "bg-emerald-100 text-emerald-700"
                            : "bg-blue-100 text-royal-700"
                        }`}
                      >
                        {phase.completion_status}
                      </span>
                    </div>

                    <div className="space-y-2">
                      {phase.tasks.map((task) => (
                        <label
                          key={task.id}
                          className="flex items-start gap-3 rounded-lg border border-slate-200 bg-white p-3 cursor-pointer hover:border-royal-300"
                        >
                          <input
                            type="checkbox"
                            checked={task.completed}
                            onChange={() => handleToggleTask(task)}
                            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-royal-600"
                          />
                          <div className="flex-1 min-w-0">
                            <p
                              className={`text-xs font-semibold ${
                                task.completed ? "line-through text-slate-400" : "text-navy-900"
                              }`}
                            >
                              {task.learning_topic}
                            </p>
                            <p className="text-[11px] text-slate-500">{task.daily_task_description}</p>
                          </div>
                          <span className="text-[10px] text-slate-400 shrink-0">
                            {task.estimated_duration}
                          </span>
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function DailyAssessmentsPanel({
  defaultRole,
  initialView = "multi_coding",
  initialCodingQuestionId = null,
  onStatsRefresh,
  onNotify,
  onError,
}) {
  const [assessmentView, setAssessmentView] = useState(
    initialCodingQuestionId
      ? "coding"
      : initialView === "coding"
      ? "multi_coding"
      : initialView
  ); // multi_coding | coding | objective
  const [codingQuestionId, setCodingQuestionId] = useState(initialCodingQuestionId);
  const [category, setCategory] = useState("daily");
  const [topic, setTopic] = useState(defaultRole || "Java");
  const [difficulty, setDifficulty] = useState("intermediate");
  const [questionCount, setQuestionCount] = useState("4");
  const [historySearch, setHistorySearch] = useState("");
  const [generating, setGenerating] = useState(false);
  const [activePackage, setActivePackage] = useState(null);
  const [answers, setAnswers] = useState({});
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [pastResults, setPastResults] = useState([]);

  const loadHistory = async () => {
    try {
      const data = await module2Api.listAssessments();
      setPastResults(data?.results || []);
    } catch {
      // Ignore silent history fetch issue
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  useEffect(() => {
    if (initialCodingQuestionId) {
      setCodingQuestionId(initialCodingQuestionId);
      setAssessmentView("coding");
    }
  }, [initialCodingQuestionId]);

  useEffect(() => {
    if (!activePackage || result) return undefined;
    const timer = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [activePackage, result]);

  const handleGenerate = async (event) => {
    event.preventDefault();
    if (generating) return;
    setGenerating(true);
    onError("");
    setResult(null);
    try {
      const pkg = await module2Api.generateAssessment({
        category,
        topic: topic.trim() || "Java",
        difficulty,
        question_count: Number(questionCount || 4),
      });
      setActivePackage(pkg);
      setAnswers({});
      setElapsedSeconds(0);
      onNotify(`Generated timed ${pkg.category} assessment: ${pkg.title}`);
    } catch (err) {
      onError(err.message || "Failed to generate assessment.");
    } finally {
      setGenerating(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!activePackage || submitting) return;
    const payloadAnswers = activePackage.questions
      .filter((q) => (answers[q.id] || "").trim())
      .map((q) => ({ question_id: q.id, answer: answers[q.id].trim() }));

    if (payloadAnswers.length === 0) {
      onError("Please answer at least one question before submitting.");
      return;
    }

    setSubmitting(true);
    onError("");
    try {
      const evaluated = await module2Api.submitAssessment({
        assessment_id: activePackage.id,
        time_taken_seconds: elapsedSeconds,
        answers: payloadAnswers,
      });
      setResult(evaluated);
      await loadHistory();
      await onStatsRefresh?.();
      onNotify(`Assessment evaluated: ${evaluated.score}/${evaluated.total_questions} (${evaluated.percentage}%).`);
    } catch (err) {
      onError(err.message || "Failed to submit assessment.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Assessment Mode Switcher */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
            <ClipboardCheck className="h-5 w-5 text-royal-600" />
            Daily Assessments &amp; Built-in Coding IDE
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Practice or take timed coding assessments in C, Python, and Java directly in CareerPilot, or complete objective &amp; aptitude sets.
          </p>
        </div>

        <div className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-slate-100 p-1 text-xs gap-1">
          <button
            type="button"
            onClick={() => setAssessmentView("multi_coding")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 font-semibold transition-all ${
              assessmentView === "multi_coding"
                ? "bg-white text-royal-700 shadow-sm"
                : "text-slate-600 hover:text-navy-900"
            }`}
          >
            <Sparkles className="h-4 w-4" />
            Coding Assessment
          </button>
          <button
            type="button"
            onClick={() => setAssessmentView("coding")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 font-semibold transition-all ${
              assessmentView === "coding"
                ? "bg-white text-royal-700 shadow-sm"
                : "text-slate-600 hover:text-navy-900"
            }`}
          >
            <Code2 className="h-4 w-4" />
            Practice IDE
          </button>
          <button
            type="button"
            onClick={() => setAssessmentView("objective")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 font-semibold transition-all ${
              assessmentView === "objective"
                ? "bg-white text-royal-700 shadow-sm"
                : "text-slate-600 hover:text-navy-900"
            }`}
          >
            <ClipboardCheck className="h-4 w-4" />
            Written &amp; Aptitude Tests
          </button>
        </div>
      </div>

      {assessmentView === "multi_coding" ? (
        <MultiQuestionAssessmentWorkspace
          onStatsRefresh={onStatsRefresh}
          onNotify={onNotify}
          onError={onError}
        />
      ) : assessmentView === "coding" ? (
        <CodingAssessmentIDE
          initialQuestionId={codingQuestionId}
          onStatsRefresh={onStatsRefresh}
          onNotify={onNotify}
          onError={onError}
        />
      ) : (
        <>
          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <h3 className="font-display text-base font-bold text-navy-900">
              Daily Assessment Agent (Objective &amp; Short Answer)
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Generate timed daily, topic, job, or skill assessments with deterministic scoring and weak-topic diagnostics.
            </p>

        <form onSubmit={handleGenerate} className="mt-5 grid gap-3 sm:grid-cols-5">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
          >
            <option value="daily">Daily Assessment</option>
            <option value="topic">Topic-wise Assessment</option>
            <option value="job">Job-Specific Assessment</option>
            <option value="skill">Skill-Based Assessment</option>
          </select>
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Topic (e.g., Java, Python, SQL)"
            className="sm:col-span-2 rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
          />
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
          >
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
          <button
            type="submit"
            disabled={generating}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-royal-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
          >
            {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            Start Assessment
          </button>
        </form>
      </div>

      {activePackage && !result && (
        <form onSubmit={handleSubmit} className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
            <div>
              <h3 className="font-display text-base font-bold text-navy-900">
                {activePackage.title}
              </h3>
              <p className="text-xs text-slate-500">{activePackage.description}</p>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-royal-50 px-3 py-1 text-xs font-semibold text-royal-700">
              <Clock className="h-3.5 w-3.5" />
              {elapsedSeconds}s elapsed ({activePackage.duration_minutes}m limit)
            </span>
          </div>

          <div className="space-y-4">
            {activePackage.questions.map((q, idx) => (
              <div key={q.id} className="rounded-xl border border-slate-200 p-4 space-y-2.5">
                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span>Question {idx + 1}</span>
                  <span className="uppercase font-semibold text-royal-700">{q.question_type}</span>
                </div>
                <p className="text-sm font-semibold text-navy-900">{q.question}</p>
                {q.options?.length > 0 ? (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {q.options.map((opt) => (
                      <label
                        key={opt}
                        className={`flex items-center gap-2 rounded-lg border p-2.5 text-xs cursor-pointer ${
                          answers[q.id] === opt
                            ? "border-royal-500 bg-royal-50 font-semibold text-navy-900"
                            : "border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        <input
                          type="radio"
                          name={`assess-q-${q.id}`}
                          value={opt}
                          checked={answers[q.id] === opt}
                          onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                        />
                        <span>{opt}</span>
                      </label>
                    ))}
                  </div>
                ) : (
                  <input
                    type="text"
                    value={answers[q.id] || ""}
                    onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                    placeholder="Enter short answer..."
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                  />
                )}
              </div>
            ))}
          </div>

            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-6 py-3 text-sm font-semibold text-white hover:shadow-glow disabled:opacity-60"
            >
              {submitting ? "Evaluating..." : "Submit Assessment"}
            </button>
          </form>
        )}

      {activePackage?.recommended_coding_questions?.length > 0 && (
        <div className="rounded-2xl border border-blue-100 bg-royal-50/60 p-5 space-y-3">
          <p className="text-xs font-bold uppercase tracking-wide text-royal-700 flex items-center gap-1.5">
            <Code2 className="h-4 w-4" />
            Recommended Hands-on Coding Challenges (Open in Built-in IDE)
          </p>
          <div className="flex flex-wrap gap-2">
            {activePackage.recommended_coding_questions.map((cq) => (
              <button
                key={cq.id}
                type="button"
                onClick={() => {
                  setCodingQuestionId(cq.id);
                  setAssessmentView("coding");
                }}
                className="rounded-xl border border-royal-200 bg-white px-3.5 py-2 text-xs font-semibold text-navy-900 hover:border-royal-500 hover:bg-royal-50"
              >
                {cq.title} ({cq.difficulty}) →
              </button>
            ))}
          </div>
        </div>
      )}

      {result && (
        <div className="rounded-2xl border border-emerald-200 bg-white p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-display text-lg font-bold text-navy-900">
                Result: {result.score}/{result.total_questions} ({result.percentage}%)
              </h3>
              <p className="text-sm text-slate-600">{result.feedback_summary}</p>
            </div>
            {result.weak_topics.length > 0 && (
              <span className="rounded-full bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-semibold text-amber-800">
                Weak Areas: {result.weak_topics.join(", ")}
              </span>
            )}
          </div>
          <div className="space-y-2.5">
            {result.question_breakdown.map((item, idx) => (
              <div
                key={idx}
                className={`rounded-xl border p-3.5 text-xs ${
                  item.is_correct ? "border-emerald-200 bg-emerald-50/50" : "border-rose-200 bg-rose-50/50"
                }`}
              >
                <p className="font-semibold text-navy-900">{item.question}</p>
                <p className="mt-1">
                  Your Answer: <strong>{item.submitted_answer}</strong> • Correct:{" "}
                  <strong>{item.correct_answer}</strong>
                </p>
                <p className="mt-1 text-slate-600">{item.explanation}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <h3 className="font-display text-base font-bold text-navy-900">
            Assessment History ({pastResults.length})
          </h3>
          {pastResults.length > 0 && (
            <SearchFilterInput
              value={historySearch}
              onChange={setHistorySearch}
              placeholder="Search history..."
              className="sm:w-56"
            />
          )}
        </div>
        <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
          {(() => {
            const q = historySearch.trim().toLowerCase();
            const filteredHist = pastResults.filter(
              (r) =>
                !q ||
                (r.topic || "").toLowerCase().includes(q) ||
                (r.category || "").toLowerCase().includes(q)
            );
            if (filteredHist.length === 0) {
              return (
                <p className="text-sm text-slate-500">
                  {pastResults.length === 0
                    ? "No evaluations recorded yet."
                    : "No assessment history items match your search."}
                </p>
              );
            }
            return filteredHist.map((r) => (
              <div
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-4 py-2.5 text-xs"
              >
                <div>
                  <span className="font-bold text-navy-900">{r.topic}</span>
                  <span className="ml-2 text-slate-500">({r.category})</span>
                </div>
                <span className="font-bold text-royal-600">
                  {r.score}/{r.total_questions} ({r.percentage}%)
                </span>
              </div>
            ));
          })()}
        </div>
      </div>
        </>
      )}
    </div>
  );
}

export function DailyQuizzesPanel({ onStatsRefresh, onNotify, onError }) {
  const [quiz, setQuiz] = useState(null);
  const [loading, setLoading] = useState(true);
  const [topic, setTopic] = useState("Java Loops");
  const [difficulty, setDifficulty] = useState("medium");
  const [answers, setAnswers] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [attemptResult, setAttemptResult] = useState(null);

  const loadDailyQuiz = async () => {
    setLoading(true);
    onError("");
    try {
      const data = await module2Api.getDailyQuiz();
      setQuiz(data);
    } catch (err) {
      onError(err.message || "Unable to load daily quiz.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDailyQuiz();
  }, []);

  const handleGenerateTopicQuiz = async (event) => {
    event.preventDefault();
    if (loading) return;
    setLoading(true);
    onError("");
    setAttemptResult(null);
    setAnswers({});
    try {
      const data = await module2Api.generateQuiz({
        topic: topic.trim() || "Java Loops",
        difficulty,
        quiz_type: "topic",
      });
      setQuiz(data);
      onNotify(`Generated non-repeating quiz on ${data.topic} (${data.difficulty}).`);
    } catch (err) {
      onError(err.message || "Unable to generate quiz.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitQuiz = async (event) => {
    event.preventDefault();
    if (!quiz || submitting) return;
    const payload = quiz.questions
      .filter((q) => (answers[q.id] || "").trim())
      .map((q) => ({ question_id: q.id, answer: answers[q.id].trim() }));
    if (payload.length === 0) {
      onError("Answer at least one quiz question before submitting.");
      return;
    }

    setSubmitting(true);
    onError("");
    try {
      const res = await module2Api.submitQuiz({ quiz_id: quiz.id, answers: payload });
      setAttemptResult(res);
      await onStatsRefresh?.();
      onNotify(`Quiz graded: ${res.score}/${res.total_questions} (${res.percentage}%).`);
    } catch (err) {
      onError(err.message || "Unable to submit quiz.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <HelpCircle className="h-5 w-5 text-royal-600" />
              Daily Quiz Agent
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Randomized daily &amp; topic quizzes (MCQs, Conceptual &amp; Output Prediction) with instant answer explanations.
            </p>
          </div>
          <form onSubmit={handleGenerateTopicQuiz} className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="Topic (e.g., Java Loops, Python, SQL)"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              New Quiz
            </button>
          </form>
        </div>
      </div>

      {loading ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Preparing your quiz...
        </div>
      ) : (
        quiz && (
          <div className="grid gap-6 lg:grid-cols-3">
            <form
              onSubmit={handleSubmitQuiz}
              className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
            >
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div>
                  <h3 className="font-display text-base font-bold text-navy-900">{quiz.title}</h3>
                  <p className="text-xs text-slate-500">
                    {quiz.questions.length} questions • Difficulty: {quiz.difficulty}
                  </p>
                </div>
              </div>

              {quiz.questions.map((q, idx) => (
                <div key={q.id} className="rounded-xl border border-slate-200 p-4 space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-slate-500">
                    <span>Q{idx + 1} • {q.topic}</span>
                    <span className="rounded-full bg-purple-50 px-2 py-0.5 font-semibold text-purple-700 uppercase">
                      {q.question_format.replace("_", " ")}
                    </span>
                  </div>
                  <p className="text-sm font-medium text-navy-900">{q.question_text}</p>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {(q.options || []).map((opt) => (
                      <label
                        key={opt}
                        className={`flex items-center gap-2 rounded-lg border p-2 text-xs cursor-pointer ${
                          answers[q.id] === opt
                            ? "border-royal-500 bg-royal-50 font-semibold"
                            : "border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        <input
                          type="radio"
                          name={`quiz-q-${q.id}`}
                          value={opt}
                          checked={answers[q.id] === opt}
                          onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                        />
                        <span>{opt}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}

              <button
                type="submit"
                disabled={submitting}
                className="rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-6 py-3 text-sm font-semibold text-white hover:shadow-glow disabled:opacity-60"
              >
                {submitting ? "Checking Answers..." : "Submit Quiz & View Explanations"}
              </button>
            </form>

            <div className="space-y-4">
              {attemptResult && (
                <div className="rounded-2xl border border-emerald-200 bg-white p-5 space-y-3">
                  <div className="flex items-center gap-2 text-emerald-700 font-display font-bold">
                    <CheckCircle2 className="h-5 w-5" />
                    Score: {attemptResult.score}/{attemptResult.total_questions} ({attemptResult.percentage}%)
                  </div>
                  <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                    {attemptResult.feedback.map((fb, idx) => (
                      <div
                        key={idx}
                        className={`rounded-xl border p-3 text-xs ${
                          fb.is_correct ? "border-emerald-200 bg-emerald-50/50" : "border-rose-200 bg-rose-50/50"
                        }`}
                      >
                        <p className="font-semibold text-navy-900">Q{idx + 1}: {fb.is_correct ? "Correct" : "Review"}</p>
                        <p className="mt-0.5 text-slate-700">Correct: {fb.correct_answer}</p>
                        <p className="mt-1 text-slate-600">{fb.explanation}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <h3 className="font-display text-sm font-bold text-navy-900">
                  Recent Quiz History
                </h3>
                <ul className="mt-3 space-y-2">
                  {(quiz.recent_attempts || []).length === 0 ? (
                    <li className="text-xs text-slate-500">No quiz attempts submitted yet.</li>
                  ) : (
                    quiz.recent_attempts.map((a) => (
                      <li
                        key={a.id}
                        className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs"
                      >
                        <span>Quiz #{a.quiz_id}</span>
                        <span className="font-bold text-royal-600">
                          {a.score}/{a.total_questions} ({a.percentage}%)
                        </span>
                      </li>
                    ))
                  )}
                </ul>
              </div>
            </div>
          </div>
        )
      )}
    </div>
  );
}
