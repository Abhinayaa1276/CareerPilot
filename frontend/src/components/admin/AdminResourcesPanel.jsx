import React, { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Edit3,
  ExternalLink,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
  XCircle,
} from "lucide-react";
import { adminApi } from "../../services/api";

const EMPTY_FORM = {
  title: "",
  url: "",
  description: "",
  resource_type: "article",
  skill_id: "",
  related_branch: "",
  related_exam: "",
  related_role: "",
  topic: "",
  difficulty: "beginner",
  provider: "",
};

function isValidHttpUrl(val) {
  try {
    const parsed = new URL((val || "").trim());
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function AdminResourcesPanel({ skills = [], canWrite = false, onNotify, onError }) {
  const [resources, setResources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState(EMPTY_FORM);
  const [editingId, setEditingId] = useState(null);
  const [saving, setSaving] = useState(false);

  const [filters, setFilters] = useState({
    search: "",
    branch: "",
    exam: "",
    topic: "",
    resource_type: "",
    verification_status: "",
  });
  const [probingId, setProbingId] = useState(null);

  const loadResources = useCallback(async () => {
    setLoading(true);
    try {
      const params = {};
      if (filters.search.trim()) params.search = filters.search.trim();
      if (filters.branch.trim()) params.branch = filters.branch.trim();
      if (filters.exam.trim()) params.exam = filters.exam.trim();
      if (filters.topic.trim()) params.topic = filters.topic.trim();
      if (filters.resource_type) params.resource_type = filters.resource_type;
      if (filters.verification_status) params.verification_status = filters.verification_status;
      const list = await adminApi.listResources(params);
      setResources(Array.isArray(list) ? list : []);
    } catch (err) {
      onError?.(err.message || "Unable to load learning resources.");
    } finally {
      setLoading(false);
    }
  }, [filters, onError]);

  useEffect(() => {
    loadResources();
  }, [loadResources]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!canWrite) return;
    if (!form.title.trim()) {
      onError?.("Resource title is required.");
      return;
    }
    if (!isValidHttpUrl(form.url)) {
      onError?.("Please provide a valid http:// or https:// resource URL.");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...form,
        title: form.title.trim(),
        url: form.url.trim(),
        skill_id: form.skill_id ? Number(form.skill_id) : null,
        description: form.description.trim() || null,
        related_branch: form.related_branch.trim() || null,
        related_exam: form.related_exam.trim() || null,
        related_role: form.related_role.trim() || null,
        topic: form.topic.trim() || null,
        provider: form.provider.trim() || null,
      };
      if (editingId) {
        await adminApi.updateResource(editingId, payload);
        onNotify?.("Learning resource updated.");
      } else {
        await adminApi.createResource(payload);
        onNotify?.("Learning resource added (pending manual verification).");
      }
      setForm(EMPTY_FORM);
      setEditingId(null);
      loadResources();
    } catch (err) {
      onError?.(err.message || "Unable to save resource.");
    } finally {
      setSaving(false);
    }
  };

  const handleEdit = (item) => {
    setEditingId(item.id);
    setForm({
      title: item.title || "",
      url: item.url || "",
      description: item.description || "",
      resource_type: item.resource_type || "article",
      skill_id: item.skill_id ? String(item.skill_id) : "",
      related_branch: item.related_branch || "",
      related_exam: item.related_exam || "",
      related_role: item.related_role || "",
      topic: item.topic || "",
      difficulty: item.difficulty || "beginner",
      provider: item.provider || "",
    });
  };

  const handleCheckLink = async (item) => {
    if (!canWrite) return;
    setProbingId(item.id);
    try {
      const res = await adminApi.checkResourceLink(item.id);
      if (res?.probe?.reachable) {
        onNotify?.(`Link reachable (HTTP ${res.probe.http_status || 200}). Ready for verification.`);
      } else {
        onError?.(`Link check failed: ${res?.probe?.error || "Unreachable"}. Marked as broken.`);
      }
      loadResources();
    } catch (err) {
      onError?.(err.message || "Unable to probe link.");
    } finally {
      setProbingId(null);
    }
  };

  const handleVerifyAction = async (item, status, reverify = false, runLinkCheck = false) => {
    if (!canWrite) return;
    try {
      await adminApi.verifyResource(item.id, {
        status,
        is_verified: status === "verified",
        reverify,
        run_link_check: runLinkCheck,
      });
      const labels = {
        verified: reverify ? `Re-verified "${item.title}".` : `Verified "${item.title}".`,
        broken: `Marked "${item.title}" as broken/inaccessible.`,
        unverified: `Marked "${item.title}" as unverified.`,
        pending: `Moved "${item.title}" back to pending review.`,
      };
      onNotify?.(labels[status] || "Verification status updated.");
      loadResources();
    } catch (err) {
      onError?.(err.message || "Unable to update verification status.");
      loadResources();
    }
  };

  const handleDelete = async (item) => {
    if (!canWrite) return;
    if (!window.confirm(`Delete learning resource "${item.title}"? This action cannot be undone.`)) {
      return;
    }
    try {
      await adminApi.deleteResource(item.id);
      if (editingId === item.id) {
        setEditingId(null);
        setForm(EMPTY_FORM);
      }
      onNotify?.("Learning resource deleted.");
      loadResources();
    } catch (err) {
      onError?.(err.message || "Unable to delete resource.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Filters */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={filters.search}
            onChange={(e) => setFilters({ ...filters, search: e.target.value })}
            placeholder="Search title, URL, provider, topic..."
            className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <input
          type="text"
          value={filters.branch}
          onChange={(e) => setFilters({ ...filters, branch: e.target.value })}
          placeholder="Branch (e.g. CSE, ECE)"
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
        />
        <input
          type="text"
          value={filters.exam}
          onChange={(e) => setFilters({ ...filters, exam: e.target.value })}
          placeholder="Exam (e.g. GATE CS)"
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
        />
        <select
          value={filters.resource_type}
          onChange={(e) => setFilters({ ...filters, resource_type: e.target.value })}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Types</option>
          <option value="article">Article</option>
          <option value="course">Course</option>
          <option value="documentation">Documentation</option>
          <option value="video">Video</option>
          <option value="project">Project</option>
        </select>
        <select
          value={filters.verification_status}
          onChange={(e) => setFilters({ ...filters, verification_status: e.target.value })}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Verification States</option>
          <option value="pending">Pending Verification</option>
          <option value="verified">Verified</option>
          <option value="broken">Broken / Inaccessible</option>
          <option value="unverified">Unverified</option>
        </select>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {canWrite && (
          <form
            onSubmit={handleSubmit}
            className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-3 h-fit"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-display text-base font-bold text-navy-900">
                {editingId ? "Edit Learning Resource" : "Add Learning Resource"}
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
              placeholder="Resource Title *"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <input
              type="url"
              placeholder="https://docs.python.org/3/ *"
              value={form.url}
              onChange={(e) => setForm({ ...form, url: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <textarea
              rows={2}
              placeholder="Brief description of what learners gain..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <select
                value={form.resource_type}
                onChange={(e) => setForm({ ...form, resource_type: e.target.value })}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
              >
                <option value="article">Article</option>
                <option value="course">Course</option>
                <option value="documentation">Documentation</option>
                <option value="video">Video</option>
                <option value="project">Project</option>
              </select>
              <select
                value={form.difficulty}
                onChange={(e) => setForm({ ...form, difficulty: e.target.value })}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <select
                value={form.skill_id}
                onChange={(e) => setForm({ ...form, skill_id: e.target.value })}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
              >
                <option value="">Optional Skill</option>
                {skills.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Branch (e.g. CSE, ECE)"
                value={form.related_branch}
                onChange={(e) => setForm({ ...form, related_branch: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <input
                type="text"
                placeholder="Related Job Role"
                value={form.related_role}
                onChange={(e) => setForm({ ...form, related_role: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Related Exam (e.g. GATE CS)"
                value={form.related_exam}
                onChange={(e) => setForm({ ...form, related_exam: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <input
                type="text"
                placeholder="Topic"
                value={form.topic}
                onChange={(e) => setForm({ ...form, topic: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
              <input
                type="text"
                placeholder="Provider (e.g. NPTEL, MDN)"
                value={form.provider}
                onChange={(e) => setForm({ ...form, provider: e.target.value })}
                className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <p className="text-[11px] text-slate-500">
              Only HTTP/HTTPS URLs are permitted. New resources require manual admin verification before being marked trusted.
            </p>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
            >
              <Plus className="h-4 w-4" />
              {saving ? "Saving..." : editingId ? "Save Changes" : "Add Resource"}
            </button>
          </form>
        )}

        <div className={`${canWrite ? "lg:col-span-7" : "lg:col-span-12"} rounded-2xl border border-slate-200 bg-white p-6`}>
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-base font-bold text-navy-900">
              Resource Verification Catalog ({resources.length})
            </h2>
            <button
              type="button"
              onClick={loadResources}
              className="text-xs font-semibold text-royal-600 hover:underline"
            >
              Refresh
            </button>
          </div>
          {loading ? (
            <div className="py-8 text-center text-xs text-slate-500">Loading resources...</div>
          ) : resources.length === 0 ? (
            <div className="py-8 text-center text-sm text-slate-500">No resources match these filters.</div>
          ) : (
            <ul className="space-y-3 max-h-[640px] overflow-y-auto pr-1">
              {resources.map((item) => (
                <li
                  key={item.id}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-sm font-bold text-royal-600 hover:underline"
                        >
                          {item.title}
                          <ExternalLink className="h-3.5 w-3.5" />
                        </a>
                        {item.verification_status === "verified" || item.is_verified ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
                            <CheckCircle2 className="h-3 w-3" /> Verified
                          </span>
                        ) : item.verification_status === "broken" ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-[11px] font-semibold text-rose-700">
                            <XCircle className="h-3 w-3" /> Broken Link
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700">
                            <ShieldAlert className="h-3 w-3" />{" "}
                            {item.verification_status === "unverified" ? "Unverified" : "Pending Verification"}
                          </span>
                        )}
                        {item.last_check_http_status && (
                          <span className="rounded bg-slate-200/70 px-1.5 py-0.5 font-mono text-[10px] text-slate-700">
                            HTTP {item.last_check_http_status}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500 break-all">{item.url}</p>
                      {item.verification_error && (
                        <p className="text-[11px] text-rose-600 font-medium">{item.verification_error}</p>
                      )}
                    </div>
                  </div>

                  {item.description && (
                    <p className="text-xs text-slate-600">{item.description}</p>
                  )}

                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    <span className="rounded-md bg-white border border-slate-200 px-2 py-0.5 font-medium text-slate-700">
                      {item.resource_type} · {item.difficulty}
                    </span>
                    {item.related_branch && (
                      <span className="rounded-md bg-royal-50 text-royal-700 px-2 py-0.5 font-semibold">
                        Branch: {item.related_branch}
                      </span>
                    )}
                    {item.related_exam && (
                      <span className="rounded-md bg-indigo-50 text-indigo-700 px-2 py-0.5 font-semibold">
                        Exam: {item.related_exam}
                      </span>
                    )}
                    {item.related_role && (
                      <span className="rounded-md bg-cyan-50 text-cyan-800 px-2 py-0.5 font-semibold">
                        Role: {item.related_role}
                      </span>
                    )}
                    {item.topic && (
                      <span className="rounded-md bg-slate-200/70 text-slate-700 px-2 py-0.5">
                        Topic: {item.topic}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/70 text-[11px] text-slate-500">
                    <div>
                      {item.last_verified_at ? (
                        <span>
                          Last verified: {new Date(item.last_verified_at).toLocaleDateString()}
                          {item.verified_by_name ? ` by ${item.verified_by_name}` : ""}
                        </span>
                      ) : (
                        <span>Not manually verified yet</span>
                      )}
                    </div>
                    {canWrite && (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          disabled={probingId === item.id}
                          onClick={() => handleCheckLink(item)}
                          className="inline-flex items-center gap-1 rounded-lg border border-royal-200 bg-royal-50 px-2.5 py-1 text-[11px] font-semibold text-royal-700 hover:bg-royal-100 disabled:opacity-50"
                        >
                          <RefreshCw className={`h-3 w-3 ${probingId === item.id ? "animate-spin" : ""}`} />
                          Check Link
                        </button>
                        {!item.is_verified ? (
                          <button
                            type="button"
                            onClick={() => handleVerifyAction(item, "verified", false, true)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3 w-3" /> Verify Link &amp; Approve
                          </button>
                        ) : (
                          <>
                            <button
                              type="button"
                              onClick={() => handleVerifyAction(item, "verified", true, true)}
                              className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-100"
                            >
                              <RefreshCw className="h-3 w-3" /> Re-verify
                            </button>
                            <button
                              type="button"
                              onClick={() => handleVerifyAction(item, "unverified", false, false)}
                              className="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-700 hover:bg-amber-100"
                            >
                              <XCircle className="h-3 w-3" /> Unverify
                            </button>
                          </>
                        )}
                        {item.verification_status !== "broken" && (
                          <button
                            type="button"
                            onClick={() => handleVerifyAction(item, "broken", false, false)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-[11px] font-semibold text-rose-700 hover:bg-rose-100"
                          >
                            <XCircle className="h-3 w-3" /> Mark Broken
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleEdit(item)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-navy-900 hover:bg-slate-100"
                        >
                          <Edit3 className="h-3 w-3" /> Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(item)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-[11px] font-semibold text-rose-700 hover:bg-rose-100"
                        >
                          <Trash2 className="h-3 w-3" /> Delete
                        </button>
                      </div>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
