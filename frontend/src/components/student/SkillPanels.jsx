import React, { useEffect, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  ExternalLink,
  Layers,
  Loader2,
  Target,
} from "lucide-react";
import { module2Api, studentApi } from "../../services/api";

const PRIORITY_BADGE = {
  critical: "bg-rose-100 text-rose-800 border-rose-200",
  high: "bg-amber-100 text-amber-800 border-amber-200",
  medium: "bg-blue-100 text-blue-800 border-blue-200",
  low: "bg-emerald-100 text-emerald-800 border-emerald-200",
};

export function SkillAnalysisPanel({
  jobs,
  skillsCatalog,
  mySkills,
  defaultRole,
  onSkillsUpdated,
  onStatsRefresh,
  onNotify,
  onError,
}) {
  const [targetRole, setTargetRole] = useState(defaultRole || "Java Developer");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (defaultRole) {
      setTargetRole(defaultRole);
    }
  }, [defaultRole]);
  const [report, setReport] = useState(null);
  const [selectedSkillId, setSelectedSkillId] = useState(
    skillsCatalog?.[0]?.id ? String(skillsCatalog[0].id) : ""
  );
  const [proficiency, setProficiency] = useState("3");
  const [savingSkill, setSavingSkill] = useState(false);

  const handleAnalyze = async () => {
    if (loading) return;
    setLoading(true);
    onError("");
    try {
      const res = await module2Api.analyzeSkills({ target_role: targetRole });
      setReport(res);
      await onStatsRefresh?.();
      onNotify(`Skill Analysis Agent evaluated gaps for ${res.target_role}.`);
    } catch (err) {
      onError(err.message || "Failed to analyze skills.");
    } finally {
      setLoading(false);
    }
  };

  const handleSaveProficiency = async (event) => {
    event.preventDefault();
    const skillId = Number(selectedSkillId || skillsCatalog?.[0]?.id);
    if (!skillId || savingSkill) return;
    setSavingSkill(true);
    onError("");
    try {
      await studentApi.setMySkill(skillId, Number(proficiency));
      await onSkillsUpdated?.();
      await onStatsRefresh?.();
      onNotify("Skill proficiency saved. Re-run Skill Analysis to refresh gaps.");
    } catch (err) {
      onError(err.message || "Unable to update skill rating.");
    } finally {
      setSavingSkill(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <h2 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <Layers className="h-4 w-4 text-royal-600" />
            My Recorded Skills ({(mySkills || []).length})
          </h2>
          <form onSubmit={handleSaveProficiency} className="space-y-3">
            <select
              value={selectedSkillId || (skillsCatalog?.[0]?.id ? String(skillsCatalog[0].id) : "")}
              onChange={(e) => setSelectedSkillId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
            >
              {(skillsCatalog || []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.category})
                </option>
              ))}
            </select>
            <div className="flex items-center gap-2">
              <select
                value={proficiency}
                onChange={(e) => setProficiency(e.target.value)}
                className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm"
              >
                <option value="1">1 - Beginner</option>
                <option value="2">2 - Basic</option>
                <option value="3">3 - Intermediate</option>
                <option value="4">4 - Proficient</option>
                <option value="5">5 - Advanced</option>
              </select>
              <button
                type="submit"
                disabled={savingSkill}
                className="rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
              >
                {savingSkill ? "Saving..." : "Save"}
              </button>
            </div>
          </form>

          <ul className="space-y-2 max-h-60 overflow-y-auto">
            {(mySkills || []).length === 0 ? (
              <li className="text-xs text-slate-500">
                Rate your skills above or list technical skills in My Profile.
              </li>
            ) : (
              mySkills.map((sk) => (
                <li
                  key={sk.skill_id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                >
                  <span className="font-semibold text-navy-900">{sk.name}</span>
                  <span className="font-bold text-royal-600">{sk.proficiency}/5</span>
                </li>
              ))
            )}
          </ul>
        </div>

        <div className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
                <Target className="h-5 w-5 text-royal-600" />
                Skill Analysis Agent
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Deterministically compare your skills against job requirements and persist skill-gap priorities.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              >
                {(jobs || []).map((j) => (
                  <option key={j.id} value={j.title}>
                    {j.title}
                  </option>
                ))}
                {defaultRole && !(jobs || []).some((j) => j.title === defaultRole) && (
                  <option value={defaultRole}>{defaultRole} (Profile Goal)</option>
                )}
              </select>
              <button
                type="button"
                onClick={handleAnalyze}
                disabled={loading}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-4 py-2 text-xs font-semibold text-white shadow-soft hover:shadow-glow disabled:opacity-60"
              >
                {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Analyze Gaps
              </button>
            </div>
          </div>

          {!report ? (
            <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
              Select a target role and click <strong>Analyze Gaps</strong> to run the Skill Analysis Agent.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-blue-100 bg-royal-50/70 p-3.5">
                  <p className="text-[11px] font-semibold uppercase text-royal-700">Role Readiness</p>
                  <p className="mt-1 font-display text-2xl font-bold text-navy-900">
                    {report.readiness_percent}%
                  </p>
                </div>
                <div className="rounded-xl border border-rose-100 bg-rose-50/60 p-3.5">
                  <p className="text-[11px] font-semibold uppercase text-rose-700">Missing Skills</p>
                  <p className="mt-1 font-display text-2xl font-bold text-rose-700">
                    {report.missing_skills.length}
                  </p>
                </div>
                <div className="rounded-xl border border-emerald-100 bg-emerald-50/60 p-3.5">
                  <p className="text-[11px] font-semibold uppercase text-emerald-700">Meets Target</p>
                  <p className="mt-1 font-display text-2xl font-bold text-emerald-700">
                    {report.strong_skills.length}
                  </p>
                </div>
              </div>

              <div className="rounded-xl bg-slate-50 p-4 text-sm text-slate-700">
                {report.ai_summary}
              </div>

              <div className="space-y-2.5">
                {report.gap_report.map((item) => (
                  <div
                    key={item.skill_name}
                    className="rounded-xl border border-slate-200 p-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="text-sm font-bold text-navy-900">{item.skill_name}</p>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                            PRIORITY_BADGE[item.priority] || PRIORITY_BADGE.medium
                          }`}
                        >
                          {item.priority}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-600">{item.recommendation}</p>
                    </div>
                    <div className="text-xs font-semibold text-navy-900 shrink-0">
                      Current {item.current_level}/5 → Required {item.required_level}/5 (Gap {item.gap_score})
                    </div>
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

export function SkillDevelopmentPanel({ skillsCatalog, onNotify, onError }) {
  const [skillName, setSkillName] = useState("Python");
  const [level, setLevel] = useState("beginner");
  const [loading, setLoading] = useState(false);
  const [devResult, setDevResult] = useState(null);

  const handleLoadSkillDev = async (event) => {
    event?.preventDefault();
    if (!skillName.trim() || loading) return;
    setLoading(true);
    onError("");
    try {
      const res = await module2Api.developSkill({ skill_name: skillName.trim(), level });
      setDevResult(res);
      onNotify(`Loaded ${res.total_count} ${res.level} modules for ${res.skill_name}.`);
    } catch (err) {
      onError(err.message || "Unable to load skill development modules.");
    } finally {
      setLoading(false);
    }
  };

  const handleToggleModule = async (mod) => {
    try {
      const updated = await module2Api.toggleSkillModule(mod.id, !mod.completed);
      setDevResult((prev) => {
        if (!prev) return prev;
        const nextMods = prev.modules.map((m) =>
          m.id === mod.id ? { ...m, completed: updated.completed } : m
        );
        return {
          ...prev,
          modules: nextMods,
          completed_count: nextMods.filter((m) => m.completed).length,
        };
      });
    } catch (err) {
      onError(err.message || "Failed to update topic completion.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <BookOpen className="h-5 w-5 text-royal-600" />
              Skill Development Agent
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Break down Programming, Web, Database, and Data/AI skills into Beginner, Intermediate, and Advanced topics with exercises &amp; verified documentation.
            </p>
          </div>
          <form onSubmit={handleLoadSkillDev} className="flex flex-wrap items-center gap-2">
            <select
              value={skillName}
              onChange={(e) => setSkillName(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
            >
              {(skillsCatalog || []).map((s) => (
                <option key={s.id} value={s.name}>
                  {s.name} ({s.category})
                </option>
              ))}
            </select>
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
            >
              {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Generate Modules
            </button>
          </form>
        </div>

        {!devResult ? (
          <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
            Select a skill and level, then click <strong>Generate Modules</strong> to study structured topics and exercises.
          </div>
        ) : (
          <div className="mt-6 space-y-4">
            <div className="flex items-center justify-between text-xs text-slate-600">
              <span>
                <strong>{devResult.skill_name}</strong> ({devResult.category} • {devResult.level})
              </span>
              <span className="font-semibold text-royal-700">
                Completed {devResult.completed_count}/{devResult.total_count} topics
              </span>
            </div>

            <div className="grid gap-4 lg:grid-cols-3">
              {devResult.modules.map((mod) => (
                <div
                  key={mod.id}
                  className={`rounded-2xl border p-5 flex flex-col justify-between space-y-4 ${
                    mod.completed ? "border-emerald-200 bg-emerald-50/40" : "border-slate-200 bg-slate-50/60"
                  }`}
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-display text-sm font-bold text-navy-900">
                        {mod.topic_title}
                      </h3>
                      <button
                        type="button"
                        onClick={() => handleToggleModule(mod)}
                        className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                          mod.completed
                            ? "bg-emerald-600 text-white"
                            : "border border-slate-300 bg-white text-slate-600 hover:bg-slate-100"
                        }`}
                      >
                        {mod.completed ? "Completed" : "Mark Done"}
                      </button>
                    </div>

                    <ul className="space-y-1 text-xs text-slate-600">
                      {(mod.learning_objectives || []).map((obj, idx) => (
                        <li key={idx} className="flex items-start gap-1.5">
                          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-royal-600 mt-0.5" />
                          <span>{obj}</span>
                        </li>
                      ))}
                    </ul>

                    <div className="rounded-xl bg-white border border-slate-200 p-3 text-xs">
                      <p className="font-semibold text-navy-900">Practice Exercise</p>
                      <p className="mt-1 text-slate-600">{mod.practice_exercise}</p>
                    </div>
                  </div>

                  {(mod.resources || []).length > 0 && (
                    <div className="pt-2 border-t border-slate-200/70 space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase text-slate-500">
                        Verified Docs &amp; Resources
                      </p>
                      {mod.resources.map((res, rIdx) => (
                        <a
                          key={rIdx}
                          href={res.url}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center justify-between text-xs font-semibold text-royal-600 hover:underline"
                        >
                          <span className="truncate">{res.title}</span>
                          <ExternalLink className="h-3 w-3 shrink-0 ml-1" />
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
