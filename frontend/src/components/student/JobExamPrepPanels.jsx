import React, { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  Compass,
  ExternalLink,
  Filter,
  GraduationCap,
  HelpCircle,
  History,
  Loader2,
  Search,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { module2Api } from "../../services/api";

const BRANCH_OPTIONS = ["", "CSE", "IT", "ECE", "EEE", "ME", "CE", "AIML"];

function VerifiedResourcesSection({
  title = "Verified Learning Resources",
  defaultBranch = "",
  contextRole = "",
  contextExam = "",
  mode = "job", // "job" | "exam"
}) {
  const [branchFilter, setBranchFilter] = useState(defaultBranch || "");
  const [topicQuery, setTopicQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [difficultyFilter, setDifficultyFilter] = useState("all");
  const [matchContextOnly, setMatchContextOnly] = useState(false);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setBranchFilter(defaultBranch || "");
  }, [defaultBranch]);

  const fetchResources = useCallback(async () => {
    setLoading(true);
    try {
      const params = {
        ...(branchFilter ? { branch: branchFilter } : {}),
        ...(topicQuery.trim() ? { topic: topicQuery.trim() } : {}),
        ...(typeFilter !== "all" ? { resource_type: typeFilter } : {}),
        ...(difficultyFilter !== "all" ? { difficulty: difficultyFilter } : {}),
        ...(matchContextOnly && contextRole ? { role: contextRole } : {}),
        ...(matchContextOnly && contextExam ? { exam: contextExam } : {}),
      };
      const fetcher =
        mode === "exam" ? module2Api.getExamPrepResources : module2Api.getJobPrepResources;
      const res = await fetcher(params);
      setItems(res?.resources || []);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [branchFilter, topicQuery, typeFilter, difficultyFilter, matchContextOnly, contextRole, contextExam, mode]);

  useEffect(() => {
    fetchResources();
  }, [fetchResources]);

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-royal-600" />
            {title} ({items.length})
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Official documentation and academic references prioritized by your branch, target role, and examination.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={topicQuery}
              onChange={(e) => setTopicQuery(e.target.value)}
              placeholder="Filter topic..."
              className="rounded-xl border border-slate-200 pl-8 pr-3 py-1.5 text-xs focus:border-royal-500 focus:outline-none"
            />
          </div>
          <select
            value={branchFilter}
            onChange={(e) => setBranchFilter(e.target.value)}
            aria-label="Filter resources by branch"
            className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="">All Branches</option>
            {BRANCH_OPTIONS.filter(Boolean).map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            aria-label="Filter resources by type"
            className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="all">All Types</option>
            <option value="documentation">Documentation</option>
            <option value="course">Course</option>
            <option value="official_exam">Official Exam</option>
            <option value="article">Article</option>
          </select>
          <select
            value={difficultyFilter}
            onChange={(e) => setDifficultyFilter(e.target.value)}
            aria-label="Filter resources by difficulty"
            className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="all">All Levels</option>
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
          {(contextRole || contextExam) && (
            <label className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={matchContextOnly}
                onChange={(e) => setMatchContextOnly(e.target.checked)}
                className="rounded border-slate-300 text-royal-600"
              />
              Match Active {contextExam ? "Exam" : "Role"}
            </label>
          )}
        </div>
      </div>

      {loading ? (
        <div className="py-6 text-center text-xs text-slate-500 flex items-center justify-center gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-royal-600" />
          Loading verified learning resources...
        </div>
      ) : items.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-5 text-center text-xs text-slate-500">
          No resources match the selected filters. Try switching Branch to All Branches or clearing the topic filter.
        </p>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {items.slice(0, 12).map((res) => (
            <div
              key={res.id}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 flex flex-col justify-between gap-2.5"
            >
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                    <ShieldCheck className="h-3 w-3" />
                    {res.verification_status}
                  </span>
                  <div className="flex items-center gap-1.5 text-[10px]">
                    <span className="rounded-md bg-white border border-slate-200 px-1.5 py-0.5 font-semibold text-navy-900">
                      {res.related_branch}
                    </span>
                    <span className="rounded-md bg-royal-50 px-1.5 py-0.5 font-semibold text-royal-700 capitalize">
                      {res.resource_type.replace("_", " ")} • {res.difficulty}
                    </span>
                  </div>
                </div>
                <p className="font-display text-sm font-bold text-navy-900">{res.title}</p>
                <p className="text-xs text-slate-600">{res.description}</p>
                <p className="text-[11px] text-slate-500">
                  <strong>Topic:</strong> {res.topic} • <strong>Source:</strong> {res.provider}
                  {res.related_role ? ` • Role: ${res.related_role}` : ""}
                  {res.related_exam ? ` • Exam: ${res.related_exam}` : ""}
                </p>
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-slate-200/70 text-[11px]">
                <span className="text-slate-400">
                  {res.last_verified_at
                    ? `Verified ${new Date(res.last_verified_at).toLocaleDateString()}`
                    : "Verified catalog link"}
                </span>
                <a
                  href={res.url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-royal-600 hover:underline"
                >
                  Open Resource <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function JobPreparationPanel({
  jobs,
  defaultRole,
  profileDepartment,
  onGoalUpdated,
  onNotify,
  onError,
}) {
  const [personalizedRoles, setPersonalizedRoles] = useState([]);
  const [studentBranch, setStudentBranch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [showCrossBranch, setShowCrossBranch] = useState(true);
  const [roleSearch, setRoleSearch] = useState("");
  const [selectedJobId, setSelectedJobId] = useState(null);
  const [activeJobDetail, setActiveJobDetail] = useState(null);
  const [customFocus, setCustomFocus] = useState("");
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [plan, setPlan] = useState(null);
  const [pendingApproval, setPendingApproval] = useState(null);
  const [confirmingDecision, setConfirmingDecision] = useState("");

  const loadPersonalizedRoles = useCallback(async () => {
    try {
      const res = await module2Api.getJobPrepRoles();
      setPersonalizedRoles(res?.roles || []);
      setStudentBranch(res?.student_branch || "");
    } catch {
      setPersonalizedRoles([]);
    }
  }, []);

  useEffect(() => {
    loadPersonalizedRoles();
  }, [loadPersonalizedRoles, profileDepartment, defaultRole]);

  const rolePool = personalizedRoles.length > 0 ? personalizedRoles : jobs || [];
  const categories = ["All", ...Array.from(new Set(rolePool.map((j) => j.category)))];

  const filteredJobs = rolePool.filter((j) => {
    if (!showCrossBranch && j.is_cross_branch && !j.is_target_role) return false;
    if (categoryFilter !== "All" && j.category !== categoryFilter) return false;
    if (roleSearch.trim()) {
      const q = roleSearch.trim().toLowerCase();
      if (
        !j.title.toLowerCase().includes(q) &&
        !j.category.toLowerCase().includes(q) &&
        !(j.overview || "").toLowerCase().includes(q)
      ) {
        return false;
      }
    }
    return true;
  });

  const activeJobSummary =
    filteredJobs.find((j) => j.id === selectedJobId) ||
    rolePool.find((j) => j.title.toLowerCase() === (defaultRole || "").toLowerCase()) ||
    filteredJobs[0] ||
    null;

  useEffect(() => {
    let cancelled = false;
    const fetchJobDetail = async () => {
      if (!activeJobSummary?.id) {
        setActiveJobDetail(null);
        return;
      }
      // Always load full JobRoleOut (required_skills, technical_interview_topics, aptitude, coding, communication)
      try {
        const detail = await module2Api.getJob(activeJobSummary.id);
        if (!cancelled) setActiveJobDetail(detail);
      } catch {
        if (!cancelled) setActiveJobDetail(activeJobSummary);
      }
    };
    fetchJobDetail();
    return () => {
      cancelled = true;
    };
  }, [activeJobSummary?.id]);

  const activeJob = activeJobDetail || activeJobSummary;

  const handlePrepare = async () => {
    if (!activeJob || loadingPlan || confirmingDecision) return;
    setLoadingPlan(true);
    setPendingApproval(null);
    onError("");
    try {
      const result = await module2Api.prepareJob({
        job_role_id: activeJob.id,
        custom_focus: customFocus.trim() || undefined,
      });
      setPlan(result);
      if (result.execution_mode === "approval_required" && result.pending_approval) {
        setPendingApproval(result.pending_approval);
        onNotify(
          `Confirmation required before updating your saved career goal to ${
            result.pending_approval?.proposed_arguments?.target_role || activeJob.title
          }.`
        );
      } else {
        if (result.agent_telemetry?.goal_updated) {
          onGoalUpdated?.(result.job_role?.title || activeJob.title);
        }
        onNotify(`Job Preparation Agent generated readiness plan for ${activeJob.title}.`);
      }
    } catch (err) {
      onError(err.message || "Failed to run Job Preparation Agent.");
    } finally {
      setLoadingPlan(false);
    }
  };

  const handleApprovalDecision = async (decision) => {
    if (!pendingApproval?.approval_token || confirmingDecision) return;
    setConfirmingDecision(decision);
    onError("");
    try {
      const outcome = await module2Api.confirmAgentApproval({
        approval_token: pendingApproval.approval_token,
        decision,
      });
      setPendingApproval(null);
      if (outcome.approval_status === "completed" && outcome.result) {
        setPlan(outcome.result);
        const updatedRole = outcome.result.job_role?.title || activeJob?.title;
        if (outcome.goal_updated && updatedRole) {
          onGoalUpdated?.(updatedRole);
        }
        onNotify(`Career goal updated to ${updatedRole} and preparation plan resumed.`);
      } else if (outcome.approval_status === "rejected") {
        onNotify("Career goal update cancelled. Your existing target career was preserved.");
      }
    } catch (err) {
      onError(err.message || "Failed to process approval confirmation.");
    } finally {
      setConfirmingDecision("");
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <Briefcase className="h-5 w-5 text-royal-600" />
              Job Preparation Agent ({rolePool.length} Roles)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {studentBranch
                ? `Prioritized for ${studentBranch} & your target career (${defaultRole || "Explore all"}). Toggle filters to explore outside your branch anytime.`
                : "Personalized across Software, Data, ECE, EEE, Mechanical, and Civil careers with interview plans."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={roleSearch}
                onChange={(e) => setRoleSearch(e.target.value)}
                placeholder="Search roles..."
                className="rounded-xl border border-slate-200 pl-8 pr-3 py-1.5 text-xs focus:border-royal-500 focus:outline-none"
              />
            </div>
            <label className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={showCrossBranch}
                onChange={(e) => setShowCrossBranch(e.target.checked)}
                className="rounded border-slate-300 text-royal-600"
              />
              Explore Outside Branch
            </label>
          </div>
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

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 max-h-96 overflow-y-auto pr-1">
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
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-royal-700">
                    {job.category}
                  </span>
                  <div className="flex items-center gap-1">
                    {job.is_target_role && (
                      <span className="rounded-full bg-royal-600 px-2 py-0.5 text-[10px] font-bold text-white">
                        Target
                      </span>
                    )}
                    {typeof job.skill_match_percent === "number" && (
                      <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                        {job.skill_match_percent}%
                      </span>
                    )}
                  </div>
                </div>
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
                {(activeJob.required_skills || []).map((req, idx) => (
                  <span
                    key={typeof req === "string" ? `${req}-${idx}` : req.skill}
                    className="rounded-lg border border-blue-100 bg-blue-50/60 px-2.5 py-1 text-xs font-medium text-navy-900"
                  >
                    {typeof req === "string" ? req : `${req.skill} (Lvl ${req.required_level}/5)`}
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
                <p className="font-semibold text-navy-900">Coding / Practical Requirements</p>
                <p className="mt-1 text-slate-600">{activeJob.coding_requirements}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <p className="font-semibold text-navy-900">Aptitude Topics</p>
                <p className="mt-1 text-slate-600">{(activeJob.aptitude_topics || []).join(", ")}</p>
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
                placeholder="Optional focus (e.g., technical interview drills, system design)"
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

                {pendingApproval && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50/90 p-4 space-y-3 text-sm">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-xs font-bold uppercase tracking-wide text-amber-800 flex items-center gap-1.5">
                          <ShieldCheck className="h-4 w-4 text-amber-700" />
                          {pendingApproval.action_label || "Confirm Career Goal Update"}
                        </p>
                        <p className="mt-1 text-xs text-amber-900">
                          Review this single-use change before CareerPilot updates your saved profile goal.
                        </p>
                      </div>
                      {pendingApproval.expires_at && (
                        <span className="inline-flex items-center gap-1 rounded-lg bg-white px-2 py-1 text-[11px] font-medium text-amber-800 border border-amber-200">
                          <History className="h-3 w-3" />
                          Expires {new Date(pendingApproval.expires_at).toLocaleTimeString()}
                        </span>
                      )}
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                      <div className="rounded-lg border border-amber-200/80 bg-white px-3 py-2">
                        <span className="block font-semibold text-slate-500">Current Saved Goal</span>
                        <span className="mt-0.5 block font-semibold text-navy-900">
                          {pendingApproval.current_arguments?.target_role || "Not set"}
                        </span>
                      </div>
                      <div className="rounded-lg border border-amber-200/80 bg-white px-3 py-2">
                        <span className="block font-semibold text-slate-500">Proposed New Goal</span>
                        <span className="mt-0.5 block font-semibold text-royal-700">
                          {pendingApproval.proposed_arguments?.target_role || activeJob?.title}
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <button
                        type="button"
                        disabled={Boolean(confirmingDecision)}
                        onClick={() => handleApprovalDecision("approve")}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-royal-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
                      >
                        {confirmingDecision === "approve" ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        )}
                        Confirm Goal Update
                      </button>
                      <button
                        type="button"
                        disabled={Boolean(confirmingDecision)}
                        onClick={() => handleApprovalDecision("reject")}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                      >
                        {confirmingDecision === "reject" ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : null}
                        Reject / Keep Current
                      </button>
                    </div>
                  </div>
                )}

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

      <VerifiedResourcesSection
        title="Verified Job Preparation Resources"
        defaultBranch={studentBranch}
        contextRole={activeJob?.title || ""}
        mode="job"
      />
    </div>
  );
}

export function ExamPreparationPanel({
  exams,
  profileDepartment,
  onOpenCodingIde,
  onNotify,
  onError,
}) {
  const [overview, setOverview] = useState(null);
  const [categoryFilter, setCategoryFilter] = useState("Recommended");
  const [examSearch, setExamSearch] = useState("");
  const [selectedExamId, setSelectedExamId] = useState(null);
  const [weakInput, setWeakInput] = useState("");
  const [hoursPerDay, setHoursPerDay] = useState("2");
  const [loading, setLoading] = useState(false);
  const [prepPlan, setPrepPlan] = useState(null);
  const [selectedAnswers, setSelectedAnswers] = useState({});

  const loadExamOverview = useCallback(async () => {
    try {
      const res = await module2Api.getExamPrepOverview();
      setOverview(res);
      if (res?.recommended_gate_paper?.id) {
        setSelectedExamId((prev) => prev || res.recommended_gate_paper.id);
      } else if (res?.exams?.length) {
        setSelectedExamId((prev) => prev || res.exams[0].id);
      }
    } catch {
      // Fallback to parent exams prop
    }
  }, []);

  useEffect(() => {
    loadExamOverview();
  }, [loadExamOverview, profileDepartment]);

  const examList = overview?.exams || exams || [];
  const studentBranch = overview?.student_branch || "";
  const recommendedGate = overview?.recommended_gate_paper || null;

  const filteredExams = examList.filter((ex) => {
    if (categoryFilter === "Recommended") {
      if (studentBranch && !ex.is_recommended) {
        return false;
      }
    } else if (categoryFilter !== "All" && ex.category !== categoryFilter) {
      return false;
    }
    if (examSearch.trim()) {
      const q = examSearch.trim().toLowerCase();
      if (
        !ex.name.toLowerCase().includes(q) &&
        !(ex.exam_code || "").toLowerCase().includes(q) &&
        !(ex.description || "").toLowerCase().includes(q)
      ) {
        return false;
      }
    }
    return true;
  });

  const activeExam =
    examList.find((e) => e.id === selectedExamId) ||
    filteredExams[0] ||
    examList[0] ||
    null;

  const categories = [
    ...(studentBranch ? ["Recommended"] : []),
    "All",
    "GATE Papers",
    "Technical Examinations",
    "Placement Preparation",
    "Competitive Exams",
  ];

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
      loadExamOverview();
      onNotify(`Exam Preparation Agent generated study plan for ${activeExam.name}.`);
    } catch (err) {
      onError(err.message || "Failed to generate exam preparation plan.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <GraduationCap className="h-5 w-5 text-royal-600" />
              Exam Preparation Agent ({examList.length} Papers &amp; Assessments)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Covers all 30 official GATE papers, branch technical assessments, Placement Prep, GRE, and CAT.
            </p>
          </div>
          <div className="relative">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={examSearch}
              onChange={(e) => {
                setExamSearch(e.target.value);
                if (e.target.value.trim() && categoryFilter === "Recommended") {
                  setCategoryFilter("All");
                }
              }}
              placeholder="Search GATE EC, ME, CE, Placement..."
              className="rounded-xl border border-slate-200 pl-8 pr-3 py-2 text-xs focus:border-royal-500 focus:outline-none w-64"
            />
          </div>
        </div>

        {/* Detected branch & recommended GATE banner */}
        {recommendedGate && (
          <div className="rounded-xl border border-royal-200 bg-gradient-to-r from-royal-50 to-cyan-50 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-royal-700">
                Detected Academic Branch: {overview?.raw_department || studentBranch}
              </p>
              <p className="mt-0.5 text-sm font-bold text-navy-900">
                Recommended GATE Paper: {recommendedGate.name}
              </p>
              <p className="text-xs text-slate-600 mt-0.5">
                Preferred paper codes: {(overview?.preferred_gate_codes || []).join(", ")} — you can also select any other GATE paper below.
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setSelectedExamId(recommendedGate.id);
                setPrepPlan(null);
              }}
              className="shrink-0 rounded-xl bg-royal-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-royal-700"
            >
              Open Recommended GATE ({recommendedGate.exam_code})
            </button>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <Filter className="h-3.5 w-3.5 text-slate-400" />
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

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 max-h-80 overflow-y-auto pr-1">
          {filteredExams.map((ex) => {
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
                <div className="flex items-center justify-between gap-1.5">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-royal-700">
                    {ex.exam_code ? `${ex.category} • ${ex.exam_code}` : ex.category}
                  </span>
                  {ex.is_recommended && (
                    <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                      For Your Branch
                    </span>
                  )}
                </div>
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

            {(activeExam.resources || []).length > 0 && (
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-1.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                  Official Examination Portal &amp; Prep Guides
                </p>
                {activeExam.resources.map((res, i) => (
                  <a
                    key={i}
                    href={res.url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center justify-between text-xs font-semibold text-royal-600 hover:underline"
                  >
                    <span>
                      {res.title} ({res.provider})
                    </span>
                    <ExternalLink className="h-3 w-3 shrink-0" />
                  </a>
                ))}
              </div>
            )}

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
              <div className="space-y-4">
                <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
                  Configure your daily hours and weak subjects to generate a custom exam schedule and branch-specific practice set for <strong>{activeExam.name}</strong>.
                </div>

                {(overview?.prep_history || []).length > 0 && (
                  <div className="rounded-xl border border-slate-200 p-4 space-y-2">
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                      <History className="h-3.5 w-3.5 text-royal-600" />
                      Recent Exam Preparation Progress ({overview.prep_history.length})
                    </p>
                    <ul className="space-y-1.5 text-xs">
                      {overview.prep_history.slice(0, 5).map((h) => (
                        <li
                          key={h.id}
                          className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2"
                        >
                          <span className="font-semibold text-navy-900">{h.exam_name}</span>
                          <span className="text-slate-500">
                            {(h.weak_subjects || []).join(", ") || "Full Syllabus"}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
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

      <VerifiedResourcesSection
        title="Verified Exam & Branch Learning Resources"
        defaultBranch={studentBranch}
        contextExam={activeExam?.name || ""}
        mode="exam"
      />
    </div>
  );
}
