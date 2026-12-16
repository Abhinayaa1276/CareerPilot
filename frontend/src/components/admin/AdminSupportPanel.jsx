import React, { useCallback, useEffect, useState } from "react";
import { LifeBuoy, Mail, Search, Send, UserCheck } from "lucide-react";
import { adminApi } from "../../services/api";

const STATUS_BADGES = {
  open: "bg-rose-50 text-rose-700 border-rose-200",
  in_progress: "bg-amber-50 text-amber-700 border-amber-200",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  closed: "bg-slate-100 text-slate-600 border-slate-200",
};

const STATUS_LABELS = {
  open: "Open",
  in_progress: "In Progress",
  resolved: "Resolved",
  closed: "Closed",
};

export function AdminSupportPanel({ canWrite = false, onNotify, onError }) {
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState([]);
  const [summary, setSummary] = useState({ total: 0, open: 0, in_progress: 0, resolved: 0, closed: 0 });
  const [assignees, setAssignees] = useState([]);
  const [selected, setSelected] = useState(null);

  const [filters, setFilters] = useState({
    search: "",
    status: "",
    category: "",
    source: "",
    date_from: "",
    date_to: "",
  });

  const [editState, setEditState] = useState({
    status: "open",
    assigned_to_id: "",
    admin_notes: "",
  });
  const [saving, setSaving] = useState(false);

  const fetchInbox = useCallback(async () => {
    setLoading(true);
    try {
      const cleanParams = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => String(v || "").trim() !== "")
      );
      const res = await adminApi.listSupportRequests(cleanParams);
      const list = res?.items || [];
      setItems(list);
      setSummary(res?.summary || { total: list.length, open: 0, in_progress: 0, resolved: 0, closed: 0 });
      setAssignees(res?.assignees || []);
      setSelected((prev) => {
        if (!list.length) return null;
        if (prev) {
          const match = list.find((i) => i.source === prev.source && i.id === prev.id);
          if (match) return match;
        }
        return list[0];
      });
    } catch (err) {
      onError?.(err.message || "Unable to load support requests.");
    } finally {
      setLoading(false);
    }
  }, [filters, onError]);

  useEffect(() => {
    fetchInbox();
  }, [fetchInbox]);

  useEffect(() => {
    if (selected) {
      setEditState({
        status: selected.status || "open",
        assigned_to_id: selected.assigned_to_id ? String(selected.assigned_to_id) : "",
        admin_notes: selected.admin_notes || "",
      });
    }
  }, [selected]);

  const handleSave = async (e) => {
    e.preventDefault();
    if (!selected || !canWrite) return;
    setSaving(true);
    try {
      const payload = {
        status: editState.status,
        admin_notes: editState.admin_notes,
        clear_assignee: editState.assigned_to_id === "",
        assigned_to_id: editState.assigned_to_id ? Number(editState.assigned_to_id) : null,
      };
      const updated = await adminApi.updateSupportRequest(selected.source, selected.id, payload);
      setSelected(updated);
      setItems((prev) =>
        prev.map((row) =>
          row.source === updated.source && row.id === updated.id ? updated : row
        )
      );
      onNotify?.(`Updated ${selected.source === "support_ticket" ? "Support Ticket" : "Contact Inquiry"} #${selected.id}.`);
      fetchInbox();
    } catch (err) {
      onError?.(err.message || "Unable to update request.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Status Summary Bar */}
      <div className="grid gap-3 grid-cols-2 sm:grid-cols-5">
        {[
          { label: "Total Requests", val: summary.total, tone: "bg-white border-slate-200 text-navy-900" },
          { label: "Open", val: summary.open, tone: "bg-rose-50 border-rose-200 text-rose-700" },
          { label: "In Progress", val: summary.in_progress, tone: "bg-amber-50 border-amber-200 text-amber-700" },
          { label: "Resolved", val: summary.resolved, tone: "bg-emerald-50 border-emerald-200 text-emerald-700" },
          { label: "Closed", val: summary.closed, tone: "bg-slate-50 border-slate-200 text-slate-600" },
        ].map((card) => (
          <div key={card.label} className={`rounded-2xl border px-4 py-3 ${card.tone}`}>
            <p className="text-[11px] font-semibold uppercase tracking-wide opacity-80">{card.label}</p>
            <p className="mt-1 font-display text-xl font-bold">{card.val ?? 0}</p>
          </div>
        ))}
      </div>

      {/* Filters */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={filters.search}
            onChange={(e) => setFilters({ ...filters, search: e.target.value })}
            placeholder="Search requester, email, #ID, subject..."
            className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <select
          value={filters.source}
          onChange={(e) => setFilters({ ...filters, source: e.target.value })}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Sources</option>
          <option value="support_ticket">Student Support Tickets</option>
          <option value="contact_inquiry">Homepage Contact Inquiries</option>
        </select>
        <select
          value={filters.status}
          onChange={(e) => setFilters({ ...filters, status: e.target.value })}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="open">Open</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
          <option value="closed">Closed</option>
        </select>
        <input
          type="text"
          value={filters.category}
          onChange={(e) => setFilters({ ...filters, category: e.target.value })}
          placeholder="Category (e.g. Technical Issue)"
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
        />
        <div className="flex gap-2">
          <input
            type="date"
            value={filters.date_from}
            onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
            className="flex-1 rounded-xl border border-slate-200 px-2 py-2 text-xs"
            aria-label="From date"
          />
          <input
            type="date"
            value={filters.date_to}
            onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
            className="flex-1 rounded-xl border border-slate-200 px-2 py-2 text-xs"
            aria-label="To date"
          />
        </div>
      </div>

      {/* Inbox Split View */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white overflow-hidden">
          <div className="border-b border-slate-200 px-4 py-3 flex items-center justify-between">
            <h2 className="font-display text-sm font-bold text-navy-900">
              Inbox ({items.length})
            </h2>
            <button
              type="button"
              onClick={fetchInbox}
              className="text-xs font-semibold text-royal-600 hover:underline"
            >
              Refresh
            </button>
          </div>
          {loading ? (
            <div className="p-6 text-center text-xs text-slate-500">Loading inbox...</div>
          ) : items.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">
              No support tickets or contact inquiries match your filters.
            </div>
          ) : (
            <ul className="divide-y divide-slate-100 max-h-[540px] overflow-y-auto">
              {items.map((item) => {
                const isSelected = selected?.source === item.source && selected?.id === item.id;
                return (
                  <li key={`${item.source}-${item.id}`}>
                    <button
                      type="button"
                      onClick={() => setSelected(item)}
                      className={`w-full text-left px-4 py-3.5 transition ${
                        isSelected ? "bg-royal-50/70 border-l-4 border-royal-600" : "hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500">
                          {item.source === "support_ticket" ? (
                            <LifeBuoy className="h-3.5 w-3.5 text-royal-600" />
                          ) : (
                            <Mail className="h-3.5 w-3.5 text-cyan-600" />
                          )}
                          #{item.id} · {item.category}
                        </span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                            STATUS_BADGES[item.status] || STATUS_BADGES.open
                          }`}
                        >
                          {STATUS_LABELS[item.status] || item.status}
                        </span>
                      </div>
                      <p className="mt-1 text-sm font-bold text-navy-900 truncate">{item.subject}</p>
                      <p className="text-xs text-slate-500 truncate">
                        {item.requester_name} ({item.requester_email})
                      </p>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6">
          {!selected ? (
            <div className="py-12 text-center text-sm text-slate-500">
              Select a support ticket or contact inquiry from the inbox to inspect details.
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                    {selected.source === "support_ticket" ? "Student Support Ticket" : "Homepage Contact Inquiry"} #{selected.id}
                  </span>
                  <h3 className="mt-2 font-display text-lg font-bold text-navy-900">
                    {selected.subject}
                  </h3>
                  <p className="text-xs text-slate-500 mt-1">
                    From <strong>{selected.requester_name}</strong> ({selected.requester_email}) · Category:{" "}
                    <span className="font-semibold">{selected.category}</span>
                  </p>
                </div>
                <span
                  className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                    STATUS_BADGES[selected.status] || STATUS_BADGES.open
                  }`}
                >
                  {STATUS_LABELS[selected.status] || selected.status}
                </span>
              </div>

              <div className="rounded-xl border border-slate-100 bg-slate-50 p-4 text-sm text-slate-700 whitespace-pre-wrap">
                {selected.description}
              </div>

              <div className="grid gap-2 text-xs text-slate-500 sm:grid-cols-2">
                <div>
                  Submitted:{" "}
                  <strong className="text-navy-900">
                    {selected.created_at ? new Date(selected.created_at).toLocaleString() : "-"}
                  </strong>
                </div>
                <div>
                  Resolved:{" "}
                  <strong className="text-navy-900">
                    {selected.resolved_at ? new Date(selected.resolved_at).toLocaleString() : "Not yet resolved"}
                  </strong>
                </div>
                {selected.attachment_name && (
                  <div className="sm:col-span-2">
                    Attachment reference: <strong className="text-navy-900">{selected.attachment_name}</strong>
                  </div>
                )}
              </div>

              <form onSubmit={handleSave} className="space-y-4 border-t border-slate-100 pt-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Status
                    </label>
                    <select
                      value={editState.status}
                      disabled={!canWrite}
                      onChange={(e) => setEditState({ ...editState, status: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm disabled:bg-slate-50"
                    >
                      <option value="open">Open</option>
                      <option value="in_progress">In Progress</option>
                      <option value="resolved">Resolved</option>
                      <option value="closed">Closed</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Assigned Administrator
                    </label>
                    <div className="relative">
                      <UserCheck className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                      <select
                        value={editState.assigned_to_id}
                        disabled={!canWrite}
                        onChange={(e) =>
                          setEditState({ ...editState, assigned_to_id: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm disabled:bg-slate-50"
                      >
                        <option value="">Unassigned</option>
                        {assignees.map((adm) => (
                          <option key={adm.id} value={String(adm.id)}>
                            {adm.full_name} ({adm.admin_role})
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Internal Admin Notes{" "}
                    <span className="font-normal text-slate-400">(never visible to students)</span>
                  </label>
                  <textarea
                    rows={3}
                    disabled={!canWrite}
                    value={editState.admin_notes}
                    onChange={(e) => setEditState({ ...editState, admin_notes: e.target.value })}
                    placeholder="Record investigation steps, resolution notes, or internal follow-ups..."
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>

                {canWrite && (
                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
                  >
                    <Send className="h-3.5 w-3.5" />
                    {saving ? "Saving..." : "Update Request"}
                  </button>
                )}
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
