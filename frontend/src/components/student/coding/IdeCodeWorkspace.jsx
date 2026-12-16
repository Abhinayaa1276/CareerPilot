import React, { useRef, useState } from "react";
import Editor, { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";
import {
  GripHorizontal,
  Loader2,
  Maximize2,
  Minimize2,
  Moon,
  Play,
  RotateCcw,
  Send,
  Sun,
} from "lucide-react";

loader.config({ monaco });

const LANGUAGES = [
  { id: "python", label: "Python 3" },
  { id: "c", label: "C (C11)" },
  { id: "java", label: "Java" },
];

export function IdeCodeWorkspace({
  language,
  onChangeLanguage,
  code,
  onChangeCode,
  onResetCode,
  theme,
  onToggleTheme,
  engineCapabilities,
  running,
  submitting,
  onRunCode,
  onSubmitCode,
  fullscreen,
  onToggleFullscreen,
}) {
  const editorRef = useRef(null);
  const [editorHeight, setEditorHeight] = useState(390);
  const draggingRef = useRef(false);
  const startYRef = useRef(0);
  const startHeightRef = useRef(390);

  const langCap = engineCapabilities?.languages?.[language];

  const handleMouseDownResize = (e) => {
    e.preventDefault();
    draggingRef.current = true;
    startYRef.current = e.clientY;
    startHeightRef.current = editorHeight;

    const handleMove = (ev) => {
      if (!draggingRef.current) return;
      const delta = ev.clientY - startYRef.current;
      const next = Math.max(240, Math.min(640, startHeightRef.current + delta));
      setEditorHeight(next);
    };

    const handleUp = () => {
      draggingRef.current = false;
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("mouseup", handleUp);
    };

    window.addEventListener("mousemove", handleMove);
    window.addEventListener("mouseup", handleUp);
  };

  return (
    <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-soft">
      {/* Editor Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          {/* Language Selector Pills */}
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-0.5 text-xs">
            {LANGUAGES.map((lang) => {
              const active = language === lang.id;
              return (
                <button
                  key={lang.id}
                  type="button"
                  onClick={() => onChangeLanguage(lang.id)}
                  className={`rounded-lg px-3 py-1 font-semibold transition-all ${
                    active
                      ? "bg-navy-900 text-white shadow-sm"
                      : "text-slate-600 hover:text-navy-900"
                  }`}
                >
                  {lang.label}
                </button>
              );
            })}
          </div>

          <span className="rounded-full bg-royal-50 px-2.5 py-0.5 text-[10px] font-bold uppercase text-royal-700">
            Active: {language}
          </span>

          {langCap && (
            <span
              title={langCap.detail}
              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                langCap.available
                  ? "bg-emerald-100 text-emerald-700"
                  : "bg-amber-100 text-amber-800"
              }`}
            >
              {langCap.available ? "Runtime Ready" : "Engine Setup Needed"}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={onToggleTheme}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
            title="Toggle Dark / Light editor theme"
          >
            {theme === "vs-dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            {theme === "vs-dark" ? "Light" : "Dark"}
          </button>

          <button
            type="button"
            onClick={onResetCode}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
            title="Reset current language starter template"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>

          <button
            type="button"
            onClick={onToggleFullscreen}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
            title={fullscreen ? "Exit Fullscreen" : "Fullscreen Editor"}
          >
            {fullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
            {fullscreen ? "Exit Fullscreen" : "Fullscreen"}
          </button>
        </div>
      </div>

      {langCap && !langCap.available && (
        <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900">
          {langCap.detail}
        </div>
      )}

      {/* Monaco Editor Surface */}
      <div style={{ height: `${fullscreen ? 520 : editorHeight}px` }} className="w-full relative">
        <Editor
          height="100%"
          language={language}
          theme={theme}
          value={code}
          onChange={(val) => onChangeCode(val ?? "")}
          onMount={(editor) => {
            editorRef.current = editor;
          }}
          options={{
            minimap: { enabled: false },
            fontSize: 13.5,
            lineHeight: 21,
            fontFamily: "'JetBrains Mono', 'Fira Code', Consolas, monospace",
            lineNumbers: "on",
            autoIndent: "full",
            bracketPairColorization: { enabled: true },
            matchBrackets: "always",
            folding: true,
            quickSuggestions: true,
            suggestOnTriggerCharacters: true,
            formatOnPaste: true,
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 4,
            smoothScrolling: true,
          }}
        />
      </div>

      {/* Vertical Resize Handle */}
      {!fullscreen && (
        <div
          onMouseDown={handleMouseDownResize}
          title="Drag vertically to resize code editor"
          className="flex h-3 w-full cursor-row-resize items-center justify-center border-t border-slate-200 bg-slate-100 text-slate-400 hover:bg-slate-200 hover:text-slate-600 select-none"
        >
          <GripHorizontal className="h-3.5 w-3.5" />
        </div>
      )}

      {/* Action Footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-4 py-2.5">
        <span className="text-[11px] text-slate-500">
          Per-language code drafts are preserved separately while navigating questions.
        </span>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={running || submitting}
            onClick={onRunCode}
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
            disabled={running || submitting}
            onClick={onSubmitCode}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-5 py-2 text-xs font-bold text-white shadow-soft hover:shadow-glow disabled:opacity-60"
          >
            {submitting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Send className="h-3.5 w-3.5" />
            )}
            {submitting ? "Evaluating Hidden Cases..." : "Submit Code"}
          </button>
        </div>
      </div>
    </div>
  );
}
