import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, Edit3, GitBranch, GraduationCap, HelpCircle, Layers, Plus, Search, Trash2 } from "lucide-react";
import { adminApi } from "../../services/api";

function parseSyllabusText(text) {
  const trimmed = (text || "").trim();
  if (!trimmed) return {};
  if (trimmed.startsWith("{")) {
    return JSON.parse(trimmed);
  }
  const result = {};
  for (const line of trimmed.split("\n")) {
    const clean = line.trim();
    if (!clean) continue;
    const idx = clean.indexOf(":");
    if (idx === -1) {
      result[clean] = [];
    } else {
      const subject = clean.slice(0, idx).trim();
      const topics = clean
        .slice(idx + 1)
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      if (subject) result[subject] = topics;
    }
  }
  return result;
}

function formatSyllabusText(syllabus) {
  if (!syllabus || typeof syllabus !== "object") return "";
  return Object.entries(syllabus)
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : ""}`)
    .join("\n");
}

export function AdminCatalogsPanel({
  canContentRead = false,
  canContentWrite = false,
  canAssessmentsRead = false,
  canAssessmentsWrite = false,
  onNotify,
  onError,
}) {
  const initialTab = canContentRead ? "branches" : "quiz_bank";
  const [subTab, setSubTab] = useState(initialTab);

  // Shared states
  const [branches, setBranches] = useState([]);
  const [mappings, setMappings] = useState([]);
  const [jobRoles, setJobRoles] = useState([]);
  const [roleSkills, setRoleSkills] = useState([]);
  const [exams, setExams] = useState([]);
  const [quizQuestions, setQuizQuestions] = useState([]);
  const [loading, setLoading] = useState(false);

  // Filters
  const [branchSearch, setBranchSearch] = useState("");
  const [mappingBranchFilter, setMappingBranchFilter] = useState("");
  const [roleSkillFilter, setRoleSkillFilter] = useState("");
  const [roleSkillSearch, setRoleSkillSearch] = useState("");
  const [examSearch, setExamSearch] = useState("");
  const [quizSearch, setQuizSearch] = useState("");
  const [quizDiffFilter, setQuizDiffFilter] = useState("");

  // Forms
  const [branchForm, setBranchForm] = useState({ id: null, code: "", name: "", description: "", is_active: true });
  const [mappingForm, setMappingForm] = useState({ id: null, branch_id: "", job_role_id: "", relevance_weight: 4, rationale: "" });
  const [roleSkillForm, setRoleSkillForm] = useState({
    id: null,
    job_role_id: "",
    skill_name: "",
    skill_group: "Core",
    required_level: 3,
    importance: 3,
    learning_order: 1,
    is_optional: false,
  });
  const [examForm, setExamForm] = useState({
    id: null,
    name: "",
    category: "GATE Papers",
    exam_code: "",
    relevant_branches: "",
    is_branch_specific: true,
    description: "",
    sections: "",
    syllabusText: "",
    official_url: "",
    availability_period: "",
    official_notice: "Verify official exam schedule, pattern, and eligibility on the organizing institute portal.",
    is_active: true,
  });
  const [quizForm, setQuizForm] = useState({
    id: null,
    topic: "",
    difficulty: "medium",
    question_format: "mcq",
    question_text: "",
    optionsText: "",
    correct_answer: "",
    explanation: "",
    is_active: true,
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const promises = [];
      if (canContentRead) {
        promises.push(
          adminApi.listBranches().then(setBranches),
          adminApi.listBranchMappings(mappingBranchFilter ? { branch_id: mappingBranchFilter } : {}).then((res) => {
            setMappings(res?.items || []);
            setJobRoles(res?.job_roles || []);
          }),
          adminApi.listRoleSkills({
            ...(roleSkillFilter ? { job_role_id: roleSkillFilter } : {}),
            ...(roleSkillSearch.trim() ? { search: roleSkillSearch.trim() } : {}),
          }).then((res) => {
            setRoleSkills(res?.items || []);
            if (res?.job_roles?.length) setJobRoles(res.job_roles);
          }),
          adminApi.listExams(examSearch.trim() ? { search: examSearch.trim() } : {}).then(setExams)
        );
      }
      if (canAssessmentsRead) {
        promises.push(
          adminApi.listQuizQuestions({
            ...(quizSearch.trim() ? { search: quizSearch.trim() } : {}),
            ...(quizDiffFilter ? { difficulty: quizDiffFilter } : {}),
          }).then(setQuizQuestions)
        );
      }
      await Promise.all(promises);
    } catch (err) {
      onError?.(err.message || "Unable to load catalog records.");
    } finally {
      setLoading(false);
    }
  }, [
    canContentRead,
    canAssessmentsRead,
    mappingBranchFilter,
    roleSkillFilter,
    roleSkillSearch,
    examSearch,
    quizSearch,
    quizDiffFilter,
    onError,
  ]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // --- Handlers ---
  const handleSaveBranch = async (e) => {
    e.preventDefault();
    if (!canContentWrite) return;
    try {
      const payload = {
        code: branchForm.code,
        name: branchForm.name,
        description: branchForm.description || null,
        is_active: branchForm.is_active,
      };
      if (branchForm.id) {
        await adminApi.updateBranch(branchForm.id, payload);
        onNotify?.("Academic branch updated.");
      } else {
        await adminApi.createBranch(payload);
        onNotify?.("Academic branch created.");
      }
      setBranchForm({ id: null, code: "", name: "", description: "", is_active: true });
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to save branch.");
    }
  };

  const handleToggleBranch = async (b) => {
    if (!canContentWrite) return;
    try {
      await adminApi.toggleBranchStatus(b.id, !b.is_active);
      onNotify?.(`${b.code} ${!b.is_active ? "activated" : "deactivated"}.`);
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to toggle branch status.");
    }
  };

  const handleSaveMapping = async (e) => {
    e.preventDefault();
    if (!canContentWrite) return;
    try {
      const payload = {
        branch_id: Number(mappingForm.branch_id),
        job_role_id: Number(mappingForm.job_role_id),
        relevance_weight: Number(mappingForm.relevance_weight),
        rationale: mappingForm.rationale || null,
      };
      if (mappingForm.id) {
        await adminApi.updateBranchMapping(mappingForm.id, payload);
        onNotify?.("Branch-career mapping updated.");
      } else {
        await adminApi.createBranchMapping(payload);
        onNotify?.("Branch-career mapping added.");
      }
      setMappingForm({ id: null, branch_id: "", job_role_id: "", relevance_weight: 4, rationale: "" });
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to save mapping.");
    }
  };

  const handleDeleteMapping = async (m) => {
    if (!canContentWrite || !window.confirm(`Remove mapping ${m.branch_code} -> ${m.job_role_title}?`)) return;
    try {
      await adminApi.deleteBranchMapping(m.id);
      onNotify?.("Mapping removed.");
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to remove mapping.");
    }
  };

  const handleSaveRoleSkill = async (e) => {
    e.preventDefault();
    if (!canContentWrite) return;
    try {
      const payload = {
        job_role_id: Number(roleSkillForm.job_role_id),
        skill_name: roleSkillForm.skill_name,
        skill_group: roleSkillForm.skill_group || "Core",
        required_level: Number(roleSkillForm.required_level),
        importance: Number(roleSkillForm.importance),
        learning_order: Number(roleSkillForm.learning_order),
        is_optional: Boolean(roleSkillForm.is_optional),
      };
      if (roleSkillForm.id) {
        await adminApi.updateRoleSkill(roleSkillForm.id, payload);
        onNotify?.("Job role skill updated.");
      } else {
        await adminApi.createRoleSkill(payload);
        onNotify?.("Job role skill added.");
      }
      setRoleSkillForm({
        id: null,
        job_role_id: "",
        skill_name: "",
        skill_group: "Core",
        required_level: 3,
        importance: 3,
        learning_order: 1,
        is_optional: false,
      });
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to save job role skill.");
    }
  };

  const handleDeleteRoleSkill = async (rs) => {
    if (!canContentWrite || !window.confirm(`Delete skill "${rs.skill_name}" from ${rs.job_role_title}?`)) return;
    try {
      await adminApi.deleteRoleSkill(rs.id);
      onNotify?.("Job role skill deleted.");
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to delete role skill.");
    }
  };

  const handleSaveExam = async (e) => {
    e.preventDefault();
    if (!canContentWrite) return;
    let parsedSyllabus = {};
    try {
      parsedSyllabus = parseSyllabusText(examForm.syllabusText);
    } catch {
      onError?.("Invalid syllabus JSON format.");
      return;
    }
    try {
      const payload = {
        name: examForm.name,
        category: examForm.category,
        exam_code: examForm.exam_code || null,
        relevant_branches: examForm.relevant_branches
          .split(",")
          .map((s) => s.trim().toUpperCase())
          .filter(Boolean),
        is_branch_specific: examForm.is_branch_specific,
        description: examForm.description,
        sections: examForm.sections
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        syllabus: parsedSyllabus,
        official_url: examForm.official_url.trim() || null,
        availability_period: examForm.availability_period.trim() || null,
        official_notice: examForm.official_notice,
        is_active: examForm.is_active,
      };
      if (examForm.id) {
        await adminApi.updateExam(examForm.id, payload);
        onNotify?.("Examination updated.");
      } else {
        await adminApi.createExam(payload);
        onNotify?.("Examination added to catalog.");
      }
      setExamForm({
        id: null,
        name: "",
        category: "GATE Papers",
        exam_code: "",
        relevant_branches: "",
        is_branch_specific: true,
        description: "",
        sections: "",
        syllabusText: "",
        official_url: "",
        availability_period: "",
        official_notice: "Verify official exam schedule, pattern, and eligibility on the organizing institute portal.",
        is_active: true,
      });
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to save examination.");
    }
  };

  const handleToggleExam = async (exam) => {
    if (!canContentWrite) return;
    try {
      await adminApi.toggleExamStatus(exam.id, !exam.is_active);
      onNotify?.(`${exam.name} ${!exam.is_active ? "activated" : "deactivated"}.`);
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to toggle exam status.");
    }
  };

  const handleSaveQuiz = async (e) => {
    e.preventDefault();
    if (!canAssessmentsWrite) return;
    try {
      const payload = {
        topic: quizForm.topic,
        difficulty: quizForm.difficulty,
        question_format: quizForm.question_format,
        question_text: quizForm.question_text,
        options: quizForm.optionsText
          .split("\n")
          .map((o) => o.trim())
          .filter(Boolean),
        correct_answer: quizForm.correct_answer,
        explanation: quizForm.explanation,
        is_active: quizForm.is_active,
      };
      if (quizForm.id) {
        await adminApi.updateQuizQuestion(quizForm.id, payload);
        onNotify?.("Quiz question updated.");
      } else {
        await adminApi.createQuizQuestion(payload);
        onNotify?.("Quiz question added.");
      }
      setQuizForm({
        id: null,
        topic: "",
        difficulty: "medium",
        question_format: "mcq",
        question_text: "",
        optionsText: "",
        correct_answer: "",
        explanation: "",
        is_active: true,
      });
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to save quiz question.");
    }
  };

  const handleToggleQuiz = async (q) => {
    if (!canAssessmentsWrite) return;
    try {
      await adminApi.toggleQuizQuestionStatus(q.id, !q.is_active);
      onNotify?.(`Question ${!q.is_active ? "activated" : "deactivated"}.`);
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to toggle question status.");
    }
  };

  const handleDeleteQuiz = async (q) => {
    if (!canAssessmentsWrite || !window.confirm("Delete this quiz question permanently?")) return;
    try {
      await adminApi.deleteQuizQuestion(q.id);
      onNotify?.("Quiz question deleted.");
      loadData();
    } catch (err) {
      onError?.(err.message || "Unable to delete quiz question.");
    }
  };

  const filteredBranches = branches.filter((b) => {
    if (!branchSearch.trim()) return true;
    const term = branchSearch.trim().toLowerCase();
    return b.code.toLowerCase().includes(term) || b.name.toLowerCase().includes(term);
  });

  const tabs = [
    ...(canContentRead
      ? [
          { id: "branches", label: "Academic Branches", icon: GitBranch },
          { id: "mappings", label: "Branch-Career Mappings", icon: Layers },
          { id: "role_skills", label: "Job Role Skills", icon: BookOpen },
          { id: "exams", label: "GATE & Exam Catalog", icon: GraduationCap },
        ]
      : []),
    ...(canAssessmentsRead
      ? [{ id: "quiz_bank", label: "Quiz Question Bank", icon: HelpCircle }]
      : []),
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = subTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setSubTab(tab.id)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                active
                  ? "bg-navy-900 text-white"
                  : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {loading && <p className="text-xs text-slate-500">Syncing catalog records...</p>}

      {/* 1. Academic Branches */}
      {subTab === "branches" && canContentRead && (
        <div className="grid gap-6 lg:grid-cols-12">
          {canContentWrite && (
            <form onSubmit={handleSaveBranch} className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-bold text-navy-900">
                  {branchForm.id ? "Edit Branch" : "Add Academic Branch"}
                </h3>
                {branchForm.id && (
                  <button
                    type="button"
                    onClick={() => setBranchForm({ id: null, code: "", name: "", description: "", is_active: true })}
                    className="text-xs text-slate-500 hover:text-navy-900"
                  >
                    Cancel
                  </button>
                )}
              </div>
              <input
                type="text"
                placeholder="Branch Code (e.g. CSE, ECE)"
                value={branchForm.code}
                onChange={(e) => setBranchForm({ ...branchForm, code: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <input
                type="text"
                placeholder="Full Branch Name"
                value={branchForm.name}
                onChange={(e) => setBranchForm({ ...branchForm, name: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <textarea
                rows={3}
                placeholder="Description"
                value={branchForm.description}
                onChange={(e) => setBranchForm({ ...branchForm, description: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
              >
                <Plus className="h-3.5 w-3.5" />
                {branchForm.id ? "Update Branch" : "Create Branch"}
              </button>
            </form>
          )}

          <div className={`${canContentWrite ? "lg:col-span-8" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-5 space-y-4`}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-display text-sm font-bold text-navy-900">
                Academic Branches ({filteredBranches.length})
              </h3>
              <div className="relative w-64">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search branches..."
                  value={branchSearch}
                  onChange={(e) => setBranchSearch(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 py-1.5 pl-8 pr-3 text-xs"
                />
              </div>
            </div>
            <div className="space-y-2.5 max-h-[520px] overflow-y-auto pr-1">
              {filteredBranches.map((b) => (
                <div key={b.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3.5 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-royal-50 px-2 py-0.5 text-xs font-bold text-royal-700">{b.code}</span>
                      <span className="text-sm font-bold text-navy-900">{b.name}</span>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${b.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                        {b.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    {b.description && <p className="mt-1 text-xs text-slate-600">{b.description}</p>}
                    <p className="mt-1 text-[11px] text-slate-500">Mapped Career Roles: {b.mapped_roles_count}</p>
                  </div>
                  {canContentWrite && (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          setBranchForm({
                            id: b.id,
                            code: b.code,
                            name: b.name,
                            description: b.description || "",
                            is_active: b.is_active,
                          })
                        }
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-navy-900 hover:bg-slate-100"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleToggleBranch(b)}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-navy-900 hover:bg-slate-100"
                      >
                        {b.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 2. Branch-Career Mappings */}
      {subTab === "mappings" && canContentRead && (
        <div className="grid gap-6 lg:grid-cols-12">
          {canContentWrite && (
            <form onSubmit={handleSaveMapping} className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-bold text-navy-900">
                  {mappingForm.id ? "Edit Mapping" : "Add Branch-Career Mapping"}
                </h3>
                {mappingForm.id && (
                  <button
                    type="button"
                    onClick={() => setMappingForm({ id: null, branch_id: "", job_role_id: "", relevance_weight: 4, rationale: "" })}
                    className="text-xs text-slate-500"
                  >
                    Cancel
                  </button>
                )}
              </div>
              <select
                value={mappingForm.branch_id}
                onChange={(e) => setMappingForm({ ...mappingForm, branch_id: e.target.value })}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                required
              >
                <option value="">Select Academic Branch</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>{b.code} — {b.name}</option>
                ))}
              </select>
              <select
                value={mappingForm.job_role_id}
                onChange={(e) => setMappingForm({ ...mappingForm, job_role_id: e.target.value })}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                required
              >
                <option value="">Select Job Role</option>
                {jobRoles.map((r) => (
                  <option key={r.id} value={r.id}>{r.title} ({r.category})</option>
                ))}
              </select>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Relevance Weight (1-5)</label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={mappingForm.relevance_weight}
                  onChange={(e) => setMappingForm({ ...mappingForm, relevance_weight: e.target.value })}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </div>
              <input
                type="text"
                placeholder="Rationale (optional)"
                value={mappingForm.rationale}
                onChange={(e) => setMappingForm({ ...mappingForm, rationale: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
              >
                <Plus className="h-3.5 w-3.5" />
                {mappingForm.id ? "Save Mapping" : "Create Mapping"}
              </button>
            </form>
          )}

          <div className={`${canContentWrite ? "lg:col-span-8" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-5 space-y-4`}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-display text-sm font-bold text-navy-900">
                Branch-to-Career Mappings ({mappings.length})
              </h3>
              <select
                value={mappingBranchFilter}
                onChange={(e) => setMappingBranchFilter(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs"
              >
                <option value="">All Branches</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>{b.code}</option>
                ))}
              </select>
            </div>
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {mappings.map((m) => (
                <div key={m.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3 flex items-center justify-between gap-2 text-xs">
                  <div>
                    <p className="font-bold text-navy-900">
                      <span className="text-royal-600">{m.branch_code}</span> {"->"} {m.job_role_title}{" "}
                      <span className="ml-1 rounded bg-white border border-slate-200 px-1.5 py-0.5 text-[10px]">
                        Weight {m.relevance_weight}/5
                      </span>
                    </p>
                    {m.rationale && <p className="text-slate-500 mt-0.5">{m.rationale}</p>}
                  </div>
                  {canContentWrite && (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          setMappingForm({
                            id: m.id,
                            branch_id: String(m.branch_id),
                            job_role_id: String(m.job_role_id),
                            relevance_weight: m.relevance_weight,
                            rationale: m.rationale || "",
                          })
                        }
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-white hover:text-navy-900"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteMapping(m)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 3. Job Role Skills */}
      {subTab === "role_skills" && canContentRead && (
        <div className="grid gap-6 lg:grid-cols-12">
          {canContentWrite && (
            <form onSubmit={handleSaveRoleSkill} className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-bold text-navy-900">
                  {roleSkillForm.id ? "Edit Role Skill" : "Add Job Role Skill"}
                </h3>
                {roleSkillForm.id && (
                  <button
                    type="button"
                    onClick={() =>
                      setRoleSkillForm({
                        id: null,
                        job_role_id: "",
                        skill_name: "",
                        skill_group: "Core",
                        required_level: 3,
                        importance: 3,
                        learning_order: 1,
                        is_optional: false,
                      })
                    }
                    className="text-xs text-slate-500"
                  >
                    Cancel
                  </button>
                )}
              </div>
              <select
                value={roleSkillForm.job_role_id}
                onChange={(e) => setRoleSkillForm({ ...roleSkillForm, job_role_id: e.target.value })}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                required
              >
                <option value="">Select Job Role</option>
                {jobRoles.map((r) => (
                  <option key={r.id} value={r.id}>{r.title}</option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Skill Name (e.g. Spring Boot)"
                value={roleSkillForm.skill_name}
                onChange={(e) => setRoleSkillForm({ ...roleSkillForm, skill_name: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <input
                type="text"
                placeholder="Skill Group (e.g. Backend, Database)"
                value={roleSkillForm.skill_group}
                onChange={(e) => setRoleSkillForm({ ...roleSkillForm, skill_group: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500">Req Lvl</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={roleSkillForm.required_level}
                    onChange={(e) => setRoleSkillForm({ ...roleSkillForm, required_level: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500">Importance</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={roleSkillForm.importance}
                    onChange={(e) => setRoleSkillForm({ ...roleSkillForm, importance: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500">Order</label>
                  <input
                    type="number"
                    min={1}
                    max={100}
                    value={roleSkillForm.learning_order}
                    onChange={(e) => setRoleSkillForm({ ...roleSkillForm, learning_order: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>
              <label className="inline-flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={roleSkillForm.is_optional}
                  onChange={(e) => setRoleSkillForm({ ...roleSkillForm, is_optional: e.target.checked })}
                />
                Optional / Nice-to-have skill
              </label>
              <button
                type="submit"
                className="block rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
              >
                {roleSkillForm.id ? "Update Role Skill" : "Add Role Skill"}
              </button>
            </form>
          )}

          <div className={`${canContentWrite ? "lg:col-span-8" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-5 space-y-4`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display text-sm font-bold text-navy-900">
                Role Skill Requirements ({roleSkills.length})
              </h3>
              <div className="flex flex-wrap gap-2">
                <input
                  type="text"
                  placeholder="Search skill or role..."
                  value={roleSkillSearch}
                  onChange={(e) => setRoleSkillSearch(e.target.value)}
                  className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                />
                <select
                  value={roleSkillFilter}
                  onChange={(e) => setRoleSkillFilter(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs"
                >
                  <option value="">All Job Roles</option>
                  {jobRoles.map((r) => (
                    <option key={r.id} value={r.id}>{r.title}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {roleSkills.map((rs) => (
                <div key={rs.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3 flex items-center justify-between gap-2 text-xs">
                  <div>
                    <p className="font-bold text-navy-900">
                      {rs.skill_name} <span className="font-normal text-slate-500">({rs.skill_group})</span>
                    </p>
                    <p className="text-slate-600">
                      Role: <strong>{rs.job_role_title}</strong> · Level {rs.required_level}/5 · Order #{rs.learning_order}
                      {rs.is_optional ? " · Optional" : ""}
                    </p>
                  </div>
                  {canContentWrite && (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          setRoleSkillForm({
                            id: rs.id,
                            job_role_id: String(rs.job_role_id),
                            skill_name: rs.skill_name,
                            skill_group: rs.skill_group,
                            required_level: rs.required_level,
                            importance: rs.importance,
                            learning_order: rs.learning_order,
                            is_optional: rs.is_optional,
                          })
                        }
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-white hover:text-navy-900"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteRoleSkill(rs)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 4. GATE & Exam Catalog */}
      {subTab === "exams" && canContentRead && (
        <div className="grid gap-6 lg:grid-cols-12">
          {canContentWrite && (
            <form onSubmit={handleSaveExam} className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-bold text-navy-900">
                  {examForm.id ? "Edit Examination" : "Add GATE / Competitive Exam"}
                </h3>
                {examForm.id && (
                  <button
                    type="button"
                    onClick={() =>
                      setExamForm({
                        id: null,
                        name: "",
                        category: "GATE Papers",
                        exam_code: "",
                        relevant_branches: "",
                        is_branch_specific: true,
                        description: "",
                        sections: "",
                        syllabusText: "",
                        official_url: "",
                        availability_period: "",
                        official_notice: "Verify official exam schedule, pattern, and eligibility on the organizing institute portal.",
                        is_active: true,
                      })
                    }
                    className="text-xs text-slate-500"
                  >
                    Cancel
                  </button>
                )}
              </div>
              <input
                type="text"
                placeholder="Examination Name * (e.g. GATE Computer Science (CS))"
                value={examForm.name}
                onChange={(e) => setExamForm({ ...examForm, name: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  placeholder="Category (e.g. GATE Papers)"
                  value={examForm.category}
                  onChange={(e) => setExamForm({ ...examForm, category: e.target.value })}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
                <input
                  type="text"
                  placeholder="Paper Code (e.g. CS, EC)"
                  value={examForm.exam_code}
                  onChange={(e) => setExamForm({ ...examForm, exam_code: e.target.value })}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  placeholder="Branches (e.g. CSE, IT)"
                  value={examForm.relevant_branches}
                  onChange={(e) => setExamForm({ ...examForm, relevant_branches: e.target.value })}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
                <input
                  type="text"
                  placeholder="Availability (e.g. 2026 Cycle)"
                  value={examForm.availability_period}
                  onChange={(e) => setExamForm({ ...examForm, availability_period: e.target.value })}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </div>
              <input
                type="url"
                placeholder="Official Exam Portal URL (https://...)"
                value={examForm.official_url}
                onChange={(e) => setExamForm({ ...examForm, official_url: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Subjects / Sections (comma-separated)"
                value={examForm.sections}
                onChange={(e) => setExamForm({ ...examForm, sections: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
              <textarea
                rows={2}
                placeholder="Description *"
                value={examForm.description}
                onChange={(e) => setExamForm({ ...examForm, description: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <textarea
                rows={3}
                placeholder={"Syllabus lines: Subject: Topic 1, Topic 2\nAlgorithms: Sorting, Graphs, DP"}
                value={examForm.syllabusText}
                onChange={(e) => setExamForm({ ...examForm, syllabusText: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <button
                type="submit"
                className="rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
              >
                {examForm.id ? "Update Examination" : "Add Examination"}
              </button>
            </form>
          )}

          <div className={`${canContentWrite ? "lg:col-span-7" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-5 space-y-4`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display text-sm font-bold text-navy-900">
                Examination Catalog ({exams.length})
              </h3>
              <input
                type="text"
                placeholder="Search exam or code..."
                value={examSearch}
                onChange={(e) => setExamSearch(e.target.value)}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
              />
            </div>
            <div className="space-y-3 max-h-[600px] overflow-y-auto pr-1">
              {exams.map((exam) => (
                <div key={exam.id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-sm text-navy-900">{exam.name}</span>
                      {exam.exam_code && (
                        <span className="rounded bg-royal-50 px-2 py-0.5 font-bold text-royal-700">{exam.exam_code}</span>
                      )}
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${exam.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                        {exam.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    {canContentWrite && (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            setExamForm({
                              id: exam.id,
                              name: exam.name || "",
                              category: exam.category || "GATE Papers",
                              exam_code: exam.exam_code || "",
                              relevant_branches: (exam.relevant_branches || []).join(", "),
                              is_branch_specific: Boolean(exam.is_branch_specific),
                              description: exam.description || "",
                              sections: (exam.sections || []).join(", "),
                              syllabusText: formatSyllabusText(exam.syllabus),
                              official_url: exam.official_url || "",
                              availability_period: exam.availability_period || "",
                              official_notice: exam.official_notice || "",
                              is_active: Boolean(exam.is_active),
                            })
                          }
                          className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-semibold text-navy-900 hover:bg-slate-100"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => handleToggleExam(exam)}
                          className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-semibold text-navy-900 hover:bg-slate-100"
                        >
                          {exam.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </div>
                    )}
                  </div>
                  <p className="text-slate-600">{exam.description}</p>
                  <div className="flex flex-wrap gap-2 text-[11px] text-slate-500">
                    <span>Category: {exam.category}</span>
                    {exam.availability_period && <span>· Cycle: {exam.availability_period}</span>}
                    {exam.relevant_branches?.length > 0 && (
                      <span>· Branches: {exam.relevant_branches.join(", ")}</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 5. Quiz Question Bank */}
      {subTab === "quiz_bank" && canAssessmentsRead && (
        <div className="grid gap-6 lg:grid-cols-12">
          {canAssessmentsWrite && (
            <form onSubmit={handleSaveQuiz} className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-bold text-navy-900">
                  {quizForm.id ? "Edit Quiz Question" : "Add Quiz Question"}
                </h3>
                {quizForm.id && (
                  <button
                    type="button"
                    onClick={() =>
                      setQuizForm({
                        id: null,
                        topic: "",
                        difficulty: "medium",
                        question_format: "mcq",
                        question_text: "",
                        optionsText: "",
                        correct_answer: "",
                        explanation: "",
                        is_active: true,
                      })
                    }
                    className="text-xs text-slate-500"
                  >
                    Cancel
                  </button>
                )}
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  placeholder="Topic * (e.g. SQL Joins)"
                  value={quizForm.topic}
                  onChange={(e) => setQuizForm({ ...quizForm, topic: e.target.value })}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                  required
                />
                <select
                  value={quizForm.difficulty}
                  onChange={(e) => setQuizForm({ ...quizForm, difficulty: e.target.value })}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </div>
              <textarea
                rows={3}
                placeholder="Question prompt *"
                value={quizForm.question_text}
                onChange={(e) => setQuizForm({ ...quizForm, question_text: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <textarea
                rows={3}
                placeholder={"Options (one per line)\nOption A\nOption B\nOption C\nOption D"}
                value={quizForm.optionsText}
                onChange={(e) => setQuizForm({ ...quizForm, optionsText: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                type="text"
                placeholder="Correct Answer *"
                value={quizForm.correct_answer}
                onChange={(e) => setQuizForm({ ...quizForm, correct_answer: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <textarea
                rows={2}
                placeholder="Explanation *"
                value={quizForm.explanation}
                onChange={(e) => setQuizForm({ ...quizForm, explanation: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                required
              />
              <button
                type="submit"
                className="rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
              >
                {quizForm.id ? "Update Question" : "Add Question"}
              </button>
            </form>
          )}

          <div className={`${canAssessmentsWrite ? "lg:col-span-7" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-5 space-y-4`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display text-sm font-bold text-navy-900">
                Quiz Question Bank ({quizQuestions.length})
              </h3>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Search topic or text..."
                  value={quizSearch}
                  onChange={(e) => setQuizSearch(e.target.value)}
                  className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                />
                <select
                  value={quizDiffFilter}
                  onChange={(e) => setQuizDiffFilter(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="">All Levels</option>
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </div>
            </div>
            <div className="space-y-2.5 max-h-[600px] overflow-y-auto pr-1">
              {quizQuestions.map((q) => (
                <div key={q.id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded bg-royal-50 px-2 py-0.5 font-semibold text-royal-700">{q.topic}</span>
                      <span className="rounded bg-white border border-slate-200 px-2 py-0.5 capitalize">{q.difficulty}</span>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${q.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                        {q.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    {canAssessmentsWrite && (
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() =>
                            setQuizForm({
                              id: q.id,
                              topic: q.topic,
                              difficulty: q.difficulty,
                              question_format: q.question_format || "mcq",
                              question_text: q.question_text,
                              optionsText: (q.options || []).join("\n"),
                              correct_answer: q.correct_answer,
                              explanation: q.explanation,
                              is_active: Boolean(q.is_active),
                            })
                          }
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-white hover:text-navy-900"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleToggleQuiz(q)}
                          className="rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-navy-900"
                        >
                          {q.is_active ? "Disable" : "Enable"}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteQuiz(q)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}
                  </div>
                  <p className="font-semibold text-navy-900">{q.question_text}</p>
                  <p className="text-emerald-700">Answer: {q.correct_answer}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
