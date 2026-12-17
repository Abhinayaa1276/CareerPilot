import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Edit3, Plus, Sparkles, Trash2, XCircle } from "lucide-react";
import { adminApi } from "../../services/api";

const EMPTY_FORM = {
  id: null,
  branch_code: "CE",
  subject: "",
  topic: "",
  difficulty: "intermediate",
  answer_format: "numerical",
  programming_required: false,
  question: "",
  unit: "",
  expected_numeric: "",
  tolerance: "0.05",
  keyConceptsText: "",
  min_length: "50",
  max_length: "1200",
  correct_answer: "",
  explanation: "",
  relatedRolesText: "",
  marks: "5",
  verification_status: "verified",
  is_active: true,
};

export function AdminPracticalBankPanel({ canWrite = false, onNotify, onError }) {
  const [questions, setQuestions] = useState([]);
  const [assessments, setAssessments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [branchFilter, setBranchFilter] = useState("");
  const [formatFilter, setFormatFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [form, setForm] = useState(EMPTY_FORM);

  const [aiDraftForm, setAiDraftForm] = useState({
    kind: "practical",
    branch_code: "CE",
    subject: "Structural Analysis",
    topic: "Bending Moment",
    difficulty: "intermediate",
    answer_format: "numerical",
    count: "2",
    programming_required: false,
  });
  const [generatingAi, setGeneratingAi] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [qList, aList] = await Promise.all([
        adminApi.listPracticalQuestions({
          ...(branchFilter ? { branch_code: branchFilter } : {}),
          ...(formatFilter ? { answer_format: formatFilter } : {}),
          ...(statusFilter ? { verification_status: statusFilter } : {}),
          ...(search.trim() ? { search: search.trim() } : {}),
        }),
        adminApi.listPracticalAssessments(branchFilter ? { branch_code: branchFilter } : {}),
      ]);
      setQuestions(Array.isArray(qList) ? qList : []);
      setAssessments(Array.isArray(aList) ? aList : []);
    } catch (err) {
      onError?.(err.message || "Unable to load practical question bank.");
    } finally {
      setLoading(false);
    }
  }, [branchFilter, formatFilter, statusFilter, search, onError]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveQuestion = async (e) => {
    e.preventDefault();
    if (!canWrite) return;
    try {
      const keyConcepts = (form.keyConceptsText || "")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const payload = {
        branch_code: form.branch_code.trim().toUpperCase(),
        subject: form.subject.trim(),
        topic: form.topic.trim(),
        difficulty: form.difficulty,
        answer_format: form.answer_format,
        programming_required: Boolean(form.programming_required),
        question: form.question.trim(),
        unit: form.answer_format === "numerical" ? form.unit.trim() || null : null,
        expected_numeric: form.answer_format === "numerical" ? Number(form.expected_numeric) : null,
        tolerance: form.answer_format === "numerical" ? Number(form.tolerance || 0.05) : null,
        rubric: form.answer_format === "written" ? { key_concepts: keyConcepts, min_words: 15, max_words: 250 } : null,
        min_length: form.answer_format === "written" ? Number(form.min_length || 40) : null,
        max_length: form.answer_format === "written" ? Number(form.max_length || 1500) : null,
        correct_answer:
          form.answer_format === "numerical"
            ? String(form.expected_numeric)
            : form.correct_answer.trim() || keyConcepts.join("; "),
        explanation: form.explanation.trim(),
        related_roles: (form.relatedRolesText || "")
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        marks: Number(form.marks || 5),
        verification_status: form.verification_status,
        is_active: form.is_active,
      };
      if (form.id) {
        await adminApi.updatePracticalQuestion(form.id, payload);
        onNotify?.("Practical question updated.");
      } else {
        await adminApi.createPracticalQuestion(payload);
        onNotify?.("Practical question added to bank.");
      }
      setForm(EMPTY_FORM);
      loadAll();
    } catch (err) {
      onError?.(err.message || "Unable to save practical question.");
    }
  };

  const handleVerify = async (q, nextStatus) => {
    if (!canWrite) return;
    try {
      await adminApi.verifyPracticalQuestion(q.id, {
        verification_status: nextStatus,
        is_active: nextStatus === "verified",
      });
      onNotify?.(`Question marked as ${nextStatus.replace("_", " ")}.`);
      loadAll();
    } catch (err) {
      onError?.(err.message || "Unable to update verification status.");
    }
  };

  const handleDelete = async (q) => {
    if (!canWrite || !window.confirm("Delete this practical question permanently?")) return;
    try {
      await adminApi.deletePracticalQuestion(q.id);
      onNotify?.("Practical question deleted.");
      loadAll();
    } catch (err) {
      onError?.(err.message || "Unable to delete practical question.");
    }
  };

  const handleGenerateAiDrafts = async (e) => {
    e.preventDefault();
    if (!canWrite || generatingAi) return;
    setGeneratingAi(true);
    try {
      const res = await adminApi.generateAiQuestions({
        ...aiDraftForm,
        count: Number(aiDraftForm.count || 2),
      });
      onNotify?.(`Generated ${res.generated_count} ${aiDraftForm.kind} draft question(s) for review (${res.mode}).`);
      loadAll();
    } catch (err) {
      onError?.(err.message || "Failed to generate AI drafts.");
    } finally {
      setGeneratingAi(false);
    }
  };

  return (
    <div className="space-y-6">
      {canWrite && (
        <form onSubmit={handleGenerateAiDrafts} className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-display text-sm font-bold text-navy-900 flex items-center gap-1.5">
                <Sparkles className="h-4 w-4 text-indigo-600" />
                AI Question Generation &amp; Admin Review Queue
              </h3>
              <p className="text-xs text-slate-600">
                Generated drafts undergo automated validation and enter Pending Review until verified by an administrator.
              </p>
            </div>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-6">
            <select
              value={aiDraftForm.kind}
              onChange={(e) =>
                setAiDraftForm({
                  ...aiDraftForm,
                  kind: e.target.value,
                  answer_format: e.target.value === "quiz" ? "mcq" : "numerical",
                })
              }
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              <option value="practical">Practical Question</option>
              <option value="quiz">Daily Quiz MCQ</option>
            </select>
            <select
              value={aiDraftForm.branch_code}
              onChange={(e) => setAiDraftForm({ ...aiDraftForm, branch_code: e.target.value })}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              {["CE", "EEE", "ECE", "ME", "CSE", "IT", "AIML", "COMMON"].map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
            <input
              type="text"
              value={aiDraftForm.subject}
              onChange={(e) => setAiDraftForm({ ...aiDraftForm, subject: e.target.value })}
              placeholder="Subject"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
              required
            />
            <input
              type="text"
              value={aiDraftForm.topic}
              onChange={(e) => setAiDraftForm({ ...aiDraftForm, topic: e.target.value })}
              placeholder="Topic"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
              required
            />
            <select
              value={aiDraftForm.answer_format}
              onChange={(e) => setAiDraftForm({ ...aiDraftForm, answer_format: e.target.value })}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              {aiDraftForm.kind === "quiz" ? (
                <option value="mcq">MCQ</option>
              ) : (
                <>
                  <option value="numerical">Numerical</option>
                  <option value="written">Written Technical</option>
                </>
              )}
            </select>
            <button
              type="submit"
              disabled={generatingAi}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {generatingAi ? "Generating..." : "Generate Drafts"}
            </button>
          </div>
        </form>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {canWrite && (
          <form onSubmit={handleSaveQuestion} className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-bold text-navy-900">
                {form.id ? "Edit Practical Question" : "Add Practical Question (Numerical / Written)"}
              </h3>
              {form.id && (
                <button type="button" onClick={() => setForm(EMPTY_FORM)} className="text-xs text-slate-500">
                  Cancel
                </button>
              )}
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={form.branch_code}
                onChange={(e) => setForm({ ...form, branch_code: e.target.value })}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold"
              >
                {["CE", "EEE", "ECE", "ME", "CSE", "IT", "AIML", "COMMON"].map((b) => (
                  <option key={b} value={b}>{b}</option>
                ))}
              </select>
              <select
                value={form.answer_format}
                onChange={(e) => setForm({ ...form, answer_format: e.target.value })}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold"
              >
                <option value="numerical">Numerical Problem</option>
                <option value="written">Written Technical Answer</option>
                <option value="short_answer">Short Technical Answer</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                placeholder="Subject * (e.g. Surveying)"
                value={form.subject}
                onChange={(e) => setForm({ ...form, subject: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                required
              />
              <input
                type="text"
                placeholder="Topic * (e.g. Leveling)"
                value={form.topic}
                onChange={(e) => setForm({ ...form, topic: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                required
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={form.difficulty}
                onChange={(e) => setForm({ ...form, difficulty: e.target.value })}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
              <input
                type="number"
                step="0.5"
                min="1"
                placeholder="Marks"
                value={form.marks}
                onChange={(e) => setForm({ ...form, marks: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
            </div>
            <textarea
              rows={3}
              placeholder="Practical problem statement *"
              value={form.question}
              onChange={(e) => setForm({ ...form, question: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              required
            />
            {form.answer_format === "numerical" ? (
              <div className="grid grid-cols-3 gap-2">
                <input
                  type="number"
                  step="any"
                  placeholder="Expected Numeric *"
                  value={form.expected_numeric}
                  onChange={(e) => setForm({ ...form, expected_numeric: e.target.value })}
                  className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  required
                />
                <input
                  type="number"
                  step="any"
                  min="0"
                  placeholder="Tolerance (0.05)"
                  value={form.tolerance}
                  onChange={(e) => setForm({ ...form, tolerance: e.target.value })}
                  className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                />
                <input
                  type="text"
                  placeholder="Unit (kN, m^3, %)"
                  value={form.unit}
                  onChange={(e) => setForm({ ...form, unit: e.target.value })}
                  className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                />
              </div>
            ) : (
              <div className="space-y-2">
                <input
                  type="text"
                  placeholder="Rubric key concepts (comma-separated: cavitation, npsh, suction)"
                  value={form.keyConceptsText}
                  onChange={(e) => setForm({ ...form, keyConceptsText: e.target.value })}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="number"
                    placeholder="Min chars (50)"
                    value={form.min_length}
                    onChange={(e) => setForm({ ...form, min_length: e.target.value })}
                    className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  />
                  <input
                    type="number"
                    placeholder="Max chars (1200)"
                    value={form.max_length}
                    onChange={(e) => setForm({ ...form, max_length: e.target.value })}
                    className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  />
                </div>
              </div>
            )}
            <input
              type="text"
              placeholder="Mapped Career Roles (comma-separated: Site Engineer, Structural Design Engineer)"
              value={form.relatedRolesText}
              onChange={(e) => setForm({ ...form, relatedRolesText: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <textarea
              rows={2}
              placeholder="Step-by-step solution explanation *"
              value={form.explanation}
              onChange={(e) => setForm({ ...form, explanation: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              required
            />
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={form.programming_required}
                onChange={(e) => setForm({ ...form, programming_required: e.target.checked })}
              />
              Requires programming knowledge
            </label>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
            >
              <Plus className="h-3.5 w-3.5" />
              {form.id ? "Update Question" : "Add Practical Question"}
            </button>
          </form>
        )}

        <div className={`${canWrite ? "lg:col-span-7" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-5 space-y-4`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-display text-sm font-bold text-navy-900">
              Practical Question Bank ({questions.length}) • Assessments ({assessments.length})
            </h3>
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                placeholder="Search practicals..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
              />
              <select
                value={branchFilter}
                onChange={(e) => setBranchFilter(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="">All Branches</option>
                {["CE", "EEE", "ECE", "ME", "CSE", "IT", "AIML", "COMMON"].map((b) => (
                  <option key={b} value={b}>{b}</option>
                ))}
              </select>
              <select
                value={formatFilter}
                onChange={(e) => setFormatFilter(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="">All Formats</option>
                <option value="numerical">Numerical</option>
                <option value="written">Written</option>
              </select>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="">All Statuses</option>
                <option value="verified">Verified</option>
                <option value="pending_review">Pending Review</option>
              </select>
            </div>
          </div>

          {loading ? (
            <p className="text-xs text-slate-500">Loading practical question bank...</p>
          ) : (
            <div className="space-y-2.5 max-h-[600px] overflow-y-auto pr-1">
              {questions.map((q) => (
                <div key={q.id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded bg-navy-900 px-2 py-0.5 text-[10px] font-bold text-white">
                        {q.branch_code || "COMMON"}
                      </span>
                      <span className="rounded bg-royal-50 px-2 py-0.5 font-semibold text-royal-700">
                        {q.subject || q.topic}
                      </span>
                      <span className="rounded bg-white border border-slate-200 px-2 py-0.5 uppercase font-semibold">
                        {q.answer_format}
                      </span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 capitalize">{q.difficulty}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold inline-flex items-center gap-1 ${
                          q.verification_status === "verified"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {q.verification_status === "verified" ? (
                          <CheckCircle2 className="h-3 w-3" />
                        ) : (
                          <XCircle className="h-3 w-3" />
                        )}
                        {q.verification_status}
                      </span>
                    </div>
                    {canWrite && (
                      <div className="flex items-center gap-1">
                        {q.verification_status !== "verified" && (
                          <button
                            type="button"
                            onClick={() => handleVerify(q, "verified")}
                            className="rounded-lg bg-emerald-600 px-2 py-0.5 text-[11px] font-semibold text-white hover:bg-emerald-700"
                          >
                            Approve
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            setForm({
                              id: q.id,
                              branch_code: q.branch_code || "COMMON",
                              subject: q.subject || "",
                              topic: q.topic || "",
                              difficulty: q.difficulty || "intermediate",
                              answer_format: q.answer_format || "numerical",
                              programming_required: Boolean(q.programming_required),
                              question: q.question || "",
                              unit: q.unit || "",
                              expected_numeric: q.expected_numeric !== null && q.expected_numeric !== undefined ? String(q.expected_numeric) : "",
                              tolerance: q.tolerance !== null && q.tolerance !== undefined ? String(q.tolerance) : "0.05",
                              keyConceptsText: (q.rubric?.key_concepts || []).join(", "),
                              min_length: String(q.min_length || 50),
                              max_length: String(q.max_length || 1200),
                              correct_answer: q.correct_answer || "",
                              explanation: q.explanation || "",
                              relatedRolesText: (q.related_roles || []).join(", "),
                              marks: String(q.marks || 5),
                              verification_status: q.verification_status || "verified",
                              is_active: Boolean(q.is_active),
                            })
                          }
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-white hover:text-navy-900"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(q)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}
                  </div>
                  <p className="font-semibold text-navy-900">{q.question}</p>
                  <p className="text-slate-600">
                    {q.answer_format === "numerical"
                      ? `Expected: ${q.expected_numeric} ${q.unit || ""} (+/-${q.tolerance ?? 0.05}) • ${q.marks} marks`
                      : `Rubric keywords: ${(q.rubric?.key_concepts || []).join(", ") || q.correct_answer} • ${q.marks} marks`}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
