import React, { useCallback, useEffect, useState } from "react";
import { Download, FileSpreadsheet, Filter, RefreshCw } from "lucide-react";
import { adminApi } from "../../services/api";

function ReportBars({ title, items, emptyText, color = "bg-royal-600" }) {
  const maxVal = Math.max(...(items || []).map((i) => Number(i.count || 0)), 1);
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5">
      <h3 className="font-display text-sm font-bold text-navy-900 mb-3">{title}</h3>
      {!items || items.length === 0 ? (
        <p className="text-xs text-slate-500 py-3">{emptyText}</p>
      ) : (
        <ul className="space-y-2.5">
          {items.map((item) => (
            <li key={item.label} className="space-y-1">
              <div className="flex justify-between text-xs font-semibold text-navy-900">
                <span className="truncate pr-2">{item.label}</span>
                <span className="text-slate-600">{item.count}</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-2 rounded-full ${color}`}
                  style={{ width: `${Math.min(100, (Number(item.count || 0) / maxVal) * 100)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function AdminReportsPanel({ onNotify, onError }) {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState("");
  const [filters, setFilters] = useState({
    date_from: "",
    date_to: "",
    branch: "",
    career: "",
    assessment_id: "",
  });

  const loadReports = useCallback(async () => {
    setLoading(true);
    try {
      const clean = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => String(v || "").trim() !== "")
      );
      const data = await adminApi.getDetailedReports(clean);
      setReport(data);
    } catch (err) {
      onError?.(err.message || "Unable to load detailed analytics report.");
    } finally {
      setLoading(false);
    }
  }, [filters, onError]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleExport = async (format) => {
    setExporting(format);
    try {
      const clean = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => String(v || "").trim() !== "")
      );
      const { blob, filename } = await adminApi.exportDetailedReports(format, clean);
      const objUrl = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(objUrl);
      onNotify?.(`Exported ${filename}.`);
    } catch (err) {
      onError?.(err.message || "Unable to export analytics report.");
    } finally {
      setExporting("");
    }
  };

  const summary = report?.summary || {};
  const availableBranches = report?.available_filters?.branches || [];
  const availableAssessments = report?.available_filters?.assessments || [];

  return (
    <div className="space-y-6">
      {/* Header & Export Toolbar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">
            Detailed Platform Reports &amp; Analytics
          </h2>
          <p className="text-xs text-slate-500">
            Filter student registrations, career interests, assessments, coding pass rates, roadmaps, study activity, and AI usage.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={exporting === "csv"}
            onClick={() => handleExport("csv")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "csv" ? "Exporting..." : "Export CSV"}
          </button>
          <button
            type="button"
            disabled={exporting === "xlsx"}
            onClick={() => handleExport("xlsx")}
            className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-50"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" />
            {exporting === "xlsx" ? "Exporting..." : "Export Excel (.xlsx)"}
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-6 items-end">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">From Date</label>
          <input
            type="date"
            value={filters.date_from}
            onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">To Date</label>
          <input
            type="date"
            value={filters.date_to}
            onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Branch / Dept</label>
          <select
            value={filters.branch}
            onChange={(e) => setFilters({ ...filters, branch: e.target.value })}
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
          >
            <option value="">All Branches</option>
            {availableBranches.map((b) => (
              <option key={b} value={b}>{b}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Career / Role</label>
          <input
            type="text"
            placeholder="e.g. Java Developer"
            value={filters.career}
            onChange={(e) => setFilters({ ...filters, career: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Assessment</label>
          <select
            value={filters.assessment_id}
            onChange={(e) => setFilters({ ...filters, assessment_id: e.target.value })}
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
          >
            <option value="">All Assessments</option>
            {availableAssessments.map((a) => (
              <option key={a.id} value={a.id}>{a.title}</option>
            ))}
          </select>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={loadReports}
            className="flex-1 inline-flex items-center justify-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Apply
          </button>
          <button
            type="button"
            onClick={() =>
              setFilters({ date_from: "", date_to: "", branch: "", career: "", assessment_id: "" })
            }
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-600 hover:bg-slate-50"
          >
            <Filter className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Filtered Summary KPIs */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 text-xs">
        {[
          { label: "Matched Students", value: summary.students_matched ?? 0 },
          { label: "Assessment Avg", value: `${summary.avg_assessment_score ?? 0}% (${summary.assessments_completed ?? 0})` },
          { label: "Coding Pass Rate", value: `${summary.coding_pass_rate ?? 0}% (${summary.coding_attempts ?? 0})` },
          { label: "Roadmaps Completed", value: `${summary.roadmaps_completed ?? 0}/${summary.roadmaps_total ?? 0}` },
          { label: "Study Logs / AI Runs", value: `${summary.study_activities ?? 0} / ${summary.ai_executions ?? 0}` },
        ].map((card) => (
          <div key={card.label} className="rounded-2xl border border-slate-200 bg-white p-4">
            <p className="text-[11px] font-semibold uppercase text-slate-500">{card.label}</p>
            <p className="mt-1 font-display text-lg font-bold text-navy-900">{card.value}</p>
          </div>
        ))}
      </div>

      {/* Detailed Report Charts */}
      <div className="grid gap-5 lg:grid-cols-2">
        <ReportBars
          title="Student Registration Analytics"
          items={report?.registration_trends || []}
          emptyText="No registrations match your filter window."
          color="bg-royal-600"
        />
        <ReportBars
          title="Career Interest Trends"
          items={report?.career_interest_trends || []}
          emptyText="No student career goals recorded for this filter."
          color="bg-indigo-600"
        />
        <ReportBars
          title="Branch-wise Distribution"
          items={report?.branch_distribution || []}
          emptyText="No branch distribution records."
          color="bg-cyan-600"
        />
        <ReportBars
          title="Graduation-Year Distribution"
          items={(report?.graduation_year_distribution || []).map((g) => ({
            label: `Class of ${g.label}`,
            count: g.count,
          }))}
          emptyText="No graduation-year records."
          color="bg-purple-600"
        />
        <ReportBars
          title="Coding Performance by Difficulty"
          items={report?.coding_by_difficulty || []}
          emptyText="No coding attempts recorded for this filter."
          color="bg-navy-900"
        />
        <ReportBars
          title="AI Usage Statistics by Agent"
          items={report?.ai_usage_by_agent || []}
          emptyText="No AI executions recorded for this filter."
          color="bg-amber-600"
        />
      </div>

      {/* Study Activity & Roadmap Tasks Summary */}
      <div className="grid gap-5 lg:grid-cols-2">
        <ReportBars
          title="Study Activity by Status"
          items={report?.study_activity_breakdown || []}
          emptyText="No study activity entries recorded for this filter."
          color="bg-emerald-600"
        />
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2 text-xs">
          <h3 className="font-display text-sm font-bold text-navy-900">Roadmap Task Completion</h3>
          <p className="text-slate-600">
            Completed Tasks:{" "}
            <strong className="text-navy-900">
              {report?.roadmap_tasks?.completed ?? 0} / {report?.roadmap_tasks?.total ?? 0}
            </strong>
          </p>
          <p className="text-slate-600">
            AI Fallback Rate in Scope:{" "}
            <strong className="text-amber-700">{summary.ai_fallback_rate ?? 0}%</strong>
          </p>
        </div>
      </div>
    </div>
  );
}
