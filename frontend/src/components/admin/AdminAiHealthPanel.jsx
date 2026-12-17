import React, { useCallback, useEffect, useState } from "react";
import { Activity, Bot, Cpu, Database, Mail, RefreshCw, Server, Terminal } from "lucide-react";
import { adminApi } from "../../services/api";

function StatusPill({ status }) {
  const normalized = (status || "").toLowerCase();
  const good = normalized === "healthy" || normalized === "configured";
  const warn = normalized === "degraded" || normalized === "fallback_only" || normalized === "not_configured";
  return (
    <span
      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
        good
          ? "bg-emerald-50 text-emerald-700"
          : warn
          ? "bg-amber-50 text-amber-700"
          : "bg-rose-50 text-rose-700"
      }`}
    >
      {status}
    </span>
  );
}

export function AdminAiHealthPanel({ onError }) {
  const [aiHealth, setAiHealth] = useState(null);
  const [sysHealth, setSysHealth] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadMonitoring = useCallback(async () => {
    setLoading(true);
    try {
      const [aiRes, sysRes] = await Promise.all([
        adminApi.getAiHealth(),
        adminApi.getSystemHealth(),
      ]);
      setAiHealth(aiRes);
      setSysHealth(sysRes);
    } catch (err) {
      onError?.(err.message || "Unable to load AI and system monitoring data.");
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    loadMonitoring();
  }, [loadMonitoring]);

  if (loading && !aiHealth) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        Checking live system health and AI agent telemetry...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">
            AI Agent & System Health Monitoring
          </h2>
          <p className="text-xs text-slate-500">
            Live database, runtime, SMTP, LLM fallback rate, and multi-agent execution metrics.
          </p>
        </div>
        <button
          type="button"
          onClick={loadMonitoring}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Status
        </button>
      </div>

      {/* A. System Health */}
      {sysHealth && (
        <div className="space-y-3">
          <h3 className="font-display text-sm font-bold uppercase tracking-wide text-slate-600">
            A. System Health &amp; Infrastructure
          </h3>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 text-sm font-bold text-navy-900">
                <Server className="h-4 w-4 text-royal-600" /> FastAPI Application
              </span>
              <StatusPill status={sysHealth.api?.status} />
            </div>
            <p className="text-xs text-slate-600">
              Environment: <strong>{sysHealth.api?.environment}</strong> · Version {sysHealth.api?.version}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 text-sm font-bold text-navy-900">
                <Database className="h-4 w-4 text-cyan-600" /> Database Connectivity
              </span>
              <StatusPill status={sysHealth.database?.status} />
            </div>
            <p className="text-xs text-slate-600">{sysHealth.database?.detail}</p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 text-sm font-bold text-navy-900">
                <Mail className="h-4 w-4 text-indigo-600" /> SMTP Email Configuration
              </span>
              <StatusPill status={sysHealth.smtp?.status} />
            </div>
            <p className="text-xs text-slate-600">{sysHealth.smtp?.detail}</p>
            {sysHealth.smtp?.host && (
              <p className="text-[11px] text-slate-500">
                Host: {sysHealth.smtp.host}:{sysHealth.smtp.port}
              </p>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 text-sm font-bold text-navy-900">
                <Cpu className="h-4 w-4 text-purple-600" /> LLM & LangSmith
              </span>
              <StatusPill status={sysHealth.llm?.status} />
            </div>
            <p className="text-xs text-slate-600">{sysHealth.llm?.detail}</p>
            <p className="text-[11px] text-slate-500">
              LangSmith Tracing: {sysHealth.llm?.langsmith_tracing ? "Enabled" : "Disabled"}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2 sm:col-span-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 text-sm font-bold text-navy-900">
                <Terminal className="h-4 w-4 text-navy-900" /> Coding Sandbox ({sysHealth.coding_sandbox?.provider})
              </span>
              <StatusPill status={sysHealth.coding_sandbox?.status} />
            </div>
            <div className="grid gap-2 sm:grid-cols-3 pt-1">
              {Object.entries(sysHealth.coding_sandbox?.languages || {}).map(([lang, info]) => (
                <div key={lang} className="rounded-xl bg-slate-50 p-2.5 text-xs">
                  <div className="flex items-center justify-between font-bold text-navy-900 uppercase">
                    <span>{lang}</span>
                    <span className={info.available ? "text-emerald-600" : "text-rose-600"}>
                      {info.available ? "Ready" : "Unavailable"}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-500">{info.detail}</p>
                </div>
              ))}
            </div>
          </div>
          </div>
        </div>
      )}

      {/* B. AI Monitoring */}
      {aiHealth && (
        <div className="space-y-5 pt-2 border-t border-slate-200">
          <h3 className="font-display text-sm font-bold uppercase tracking-wide text-slate-600">
            B. AI Agent Monitoring &amp; Telemetry
          </h3>
          <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: "Total Agent Runs", value: aiHealth.total_executions },
              { label: "LLM Executions", value: aiHealth.llm_executions },
              { label: "Fallback Runs", value: aiHealth.fallback_executions },
              { label: "Fallback Rate", value: `${aiHealth.fallback_rate}%` },
              { label: "Failed Runs", value: aiHealth.failed_executions ?? 0 },
              { label: "Avg Latency", value: `${aiHealth.avg_latency_ms} ms` },
            ].map((item) => (
              <div key={item.label} className="rounded-2xl border border-slate-200 bg-white p-4">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  {item.label}
                </p>
                <p className="mt-1 font-display text-2xl font-bold text-navy-900">{item.value}</p>
              </div>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex items-center gap-2 mb-3">
                <Bot className="h-4 w-4 text-royal-600" />
                <h3 className="font-display text-sm font-bold text-navy-900">
                  Breakdown by Agent
                </h3>
              </div>
              {(aiHealth.by_agent || []).length === 0 ? (
                <p className="text-xs text-slate-500 py-4">No agent executions logged yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {aiHealth.by_agent.map((row) => (
                    <div key={row.agent_name} className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
                      <div className="flex justify-between font-bold text-navy-900">
                        <span>{row.agent_name}</span>
                        <span>{row.total} runs</span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-3 text-slate-600">
                        <span>LLM: {row.llm_count}</span>
                        <span>Fallback: {row.fallback_count}</span>
                        <span>Failed: {row.failed_count}</span>
                        <span>Avg: {row.avg_latency_ms}ms</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex items-center gap-2 mb-3">
                <Activity className="h-4 w-4 text-indigo-600" />
                <h3 className="font-display text-sm font-bold text-navy-900">
                  Recent Agent Executions
                </h3>
              </div>
              {(aiHealth.recent_executions || []).length === 0 ? (
                <p className="text-xs text-slate-500 py-4">No execution logs available yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500 uppercase">
                      <tr>
                        <th className="py-2 pr-3">Agent</th>
                        <th className="py-2 pr-3">Intent</th>
                        <th className="py-2 pr-3">Mode</th>
                        <th className="py-2 pr-3">Latency</th>
                        <th className="py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {aiHealth.recent_executions.map((log) => (
                        <tr key={log.id}>
                          <td className="py-2 pr-3 font-semibold text-navy-900">{log.agent_name}</td>
                          <td className="py-2 pr-3 text-slate-600">{log.intent}</td>
                          <td className="py-2 pr-3 text-slate-600">{log.execution_mode}</td>
                          <td className="py-2 pr-3 text-slate-600">{log.latency_ms} ms</td>
                          <td className="py-2">
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                log.status === "completed"
                                  ? "bg-emerald-50 text-emerald-700"
                                  : "bg-rose-50 text-rose-700"
                              }`}
                            >
                              {log.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
