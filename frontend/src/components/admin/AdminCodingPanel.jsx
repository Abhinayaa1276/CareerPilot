import React, { useEffect, useMemo, useState } from "react";
import { BarChart3, Code2, Eye, EyeOff, Plus, Search, Trash2, Upload } from "lucide-react";
import { adminCodingApi } from "../../services/api";

const EMPTY_FORM = {
  title: "",
  description: "",
  input_format: "",
  output_format: "",
  constraints: "",
  sample_input: "",
  sample_output: "",
  sample_explanation: "",
  difficulty: "easy",
  category: "Arrays",
  marks: "10",
  time_limit_seconds: "5",
  memory_limit_mb: "128",
  attempt_limit: "",
  hints: "",
  is_published: true,
  test_cases: [
    { input_data: "", expected_output: "", is_sample: true, is_hidden: false, marks_weight: 1 },
    { input_data: "", expected_output: "", is_sample: false, is_hidden: true, marks_weight: 1 },
  ],
};

export function AdminCodingPanel({ onNotify, onError }) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [diffFilter, setDiffFilter] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [showBulkImport, setShowBulkImport] = useState(false);
  const [bulkJson, setBulkJson] = useState("");
  const [importing, setImporting] = useState(false);

  const loadQuestions = async () => {
    setLoading(true);
    try {
      const list = await adminCodingApi.listQuestions();
      setQuestions(list || []);
    } catch (err) {
      onError(err.message || "Unable to load coding questions.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQuestions();
  }, []);

  const handleAddTestCase = () => {
    setForm((prev) => ({
      ...prev,
      test_cases: [
        ...prev.test_cases,
        { input_data: "", expected_output: "", is_sample: false, is_hidden: true, marks_weight: 1 },
      ],
    }));
  };

  const handleSave = async (event) => {
    event.preventDefault();
    onError("");
    if (!form.title.trim() || !form.description.trim()) {
      onError("Coding question title and description are required.");
      return;
    }
    const payload = {
      title: form.title.trim(),
      description: form.description.trim(),
      input_format: form.input_format.trim() || "Standard input",
      output_format: form.output_format.trim() || "Standard output",
      constraints: form.constraints.trim() || "Standard limits",
      sample_input: form.sample_input,
      sample_output: form.sample_output,
      sample_explanation: form.sample_explanation.trim() || null,
      difficulty: form.difficulty,
      category: form.category.trim() || "Arrays",
      marks: Number(form.marks || 10),
      time_limit_seconds: Number(form.time_limit_seconds || 5),
      memory_limit_mb: Number(form.memory_limit_mb || 128),
      attempt_limit: form.attempt_limit ? Number(form.attempt_limit) : null,
      hints: form.hints.trim() || null,
      is_published: form.is_published,
      test_cases: form.test_cases.map((tc, idx) => ({
        input_data: tc.input_data,
        expected_output: tc.expected_output,
        is_sample: Boolean(tc.is_sample),
        is_hidden: Boolean(tc.is_hidden),
        marks_weight: Number(tc.marks_weight || 1),
        order_index: idx + 1,
      })),
    };

    try {
      if (editingId) {
        await adminCodingApi.updateQuestion(editingId, payload);
        onNotify("Coding question updated.");
      } else {
        await adminCodingApi.createQuestion(payload);
        onNotify("Coding question created.");
      }
      setEditingId(null);
      setForm(EMPTY_FORM);
      await loadQuestions();
    } catch (err) {
      onError(err.message || "Failed to save coding question.");
    }
  };

  const handleEdit = (q) => {
    setEditingId(q.id);
    setForm({
      title: q.title,
      description: q.description,
      input_format: q.input_format,
      output_format: q.output_format,
      constraints: q.constraints,
      sample_input: q.sample_input,
      sample_output: q.sample_output,
      sample_explanation: q.sample_explanation || "",
      difficulty: q.difficulty,
      category: q.category,
      marks: String(q.marks),
      time_limit_seconds: String(q.time_limit_seconds),
      memory_limit_mb: String(q.memory_limit_mb || 128),
      attempt_limit: q.attempt_limit ? String(q.attempt_limit) : "",
      hints: q.hints || "",
      is_published: q.is_published,
      test_cases: q.test_cases.map((tc) => ({
        input_data: tc.input_data,
        expected_output: tc.expected_output,
        is_sample: tc.is_sample,
        is_hidden: tc.is_hidden,
        marks_weight: tc.marks_weight,
      })),
    });
  };

  const handleTogglePublish = async (q) => {
    try {
      await adminCodingApi.togglePublish(q.id, !q.is_published);
      await loadQuestions();
      onNotify(`${q.title} ${!q.is_published ? "published" : "unpublished"}.`);
    } catch (err) {
      onError(err.message || "Failed to update publish status.");
    }
  };

  const handleDelete = async (id) => {
    try {
      await adminCodingApi.deleteQuestion(id);
      await loadQuestions();
      onNotify("Coding question deleted.");
    } catch (err) {
      onError(err.message || "Failed to delete coding question.");
    }
  };

  const handleBulkImport = async () => {
    onError("");
    let parsed;
    try {
      parsed = JSON.parse(bulkJson);
    } catch {
      onError("Invalid JSON payload for bulk import.");
      return;
    }
    const items = Array.isArray(parsed) ? parsed : parsed?.questions;
    if (!Array.isArray(items) || items.length === 0) {
      onError("Provide a JSON array of coding questions (or { \"questions\": [...] }).");
      return;
    }
    setImporting(true);
    try {
      const res = await adminCodingApi.bulkImportQuestions(items);
      await loadQuestions();
      setBulkJson("");
      setShowBulkImport(false);
      onNotify(
        `Bulk import finished: ${res.created_count} created${
          res.skipped_titles?.length ? `, ${res.skipped_titles.length} skipped (duplicate title)` : ""
        }.`
      );
    } catch (err) {
      onError(err.message || "Bulk import validation failed.");
    } finally {
      setImporting(false);
    }
  };

  const filteredQuestions = useMemo(() => {
    const qLower = searchTerm.trim().toLowerCase();
    return (questions || []).filter((q) => {
      if (diffFilter && q.difficulty !== diffFilter) return false;
      if (
        qLower &&
        !q.title.toLowerCase().includes(qLower) &&
        !q.category.toLowerCase().includes(qLower)
      ) {
        return false;
      }
      return true;
    });
  }, [questions, diffFilter, searchTerm]);

  const countsByDiff = useMemo(() => {
    const counts = { easy: 0, medium: 0, hard: 0 };
    for (const q of questions) {
      if (counts[q.difficulty] !== undefined) counts[q.difficulty] += 1;
    }
    return counts;
  }, [questions]);

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <form
        onSubmit={handleSave}
        className="lg:col-span-6 rounded-2xl border border-slate-200 bg-white p-6 space-y-3"
      >
        <div className="flex items-center justify-between">
          <h2 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <Code2 className="h-4 w-4 text-royal-600" />
            {editingId ? "Edit Coding Question" : "Create Coding Assessment Question"}
          </h2>
          {editingId && (
            <button
              type="button"
              onClick={() => {
                setEditingId(null);
                setForm(EMPTY_FORM);
              }}
              className="text-xs font-semibold text-slate-500 hover:text-navy-900"
            >
              Cancel Edit
            </button>
          )}
        </div>

        <input
          type="text"
          placeholder="Problem Title"
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
        />

        <div className="grid gap-3 sm:grid-cols-5">
          <select
            value={form.difficulty}
            onChange={(e) => setForm({ ...form, difficulty: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
          >
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <input
            type="text"
            placeholder="Category"
            value={form.category}
            onChange={(e) => setForm({ ...form, category: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <input
            type="number"
            min="1"
            max="100"
            placeholder="Marks"
            value={form.marks}
            onChange={(e) => setForm({ ...form, marks: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <input
            type="number"
            min="1"
            max="15"
            placeholder="Time (s)"
            value={form.time_limit_seconds}
            onChange={(e) => setForm({ ...form, time_limit_seconds: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            title="Time limit in seconds"
          />
          <input
            type="number"
            min="64"
            max="512"
            placeholder="Memory (MB)"
            value={form.memory_limit_mb}
            onChange={(e) => setForm({ ...form, memory_limit_mb: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            title="Memory limit in MB"
          />
        </div>

        <textarea
          rows={3}
          placeholder="Problem description"
          value={form.description}
          onChange={(e) => setForm({ ...form, description: e.target.value })}
          className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
        />

        <div className="grid gap-3 sm:grid-cols-2">
          <input
            type="text"
            placeholder="Input format"
            value={form.input_format}
            onChange={(e) => setForm({ ...form, input_format: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <input
            type="text"
            placeholder="Output format"
            value={form.output_format}
            onChange={(e) => setForm({ ...form, output_format: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
        </div>

        <input
          type="text"
          placeholder="Constraints"
          value={form.constraints}
          onChange={(e) => setForm({ ...form, constraints: e.target.value })}
          className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
        />

        <div className="grid gap-3 sm:grid-cols-2">
          <textarea
            rows={2}
            placeholder="Sample input"
            value={form.sample_input}
            onChange={(e) => setForm({ ...form, sample_input: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 font-mono text-xs"
          />
          <textarea
            rows={2}
            placeholder="Sample output"
            value={form.sample_output}
            onChange={(e) => setForm({ ...form, sample_output: e.target.value })}
            className="rounded-xl border border-slate-200 px-3 py-2 font-mono text-xs"
          />
        </div>

        <div className="space-y-2 border-t border-slate-100 pt-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-navy-900">
              Test Cases ({form.test_cases.length})
            </span>
            <button
              type="button"
              onClick={handleAddTestCase}
              className="text-xs font-semibold text-royal-600 hover:underline"
            >
              + Add Test Case
            </button>
          </div>
          {form.test_cases.map((tc, idx) => (
            <div key={idx} className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-2">
              <div className="grid gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="Input"
                  value={tc.input_data}
                  onChange={(e) => {
                    const next = [...form.test_cases];
                    next[idx] = { ...next[idx], input_data: e.target.value };
                    setForm({ ...form, test_cases: next });
                  }}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs"
                />
                <input
                  type="text"
                  placeholder="Expected output"
                  value={tc.expected_output}
                  onChange={(e) => {
                    const next = [...form.test_cases];
                    next[idx] = { ...next[idx], expected_output: e.target.value };
                    setForm({ ...form, test_cases: next });
                  }}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs"
                />
              </div>
              <div className="flex items-center justify-between text-[11px]">
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={tc.is_hidden}
                    onChange={(e) => {
                      const next = [...form.test_cases];
                      next[idx] = {
                        ...next[idx],
                        is_hidden: e.target.checked,
                        is_sample: !e.target.checked,
                      };
                      setForm({ ...form, test_cases: next });
                    }}
                  />
                  Hidden Test Case
                </label>
                {form.test_cases.length > 1 && (
                  <button
                    type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        test_cases: form.test_cases.filter((_, i) => i !== idx),
                      })
                    }
                    className="text-rose-600 hover:underline"
                  >
                    Remove
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-semibold text-navy-900">
          <input
            type="checkbox"
            checked={form.is_published}
            onChange={(e) => setForm({ ...form, is_published: e.target.checked })}
          />
          Publish to Student Coding IDE
        </label>

        <button
          type="submit"
          className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-navy-800"
        >
          <Plus className="h-4 w-4" />
          {editingId ? "Update Coding Question" : "Save Coding Question"}
        </button>
      </form>

      <div className="lg:col-span-6 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-base font-bold text-navy-900">
              Coding Question Bank ({questions.length})
            </h2>
            <p className="text-[11px] text-slate-500">
              Easy: {countsByDiff.easy} • Medium: {countsByDiff.medium} • Hard: {countsByDiff.hard}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowBulkImport((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-royal-200 bg-royal-50 px-3 py-1.5 text-xs font-semibold text-royal-700 hover:bg-royal-100"
          >
            <Upload className="h-3.5 w-3.5" />
            {showBulkImport ? "Close Bulk Import" : "Bulk JSON Import"}
          </button>
        </div>

        {showBulkImport && (
          <div className="rounded-xl border border-royal-200 bg-royal-50/40 p-4 space-y-2.5">
            <p className="text-xs font-bold text-navy-900">
              Paste validated JSON array of Coding Questions
            </p>
            <textarea
              rows={5}
              value={bulkJson}
              onChange={(e) => setBulkJson(e.target.value)}
              placeholder='[{"title": "...", "description": "...", "input_format": "...", "output_format": "...", "constraints": "...", "difficulty": "easy", "category": "Arrays", "marks": 10, "test_cases": [{"input_data": "1", "expected_output": "1", "is_sample": true, "is_hidden": false}]}]'
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 font-mono text-[11px]"
            />
            <button
              type="button"
              disabled={importing}
              onClick={handleBulkImport}
              className="rounded-xl bg-royal-600 px-4 py-2 text-xs font-bold text-white hover:bg-royal-700 disabled:opacity-50"
            >
              {importing ? "Validating & Importing..." : "Validate & Import Questions"}
            </button>
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[160px]">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search title or topic..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full rounded-xl border border-slate-200 pl-8 pr-3 py-1.5 text-xs"
            />
          </div>
          <select
            value={diffFilter}
            onChange={(e) => setDiffFilter(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
          >
            <option value="">All Difficulties</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </div>

        {loading ? (
          <p className="mt-4 text-sm text-slate-500">Loading coding bank...</p>
        ) : (
          <ul className="space-y-3 max-h-[640px] overflow-y-auto pr-1">
            {filteredQuestions.map((q) => (
              <li
                key={q.id}
                className="rounded-xl border border-slate-100 bg-slate-50 p-4 space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold text-navy-900">{q.title}</p>
                    <p className="text-xs text-slate-500">
                      {q.category} • {q.difficulty} • {q.marks} Marks • {q.test_cases.length} cases (
                      {q.test_cases.filter((t) => t.is_hidden).length} hidden) • {q.time_limit_seconds}s /{" "}
                      {q.memory_limit_mb}MB
                    </p>
                    {q.usage_stats && (
                      <p className="mt-1 inline-flex items-center gap-1.5 text-[11px] font-medium text-royal-700">
                        <BarChart3 className="h-3 w-3" />
                        Assigned: {q.usage_stats.attempts_assigned} • Submissions:{" "}
                        {q.usage_stats.total_submissions} • Pass rate:{" "}
                        {q.usage_stats.pass_rate_percent}%
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => handleTogglePublish(q)}
                      className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-100"
                      title={q.is_published ? "Unpublish" : "Publish"}
                    >
                      {q.is_published ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleEdit(q)}
                      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-royal-700 hover:bg-royal-50"
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(q.id)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      aria-label="Delete coding question"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
