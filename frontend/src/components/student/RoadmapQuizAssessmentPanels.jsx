import React, { Suspense, lazy, useEffect, useState } from "react";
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

const CodingAssessmentIDE = lazy(() =>
  import("./CodingAssessmentIDE").then((m) => ({ default: m.CodingAssessmentIDE }))
);
const MultiQuestionAssessmentWorkspace = lazy(() =>
  import("./coding/MultiQuestionAssessmentWorkspace").then((m) => ({
    default: m.MultiQuestionAssessmentWorkspace,
  }))
);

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
  const [assessmentCtx, setAssessmentCtx] = useState(null);
  const [assessmentView, setAssessmentView] = useState(
    initialCodingQuestionId
      ? "coding"
      : "objective"
  ); // objective (Branch Practicals) | multi_coding | coding
  const [codingQuestionId, setCodingQuestionId] = useState(initialCodingQuestionId);
  const [category, setCategory] = useState("practical");
  const [selectedBranch, setSelectedBranch] = useState("");
  const [selectedSubject, setSelectedSubject] = useState("");
  const [answerFormat, setAnswerFormat] = useState("");
  const [topic, setTopic] = useState(defaultRole || "");
  const [difficulty, setDifficulty] = useState("intermediate");
  const [questionCount, setQuestionCount] = useState("4");
  const [historySearch, setHistorySearch] = useState("");
  const [generating, setGenerating] = useState(false);
  const [activePackage, setActivePackage] = useState(null);
  const [availableAssessments, setAvailableAssessments] = useState([]);
  const [answers, setAnswers] = useState({});
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [pastResults, setPastResults] = useState([]);

  const loadHistory = async () => {
    try {
      const [data, ctxRes] = await Promise.all([
        module2Api.listAssessments(),
        module2Api.getAssessmentContext().catch(() => null),
      ]);
      setPastResults(data?.results || []);
      setAvailableAssessments(data?.assessments || []);
      if (ctxRes?.profile) {
        setAssessmentCtx(ctxRes);
        setSelectedBranch((prev) => prev || ctxRes.profile.effective_branch || "");
        setTopic((prev) => prev || ctxRes.profile.target_job_role || "");
        if (!initialCodingQuestionId) {
          setAssessmentView(ctxRes.profile.programming_required && initialView === "coding" ? "multi_coding" : "objective");
        }
      }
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

  const branchSubjects =
    (assessmentCtx?.branches || []).find((b) => b.code === selectedBranch)?.practical_subjects ||
    assessmentCtx?.profile?.practical_subjects ||
    [];

  const programmingRelevant = Boolean(assessmentCtx?.profile?.programming_required);

  const handleGenerate = async (event) => {
    event.preventDefault();
    if (generating) return;
    setGenerating(true);
    onError("");
    setResult(null);
    try {
      const pkg = await module2Api.generateAssessment({
        category,
        branch_code: selectedBranch || undefined,
        subject: selectedSubject || undefined,
        topic: topic.trim() || undefined,
        difficulty,
        answer_format: answerFormat || undefined,
        question_count: Number(questionCount || 4),
      });
      setActivePackage(pkg);
      setAnswers({});
      setElapsedSeconds(0);
      onNotify(`Generated branch-aware ${pkg.category} assessment: ${pkg.title}`);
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
      onNotify(
        `Evaluated: ${evaluated.obtained_marks ?? evaluated.score}/${evaluated.max_marks ?? evaluated.total_questions} marks (${evaluated.percentage}%).`
      );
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
            Practical Assessments &amp; Built-in Coding IDE
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Application-oriented Numerical, Written Technical &amp; Coding assessments personalized to your branch and career goal.
          </p>
        </div>

        <div className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-slate-100 p-1 text-xs gap-1">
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
            Practical Assessments
          </button>
          {(programmingRelevant || assessmentView === "multi_coding" || assessmentView === "coding") && (
            <>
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
            </>
          )}
          {!programmingRelevant && assessmentView === "objective" && (
            <button
              type="button"
              onClick={() => setAssessmentView("multi_coding")}
              className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 font-medium text-slate-500 hover:text-navy-900"
              title="Optional cross-branch coding exploration"
            >
              <Code2 className="h-3.5 w-3.5" />
              Explore Coding IDE
            </button>
          )}
        </div>
      </div>

      {assessmentView === "multi_coding" ? (
        <Suspense
          fallback={
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              Loading Coding Assessment IDE...
            </div>
          }
        >
          <MultiQuestionAssessmentWorkspace
            onStatsRefresh={onStatsRefresh}
            onNotify={onNotify}
            onError={onError}
          />
        </Suspense>
      ) : assessmentView === "coding" ? (
        <Suspense
          fallback={
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              Loading Practice IDE...
            </div>
          }
        >
          <CodingAssessmentIDE
            initialQuestionId={codingQuestionId}
            onStatsRefresh={onStatsRefresh}
            onNotify={onNotify}
            onError={onError}
          />
        </Suspense>
      ) : (
        <>
          {assessmentCtx?.profile && (
            <div className={`rounded-2xl border p-4 text-xs flex flex-wrap items-center justify-between gap-3 ${
              assessmentCtx.profile.profile_incomplete
                ? "border-amber-200 bg-amber-50/70 text-amber-900"
                : "border-blue-100 bg-royal-50/60 text-navy-900"
            }`}>
              <div className="space-y-1">
                <p className="font-semibold">
                  Branch Track: <span className="text-royal-700">{assessmentCtx.profile.branch_name} ({assessmentCtx.profile.effective_branch})</span>
                  {assessmentCtx.profile.target_job_role && (
                    <> • Target Role: <span className="text-navy-900">{assessmentCtx.profile.target_job_role}</span></>
                  )}
                  {assessmentCtx.profile.cross_branch_career && (
                    <span className="ml-2 rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-800">
                      Cross-Branch Goal Track
                    </span>
                  )}
                </p>
                <p className="text-slate-600">
                  {assessmentCtx.profile.profile_completion_prompt || assessmentCtx.profile.programming_reason}
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(assessmentCtx.profile.recommended_answer_formats || []).map((fmt) => (
                  <span key={fmt} className="rounded-full bg-white border border-slate-200 px-2.5 py-0.5 font-semibold uppercase text-[10px] text-navy-900">
                    {fmt}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <h3 className="font-display text-base font-bold text-navy-900">
              Generate Branch-Wise Practical Assessment
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Evaluates engineering calculations (numerical with configurable tolerance), written technical reasoning, and domain problems.
            </p>

        <form onSubmit={handleGenerate} className="mt-5 grid gap-3 sm:grid-cols-6">
          <select
            value={selectedBranch}
            onChange={(e) => {
              setSelectedBranch(e.target.value);
              setSelectedSubject("");
            }}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-semibold"
          >
            <option value="">Auto (Profile Track)</option>
            {(assessmentCtx?.branches || []).map((b) => (
              <option key={b.code} value={b.code}>{b.code} — {b.name}</option>
            ))}
            <option value="COMMON">Foundation / General</option>
          </select>
          <select
            value={selectedSubject}
            onChange={(e) => setSelectedSubject(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs"
          >
            <option value="">All Branch Subjects</option>
            {branchSubjects.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            value={answerFormat}
            onChange={(e) => setAnswerFormat(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs"
          >
            <option value="">Mixed Practical Formats</option>
            <option value="numerical">Numerical Problems</option>
            <option value="written">Written Technical Answers</option>
          </select>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs"
          >
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
          <select
            value={questionCount}
            onChange={(e) => setQuestionCount(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs"
          >
            <option value="3">3 Questions</option>
            <option value="4">4 Questions</option>
            <option value="5">5 Questions</option>
          </select>
          <button
            type="submit"
            disabled={generating}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-royal-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
          >
            {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            Start Practical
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
              <p className="text-xs text-slate-500">
                {activePackage.description} • Total Marks: {activePackage.total_marks || activePackage.questions.length * 5}
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-royal-50 px-3 py-1 text-xs font-semibold text-royal-700">
              <Clock className="h-3.5 w-3.5" />
              {elapsedSeconds}s elapsed ({activePackage.duration_minutes}m limit)
            </span>
          </div>

          <div className="space-y-4">
            {activePackage.questions.map((q, idx) => {
              const fmt = (q.answer_format || q.question_type || "mcq").toLowerCase();
              const curVal = answers[q.id] || "";
              return (
                <div key={q.id} className="rounded-xl border border-slate-200 p-4 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
                    <span>
                      Question {idx + 1}
                      {q.subject ? ` • ${q.subject}` : ""}
                      {q.topic ? ` (${q.topic})` : ""}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-slate-100 px-2 py-0.5 uppercase font-semibold text-royal-700">
                        {fmt}
                      </span>
                      <span className="font-semibold text-navy-900">{q.marks || 5} marks</span>
                    </div>
                  </div>
                  <p className="text-sm font-semibold text-navy-900">{q.question}</p>

                  {fmt === "numerical" ? (
                    <div className="flex items-center gap-2 max-w-sm">
                      <input
                        type="text"
                        inputMode="decimal"
                        value={curVal}
                        onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                        placeholder="Enter numerical answer (integer or decimal)..."
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                      />
                      {q.unit && (
                        <span className="shrink-0 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-navy-900">
                          {q.unit}
                        </span>
                      )}
                    </div>
                  ) : fmt === "written" ? (
                    <div className="space-y-1">
                      <textarea
                        rows={4}
                        value={curVal}
                        onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                        placeholder="Write your technical analysis and justification..."
                        maxLength={q.max_length || 2000}
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm"
                      />
                      <p className="text-[11px] text-slate-500">
                        Length: {curVal.length} chars
                        {q.min_length ? ` (min ${q.min_length}` : ""}
                        {q.max_length ? `, max ${q.max_length})` : q.min_length ? ")" : ""}
                      </p>
                    </div>
                  ) : q.options?.length > 0 ? (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {q.options.map((opt) => (
                        <label
                          key={opt}
                          className={`flex items-center gap-2 rounded-lg border p-2.5 text-xs cursor-pointer ${
                            curVal === opt
                              ? "border-royal-500 bg-royal-50 font-semibold text-navy-900"
                              : "border-slate-200 hover:bg-slate-50"
                          }`}
                        >
                          <input
                            type="radio"
                            name={`assess-q-${q.id}`}
                            value={opt}
                            checked={curVal === opt}
                            onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                          />
                          <span>{opt}</span>
                        </label>
                      ))}
                    </div>
                  ) : (
                    <input
                      type="text"
                      value={curVal}
                      onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                      placeholder="Enter short answer..."
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                  )}
                </div>
              );
            })}
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-6 py-3 text-sm font-semibold text-white hover:shadow-glow disabled:opacity-60"
          >
            {submitting ? "Evaluating..." : "Submit Practical Assessment"}
          </button>
        </form>
      )}

      {programmingRelevant && activePackage?.recommended_coding_questions?.length > 0 && (
        <div className="rounded-2xl border border-blue-100 bg-royal-50/60 p-5 space-y-3">
          <p className="text-xs font-bold uppercase tracking-wide text-royal-700 flex items-center gap-1.5">
            <Code2 className="h-4 w-4" />
            Recommended Hands-on Coding Challenges (Career-Matched)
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
                Marks: {result.obtained_marks ?? result.score}/{result.max_marks ?? result.total_questions} ({result.percentage}%)
              </h3>
              <p className="text-sm text-slate-600">{result.feedback_summary}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {result.needs_review && (
                <span className="rounded-full bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-semibold text-amber-800">
                  Written Response Queued for Admin Review
                </span>
              )}
              {result.weak_topics.length > 0 && (
                <span className="rounded-full bg-rose-50 border border-rose-200 px-3 py-1 text-xs font-semibold text-rose-800">
                  Focus Areas: {result.weak_topics.join(", ")}
                </span>
              )}
            </div>
          </div>
          <div className="space-y-2.5">
            {result.question_breakdown.map((item, idx) => (
              <div
                key={idx}
                className={`rounded-xl border p-3.5 text-xs ${
                  item.evaluation_status === "needs_review"
                    ? "border-amber-200 bg-amber-50/50"
                    : item.is_correct
                    ? "border-emerald-200 bg-emerald-50/50"
                    : "border-rose-200 bg-rose-50/50"
                }`}
              >
                <div className="flex justify-between gap-2 font-semibold text-navy-900">
                  <span>{item.question}</span>
                  <span className="shrink-0">{item.marks_awarded}/{item.max_marks} marks</span>
                </div>
                <p className="mt-1">
                  Your Answer: <strong>{item.submitted_answer}</strong>{" "}
                  {item.expected_numeric !== null && item.expected_numeric !== undefined ? (
                    <>• Expected: <strong>{item.expected_numeric} {item.unit || ""} (±{item.tolerance ?? 0.05})</strong></>
                  ) : (
                    <>• Key Reference: <strong>{item.correct_answer}</strong></>
                  )}
                </p>
                {item.feedback && <p className="mt-1 font-medium text-royal-700">{item.feedback}</p>}
                <p className="mt-1 text-slate-600">{item.explanation}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {availableAssessments.length > 0 && !activePackage && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
          <h3 className="font-display text-sm font-bold text-navy-900">
            Recent &amp; Published Practical Sets ({availableAssessments.length})
          </h3>
          <div className="grid gap-2 sm:grid-cols-2">
            {availableAssessments.slice(0, 6).map((a) => (
              <button
                key={a.id}
                type="button"
                onClick={() => {
                  setActivePackage(a);
                  setAnswers({});
                  setResult(null);
                  setElapsedSeconds(0);
                }}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-left text-xs hover:border-royal-400 hover:bg-royal-50/40"
              >
                <p className="font-bold text-navy-900 truncate">{a.title}</p>
                <p className="mt-0.5 text-slate-500">
                  {a.questions?.length || 0} Qs • {a.duration_minutes}m • {a.difficulty}
                </p>
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <h3 className="font-display text-base font-bold text-navy-900">
            Practical Assessment History ({pastResults.length})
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
                (r.category || "").toLowerCase().includes(q) ||
                (r.subject || "").toLowerCase().includes(q)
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
                  <span className="ml-2 text-slate-500">
                    ({r.branch_code || r.category}{r.subject ? ` • ${r.subject}` : ""})
                  </span>
                </div>
                <span className="font-bold text-royal-600">
                  {r.obtained_marks ?? r.score}/{r.max_marks ?? r.total_questions} ({r.percentage}%)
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
  const [ctxInfo, setCtxInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [quizCategory, setQuizCategory] = useState("branch"); // branch | common
  const [branchCode, setBranchCode] = useState("");
  const [subject, setSubject] = useState("");
  const [topic, setTopic] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [questionCount, setQuestionCount] = useState("8");
  const [answers, setAnswers] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [attemptResult, setAttemptResult] = useState(null);

  const loadDailyQuiz = async () => {
    setLoading(true);
    onError("");
    try {
      const [data, ctxRes] = await Promise.all([
        module2Api.getDailyQuiz(),
        module2Api.getAssessmentContext().catch(() => null),
      ]);
      setQuiz(data);
      if (ctxRes?.profile) {
        setCtxInfo(ctxRes);
        const effBranch = ctxRes.profile.effective_branch || "COMMON";
        setBranchCode(effBranch === "COMMON" ? "CSE" : effBranch);
        setQuizCategory(effBranch === "COMMON" ? "common" : "branch");
      }
    } catch (err) {
      onError(err.message || "Unable to load daily quiz.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDailyQuiz();
  }, []);

  const subjectOptions =
    quizCategory === "common"
      ? ctxInfo?.profile?.common_quiz_subjects || []
      : (ctxInfo?.branches || []).find((b) => b.code === branchCode)?.quiz_subjects ||
        ctxInfo?.profile?.quiz_subjects ||
        [];

  const handleGenerateTopicQuiz = async (event) => {
    event.preventDefault();
    if (loading) return;
    setLoading(true);
    onError("");
    setAttemptResult(null);
    setAnswers({});
    try {
      const data = await module2Api.generateQuiz({
        category: quizCategory,
        branch_code: quizCategory === "common" ? "COMMON" : branchCode || undefined,
        subject: subject || undefined,
        topic: topic.trim() || subject || undefined,
        difficulty,
        quiz_type: "topic",
        question_count: Number(questionCount || 8),
      });
      setQuiz(data);
      onNotify(`Generated non-repeating ${data.category} quiz on ${data.topic} (${data.difficulty}).`);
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
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <HelpCircle className="h-5 w-5 text-royal-600" />
              Daily Quizzes (MCQ Knowledge Check)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Branch-specific engineering concept quizzes &amp; common placement aptitude/verbal MCQs with instant explanations.
            </p>
          </div>
          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1 text-xs">
            <button
              type="button"
              onClick={() => {
                setQuizCategory("branch");
                setSubject("");
              }}
              className={`rounded-lg px-3 py-1.5 font-semibold ${
                quizCategory === "branch" ? "bg-white text-royal-700 shadow-sm" : "text-slate-600"
              }`}
            >
              Branch-Specific
            </button>
            <button
              type="button"
              onClick={() => {
                setQuizCategory("common");
                setSubject("");
              }}
              className={`rounded-lg px-3 py-1.5 font-semibold ${
                quizCategory === "common" ? "bg-white text-royal-700 shadow-sm" : "text-slate-600"
              }`}
            >
              Common Career &amp; Aptitude
            </button>
          </div>
        </div>

        <form onSubmit={handleGenerateTopicQuiz} className="grid gap-2.5 sm:grid-cols-6 items-center">
          {quizCategory === "branch" && (
            <select
              value={branchCode}
              onChange={(e) => {
                setBranchCode(e.target.value);
                setSubject("");
              }}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold"
            >
              {(ctxInfo?.branches || []).map((b) => (
                <option key={b.code} value={b.code}>{b.code} — {b.name}</option>
              ))}
            </select>
          )}
          <select
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            className={`${quizCategory === "common" ? "sm:col-span-2" : ""} rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs`}
          >
            <option value="">All {quizCategory === "common" ? "Common" : branchCode || "Branch"} Subjects</option>
            {subjectOptions.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Custom Topic (optional)"
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
          >
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <select
            value={questionCount}
            onChange={(e) => setQuestionCount(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
          >
            <option value="5">5 MCQs</option>
            <option value="8">8 MCQs</option>
          </select>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            New Quiz
          </button>
        </form>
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
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <h3 className="font-display text-base font-bold text-navy-900">{quiz.title}</h3>
                  <p className="text-xs text-slate-500">
                    {quiz.questions.length} MCQs • Category: {quiz.category || "branch"}
                    {quiz.branch_code ? ` (${quiz.branch_code})` : ""} • Difficulty: {quiz.difficulty}
                  </p>
                </div>
              </div>

              {quiz.questions.map((q, idx) => (
                <div key={q.id} className="rounded-xl border border-slate-200 p-4 space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-slate-500">
                    <span>Q{idx + 1} • {q.subject || q.topic}</span>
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
                  <p className="text-xs text-slate-600">
                    Correct: {attemptResult.correct_count ?? attemptResult.score} • Incorrect: {attemptResult.incorrect_count ?? 0}
                  </p>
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
                        <span>
                          {a.subject || `Quiz #${a.quiz_id}`}
                          {a.category ? ` (${a.category})` : ""}
                        </span>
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
