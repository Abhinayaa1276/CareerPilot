import React from "react";
import { AlertCircle, CheckCircle2, Terminal, XCircle } from "lucide-react";

const STATUS_BADGE = {
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  passed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  partial: "bg-amber-50 text-amber-800 border-amber-200",
  failed: "bg-rose-50 text-rose-700 border-rose-200",
  compile_error: "bg-rose-50 text-rose-700 border-rose-200",
  runtime_error: "bg-rose-50 text-rose-700 border-rose-200",
  timeout: "bg-amber-50 text-amber-800 border-amber-200",
  engine_unavailable: "bg-slate-100 text-slate-700 border-slate-300",
};

export function OutputConsolePanel({
  activeTab,
  onSelectTab,
  runResult,
  submitResult,
}) {
  const latestPayload = submitResult || runResult;
  const compileOrRuntimeErr =
    runResult?.compile_output || runResult?.stderr || submitResult?.stderr_preview || "";
  const hasErrors = Boolean(
    compileOrRuntimeErr.trim() ||
      latestPayload?.execution_status === "compile_error" ||
      latestPayload?.execution_status === "runtime_error" ||
      latestPayload?.execution_status === "timeout"
  );

  const tabs = [
    { id: "output", label: "Output" },
    { id: "testcases", label: "Test Cases" },
    { id: "errors", label: hasErrors ? "Compilation Errors (!)" : "Compilation Errors" },
  ];

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 space-y-4 shadow-soft">
      {/* Console Tab Bar + Status Pill */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2 flex-wrap">
          <Terminal className="h-4 w-4 text-royal-600 shrink-0" />
          <div className="flex flex-wrap gap-1.5 text-xs">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => onSelectTab(tab.id)}
                className={`rounded-lg px-3 py-1 font-semibold transition-colors ${
                  activeTab === tab.id
                    ? tab.id === "errors" && hasErrors
                      ? "bg-rose-50 text-rose-700 border border-rose-200"
                      : "bg-royal-50 text-royal-700 border border-royal-200"
                    : "text-slate-500 hover:text-navy-900"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {latestPayload && (
          <div className="flex items-center gap-2 text-xs">
            <span
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                STATUS_BADGE[latestPayload.execution_status] || STATUS_BADGE.failed
              }`}
            >
              {latestPayload.execution_status.replace(/_/g, " ")}
            </span>
            <span className="font-mono text-[11px] text-slate-500">
              {latestPayload.execution_time_ms} ms
            </span>
          </div>
        )}
      </div>

      {/* Tab 1: Output */}
      {activeTab === "output" && (
        <div className="space-y-3 text-xs">
          {!latestPayload ? (
            <p className="text-slate-500">
              Click <strong>Run Code</strong> to test against sample input, or{" "}
              <strong>Submit Code</strong> to evaluate all sample and hidden test cases.
            </p>
          ) : (
            <>
              {runResult?.error_message && (
                <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-rose-800">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{runResult.error_message}</span>
                </div>
              )}

              {runResult && runResult.sample_passed !== null && (
                <div
                  className={`flex items-center gap-2 rounded-xl border p-3 font-semibold ${
                    runResult.sample_passed
                      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                      : "border-rose-200 bg-rose-50 text-rose-800"
                  }`}
                >
                  {runResult.sample_passed ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                  ) : (
                    <XCircle className="h-4 w-4 shrink-0" />
                  )}
                  {runResult.sample_passed
                    ? "Sample output matches expected output!"
                    : `Sample mismatch — Expected: ${runResult.expected_sample_output}`}
                </div>
              )}

              <div className="rounded-xl bg-slate-950 p-3.5 text-slate-100">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
                  Standard Output (stdout)
                </p>
                <pre className="mt-1.5 font-mono text-xs whitespace-pre-wrap">
                  {(runResult?.stdout ?? submitResult?.stdout_preview) || "(no output produced)"}
                </pre>
              </div>
            </>
          )}
        </div>
      )}

      {/* Tab 2: Test Cases */}
      {activeTab === "testcases" && (
        <div className="space-y-3 text-xs">
          {!submitResult ? (
            <p className="text-slate-500">
              Submit this problem solution to view sample &amp; private hidden test-case pass counts.
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <span className="font-display text-sm font-bold text-navy-900">
                  Passed {submitResult.passed_test_cases} / {submitResult.total_test_cases} Test Cases
                </span>
                <span className="font-bold text-royal-700">
                  Score: {submitResult.score} / {submitResult.max_score} Marks
                </span>
              </div>

              <div className="grid gap-2 sm:grid-cols-2">
                {submitResult.test_results.map((tc) => (
                  <div
                    key={tc.case_number}
                    className={`rounded-xl border p-3 ${
                      tc.passed
                        ? "border-emerald-200 bg-emerald-50/40"
                        : "border-rose-200 bg-rose-50/40"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-navy-900">
                        Case #{tc.case_number} {tc.is_hidden ? "(Hidden)" : "(Sample)"}
                      </span>
                      <span
                        className={`font-bold text-[11px] ${
                          tc.passed ? "text-emerald-700" : "text-rose-700"
                        }`}
                      >
                        {tc.passed ? "PASSED" : tc.execution_status.toUpperCase()} • {tc.execution_time_ms}ms
                      </span>
                    </div>
                    {!tc.is_hidden && !tc.passed && (
                      <div className="mt-2 space-y-1 font-mono text-[11px] text-slate-700">
                        <div>Input: {tc.input_data}</div>
                        <div>Expected: {tc.expected_output}</div>
                        <div>Actual: {tc.actual_output || tc.error || "(empty)"}</div>
                      </div>
                    )}
                    {tc.is_hidden && !tc.passed && (
                      <p className="mt-1 text-[11px] text-slate-500">
                        Hidden test case details remain private.
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* Tab 4: Compilation Errors */}
      {activeTab === "errors" && (
        <div className="space-y-3 text-xs">
          <div className="rounded-xl bg-slate-950 p-3.5 text-rose-200">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-rose-300">
              Compiler &amp; Runtime Diagnostics (stderr)
            </p>
            <pre className="mt-1.5 font-mono text-xs whitespace-pre-wrap">
              {compileOrRuntimeErr.trim() ? compileOrRuntimeErr : "(no compilation or runtime errors)"}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
