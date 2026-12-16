import React from "react";
import { Search, X } from "lucide-react";

export function SearchFilterInput({
  value,
  onChange,
  placeholder = "Search...",
  resultCount = null,
  totalCount = null,
  className = "",
}) {
  return (
    <div className={`relative flex items-center ${className}`}>
      <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 pointer-events-none" />
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="w-full rounded-xl border border-slate-200 bg-slate-50/70 pl-8 pr-20 py-2 text-xs text-navy-900 placeholder:text-slate-400 focus:border-royal-500 focus:bg-white focus:outline-none"
      />
      <div className="absolute right-2.5 flex items-center gap-1.5">
        {value && typeof resultCount === "number" && typeof totalCount === "number" && (
          <span className="rounded-full bg-royal-50 px-2 py-0.5 text-[10px] font-semibold text-royal-700">
            {resultCount}/{totalCount}
          </span>
        )}
        {value && (
          <button
            type="button"
            onClick={() => onChange("")}
            aria-label="Clear search"
            className="rounded-full p-0.5 text-slate-400 hover:bg-slate-200 hover:text-navy-900"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
    </div>
  );
}
