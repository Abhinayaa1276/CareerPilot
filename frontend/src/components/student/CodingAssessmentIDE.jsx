import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Editor, { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Code2,
  Eraser,
  Lightbulb,
  Loader2,
  Moon,
  Play,
  RotateCcw,
  Send,
  Sun,
  Terminal,
  XCircle,
} from "lucide-react";
import { codingApi } from "../../services/api";
import { SearchFilterInput } from "../SearchFilterInput";

// Configure Monaco loader to use the bundled local package (no external CDN dependency)
loader.config({ monaco });

const STORAGE_PREFIX = "careerpilot_coding_draft_v1";

const DIFFICULTY_BADGE = {
  easy: "bg-emerald-50 text-emerald-700 border-emerald-200",
  medium: "bg-amber-50 text-amber-800 border-amber-200",
  hard: "bg-rose-50 text-rose-700 border-rose-200",
};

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

export function CodingAssessmentIDE({
  initialQuestionId = null,
  onStatsRefresh,
  onNotify,
  onError,
}) {
  const [questions, setQuestions] = useState([]);
  const [selectedId, setSelectedId] = useState(initialQuestionId);
  const [detail, setDetail] = useState(null);
  const [engineStatus, setEngineStatus] = useState(null);
  const [submissions, setSubmissions] = useState([]);

  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [difficultyFilter, setDifficultyFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [questionSearch, setQuestionSearch] = useState("");

  const [mode, setMode] = useState("practice"); // practice | assessment
  const [language, setLanguage] = useState("python");
  const [editorTheme, setEditorTheme] = useState("vs-dark");
  const [codeMap, setCodeMap] = useState({});
  const [useCustomInput, setUseCustomInput] = useState(false);
  const [customInput, setCustomInput] = useState("");
  const [showHint, setShowHint] = useState(false);
  const [mobilePane, setMobilePane] = useState("both"); // both | problem | editor

  const [running, setRunning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [runResult, setRunResult] = useState(null);
  const [submitResult, setSubmitResult] = useState(null);
  const [outputTab, setOutputTab] = useState("output"); // output | testcases | submissions

  const [assessmentSeconds, setAssessmentSeconds] = useState(0);
  const editorRef = useRef(null);

  const loadCatalogAndEngine = useCallback(async () => {
    setLoadingList(true);
    try {
      const [qList, eng] = await Promise.all([
        codingApi.listQuestions(),
        codingApi.getEngineStatus(),
      ]);
      setQuestions(qList || []);
      setEngineStatus(eng || null);
      setSelectedId((prev) => {
        if (initialQuestionId) return initialQuestionId;
        if (prev && (qList || []).some((q) => q.id === prev)) return prev;
        return qList?.[0]?.id || null;
      });
    } catch (err) {
      onError(err.message || "Unable to load coding questions.");
    } finally {
      setLoadingList(false);
    }
  }, [initialQuestionId, onError]);

  useEffect(() => {
    loadCatalogAndEngine();
  }, [loadCatalogAndEngine]);

  useEffect(() => {
    if (initialQuestionId) {
      setSelectedId(initialQuestionId);
    }
  }, [initialQuestionId]);

  useEffect(() => {
    if (!selectedId) return;
    let active = true;
    setLoadingDetail(true);
    setRunResult(null);
    setSubmitResult(null);
    setShowHint(false);

    Promise.all([
      codingApi.getQuestion(selectedId),
      codingApi.listSubmissions(selectedId),
    ])
      .then(([qDetail, subList]) => {
        if (!active) return;
        setDetail(qDetail);
        setSubmissions(subList || []);
        setCustomInput(qDetail?.sample_input || "");
        setAssessmentSeconds(0);
      })
      .catch((err) => {
        if (active) onError(err.message || "Failed to load coding problem.");
      })
      .finally(() => {
        if (active) setLoadingDetail(false);
      });

    return () => {
      active = false;
    };
  }, [selectedId, onError]);

  // Assessment timer runs while in assessment mode
  useEffect(() => {
    if (mode !== "assessment" || !detail) return undefined;
    const timer = window.setInterval(() => {
      setAssessmentSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [mode, detail]);

  const draftKey = detail ? `${detail.id}:${language}` : "";

  const currentCode = useMemo(() => {
    if (!detail) return "";
    if (codeMap[draftKey] !== undefined) return codeMap[draftKey];
    const saved = window.sessionStorage.getItem(`${STORAGE_PREFIX}:${draftKey}`);
    if (saved !== null) return saved;
    return detail.starter_code?.[language] || "";
  }, [detail, draftKey, codeMap, language]);

  const updateCode = (nextValue) => {
    if (!detail) return;
    const val = nextValue ?? "";
    setCodeMap((prev) => ({ ...prev, [draftKey]: val }));
    window.sessionStorage.setItem(`${STORAGE_PREFIX}:${draftKey}`, val);
  };

  const handleResetCode = () => {
    if (!detail) return;
    const starter = detail.starter_code?.[language] || "";
    updateCode(starter);
    onNotify(`Reset ${language.toUpperCase()} starter code.`);
  };

  const handleClearCode = () => {
    if (!detail) return;
    updateCode("");
  };

  const handleRunCode = async () => {
    if (!detail || running || submitting) return;
    if (!currentCode.trim()) {
      onError("Please write code before running.");
      return;
    }
    setRunning(true);
    setSubmitResult(null);
    onError("");
    try {
      const res = await codingApi.runCode({
        question_id: detail.id,
        language,
        source_code: currentCode,
        use_custom_input: mode === "practice" && useCustomInput,
        custom_input: mode === "practice" && useCustomInput ? customInput : undefined,
      });
      setRunResult(res);
      setOutputTab("output");
    } catch (err) {
      onError(err.message || "Code execution failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleSubmitSolution = async () => {
    if (!detail || running || submitting) return;
    if (!currentCode.trim()) {
      onError("Please write code before submitting.");
      return;
    }
    setSubmitting(true);
    onError("");
    try {
      const res = await codingApi.submitSolution({
        question_id: detail.id,
        language,
        source_code: currentCode,
        mode,
        assessment_id: detail.assessment_id || undefined,
        time_taken_seconds: assessmentSeconds,
      });
      setSubmitResult(res);
      setOutputTab("testcases");
      const updatedSubs = await codingApi.listSubmissions(detail.id);
      setSubmissions(updatedSubs || []);
      await onStatsRefresh?.();
      onNotify(
        `Evaluated (${res.execution_status}): ${res.passed_test_cases}/${res.total_test_cases} test cases passed (${res.score}/${res.max_score} marks).`
      );
    } catch (err) {
      onError(err.message || "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const filteredQuestions = useMemo(() => {
    const qLower = questionSearch.trim().toLowerCase();
    return (questions || []).filter((q) => {
      if (difficultyFilter && q.difficulty !== difficultyFilter) return false;
      if (categoryFilter && q.category !== categoryFilter) return false;
      if (
        qLower &&
        !q.title.toLowerCase().includes(qLower) &&
        !(q.category || "").toLowerCase().includes(qLower) &&
        !(q.difficulty || "").toLowerCase().includes(qLower)
      ) {
        return false;
      }
      return true;
    });
  }, [questions, difficultyFilter, categoryFilter, questionSearch]);

  const categories = useMemo(
    () => Array.from(new Set((questions || []).map((q) => q.category))),
    [questions]
  );

  const langCapability = engineStatus?.languages?.[language];

  if (loadingList) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Loading built-in Coding Assessment IDE...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Top IDE Control Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
            <Code2 className="h-5 w-5 text-royal-600" />
            In-Platform Coding Assessment IDE
          </h3>
          <p className="text-xs text-slate-500">
            Write, compile, run, and submit C, Python, and Java programs directly inside CareerPilot.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <SearchFilterInput
            value={questionSearch}
            onChange={setQuestionSearch}
            placeholder="Search coding problems..."
            resultCount={filteredQuestions.length}
            totalCount={questions.length}
            className="w-52"
          />
          <select
            value={difficultyFilter}
            onChange={(e) => setDifficultyFilter(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
            aria-label="Filter by difficulty"
          >
            <option value="">All Difficulties</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
            aria-label="Filter by category"
          >
            <option value="">All Categories</option>
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <select
            value={selectedId || ""}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-navy-900 max-w-xs"
            aria-label="Select coding problem"
          >
            {filteredQuestions.map((q) => (
              <option key={q.id} value={q.id}>
                #{q.id} {q.title} ({q.difficulty})
              </option>
            ))}
          </select>

          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setMode("practice")}
              className={`rounded-lg px-3 py-1 font-semibold transition-colors ${
                mode === "practice" ? "bg-white text-royal-700 shadow-sm" : "text-slate-600"
              }`}
            >
              Practice
            </button>
            <button
              type="button"
              onClick={() => setMode("assessment")}
              className={`rounded-lg px-3 py-1 font-semibold transition-colors ${
                mode === "assessment" ? "bg-white text-royal-700 shadow-sm" : "text-slate-600"
              }`}
            >
              Assessment
            </button>
          </div>
        </div>
      </div>

      {/* Mobile View Switcher */}
      <div className="flex lg:hidden gap-2">
        {[
          { id: "both", label: "Split View" },
          { id: "problem", label: "Problem" },
          { id: "editor", label: "Code Editor" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setMobilePane(tab.id)}
            className={`flex-1 rounded-xl border py-2 text-xs font-semibold ${
              mobilePane === tab.id
                ? "border-royal-500 bg-royal-50 text-royal-700"
                : "border-slate-200 bg-white text-slate-600"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {loadingDetail || !detail ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading problem workspace...
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12 items-start">
          {/* LEFT PANEL – PROBLEM DESCRIPTION */}
          {mobilePane !== "editor" && (
            <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 space-y-4 lg:max-h-[820px] lg:overflow-y-auto">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase ${
                      DIFFICULTY_BADGE[detail.difficulty] || DIFFICULTY_BADGE.easy
                    }`}
                  >
                    {detail.difficulty}
                  </span>
                  <span className="rounded-full bg-royal-50 px-2.5 py-0.5 text-[11px] font-semibold text-royal-700">
                    {detail.category}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                    {detail.marks} Marks
                  </span>
                </div>

                {mode === "assessment" && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-navy-900 px-2.5 py-0.5 text-[11px] font-semibold text-white">
                    <Clock className="h-3 w-3 text-cyan-300" />
                    {assessmentSeconds}s • Limit {detail.attempt_limit ?? 1} submit
                  </span>
                )}
              </div>

              <div>
                <h2 className="font-display text-lg font-bold text-navy-900">{detail.title}</h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-700 whitespace-pre-wrap">
                  {detail.description}
                </p>
              </div>

              <div className="space-y-3 text-xs">
                <div className="rounded-xl bg-slate-50 border border-slate-100 p-3.5">
                  <p className="font-bold uppercase tracking-wide text-slate-500">Input Format</p>
                  <p className="mt-1 text-slate-700 whitespace-pre-wrap">{detail.input_format}</p>
                </div>

                <div className="rounded-xl bg-slate-50 border border-slate-100 p-3.5">
                  <p className="font-bold uppercase tracking-wide text-slate-500">Output Format</p>
                  <p className="mt-1 text-slate-700 whitespace-pre-wrap">{detail.output_format}</p>
                </div>

                <div className="rounded-xl bg-slate-50 border border-slate-100 p-3.5">
                  <p className="font-bold uppercase tracking-wide text-slate-500">Constraints</p>
                  <p className="mt-1 font-mono text-slate-700 whitespace-pre-wrap">{detail.constraints}</p>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl bg-slate-900 p-3.5 text-slate-100">
                    <p className="text-[11px] font-semibold uppercase text-cyan-300">Sample Input</p>
                    <pre className="mt-1.5 font-mono text-xs whitespace-pre-wrap">
                      {detail.sample_input || "(empty)"}
                    </pre>
                  </div>
                  <div className="rounded-xl bg-slate-900 p-3.5 text-slate-100">
                    <p className="text-[11px] font-semibold uppercase text-emerald-300">Sample Output</p>
                    <pre className="mt-1.5 font-mono text-xs whitespace-pre-wrap">
                      {detail.sample_output || "(empty)"}
                    </pre>
                  </div>
                </div>

                {detail.sample_explanation && (
                  <div className="rounded-xl border border-blue-100 bg-royal-50/60 p-3.5 text-navy-900">
                    <p className="font-bold text-[11px] uppercase text-royal-700">Explanation</p>
                    <p className="mt-1">{detail.sample_explanation}</p>
                  </div>
                )}

                <p className="text-[11px] text-slate-500">
                  Public samples: {detail.sample_test_cases?.length || 0} • Hidden evaluation cases:{" "}
                  {detail.hidden_test_cases_count} • Time limit: {detail.time_limit_seconds}s
                </p>

                {mode === "practice" && detail.hints && (
                  <div>
                    <button
                      type="button"
                      onClick={() => setShowHint((prev) => !prev)}
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-royal-600 hover:underline"
                    >
                      <Lightbulb className="h-3.5 w-3.5" />
                      {showHint ? "Hide Hint" : "Show Practice Hint"}
                    </button>
                    {showHint && (
                      <div className="mt-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-amber-900">
                        {detail.hints}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* RIGHT PANEL – CODE EDITOR & OUTPUT */}
          {mobilePane !== "problem" && (
            <div className="lg:col-span-7 space-y-4">
              <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-soft">
                {/* Editor Toolbar */}
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-2.5">
                  <div className="flex items-center gap-2">
                    <label htmlFor="ide-lang" className="text-xs font-semibold text-slate-600">
                      Language:
                    </label>
                    <select
                      id="ide-lang"
                      value={language}
                      onChange={(e) => setLanguage(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-navy-900"
                    >
                      <option value="python">Python 3</option>
                      <option value="c">C (C11)</option>
                      <option value="java">Java</option>
                    </select>

                    {langCapability && (
                      <span
                        title={langCapability.detail}
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          langCapability.available
                            ? "bg-emerald-100 text-emerald-700"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {langCapability.available ? "Runtime Ready" : "Compiler Not Configured"}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() =>
                        setEditorTheme((prev) => (prev === "vs-dark" ? "light" : "vs-dark"))
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      title="Toggle dark/light theme"
                    >
                      {editorTheme === "vs-dark" ? (
                        <Sun className="h-3.5 w-3.5" />
                      ) : (
                        <Moon className="h-3.5 w-3.5" />
                      )}
                      {editorTheme === "vs-dark" ? "Light" : "Dark"}
                    </button>
                    <button
                      type="button"
                      onClick={handleClearCode}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    >
                      <Eraser className="h-3.5 w-3.5" />
                      Clear
                    </button>
                    <button
                      type="button"
                      onClick={handleResetCode}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      Reset Code
                    </button>
                  </div>
                </div>

                {langCapability && !langCapability.available && (
                  <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900">
                    {langCapability.detail}
                  </div>
                )}

                {/* Embedded Monaco Editor */}
                <div className="h-[360px] w-full">
                  <Editor
                    height="100%"
                    language={language}
                    theme={editorTheme}
                    value={currentCode}
                    onChange={updateCode}
                    onMount={(editor) => {
                      editorRef.current = editor;
                    }}
                    options={{
                      minimap: { enabled: false },
                      fontSize: 13,
                      lineNumbers: "on",
                      autoIndent: "full",
                      formatOnPaste: true,
                      scrollBeyondLastLine: false,
                      automaticLayout: true,
                      tabSize: 4,
                    }}
                  />
                </div>

                {/* Practice Custom Input + Action Buttons */}
                <div className="border-t border-slate-200 bg-slate-50 px-4 py-3 space-y-3">
                  {mode === "practice" && (
                    <div className="space-y-2">
                      <label className="inline-flex items-center gap-2 text-xs font-semibold text-navy-900 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={useCustomInput}
                          onChange={(e) => setUseCustomInput(e.target.checked)}
                          className="rounded border-slate-300 text-royal-600"
                        />
                        Use Custom Input (stdin)
                      </label>
                      {useCustomInput && (
                        <textarea
                          rows={2}
                          value={customInput}
                          onChange={(e) => setCustomInput(e.target.value)}
                          placeholder="Enter custom test input..."
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono text-xs"
                        />
                      )}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={handleRunCode}
                        disabled={running || submitting}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-royal-600 bg-white px-4 py-2 text-xs font-semibold text-royal-700 hover:bg-royal-50 disabled:opacity-60"
                      >
                        {running ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Play className="h-3.5 w-3.5" />
                        )}
                        {running ? "Running..." : "Run Code"}
                      </button>

                      <button
                        type="button"
                        onClick={handleSubmitSolution}
                        disabled={running || submitting}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-5 py-2 text-xs font-semibold text-white shadow-soft hover:shadow-glow disabled:opacity-60"
                      >
                        {submitting ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Send className="h-3.5 w-3.5" />
                        )}
                        {submitting ? "Evaluating..." : "Submit Solution"}
                      </button>
                    </div>

                    <span className="text-[11px] text-slate-500">
                      Mode: <strong className="uppercase">{mode}</strong>
                    </span>
                  </div>
                </div>
              </div>

              {/* OUTPUT & TEST CASE PANEL */}
              <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <Terminal className="h-4 w-4 text-royal-600" />
                    <div className="flex gap-1.5 text-xs">
                      {[
                        { id: "output", label: "Output & Errors" },
                        { id: "testcases", label: "Test Case Results" },
                        { id: "submissions", label: `Submissions (${submissions.length})` },
                      ].map((t) => (
                        <button
                          key={t.id}
                          type="button"
                          onClick={() => setOutputTab(t.id)}
                          className={`rounded-lg px-3 py-1 font-semibold ${
                            outputTab === t.id
                              ? "bg-royal-50 text-royal-700"
                              : "text-slate-500 hover:text-navy-900"
                          }`}
                        >
                          {t.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {(runResult || submitResult) && (
                    <div className="flex items-center gap-2 text-xs">
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase ${
                          STATUS_BADGE[(submitResult || runResult).execution_status] ||
                          STATUS_BADGE.failed
                        }`}
                      >
                        {(submitResult || runResult).execution_status.replace("_", " ")}
                      </span>
                      <span className="text-slate-500 font-medium">
                        {(submitResult || runResult).execution_time_ms} ms
                      </span>
                    </div>
                  )}
                </div>

                {outputTab === "output" && (
                  <div className="space-y-3 text-xs">
                    {!runResult && !submitResult ? (
                      <p className="text-slate-500">
                        Click <strong>Run Code</strong> to test against sample/custom input, or{" "}
                        <strong>Submit Solution</strong> to evaluate all public &amp; hidden test cases.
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
                              <CheckCircle2 className="h-4 w-4" />
                            ) : (
                              <XCircle className="h-4 w-4" />
                            )}
                            {runResult.sample_passed
                              ? "Sample output matches expected output!"
                              : `Sample output mismatch (Expected: ${runResult.expected_sample_output})`}
                          </div>
                        )}

                        <div className="grid gap-3 sm:grid-cols-2">
                          <div className="rounded-xl bg-slate-900 p-3 text-slate-100">
                            <p className="text-[10px] font-semibold uppercase text-cyan-300">
                              Standard Output
                            </p>
                            <pre className="mt-1 font-mono text-xs whitespace-pre-wrap">
                              {(runResult?.stdout ?? submitResult?.stdout_preview) || "(no output)"}
                            </pre>
                          </div>

                          <div className="rounded-xl bg-slate-900 p-3 text-rose-200">
                            <p className="text-[10px] font-semibold uppercase text-rose-300">
                              Compiler / Runtime Errors
                            </p>
                            <pre className="mt-1 font-mono text-xs whitespace-pre-wrap">
                              {(runResult?.compile_output ||
                                runResult?.stderr ||
                                submitResult?.stderr_preview) || "(no errors)"}
                            </pre>
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                )}

                {outputTab === "testcases" && (
                  <div className="space-y-3 text-xs">
                    {!submitResult ? (
                      <p className="text-slate-500">
                        Submit your solution to evaluate all public and hidden test cases.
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

                        <div className="space-y-2">
                          {submitResult.test_results.map((tc) => (
                            <div
                              key={tc.case_number}
                              className={`rounded-xl border p-3 ${
                                tc.passed
                                  ? "border-emerald-200 bg-emerald-50/40"
                                  : "border-rose-200 bg-rose-50/40"
                              }`}
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-semibold text-navy-900">
                                  Test Case #{tc.case_number}{" "}
                                  {tc.is_hidden ? "(Hidden Case)" : "(Sample Case)"}
                                </span>
                                <span className="font-semibold">
                                  {tc.passed ? "PASSED" : tc.execution_status.toUpperCase()} •{" "}
                                  {tc.execution_time_ms}ms
                                </span>
                              </div>
                              {!tc.is_hidden && !tc.passed && (
                                <div className="mt-2 grid gap-2 sm:grid-cols-3 font-mono text-[11px] text-slate-700">
                                  <div>Input: {tc.input_data}</div>
                                  <div>Expected: {tc.expected_output}</div>
                                  <div>Actual: {tc.actual_output || tc.error || "(empty)"}</div>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </>
                    )}
                  </div>
                )}

                {outputTab === "submissions" && (
                  <div className="space-y-2 text-xs">
                    {submissions.length === 0 ? (
                      <p className="text-slate-500">No submissions recorded for this problem yet.</p>
                    ) : (
                      submissions.map((sub) => (
                        <div
                          key={sub.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5"
                        >
                          <div>
                            <span className="font-bold uppercase text-navy-900">{sub.language}</span>
                            <span className="ml-2 text-slate-500">({sub.mode})</span>
                          </div>
                          <div className="flex items-center gap-3">
                            <span>
                              {sub.passed_test_cases}/{sub.total_test_cases} passed
                            </span>
                            <span className="font-bold text-royal-700">
                              {sub.score}/{sub.max_score}
                            </span>
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                                STATUS_BADGE[sub.execution_status] || STATUS_BADGE.failed
                              }`}
                            >
                              {sub.execution_status}
                            </span>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
