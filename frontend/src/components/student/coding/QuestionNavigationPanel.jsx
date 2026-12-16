import React from "react";
import { Bookmark, Check, ChevronLeft, ChevronRight } from "lucide-react";

export function QuestionNavigationPanel({
  questions,
  currentIndex,
  onSelectIndex,
  onToggleReview,
}) {
  const currentQ = questions[currentIndex];
  const answeredCount = questions.filter((q) => q.is_answered).length;
  const reviewCount = questions.filter((q) => q.marked_for_review).length;
  const unansweredCount = questions.length - answeredCount;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3 shadow-soft">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="font-bold uppercase tracking-wider text-slate-600 mr-1">
            Questions
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 font-semibold text-emerald-700">
            Answered ({answeredCount})
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 font-semibold text-amber-800">
            Review ({reviewCount})
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 border border-slate-200 px-2 py-0.5 font-semibold text-slate-600">
            Unanswered ({unansweredCount})
          </span>
        </div>

        <div className="flex items-center gap-2">
          {currentQ && (
            <button
              type="button"
              onClick={() => onToggleReview(currentQ)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                currentQ.marked_for_review
                  ? "border-amber-300 bg-amber-50 text-amber-800"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              <Bookmark className="h-3.5 w-3.5" />
              {currentQ.marked_for_review ? "Marked for Review" : "Mark for Review"}
            </button>
          )}
          <button
            type="button"
            disabled={currentIndex <= 0}
            onClick={() => onSelectIndex(currentIndex - 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
            Prev
          </button>
          <button
            type="button"
            disabled={currentIndex >= questions.length - 1}
            onClick={() => onSelectIndex(currentIndex + 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-40"
          >
            Next
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Question Palette Strip */}
      <div className="flex flex-wrap gap-2">
        {questions.map((q, idx) => {
          const isCurrent = idx === currentIndex;
          const isSolved = q.execution_status === "passed";
          const isPartial = q.best_score > 0 && !isSolved;

          let tone = "border-slate-200 bg-slate-50 text-slate-700 hover:border-royal-400";
          if (q.is_answered) {
            tone = isSolved
              ? "border-emerald-300 bg-emerald-50 text-emerald-800"
              : isPartial
              ? "border-cyan-300 bg-cyan-50 text-cyan-900"
              : "border-royal-300 bg-royal-50 text-royal-800";
          }

          return (
            <button
              key={q.question_id}
              type="button"
              onClick={() => onSelectIndex(idx)}
              title={`Q${idx + 1}: ${q.title} (${q.category})`}
              className={`relative inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition-all ${tone} ${
                isCurrent ? "ring-2 ring-royal-600 ring-offset-1 shadow-sm" : ""
              }`}
            >
              <span>Q{idx + 1}</span>
              {q.is_answered && <Check className="h-3 w-3" />}
              {q.marked_for_review && (
                <span
                  className="absolute -top-1 -right-1 h-2.5 w-2.5 rounded-full bg-amber-500 border border-white"
                  aria-label="Marked for review"
                />
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
