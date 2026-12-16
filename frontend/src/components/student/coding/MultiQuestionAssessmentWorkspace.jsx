import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, X } from "lucide-react";
import { codingApi } from "../../../services/api";
import { AssessmentConfigScreen } from "./AssessmentConfigScreen";
import { AssessmentResultsView } from "./AssessmentResultsView";
import { AssessmentTopHeader } from "./AssessmentTopHeader";
import { IdeCodeWorkspace } from "./IdeCodeWorkspace";
import { OutputConsolePanel } from "./OutputConsolePanel";
import { QuestionDescriptionPanel } from "./QuestionDescriptionPanel";
import { QuestionNavigationPanel } from "./QuestionNavigationPanel";

const ACTIVE_ATTEMPT_KEY = "careerpilot_active_coding_attempt_id";

export function MultiQuestionAssessmentWorkspace({
  onStatsRefresh,
  onNotify,
  onError,
}) {
  const [stage, setStage] = useState("config"); // config | active | result
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);

  // Configuration selections
  const [difficulty, setDifficulty] = useState("easy");
  const [language, setLanguage] = useState("python");
  const [questionCount, setQuestionCount] = useState(5);
  const [reusePolicy, setReusePolicy] = useState("prefer_unseen");

  // Active attempt state
  const [attempt, setAttempt] = useState(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [editorTheme, setEditorTheme] = useState("vs-dark");
  const [fullscreenIde, setFullscreenIde] = useState(false);
  const [mobilePane, setMobilePane] = useState("both"); // both | problem | editor
  const [autosaveState, setAutosaveState] = useState("idle"); // idle | saving | saved

  // Per-question execution outputs keyed by question_id
  const [runResultsMap, setRunResultsMap] = useState({});
  const [submitResultsMap, setSubmitResultsMap] = useState({});
  const [consoleTab, setConsoleTab] = useState("output");
  const [running, setRunning] = useState(false);
  const [submittingCode, setSubmittingCode] = useState(false);
  const [submittingFinal, setSubmittingFinal] = useState(false);
  const [confirmModalOpen, setConfirmModalOpen] = useState(false);

  // Completed result
  const [resultData, setResultData] = useState(null);

  const autosaveTimerRef = useRef(null);
  const autoSubmittedRef = useRef(false);

  const hydrateAttempt = useCallback((attemptDetail) => {
    setAttempt(attemptDetail);
    setRemainingSeconds(attemptDetail.remaining_seconds ?? 0);
    setCurrentIdx(0);
    autoSubmittedRef.current = false;

    const initialSubs = {};
    for (const q of attemptDetail.questions || []) {
      if (q.latest_submission) {
        initialSubs[q.question_id] = q.latest_submission;
      }
    }
    setSubmitResultsMap(initialSubs);
    setRunResultsMap({});
    setConsoleTab("output");
    window.sessionStorage.setItem(ACTIVE_ATTEMPT_KEY, String(attemptDetail.id));
    setStage("active");
  }, []);

  const loadConfigAndRestore = useCallback(async () => {
    setLoading(true);
    try {
      const cfg = await codingApi.getAssessmentConfig();
      setConfig(cfg);

      // Restore active attempt automatically after page refresh without creating a new attempt
      const savedId = window.sessionStorage.getItem(ACTIVE_ATTEMPT_KEY);
      const restoreId = savedId ? Number(savedId) : null;
      if (restoreId && Number.isFinite(restoreId)) {
        try {
          const restored = await codingApi.getAssessmentAttempt(restoreId);
          if (restored.status === "in_progress") {
            hydrateAttempt(restored);
            return;
          }
          const res = await codingApi.getAssessmentResult(restoreId);
          setResultData(res);
          window.sessionStorage.removeItem(ACTIVE_ATTEMPT_KEY);
          setStage("result");
          return;
        } catch {
          window.sessionStorage.removeItem(ACTIVE_ATTEMPT_KEY);
        }
      }
    } catch (err) {
      onError(err.message || "Failed to load coding assessment configuration.");
    } finally {
      setLoading(false);
    }
  }, [hydrateAttempt, onError]);

  useEffect(() => {
    loadConfigAndRestore();
    return () => {
      if (autosaveTimerRef.current) {
        window.clearTimeout(autosaveTimerRef.current);
      }
    };
  }, [loadConfigAndRestore]);

  // Countdown timer & automatic expiration submission
  const triggerFinalSubmit = useCallback(
    async (isAuto = false) => {
      if (!attempt || submittingFinal) return;
      setSubmittingFinal(true);
      setConfirmModalOpen(false);
      onError("");
      try {
        const res = await codingApi.finalSubmitAssessment(attempt.id, isAuto);
        window.sessionStorage.removeItem(ACTIVE_ATTEMPT_KEY);
        setResultData(res);
        setStage("result");
        await onStatsRefresh?.();
        onNotify(
          isAuto
            ? `Time expired — assessment auto-submitted (${res.obtained_marks}/${res.total_marks} marks).`
            : `Assessment submitted! Score: ${res.obtained_marks}/${res.total_marks} (${res.overall_percentage}%).`
        );
      } catch (err) {
        onError(err.message || "Failed to submit assessment.");
      } finally {
        setSubmittingFinal(false);
      }
    },
    [attempt, submittingFinal, onError, onNotify, onStatsRefresh]
  );

  useEffect(() => {
    if (stage !== "active" || !attempt || attempt.status !== "in_progress") return undefined;
    const timer = window.setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          window.clearInterval(timer);
          if (!autoSubmittedRef.current) {
            autoSubmittedRef.current = true;
            triggerFinalSubmit(true);
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [stage, attempt, triggerFinalSubmit]);

  const handleStartAssessment = async () => {
    if (starting) return;
    setStarting(true);
    onError("");
    try {
      const started = await codingApi.startAssessment({
        difficulty,
        language,
        question_count: questionCount,
        reuse_policy: reusePolicy,
      });
      hydrateAttempt(started);
      onNotify(`Started ${started.difficulty.toUpperCase()} assessment with ${started.question_count} unique problems.`);
    } catch (err) {
      onError(err.message || "Unable to start assessment.");
    } finally {
      setStarting(false);
    }
  };

  const handleResumeAttempt = async (attemptId) => {
    onError("");
    try {
      const restored = await codingApi.getAssessmentAttempt(attemptId);
      if (restored.status === "in_progress") {
        hydrateAttempt(restored);
      } else {
        const res = await codingApi.getAssessmentResult(attemptId);
        setResultData(res);
        setStage("result");
      }
    } catch (err) {
      onError(err.message || "Unable to resume assessment.");
    }
  };

  const handleViewResult = async (attemptId) => {
    onError("");
    try {
      const res = await codingApi.getAssessmentResult(attemptId);
      setResultData(res);
      setStage("result");
    } catch (err) {
      onError(err.message || "Unable to load assessment result.");
    }
  };

  const questions = attempt?.questions || [];
  const currentQ = questions[currentIdx] || null;
  const activeLang = currentQ?.active_language || language;
  const currentCode = currentQ ? currentQ.code_drafts?.[activeLang] ?? "" : "";

  const scheduleDraftSave = (attemptId, questionId, nextLang, nextCode, nextReview) => {
    if (autosaveTimerRef.current) {
      window.clearTimeout(autosaveTimerRef.current);
    }
    setAutosaveState("saving");
    autosaveTimerRef.current = window.setTimeout(async () => {
      try {
        await codingApi.saveQuestionDraft(attemptId, questionId, {
          language: nextLang,
          source_code: nextCode,
          marked_for_review: nextReview,
        });
        setAutosaveState("saved");
      } catch {
        setAutosaveState("idle");
      }
    }, 650);
  };

  const handleChangeCode = (nextCode) => {
    if (!attempt || !currentQ) return;
    setAttempt((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        questions: prev.questions.map((q) =>
          q.question_id === currentQ.question_id
            ? {
                ...q,
                code_drafts: { ...q.code_drafts, [activeLang]: nextCode },
              }
            : q
        ),
      };
    });
    scheduleDraftSave(attempt.id, currentQ.question_id, activeLang, nextCode);
  };

  const handleChangeLanguage = (nextLang) => {
    if (!attempt || !currentQ) return;
    const preservedCode = currentQ.code_drafts?.[nextLang] ?? currentQ.starter_code?.[nextLang] ?? "";
    setAttempt((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        questions: prev.questions.map((q) =>
          q.question_id === currentQ.question_id
            ? {
                ...q,
                active_language: nextLang,
                code_drafts: {
                  ...q.code_drafts,
                  [nextLang]: preservedCode,
                },
              }
            : q
        ),
      };
    });
    codingApi
      .saveQuestionDraft(attempt.id, currentQ.question_id, {
        language: nextLang,
        source_code: preservedCode,
      })
      .catch(() => {});
  };

  const handleResetCurrentCode = () => {
    if (!currentQ) return;
    const starter = currentQ.starter_code?.[activeLang] || "";
    handleChangeCode(starter);
    onNotify(`Reset ${activeLang.toUpperCase()} starter template for Q${currentIdx + 1}.`);
  };

  const handleToggleReview = async (qItem) => {
    if (!attempt || !qItem) return;
    const nextReview = !qItem.marked_for_review;
    setAttempt((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        questions: prev.questions.map((q) =>
          q.question_id === qItem.question_id ? { ...q, marked_for_review: nextReview } : q
        ),
      };
    });
    try {
      await codingApi.saveQuestionDraft(attempt.id, qItem.question_id, {
        language: qItem.active_language,
        source_code: qItem.code_drafts?.[qItem.active_language] || "",
        marked_for_review: nextReview,
      });
    } catch (err) {
      onError(err.message || "Unable to update review marker.");
    }
  };

  const handleRunCode = async () => {
    if (!attempt || !currentQ || running || submittingCode) return;
    if (!currentCode.trim()) {
      onError("Please write code before running.");
      return;
    }
    setRunning(true);
    onError("");
    try {
      const res = await codingApi.runAttemptCode(attempt.id, {
        question_id: currentQ.question_id,
        language: activeLang,
        source_code: currentCode,
        use_custom_input: false,
      });
      setRunResultsMap((prev) => ({ ...prev, [currentQ.question_id]: res }));
      setSubmitResultsMap((prev) => ({ ...prev, [currentQ.question_id]: undefined }));
      if (res.execution_status === "compile_error" || res.execution_status === "runtime_error") {
        setConsoleTab("errors");
      } else {
        setConsoleTab("output");
      }
    } catch (err) {
      onError(err.message || "Code execution failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleSubmitQuestionCode = async () => {
    if (!attempt || !currentQ || running || submittingCode) return;
    if (!currentCode.trim()) {
      onError("Please write code before submitting this question.");
      return;
    }
    setSubmittingCode(true);
    onError("");
    try {
      const res = await codingApi.submitAttemptCode(attempt.id, {
        question_id: currentQ.question_id,
        language: activeLang,
        source_code: currentCode,
      });
      setSubmitResultsMap((prev) => ({ ...prev, [currentQ.question_id]: res.submission }));
      setRunResultsMap((prev) => ({ ...prev, [currentQ.question_id]: undefined }));
      setAttempt((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          questions: prev.questions.map((q) =>
            q.question_id === currentQ.question_id ? res.attempt_question : q
          ),
        };
      });
      setConsoleTab(res.submission.execution_status === "compile_error" ? "errors" : "testcases");
      onNotify(
        `Q${currentIdx + 1} evaluated: ${res.submission.passed_test_cases}/${res.submission.total_test_cases} test cases passed (${res.submission.score}/${res.submission.max_score} marks).`
      );
    } catch (err) {
      onError(err.message || "Failed to evaluate submission.");
    } finally {
      setSubmittingCode(false);
    }
  };

  const answeredCount = useMemo(
    () => questions.filter((q) => q.is_answered).length,
    [questions]
  );

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        Loading Multi-Question Coding Assessment workspace...
      </div>
    );
  }

  if (stage === "result" && resultData) {
    return (
      <AssessmentResultsView
        result={resultData}
        onStartNewAssessment={() => {
          setResultData(null);
          setAttempt(null);
          setStage("config");
          loadConfigAndRestore();
        }}
      />
    );
  }

  if (stage === "config" || !attempt) {
    return (
      <AssessmentConfigScreen
        config={config}
        selectedDifficulty={difficulty}
        onSelectDifficulty={setDifficulty}
        selectedLanguage={language}
        onSelectLanguage={setLanguage}
        selectedCount={questionCount}
        onSelectCount={setQuestionCount}
        reusePolicy={reusePolicy}
        onSelectReusePolicy={setReusePolicy}
        starting={starting}
        onStartAssessment={handleStartAssessment}
        onResumeAttempt={handleResumeAttempt}
        onViewResult={handleViewResult}
      />
    );
  }

  return (
    <div className="space-y-4">
      <AssessmentTopHeader
        attempt={attempt}
        remainingSeconds={remainingSeconds}
        answeredCount={answeredCount}
        autosaveState={autosaveState}
        submittingFinal={submittingFinal}
        onRequestFinalSubmit={() => setConfirmModalOpen(true)}
      />

      <QuestionNavigationPanel
        questions={questions}
        currentIndex={currentIdx}
        onSelectIndex={(idx) => setCurrentIdx(idx)}
        onToggleReview={handleToggleReview}
      />

      {/* Mobile View Switcher */}
      <div className="flex lg:hidden gap-2">
        {[
          { id: "both", label: "Split View" },
          { id: "problem", label: "Problem" },
          { id: "editor", label: "IDE" },
        ].map((pane) => (
          <button
            key={pane.id}
            type="button"
            onClick={() => setMobilePane(pane.id)}
            className={`flex-1 rounded-xl border py-2 text-xs font-semibold ${
              mobilePane === pane.id
                ? "border-royal-500 bg-royal-50 text-royal-700"
                : "border-slate-200 bg-white text-slate-600"
            }`}
          >
            {pane.label}
          </button>
        ))}
      </div>

      {/* Main Split Workspace */}
      <div className="grid gap-5 lg:grid-cols-12 items-start">
        {!fullscreenIde && mobilePane !== "editor" && (
          <div className="lg:col-span-5">
            <QuestionDescriptionPanel
              question={currentQ}
              indexLabel={`Question ${currentIdx + 1} of ${questions.length}`}
            />
          </div>
        )}

        {mobilePane !== "problem" && (
          <div className={`${fullscreenIde ? "lg:col-span-12" : "lg:col-span-7"} space-y-4`}>
            <IdeCodeWorkspace
              language={activeLang}
              onChangeLanguage={handleChangeLanguage}
              code={currentCode}
              onChangeCode={handleChangeCode}
              onResetCode={handleResetCurrentCode}
              theme={editorTheme}
              onToggleTheme={() =>
                setEditorTheme((prev) => (prev === "vs-dark" ? "light" : "vs-dark"))
              }
              engineCapabilities={config?.engine_capabilities}
              running={running}
              submitting={submittingCode}
              onRunCode={handleRunCode}
              onSubmitCode={handleSubmitQuestionCode}
              fullscreen={fullscreenIde}
              onToggleFullscreen={() => setFullscreenIde((prev) => !prev)}
            />

            <OutputConsolePanel
              activeTab={consoleTab}
              onSelectTab={setConsoleTab}
              runResult={currentQ ? runResultsMap[currentQ.question_id] : null}
              submitResult={currentQ ? submitResultsMap[currentQ.question_id] : null}
            />
          </div>
        )}
      </div>

      {/* Confirmation Modal before Final Assessment Submission */}
      {confirmModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2.5 text-navy-900">
                <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0" />
                <h4 className="font-display text-base font-bold">Submit Final Assessment?</h4>
              </div>
              <button
                type="button"
                onClick={() => setConfirmModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs leading-relaxed text-slate-600">
              You have submitted solutions for{" "}
              <strong className="text-navy-900">
                {answeredCount} of {questions.length}
              </strong>{" "}
              questions. Once submitted, your assessment will be locked and scored across all questions.
            </p>
            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setConfirmModalOpen(false)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Continue Solving
              </button>
              <button
                type="button"
                disabled={submittingFinal}
                onClick={() => triggerFinalSubmit(false)}
                className="rounded-xl bg-royal-600 px-4 py-2 text-xs font-bold text-white hover:bg-royal-700 disabled:opacity-50"
              >
                {submittingFinal ? "Submitting..." : "Confirm & View Score"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
