import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Edit3, Trash2, XCircle } from "lucide-react";
import { adminApi } from "../../services/api";

const INITIAL_QUIZ_FORM = {
  id: null,
  category: "branch",
  branch_code: "CSE",
  subject: "",
  topic: "",
  difficulty: "medium",
  question_format: "mcq",
  question_text: "",
  optionsText: "",
  correct_answer: "",
  explanation: "",
  marks: "1",
  negative_marks: "0",
  verification_status: "verified",
  is_active: true,
};

export function AdminQuizBankPanel({ canWrite = false, onNotify, onError }) {
  const [quizQuestions, setQuizQuestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [quizSearch, setQuizSearch] = useState("");
  const [quizDiffFilter, setQuizDiffFilter] = useState("");
  const [branchFilter, setBranchFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [quizForm, setQuizForm] = useState(INITIAL_QUIZ_FORM);

  const loadQuizQuestions = useCallback(async () => {
    setLoading(true);
    try {
      const list = await adminApi.listQuizQuestions({
        ...(quizSearch.trim() ? { search: quizSearch.trim() } : {}),
        ...(quizDiffFilter ? { difficulty: quizDiffFilter } : {}),
        ...(branchFilter ? { branch_code: branchFilter } : {}),
        ...(categoryFilter ? { category: categoryFilter } : {}),
      });
      setQuizQuestions(Array.isArray(list) ? list : []);
    } catch (err) {
      onError?.(err.message || "Unable to load quiz question bank.");
    } finally {
      setLoading(false);
    }
  }, [quizSearch, quizDiffFilter, branchFilter, categoryFilter, onError]);

  useEffect(() => {
    loadQuizQuestions();
  }, [loadQuizQuestions]);

  const handleSaveQuiz = async (e) => {
    e.preventDefault();
    if (!canWrite) return;
    try {
      const payload = {
        category: quizForm.category,
        branch_code: quizForm.category === "common" ? "COMMON" : (quizForm.branch_code || "CSE"),
        subject: (quizForm.subject || quizForm.topic).trim(),
        topic: quizForm.topic.trim(),
        difficulty: quizForm.difficulty,
        question_format: quizForm.question_format,
        question_text: quizForm.question_text,
        options: quizForm.optionsText
          .split("\n")
          .map((o) => o.trim())
          .filter(Boolean),
        correct_answer: quizForm.correct_answer,
        explanation: quizForm.explanation,
        marks: Number(quizForm.marks || 1),
        negative_marks: Number(quizForm.negative_marks || 0),
        verification_status: quizForm.verification_status,
        is_active: quizForm.is_active,
      };
      if (quizForm.id) {
        await adminApi.updateQuizQuestion(quizForm.id, payload);
        onNotify?.("Quiz question updated.");
      } else {
        await adminApi.createQuizQuestion(payload);
        onNotify?.("Quiz question added.");
      }
      setQuizForm(INITIAL_QUIZ_FORM);
      loadQuizQuestions();
    } catch (err) {
      onError?.(err.message || "Unable to save quiz question.");
    }
  };

  const handleToggleQuiz = async (q) => {
    if (!canWrite) return;
    try {
      await adminApi.toggleQuizQuestionStatus(q.id, !q.is_active);
      onNotify?.(`Question ${!q.is_active ? "activated" : "deactivated"}.`);
      loadQuizQuestions();
    } catch (err) {
      onError?.(err.message || "Unable to toggle question status.");
    }
  };

  const handleDeleteQuiz = async (q) => {
    if (!canWrite || !window.confirm("Delete this quiz question permanently?")) return;
    try {
      await adminApi.deleteQuizQuestion(q.id);
      onNotify?.("Quiz question deleted.");
      loadQuizQuestions();
    } catch (err) {
      onError?.(err.message || "Unable to delete quiz question.");
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {canWrite && (
        <form onSubmit={handleSaveQuiz} className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-navy-900">
              {quizForm.id ? "Edit Daily Quiz Question" : "Add Daily Quiz Question (MCQ)"}
            </h3>
            {quizForm.id && (
              <button
                type="button"
                onClick={() => setQuizForm(INITIAL_QUIZ_FORM)}
                className="text-xs text-slate-500"
              >
                Cancel
              </button>
            )}
          </div>
          <div className="grid grid-cols-2 gap-2">
            <select
              value={quizForm.category}
              onChange={(e) =>
                setQuizForm({
                  ...quizForm,
                  category: e.target.value,
                  branch_code: e.target.value === "common" ? "COMMON" : quizForm.branch_code === "COMMON" ? "CSE" : quizForm.branch_code,
                })
              }
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="branch">Branch-Specific Quiz</option>
              <option value="common">Common Quiz (All Branches)</option>
            </select>
            <input
              type="text"
              placeholder="Branch Code (CE, EEE, ECE, ME, CSE, IT, AIML)"
              value={quizForm.category === "common" ? "COMMON" : quizForm.branch_code}
              disabled={quizForm.category === "common"}
              onChange={(e) => setQuizForm({ ...quizForm, branch_code: e.target.value.toUpperCase() })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs uppercase disabled:bg-slate-50"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              placeholder="Subject * (e.g. Surveying, DBMS)"
              value={quizForm.subject}
              onChange={(e) => setQuizForm({ ...quizForm, subject: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              required
            />
            <input
              type="text"
              placeholder="Topic * (e.g. Total Station)"
              value={quizForm.topic}
              onChange={(e) => setQuizForm({ ...quizForm, topic: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              required
            />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <select
              value={quizForm.difficulty}
              onChange={(e) => setQuizForm({ ...quizForm, difficulty: e.target.value })}
              className="rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
            <input
              type="number"
              step="0.5"
              min="0.5"
              placeholder="Marks"
              value={quizForm.marks}
              onChange={(e) => setQuizForm({ ...quizForm, marks: e.target.value })}
              className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
            />
            <input
              type="number"
              step="0.25"
              min="0"
              placeholder="Neg Marks"
              value={quizForm.negative_marks}
              onChange={(e) => setQuizForm({ ...quizForm, negative_marks: e.target.value })}
              className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
            />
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
            placeholder={"4 Options (one per line)\nOption A\nOption B\nOption C\nOption D"}
            value={quizForm.optionsText}
            onChange={(e) => setQuizForm({ ...quizForm, optionsText: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <input
            type="text"
            placeholder="Exact Correct Answer *"
            value={quizForm.correct_answer}
            onChange={(e) => setQuizForm({ ...quizForm, correct_answer: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
            required
          />
          <textarea
            rows={2}
            placeholder="Explanation shown after submission *"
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

      <div className={`${canWrite ? "lg:col-span-7" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-5 space-y-4`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-sm font-bold text-navy-900">
            Daily Quiz Question Bank ({quizQuestions.length})
          </h3>
          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              placeholder="Search subject, topic or text..."
              value={quizSearch}
              onChange={(e) => setQuizSearch(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
            />
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All Categories</option>
              <option value="branch">Branch-Specific</option>
              <option value="common">Common</option>
            </select>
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
        {loading ? (
          <p className="text-xs text-slate-500">Loading quiz bank...</p>
        ) : (
          <div className="space-y-2.5 max-h-[600px] overflow-y-auto pr-1">
            {quizQuestions.map((q) => (
              <div key={q.id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {q.branch_code && (
                      <span className="rounded bg-navy-900 px-2 py-0.5 text-[10px] font-bold text-white">{q.branch_code}</span>
                    )}
                    <span className="rounded bg-royal-50 px-2 py-0.5 font-semibold text-royal-700">
                      {q.subject || q.topic}
                    </span>
                    <span className="rounded bg-white border border-slate-200 px-2 py-0.5 capitalize">{q.difficulty}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] uppercase">{q.category || "branch"}</span>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold inline-flex items-center gap-1 ${q.verification_status === "verified" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"}`}>
                      {q.verification_status === "verified" ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                      {q.verification_status || "verified"}
                    </span>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${q.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                      {q.is_active ? "Active" : "Inactive"}
                    </span>
                  </div>
                  {canWrite && (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() =>
                          setQuizForm({
                            id: q.id,
                            category: q.category || "branch",
                            branch_code: q.branch_code || "CSE",
                            subject: q.subject || q.topic,
                            topic: q.topic,
                            difficulty: q.difficulty,
                            question_format: q.question_format || "mcq",
                            question_text: q.question_text,
                            optionsText: (q.options || []).join("\n"),
                            correct_answer: q.correct_answer,
                            explanation: q.explanation,
                            marks: String(q.marks ?? 1),
                            negative_marks: String(q.negative_marks ?? 0),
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
        )}
      </div>
    </div>
  );
}
