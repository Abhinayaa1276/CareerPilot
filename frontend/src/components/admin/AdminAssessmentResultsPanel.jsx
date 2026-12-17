import React, { useCallback, useEffect, useState } from "react";
import { Award, ClipboardCheck, Code2, HelpCircle, Search } from "lucide-react";
import { adminApi } from "../../services/api";

export function AdminAssessmentResultsPanel({ onError }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [branchFilter, setBranchFilter] = useState("");
  const [diffFilter, setDiffFilter] = useState("");
  const [reviewMarks, setReviewMarks] = useState({});

  const loadResults = useCallback(async () => {
    setLoading(true);
    try {
      const res = await adminApi.listAssessmentResults({
        ...(search.trim() ? { search: search.trim() } : {}),
        ...(typeFilter ? { assessment_type: typeFilter } : {}),
        ...(branchFilter ? { branch_code: branchFilter } : {}),
        ...(diffFilter ? { difficulty: diffFilter } : {}),
      });
      setData(res);
    } catch (err) {
      onError?.(err.message || "Unable to load assessment results.");
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter, branchFilter, diffFilter, onError]);

  const handleReviewAnswer = async (ans, isCorrect) => {
    try {
      const marks = Number(reviewMarks[ans.answer_id] ?? (isCorrect ? ans.max_marks : 0));
      await adminApi.reviewAssessmentAnswer(ans.answer_id, {
        marks_awarded: marks,
        is_correct: isCorrect,
        feedback: `Reviewed by admin (${marks}/${ans.max_marks} marks).`,
      });
      loadResults();
    } catch (err) {
      onError?.(err.message || "Unable to submit answer review.");
    }
  };

  useEffect(() => {
    loadResults();
  }, [loadResults]);

  const codingSummary = data?.coding_summary || {};
  const quizSummary = data?.quiz_summary || {};
  const pendingAnswers = data?.pending_review_answers || [];
  const codingRows = data?.coding_results || [];
  const writtenRows = data?.written_results || [];
  const quizRows = data?.quiz_results || [];

  const combinedRows = [...codingRows, ...writtenRows, ...quizRows].sort(
    (a, b) => new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime()
  );

  return (
    <div className="space-y-6">
      {/* Coding Performance Breakdown (Moved from Dashboard into Assessment Management) */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <p className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
            <Code2 className="h-3.5 w-3.5 text-royal-600" /> Coding Attempts
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-navy-900">
            {codingSummary.total_attempts ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Submitted Coding Runs</p>
          <p className="mt-1 font-display text-2xl font-bold text-navy-900">
            {codingSummary.submitted_count ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <p className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
            <Award className="h-3.5 w-3.5 text-emerald-600" /> Coding Pass Rate
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-emerald-700">
            {codingSummary.pass_rate ?? 0}%
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <p className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
            <ClipboardCheck className="h-3.5 w-3.5 text-indigo-600" /> Avg Coding Score
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-navy-900">
            {codingSummary.avg_percentage ?? 0}%
          </p>
        </div>
      </div>

      {((codingSummary.by_difficulty || []).length > 0 || (codingSummary.by_language || []).length > 0) && (
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2 text-xs">
            <h3 className="font-display text-sm font-bold text-navy-900">Coding Attempts by Difficulty</h3>
            {(codingSummary.by_difficulty || []).map((d) => (
              <div key={d.label} className="flex justify-between rounded-lg bg-slate-50 px-3 py-1.5">
                <span className="capitalize font-medium">{d.label}</span>
                <span className="font-bold text-navy-900">{d.count}</span>
              </div>
            ))}
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2 text-xs">
            <h3 className="font-display text-sm font-bold text-navy-900">Coding Attempts by Language</h3>
            {(codingSummary.by_language || []).map((l) => (
              <div key={l.label} className="flex justify-between rounded-lg bg-slate-50 px-3 py-1.5">
                <span className="uppercase font-medium">{l.label}</span>
                <span className="font-bold text-navy-900">{l.count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Separated Quiz Summary KPIs */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <p className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
            <HelpCircle className="h-3.5 w-3.5 text-purple-600" /> Daily Quiz Attempts
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-navy-900">
            {quizSummary.total_quizzes ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Quiz MCQ Accuracy</p>
          <p className="mt-1 font-display text-2xl font-bold text-purple-700">
            {quizSummary.avg_percentage ?? 0}%
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Written Answers Pending Review</p>
          <p className="mt-1 font-display text-2xl font-bold text-amber-600">
            {pendingAnswers.length}
          </p>
        </div>
      </div>

      {pendingAnswers.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/40 p-5 space-y-3">
          <h3 className="font-display text-sm font-bold text-navy-900">
            Written Practical Answers Flagged for Review ({pendingAnswers.length})
          </h3>
          <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
            {pendingAnswers.map((ans) => (
              <div key={ans.answer_id} className="rounded-xl border border-amber-200 bg-white p-3.5 text-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-navy-900">
                    {ans.student_name} ({ans.branch_code || "—"} • {ans.subject || "General"})
                  </span>
                  <span className="text-slate-500">Max: {ans.max_marks} marks</span>
                </div>
                <p className="font-medium text-slate-800">{ans.question}</p>
                <p className="rounded-lg bg-slate-50 p-2 text-slate-700">{ans.submitted_answer}</p>
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    type="number"
                    step="0.5"
                    min="0"
                    max={ans.max_marks}
                    placeholder={`Marks (0-${ans.max_marks})`}
                    value={reviewMarks[ans.answer_id] ?? ans.marks_awarded}
                    onChange={(e) => setReviewMarks((p) => ({ ...p, [ans.answer_id]: e.target.value }))}
                    className="w-28 rounded-lg border border-slate-200 px-2.5 py-1 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => handleReviewAnswer(ans, true)}
                    className="rounded-lg bg-emerald-600 px-3 py-1 font-semibold text-white hover:bg-emerald-700"
                  >
                    Approve &amp; Save Marks
                  </button>
                  <button
                    type="button"
                    onClick={() => handleReviewAnswer(ans, false)}
                    className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1 font-semibold text-rose-700 hover:bg-rose-100"
                  >
                    Needs Revision
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Search & Filter */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 flex flex-wrap gap-3 items-center justify-between">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            placeholder="Search by student name, email, subject, or title..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-xs"
          />
        </div>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
        >
          <option value="">All Assessment Types</option>
          <option value="coding">Coding IDE</option>
          <option value="written">Practical / Numerical / Written</option>
          <option value="quiz">Daily Quizzes</option>
        </select>
        <select
          value={branchFilter}
          onChange={(e) => setBranchFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
        >
          <option value="">All Branches</option>
          {["CE", "EEE", "ECE", "ME", "CSE", "IT", "AIML", "COMMON"].map((b) => (
            <option key={b} value={b}>{b}</option>
          ))}
        </select>
        <select
          value={diffFilter}
          onChange={(e) => setDiffFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
        >
          <option value="">All Difficulties</option>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
      </div>

      {/* Consolidated Results Table */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 overflow-x-auto">
        <h3 className="font-display text-sm font-bold text-navy-900 mb-3">
          Recorded Assessment Results ({combinedRows.length})
        </h3>
        {loading ? (
          <p className="py-8 text-center text-xs text-slate-500">Loading assessment results...</p>
        ) : combinedRows.length === 0 ? (
          <p className="py-8 text-center text-xs text-slate-500">No assessment results match your filter.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-500 uppercase">
              <tr>
                <th className="py-2 pr-3">Student</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Assessment / Topic</th>
                <th className="py-2 pr-3">Score</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {combinedRows.map((row) => (
                <tr key={`${row.type}-${row.id}`}>
                  <td className="py-2.5 pr-3">
                    <p className="font-semibold text-navy-900">{row.student_name}</p>
                    <p className="text-[11px] text-slate-500">{row.student_email}</p>
                  </td>
                  <td className="py-2.5 pr-3 uppercase font-semibold text-royal-700">
                    {row.type}
                    {row.language ? ` (${row.language})` : ""}
                  </td>
                  <td className="py-2.5 pr-3 text-navy-900 font-medium">{row.title}</td>
                  <td className="py-2.5 pr-3 font-bold text-navy-900">
                    {row.score}/{row.max_score} ({row.percentage}%)
                  </td>
                  <td className="py-2.5 pr-3 capitalize text-slate-600">{row.status}</td>
                  <td className="py-2.5 text-slate-500 whitespace-nowrap">
                    {row.created_at ? new Date(row.created_at).toLocaleDateString() : "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
