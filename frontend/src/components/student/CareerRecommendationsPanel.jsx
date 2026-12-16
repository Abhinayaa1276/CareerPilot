import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Briefcase,
  CheckCircle2,
  Compass,
  GitCompare,
  GraduationCap,
  Layers,
  Loader2,
  Map as MapIcon,
  Search,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";
import { careerRecommendationsApi, module2Api } from "../../services/api";
import { SearchFilterInput } from "../SearchFilterInput";

const STATUS_STYLE = {
  completed: "border-emerald-200 bg-emerald-50 text-emerald-700",
  learning: "border-amber-200 bg-amber-50 text-amber-800",
  not_started: "border-slate-200 bg-slate-100 text-slate-600",
};

const STATUS_LABEL = {
  completed: "Completed",
  learning: "Learning",
  not_started: "Not Started",
};

const PRIORITY_STYLE = {
  high: "bg-rose-50 text-rose-700 border-rose-200",
  medium: "bg-blue-50 text-blue-700 border-blue-200",
  low: "bg-slate-50 text-slate-600 border-slate-200",
};

export function CareerRecommendationsPanel({
  profileDepartment,
  onGoalUpdated,
  onOpenProfile,
  onOpenTab,
  onStatsRefresh,
  onNotify,
  onError,
}) {
  const [data, setData] = useState(null);
  const [rolesCatalog, setRolesCatalog] = useState([]);
  const [loading, setLoading] = useState(true);
  const [branchFilter, setBranchFilter] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedRoleDetail, setSelectedRoleDetail] = useState(null);
  const [loadingRoleDetail, setLoadingRoleDetail] = useState(false);
  const [compareIds, setCompareIds] = useState([]);
  const [comparisonResult, setComparisonResult] = useState(null);
  const [comparing, setComparing] = useState(false);
  const [actingRoleKey, setActingRoleKey] = useState("");
  const [updatingSkill, setUpdatingSkill] = useState("");
  const [skillChecklistSearch, setSkillChecklistSearch] = useState("");

  const fetchRecommendations = useCallback(
    async (opts = {}) => {
      setLoading(true);
      try {
        const activeBranch = opts.branch !== undefined ? opts.branch : branchFilter;
        const activeSearch = opts.search !== undefined ? opts.search : searchTerm;
        const [rec, catalog] = await Promise.all([
          careerRecommendationsApi.getRecommendations({
            ...(activeBranch ? { branch: activeBranch } : {}),
            ...(activeSearch ? { search: activeSearch } : {}),
            include_cross_branch: true,
          }),
          careerRecommendationsApi.listRoles({
            ...(activeBranch ? { branch: activeBranch } : {}),
            ...(activeSearch ? { search: activeSearch } : {}),
          }),
        ]);
        setData(rec);
        setRolesCatalog(catalog || []);
      } catch (err) {
        onError?.(err.message || "Unable to load career recommendations.");
      } finally {
        setLoading(false);
      }
    },
    [branchFilter, searchTerm, onError]
  );

  useEffect(() => {
    fetchRecommendations();
  }, [fetchRecommendations, profileDepartment]);

  const handleSetTargetRole = async (role) => {
    setActingRoleKey(`target-${role.id}`);
    onError?.("");
    try {
      const updated = await careerRecommendationsApi.setTargetRole({
        job_role_id: role.id,
        target_role: role.title,
        career_goal: `Become a ${role.title}`,
        preferred_domain: role.preferred_domain || role.category,
      });
      setData(updated);
      onGoalUpdated?.(role.title, role.preferred_domain || role.category);
      await onStatsRefresh?.();
      onNotify?.(`Target career role set to ${role.title}. Skills and gaps updated.`);
      if (selectedRoleDetail?.role?.id === role.id) {
        const refreshedDetail = await careerRecommendationsApi.getRoleDetails(role.id);
        setSelectedRoleDetail(refreshedDetail);
      }
    } catch (err) {
      onError?.(err.message || "Failed to update target role.");
    } finally {
      setActingRoleKey("");
    }
  };

  const handleGenerateRoadmap = async (role) => {
    setActingRoleKey(`roadmap-${role.id}`);
    onError?.("");
    try {
      await module2Api.generateRoadmap({
        roadmap_type: "job_preparation",
        target: role.title,
        duration_weeks: 8,
      });
      await onStatsRefresh?.();
      onNotify?.(`Generated personalized 8-week learning roadmap for ${role.title}.`);
      onOpenTab?.("roadmap");
    } catch (err) {
      onError?.(err.message || "Unable to generate roadmap.");
    } finally {
      setActingRoleKey("");
    }
  };

  const handleInspectRole = async (roleId) => {
    setLoadingRoleDetail(true);
    onError?.("");
    try {
      const detail = await careerRecommendationsApi.getRoleDetails(roleId);
      setSelectedRoleDetail(detail);
    } catch (err) {
      onError?.(err.message || "Unable to load role skill breakdown.");
    } finally {
      setLoadingRoleDetail(false);
    }
  };

  const handleSkillStatusChange = async (skillName, newStatus) => {
    setUpdatingSkill(skillName);
    onError?.("");
    try {
      const updated = await careerRecommendationsApi.updateSkillStatus({
        skill_name: skillName,
        status: newStatus,
      });
      setData(updated);
      if (selectedRoleDetail?.role?.id) {
        const refreshedDetail = await careerRecommendationsApi.getRoleDetails(
          selectedRoleDetail.role.id
        );
        setSelectedRoleDetail(refreshedDetail);
      }
      await onStatsRefresh?.();
      onNotify?.(`Updated "${skillName}" status to ${STATUS_LABEL[newStatus]}.`);
    } catch (err) {
      onError?.(err.message || "Failed to update skill status.");
    } finally {
      setUpdatingSkill("");
    }
  };

  const toggleCompare = (roleId) => {
    setCompareIds((prev) => {
      if (prev.includes(roleId)) return prev.filter((id) => id !== roleId);
      if (prev.length >= 3) return [...prev.slice(1), roleId];
      return [...prev, roleId];
    });
  };

  const handleCompareSelected = async () => {
    if (compareIds.length < 2) return;
    setComparing(true);
    onError?.("");
    try {
      const res = await careerRecommendationsApi.compareRoles(compareIds);
      setComparisonResult(res);
    } catch (err) {
      onError?.(err.message || "Unable to compare selected roles.");
    } finally {
      setComparing(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500 flex items-center justify-center gap-2">
        <Loader2 className="h-4 w-4 animate-spin text-royal-600" />
        Analyzing your academic branch, skills, and career goals...
      </div>
    );
  }

  const readiness = data?.career_readiness || {};
  const student = data?.student_summary || {};
  const completeness = data?.profile_completeness || {};
  const gap = data?.skill_gap_analysis || {};
  const activeRoleBreakdown = selectedRoleDetail?.categorized_skills || gap.categorized_skills || [];
  const activeRoleTitle = selectedRoleDetail?.role?.title || gap.target_role;
  const displayOpportunities =
    branchFilter || searchTerm ? rolesCatalog : data?.recommended_job_roles || [];

  return (
    <div className="space-y-6">
      {/* Profile completeness prompt */}
      {!completeness.is_complete && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/80 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-amber-950">
                Profile Completeness: {completeness.completion_percent}%
              </p>
              <p className="text-xs text-amber-800 mt-0.5">{completeness.prompt_message}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onOpenProfile?.()}
            className="shrink-0 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700"
          >
            Complete My Profile
          </button>
        </div>
      )}

      {/* Your Career Readiness Header */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-royal-50 px-3 py-1 text-[11px] font-semibold text-royal-700">
              <Sparkles className="h-3.5 w-3.5" />
              Your Career Recommendations
            </div>
            <h2 className="mt-2 font-display text-xl font-bold text-navy-900">
              {student.normalized_branch
                ? `${student.normalized_branch} Personalized Career & Skill Intelligence`
                : "Personalized Career & Skill Intelligence"}
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Degree: <strong className="text-navy-900">{student.degree || "Not set"}</strong> •
              Branch: <strong className="text-navy-900">{student.department || "Not set"}</strong> •
              Target Role:{" "}
              <strong className="text-royal-700">
                {student.target_job_role || "Not selected yet"}
              </strong>{" "}
              • Level: <strong className="text-navy-900">{student.skill_level || "Beginner"}</strong>
            </p>
          </div>

          <div className="flex items-center gap-4 rounded-2xl border border-royal-100 bg-gradient-to-r from-royal-50 to-cyan-50 px-5 py-3.5">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Career Readiness
              </p>
              <p className="font-display text-2xl font-bold text-royal-700">
                {readiness.readiness_percent ?? 0}%
              </p>
            </div>
            <div className="h-10 w-px bg-royal-200" />
            <div className="text-xs text-slate-600 space-y-0.5">
              <p>
                <strong className="text-emerald-700">{readiness.completed_skills_count ?? 0}</strong>{" "}
                Completed
              </p>
              <p>
                <strong className="text-amber-700">{readiness.learning_skills_count ?? 0}</strong>{" "}
                Learning •{" "}
                <strong className="text-rose-700">{readiness.missing_skills_count ?? 0}</strong>{" "}
                Missing
              </p>
            </div>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3.5">
            <div className="flex justify-between text-xs font-medium text-slate-600">
              <span>Target Skill Match</span>
              <span className="font-bold text-royal-700">{readiness.skill_completion_percent ?? 0}%</span>
            </div>
            <div className="mt-2 h-2 rounded-full bg-slate-200 overflow-hidden">
              <div
                className="h-full rounded-full bg-royal-600 transition-all"
                style={{ width: `${Math.min(100, readiness.skill_completion_percent || 0)}%` }}
              />
            </div>
          </div>
          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3.5">
            <div className="flex justify-between text-xs font-medium text-slate-600">
              <span>Roadmap Progress</span>
              <span className="font-bold text-cyan-700">{readiness.roadmap_completion_percent ?? 0}%</span>
            </div>
            <div className="mt-2 h-2 rounded-full bg-slate-200 overflow-hidden">
              <div
                className="h-full rounded-full bg-cyan-500 transition-all"
                style={{ width: `${Math.min(100, readiness.roadmap_completion_percent || 0)}%` }}
              />
            </div>
          </div>
          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3.5">
            <div className="flex justify-between text-xs font-medium text-slate-600">
              <span>Assessment Avg</span>
              <span className="font-bold text-purple-700">{readiness.assessment_average_percent ?? 0}%</span>
            </div>
            <div className="mt-2 h-2 rounded-full bg-slate-200 overflow-hidden">
              <div
                className="h-full rounded-full bg-purple-600 transition-all"
                style={{ width: `${Math.min(100, readiness.assessment_average_percent || 0)}%` }}
              />
            </div>
          </div>
        </div>

        <p className="rounded-xl bg-slate-50 border border-slate-200 px-4 py-2.5 text-xs text-slate-700">
          {readiness.recommendation_summary}
        </p>
      </section>

      {/* Recommended Career Opportunities */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <h3 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <Briefcase className="h-5 w-5 text-royal-600" />
              Recommended Career Opportunities
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Ranked by academic branch alignment, current skills, and career goals. You can select roles inside or outside your branch.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search roles or skills..."
                className="rounded-xl border border-slate-200 pl-8 pr-3 py-2 text-xs focus:border-royal-500 focus:outline-none"
              />
            </div>

            <select
              value={branchFilter}
              onChange={(e) => setBranchFilter(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-medium text-navy-900 focus:border-royal-500 focus:outline-none"
            >
              <option value="">
                {student.normalized_branch
                  ? `Recommended for ${student.normalized_branch}`
                  : "All Recommended"}
              </option>
              {(data?.available_branches || []).map((br) => (
                <option key={br.code} value={br.code}>
                  {br.code} — {br.name} ({br.role_count})
                </option>
              ))}
            </select>

            {compareIds.length >= 2 && (
              <button
                type="button"
                onClick={handleCompareSelected}
                disabled={comparing}
                className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800"
              >
                <GitCompare className="h-3.5 w-3.5" />
                {comparing ? "Comparing..." : `Compare (${compareIds.length})`}
              </button>
            )}
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {displayOpportunities.map((role) => (
            <div
              key={role.id}
              className={`rounded-2xl border p-5 flex flex-col justify-between transition ${
                role.is_target_role
                  ? "border-royal-400 bg-royal-50/30 ring-1 ring-royal-200"
                  : "border-slate-200 bg-white hover:border-royal-200"
              }`}
            >
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                        {role.category}
                      </span>
                      {role.is_target_role && (
                        <span className="rounded-full bg-royal-600 px-2.5 py-0.5 text-[11px] font-semibold text-white">
                          Target Role
                        </span>
                      )}
                      {role.is_cross_branch && (
                        <span className="rounded-full bg-purple-100 px-2.5 py-0.5 text-[11px] font-semibold text-purple-800">
                          Cross-Branch
                        </span>
                      )}
                    </div>
                    <h4 className="mt-2 font-display text-base font-bold text-navy-900">
                      {role.title}
                    </h4>
                  </div>

                  <div className="text-right shrink-0">
                    <span className="inline-block rounded-xl bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-xs font-bold text-emerald-700">
                      {role.skill_match_percent}% Match
                    </span>
                  </div>
                </div>

                <p className="text-xs text-slate-600 leading-relaxed">{role.overview}</p>

                <p className="text-[11px] font-medium text-royal-700 bg-royal-50/70 rounded-lg px-2.5 py-1.5">
                  {role.recommendation_reason}
                </p>

                {role.relevant_branches?.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="text-slate-400 font-medium">Branches:</span>
                    {role.relevant_branches.map((b) => (
                      <span
                        key={b}
                        className="rounded-md border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-semibold text-slate-700"
                      >
                        {b}
                      </span>
                    ))}
                  </div>
                )}

                {role.eligibility && (
                  <p className="text-[11px] text-slate-500">
                    <strong className="text-slate-700">Eligibility:</strong> {role.eligibility}
                  </p>
                )}
                {role.career_growth && (
                  <p className="text-[11px] text-slate-500">
                    <strong className="text-slate-700">Growth Path:</strong> {role.career_growth}
                  </p>
                )}

                {role.missing_skills?.length > 0 && (
                  <div>
                    <p className="text-[11px] font-semibold text-slate-600 mb-1">
                      Skills to Learn ({role.missing_skills.length}):
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {role.missing_skills.slice(0, 5).map((ms) => (
                        <span
                          key={ms}
                          className="rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] text-rose-700"
                        >
                          {ms}
                        </span>
                      ))}
                      {role.missing_skills.length > 5 && (
                        <span className="text-[11px] text-slate-400 px-1">
                          +{role.missing_skills.length - 5} more
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleInspectRole(role.id)}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-navy-900 hover:border-royal-300 hover:bg-royal-50"
                  >
                    Required Skills
                  </button>
                  {!role.is_target_role && (
                    <button
                      type="button"
                      onClick={() => handleSetTargetRole(role)}
                      disabled={actingRoleKey === `target-${role.id}`}
                      className="rounded-lg bg-royal-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
                    >
                      {actingRoleKey === `target-${role.id}` ? "Saving..." : "Set Target Role"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => handleGenerateRoadmap(role)}
                    disabled={actingRoleKey === `roadmap-${role.id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-cyan-200 bg-cyan-50 px-2.5 py-1.5 text-xs font-semibold text-cyan-800 hover:bg-cyan-100"
                  >
                    <MapIcon className="h-3 w-3" />
                    {actingRoleKey === `roadmap-${role.id}` ? "Building..." : "Roadmap"}
                  </button>
                </div>

                <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-500 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={compareIds.includes(role.id)}
                    onChange={() => toggleCompare(role.id)}
                    className="rounded border-slate-300 text-royal-600 focus:ring-royal-500"
                  />
                  Compare
                </label>
              </div>
            </div>
          ))}
        </div>

        {displayOpportunities.length === 0 && (
          <p className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
            No matching career roles for the active filter. Try clearing the search box or switching branch to All Recommended.
          </p>
        )}
      </section>

      {/* Side-by-Side Comparison Matrix */}
      {comparisonResult?.roles?.length >= 2 && (
        <section className="rounded-2xl border border-navy-200 bg-white p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
              <GitCompare className="h-4 w-4 text-royal-600" />
              Role Comparison ({comparisonResult.roles.map((r) => r.title).join(" vs ")})
            </h3>
            <button
              type="button"
              onClick={() => setComparisonResult(null)}
              className="text-xs font-semibold text-slate-500 hover:text-navy-900"
            >
              Close
            </button>
          </div>
          {comparisonResult.common_required_skills?.length > 0 && (
            <p className="text-xs text-slate-600">
              <strong className="text-navy-900">Overlapping Required Skills:</strong>{" "}
              {comparisonResult.common_required_skills.join(", ")}
            </p>
          )}
          <div className="grid gap-4 md:grid-cols-3">
            {comparisonResult.roles.map((r) => (
              <div key={r.id} className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
                <p className="font-display text-sm font-bold text-navy-900">{r.title}</p>
                <p className="text-xs font-semibold text-emerald-700">{r.skill_match_percent}% Skill Match</p>
                <p className="text-[11px] text-slate-600">
                  <strong>Missing ({r.missing_skills.length}):</strong>{" "}
                  {r.missing_skills.slice(0, 5).join(", ") || "None"}
                </p>
                <p className="text-[11px] text-slate-500">
                  <strong>Branches:</strong> {(r.relevant_branches || []).join(", ") || "All"}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Skills Required for Your Career + Interactive Skill Gap Analysis */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
                <Target className="h-4 w-4 text-royal-600" />
                Skills Required for {activeRoleTitle || "Your Career"}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Update any skill&apos;s status (`Completed`, `Learning`, `Not Started`) as you progress — skill gaps and readiness update automatically.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <SearchFilterInput
                value={skillChecklistSearch}
                onChange={setSkillChecklistSearch}
                placeholder="Search required skills..."
                className="sm:w-52"
              />
              {selectedRoleDetail && (
                <button
                  type="button"
                  onClick={() => setSelectedRoleDetail(null)}
                  className="text-xs font-semibold text-royal-600 hover:underline"
                >
                  Reset to Target Role
                </button>
              )}
            </div>
          </div>

          {loadingRoleDetail ? (
            <div className="py-8 text-center text-xs text-slate-500">
              Loading categorized role skills...
            </div>
          ) : (
            <div className="space-y-4">
              {activeRoleBreakdown
                .map((group) => {
                  const q = skillChecklistSearch.trim().toLowerCase();
                  if (!q) return group;
                  const filteredSkills = group.skills.filter(
                    (s) =>
                      s.skill_name.toLowerCase().includes(q) ||
                      group.group_name.toLowerCase().includes(q) ||
                      s.status.toLowerCase().includes(q)
                  );
                  if (filteredSkills.length === 0) return null;
                  return { ...group, skills: filteredSkills };
                })
                .filter(Boolean)
                .map((group) => (
                <div key={group.group_name} className="rounded-xl border border-slate-200 overflow-hidden">
                  <div className="bg-slate-50 px-4 py-2 border-b border-slate-200 flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-navy-900">
                      {group.group_name}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {group.skills.filter((s) => s.status === "completed").length}/{group.skills.length} completed
                    </span>
                  </div>
                  <div className="divide-y divide-slate-100">
                    {group.skills.map((skill) => (
                      <div
                        key={`${group.group_name}-${skill.skill_name}`}
                        className="px-4 py-2.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs"
                      >
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-semibold text-navy-900">{skill.skill_name}</span>
                          {skill.is_optional && (
                            <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
                              Optional
                            </span>
                          )}
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold capitalize ${
                              PRIORITY_STYLE[skill.priority] || PRIORITY_STYLE.medium
                            }`}
                          >
                            {skill.priority} priority
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          <span
                            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                              STATUS_STYLE[skill.status] || STATUS_STYLE.not_started
                            }`}
                          >
                            {STATUS_LABEL[skill.status] || "Not Started"}
                          </span>

                          <select
                            aria-label={`Set status for ${skill.skill_name}`}
                            value={skill.status}
                            disabled={updatingSkill === skill.skill_name}
                            onChange={(e) => handleSkillStatusChange(skill.skill_name, e.target.value)}
                            className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-navy-900 focus:border-royal-500 focus:outline-none"
                          >
                            <option value="not_started">Not Started</option>
                            <option value="learning">Learning</option>
                            <option value="completed">Completed</option>
                          </select>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Suggested Skills to Learn Next */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div>
            <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-cyan-600" />
              Suggested Skills to Learn Next
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Ordered sequence to close your highest-impact gaps first.
            </p>
          </div>

          {(data?.next_skills_to_learn || []).length === 0 ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-800 flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
              All required skills for this role are marked Completed! Focus on mock interviews and daily assessments.
            </div>
          ) : (
            <ol className="space-y-3">
              {data.next_skills_to_learn.map((item, idx) => (
                <li
                  key={item.skill_name}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5 space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-navy-900">
                      {idx + 1}. {item.skill_name}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        PRIORITY_STYLE[item.priority] || PRIORITY_STYLE.medium
                      }`}
                    >
                      {item.priority}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-600">{item.reason}</p>
                  <p className="text-[11px] font-medium text-royal-700">{item.suggested_action}</p>
                </li>
              ))}
            </ol>
          )}

          <div className="pt-2 border-t border-slate-100 grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => onOpenTab?.("skill_dev")}
              className="inline-flex items-center justify-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-navy-900 hover:border-royal-300"
            >
              <BookOpen className="h-3.5 w-3.5 text-royal-600" />
              Skill Modules
            </button>
            <button
              type="button"
              onClick={() => onOpenTab?.("assessments")}
              className="inline-flex items-center justify-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-navy-900 hover:border-royal-300"
            >
              <GraduationCap className="h-3.5 w-3.5 text-purple-600" />
              Assessments
            </button>
          </div>
        </section>
      </div>

      {/* Career Exploration (Cross-branch paths) */}
      {(data?.career_exploration_roles || []).length > 0 && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div>
            <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
              <Compass className="h-4 w-4 text-purple-600" />
              Career Exploration (Beyond Your Primary Branch)
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Academic branch never limits you — explore interdisciplinary and cross-branch paths and switch your target anytime.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {data.career_exploration_roles.map((role) => (
              <div
                key={`explore-${role.id}`}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 flex flex-col justify-between gap-3"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold text-purple-700">{role.category}</span>
                    <span className="text-[11px] font-bold text-slate-600">{role.skill_match_percent}% match</span>
                  </div>
                  <p className="mt-1 font-display text-sm font-bold text-navy-900">{role.title}</p>
                  <p className="mt-1 text-[11px] text-slate-600 line-clamp-2">{role.overview}</p>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => handleInspectRole(role.id)}
                    className="text-xs font-semibold text-royal-600 hover:underline inline-flex items-center gap-1"
                  >
                    Inspect Skills <ArrowRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSetTargetRole(role)}
                    disabled={actingRoleKey === `target-${role.id}`}
                    className="rounded-lg border border-royal-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-royal-700 hover:bg-royal-50"
                  >
                    Choose Path
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {data?.disclaimer && (
        <p className="text-[11px] text-slate-400 text-center px-4">{data.disclaimer}</p>
      )}
    </div>
  );
}
