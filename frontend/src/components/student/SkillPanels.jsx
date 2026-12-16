import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  Briefcase,
  CheckCircle2,
  Clock,
  ExternalLink,
  Layers,
  Loader2,
  Search,
  Sparkles,
  Target,
  X,
} from "lucide-react";
import { module2Api, studentApi } from "../../services/api";
import { SearchFilterInput } from "../SearchFilterInput";

const PRIORITY_BADGE = {
  critical: "bg-rose-100 text-rose-800 border-rose-200",
  high: "bg-amber-100 text-amber-800 border-amber-200",
  medium: "bg-blue-100 text-blue-800 border-blue-200",
  low: "bg-emerald-100 text-emerald-800 border-emerald-200",
};

function HighlightMatch({ text, query }) {
  const value = String(text || "");
  const q = (query || "").trim();
  if (!q) return <>{value}</>;
  const idx = value.toLowerCase().indexOf(q.toLowerCase());
  if (idx === -1) return <>{value}</>;
  return (
    <>
      {value.slice(0, idx)}
      <mark className="rounded bg-amber-100 px-0.5 text-navy-900 font-semibold">
        {value.slice(idx, idx + q.length)}
      </mark>
      {value.slice(idx + q.length)}
    </>
  );
}

function BranchAwareSearchBar({
  placeholder,
  kind = "all", // "all" | "skill"
  recentSearches = [],
  onSelectItem,
  onClear,
}) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState([]);
  const [studentBranch, setStudentBranch] = useState("");
  const [activeIdx, setActiveIdx] = useState(-1);
  const wrapperRef = useRef(null);

  useEffect(() => {
    const handleOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(async () => {
      if (!open && !query.trim()) return;
      setLoading(true);
      try {
        const res = await module2Api.searchSkills({ q: query.trim(), kind });
        if (!active) return;
        setStudentBranch(res?.student_branch || "");
        const merged = [];
        if (kind === "skill") {
          for (const t of res?.topics || []) {
            merged.push({
              itemType: "topic",
              key: `topic-${t.topic}`,
              label: t.topic,
              subtitle: `Skill: ${t.skill_name} • Level: ${t.level}`,
              is_branch_relevant: t.is_branch_relevant,
              payload: t,
            });
          }
          for (const s of res?.skills || []) {
            merged.push({
              itemType: "skill",
              key: `skill-${s.id}`,
              label: s.name,
              subtitle: `Skill • ${s.category}`,
              is_branch_relevant: s.is_branch_relevant,
              payload: s,
            });
          }
        } else {
          for (const r of res?.roles || []) {
            merged.push({
              itemType: "role",
              key: `role-${r.id}`,
              label: r.title,
              subtitle: `Job Role • ${r.category} (${r.skill_match_percent}% match)`,
              is_branch_relevant: r.is_branch_relevant,
              payload: r,
            });
          }
          for (const s of res?.skills || []) {
            merged.push({
              itemType: "skill",
              key: `skill-${s.id}`,
              label: s.name,
              subtitle: `Technical Skill • ${s.category}`,
              is_branch_relevant: s.is_branch_relevant,
              payload: s,
            });
          }
        }
        setResults(merged);
        setActiveIdx(-1);
      } catch {
        if (active) setResults([]);
      } finally {
        if (active) setLoading(false);
      }
    }, 180);

    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [query, open, kind]);

  const handleChoose = (entry) => {
    setQuery(entry.label);
    setOpen(false);
    onSelectItem?.(entry);
  };

  const handleKeyDown = (e) => {
    if (!open && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      setOpen(true);
      return;
    }
    if (e.key === "Escape") {
      setOpen(false);
      return;
    }
    if (!results.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIdx((prev) => (prev + 1) % results.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIdx((prev) => (prev <= 0 ? results.length - 1 : prev - 1));
    } else if (e.key === "Enter" && activeIdx >= 0 && results[activeIdx]) {
      e.preventDefault();
      handleChoose(results[activeIdx]);
    }
  };

  return (
    <div ref={wrapperRef} className="relative space-y-2">
      <div className="relative flex items-center">
        <Search className="h-4 w-4 text-slate-400 absolute left-3.5 pointer-events-none" />
        <input
          type="text"
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          aria-label={placeholder}
          className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 pl-10 pr-20 py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:border-royal-500 focus:bg-white focus:outline-none"
        />
        <div className="absolute right-3 flex items-center gap-1.5">
          {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-royal-600" />}
          {query && (
            <button
              type="button"
              onClick={() => {
                setQuery("");
                setResults([]);
                setOpen(false);
                onClear?.();
              }}
              aria-label="Clear search"
              className="rounded-full p-1 text-slate-400 hover:bg-slate-200 hover:text-navy-900"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {recentSearches.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="inline-flex items-center gap-1 text-slate-400 font-medium">
            <Clock className="h-3 w-3" />
            Recent:
          </span>
          {recentSearches.map((term) => (
            <button
              key={term}
              type="button"
              onClick={() => {
                setQuery(term);
                setOpen(true);
              }}
              className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-600 hover:border-royal-300 hover:text-royal-700"
            >
              {term}
            </button>
          ))}
        </div>
      )}

      {open && (
        <div className="absolute z-30 left-0 right-0 mt-1 rounded-2xl border border-slate-200 bg-white shadow-xl overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-3.5 py-2 text-[11px] text-slate-500">
            <span>
              {loading
                ? "Searching..."
                : `${results.length} ${results.length === 1 ? "result" : "results"} found`}
            </span>
            {studentBranch && (
              <span className="font-semibold text-royal-700">
                Prioritized for {studentBranch} (all domains shown)
              </span>
            )}
          </div>

          {results.length === 0 && !loading ? (
            <div className="px-4 py-6 text-center text-xs text-slate-500">
              No matching entries found for &quot;{query}&quot;. Try another keyword such as Python, Java, CAD, Embedded C, or Data Analyst.
            </div>
          ) : (
            <ul className="max-h-72 overflow-y-auto divide-y divide-slate-100">
              {results.slice(0, 20).map((entry, idx) => (
                <li key={entry.key}>
                  <button
                    type="button"
                    onClick={() => handleChoose(entry)}
                    className={`w-full px-4 py-2.5 text-left flex items-center justify-between gap-2 transition-colors ${
                      idx === activeIdx ? "bg-royal-50" : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-navy-900 truncate flex items-center gap-1.5">
                        {entry.itemType === "role" ? (
                          <Briefcase className="h-3.5 w-3.5 text-royal-600 shrink-0" />
                        ) : entry.itemType === "topic" ? (
                          <Sparkles className="h-3.5 w-3.5 text-purple-600 shrink-0" />
                        ) : (
                          <Layers className="h-3.5 w-3.5 text-cyan-600 shrink-0" />
                        )}
                        <HighlightMatch text={entry.label} query={query} />
                      </p>
                      <p className="text-[11px] text-slate-500 truncate mt-0.5">{entry.subtitle}</p>
                    </div>
                    {entry.is_branch_relevant && (
                      <span className="shrink-0 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                        Branch Match
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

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
  const [report, setReport] = useState(null);
  const [selectedSkillId, setSelectedSkillId] = useState(
    skillsCatalog?.[0]?.id ? String(skillsCatalog[0].id) : ""
  );
  const [proficiency, setProficiency] = useState("3");
  const [savingSkill, setSavingSkill] = useState(false);
  const [recordedSkillSearch, setRecordedSkillSearch] = useState("");

  useEffect(() => {
    if (defaultRole) {
      setTargetRole(defaultRole);
    }
  }, [defaultRole]);

  const runAnalysisForRole = async (roleTitle) => {
    const resolved = (roleTitle || targetRole || "").trim();
    if (!resolved || loading) return;
    setLoading(true);
    onError("");
    try {
      const res = await module2Api.analyzeSkills({ target_role: resolved });
      setReport(res);
      await onStatsRefresh?.();
      onNotify(`Skill Analysis Agent evaluated gaps for ${res.target_role}.`);
    } catch (err) {
      onError(err.message || "Failed to analyze skills.");
    } finally {
      setLoading(false);
    }
  };

  const handleSearchSelect = async (entry) => {
    if (entry.itemType === "role") {
      setTargetRole(entry.payload.title);
      await runAnalysisForRole(entry.payload.title);
    } else if (entry.itemType === "skill" && entry.payload?.id) {
      setSelectedSkillId(String(entry.payload.id));
      onNotify(`Selected skill "${entry.payload.name}" in Recorded Skills editor.`);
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
      onNotify("Skill proficiency saved. Click Analyze Gaps to refresh gaps.");
    } catch (err) {
      onError(err.message || "Unable to update skill rating.");
    } finally {
      setSavingSkill(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Prominent Branch-Prioritized Search Bar across all Skills & Job Roles */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs font-bold uppercase tracking-wider text-royal-700">
            Search Skills, Technologies &amp; Job Roles ({(skillsCatalog || []).length} Skills • {(jobs || []).length} Roles)
          </p>
          <span className="text-[11px] text-slate-500">
            Select any role to analyze skill gaps or any skill to rate proficiency
          </span>
        </div>
        <BranchAwareSearchBar
          placeholder="Search skills or roles (e.g., Java Developer, Embedded Systems, Python, SQL, MATLAB, CAD)..."
          kind="all"
          onSelectItem={handleSearchSelect}
        />
      </div>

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

          {(mySkills || []).length > 3 && (
            <SearchFilterInput
              value={recordedSkillSearch}
              onChange={setRecordedSkillSearch}
              placeholder="Filter recorded skills..."
            />
          )}

          <ul className="space-y-2 max-h-60 overflow-y-auto">
            {(() => {
              const q = recordedSkillSearch.trim().toLowerCase();
              const visibleMySkills = (mySkills || []).filter(
                (sk) => !q || sk.name.toLowerCase().includes(q)
              );
              if (visibleMySkills.length === 0) {
                return (
                  <li className="text-xs text-slate-500">
                    {(mySkills || []).length === 0
                      ? "Rate your skills above or list technical skills in My Profile."
                      : "No recorded skills match your search."}
                  </li>
                );
              }
              return visibleMySkills.map((sk) => (
                <li
                  key={sk.skill_id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                >
                  <span className="font-semibold text-navy-900">{sk.name}</span>
                  <span className="font-bold text-royal-600">{sk.proficiency}/5</span>
                </li>
              ));
            })()}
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
                className="rounded-xl border border-slate-200 px-3 py-2 text-sm max-w-xs"
              >
                {(jobs || []).map((j) => (
                  <option key={j.id} value={j.title}>
                    {j.title}
                  </option>
                ))}
                {targetRole && !(jobs || []).some((j) => j.title === targetRole) && (
                  <option value={targetRole}>{targetRole} (Selected)</option>
                )}
              </select>
              <button
                type="button"
                onClick={() => runAnalysisForRole(targetRole)}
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
              Select a target role above or via the Search bar and click <strong>Analyze Gaps</strong> to run the Skill Analysis Agent.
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

const RECENT_SKILL_DEV_KEY = "careerpilot_skill_dev_recent_searches";

export function SkillDevelopmentPanel({ skillsCatalog, onNotify, onError }) {
  const [skillName, setSkillName] = useState("Python");
  const [level, setLevel] = useState("beginner");
  const [loading, setLoading] = useState(false);
  const [devResult, setDevResult] = useState(null);
  const [recentSearches, setRecentSearches] = useState(() => {
    try {
      const saved = JSON.parse(window.localStorage.getItem(RECENT_SKILL_DEV_KEY) || "[]");
      return Array.isArray(saved) ? saved : [];
    } catch {
      return [];
    }
  });

  const rememberTopic = (label) => {
    setRecentSearches((prev) => {
      const next = [label, ...prev.filter((t) => t !== label)].slice(0, 5);
      try {
        window.localStorage.setItem(RECENT_SKILL_DEV_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage error
      }
      return next;
    });
  };

  const fetchSkillModules = async (targetSkill, targetLevel) => {
    const cleanSkill = (targetSkill || skillName || "").trim();
    const chosenLevel = targetLevel || level;
    if (!cleanSkill || loading) return;
    setLoading(true);
    onError("");
    try {
      const res = await module2Api.developSkill({ skill_name: cleanSkill, level: chosenLevel });
      setDevResult(res);
      rememberTopic(cleanSkill);
      onNotify(`Loaded ${res.total_count} ${res.level} modules for ${res.skill_name}.`);
    } catch (err) {
      onError(err.message || "Unable to load skill development modules.");
    } finally {
      setLoading(false);
    }
  };

  const handleLoadSkillDev = async (event) => {
    event?.preventDefault();
    await fetchSkillModules(skillName, level);
  };

  const handleSearchSelect = async (entry) => {
    if (entry.itemType === "topic") {
      setSkillName(entry.payload.skill_name);
      setLevel(entry.payload.level || "beginner");
      rememberTopic(entry.payload.topic);
      await fetchSkillModules(entry.payload.skill_name, entry.payload.level || "beginner");
    } else if (entry.itemType === "skill") {
      setSkillName(entry.payload.name);
      await fetchSkillModules(entry.payload.name, level);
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
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
              <BookOpen className="h-5 w-5 text-royal-600" />
              Skill Development Agent ({(skillsCatalog || []).length} Skills)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Search or select Programming, Web, Database, AI, ECE, EEE, Mechanical, and Civil topics with exercises &amp; verified documentation.
            </p>
          </div>
          <form onSubmit={handleLoadSkillDev} className="flex flex-wrap items-center gap-2">
            <select
              value={skillName}
              onChange={(e) => setSkillName(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2 text-sm max-w-xs"
            >
              {(skillsCatalog || []).map((s) => (
                <option key={s.id} value={s.name}>
                  {s.name} ({s.category})
                </option>
              ))}
              {skillName && !(skillsCatalog || []).some((s) => s.name === skillName) && (
                <option value={skillName}>{skillName}</option>
              )}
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

        <BranchAwareSearchBar
          placeholder="Search skills or topics (e.g., Python Basics, Java OOP, Embedded C, Power Systems, Thermodynamics, SQL Joins)..."
          kind="skill"
          recentSearches={recentSearches}
          onSelectItem={handleSearchSelect}
        />

        {!devResult ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
            Search any learning topic above or select a skill and level, then click <strong>Generate Modules</strong> to study structured topics and exercises.
          </div>
        ) : (
          <div className="space-y-4">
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
