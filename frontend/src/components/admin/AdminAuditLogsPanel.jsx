import React, { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Search, ShieldCheck } from "lucide-react";
import { adminApi } from "../../services/api";

export function AdminAuditLogsPanel({ onError }) {
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    actor_email: "",
    action: "",
    target_type: "",
    status: "",
    date_from: "",
    date_to: "",
  });

  const loadLogs = useCallback(async () => {
    setLoading(true);
    try {
      const clean = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => String(v || "").trim() !== "")
      );
      const res = await adminApi.listAuditLogs({ ...clean, page, page_size: pageSize });
      setLogs(res?.items || []);
      setTotal(res?.total || 0);
    } catch (err) {
      onError?.(err.message || "Unable to load audit logs.");
    } finally {
      setLoading(false);
    }
  }, [filters, page, pageSize, onError]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-900 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-navy-900">
              Append-Only Administrator Audit Trail
            </h2>
            <p className="text-xs text-slate-500">
              Read-only security ledger of administrative actions and denied permission attempts ({total} entries).
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={loadLogs}
          className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            placeholder="Actor email..."
            value={filters.actor_email}
            onChange={(e) => {
              setPage(1);
              setFilters({ ...filters, actor_email: e.target.value });
            }}
            className="w-full rounded-xl border border-slate-200 py-2 pl-8 pr-3 text-xs"
          />
        </div>
        <input
          type="text"
          placeholder="Action (e.g. verify_resource)"
          value={filters.action}
          onChange={(e) => {
            setPage(1);
            setFilters({ ...filters, action: e.target.value });
          }}
          className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
        />
        <input
          type="text"
          placeholder="Target type (e.g. student)"
          value={filters.target_type}
          onChange={(e) => {
            setPage(1);
            setFilters({ ...filters, target_type: e.target.value });
          }}
          className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
        />
        <select
          value={filters.status}
          onChange={(e) => {
            setPage(1);
            setFilters({ ...filters, status: e.target.value });
          }}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
        >
          <option value="">All Statuses</option>
          <option value="success">Success</option>
          <option value="denied">Denied (RBAC)</option>
        </select>
        <input
          type="date"
          value={filters.date_from}
          onChange={(e) => {
            setPage(1);
            setFilters({ ...filters, date_from: e.target.value });
          }}
          className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
          aria-label="From date"
        />
        <input
          type="date"
          value={filters.date_to}
          onChange={(e) => {
            setPage(1);
            setFilters({ ...filters, date_to: e.target.value });
          }}
          className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
          aria-label="To date"
        />
      </div>

      {/* Log Table */}
      <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Administrator</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Target</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Metadata</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-slate-500">
                    Loading audit records...
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-slate-500">
                    No audit records found matching your filters.
                  </td>
                </tr>
              ) : (
                logs.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 whitespace-nowrap text-slate-500">
                      {row.created_at ? new Date(row.created_at).toLocaleString() : "-"}
                    </td>
                    <td className="px-4 py-3 font-semibold text-navy-900">{row.actor_email}</td>
                    <td className="px-4 py-3 text-slate-600">{row.actor_admin_role}</td>
                    <td className="px-4 py-3 font-mono text-[11px] text-navy-900">{row.action}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {row.target_type}
                      {row.target_id ? ` #${row.target_id}` : ""}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                          row.status === "success"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-rose-50 text-rose-700"
                        }`}
                      >
                        {row.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 max-w-xs truncate font-mono text-[11px] text-slate-500">
                      {row.metadata && Object.keys(row.metadata).length > 0
                        ? JSON.stringify(row.metadata)
                        : "-"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="border-t border-slate-200 px-4 py-3 flex items-center justify-between text-xs text-slate-600">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 font-semibold disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" /> Prev
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 font-semibold disabled:opacity-40"
            >
              Next <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
