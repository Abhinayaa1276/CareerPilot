import React, { useMemo, useState } from "react";
import { Award, CheckCircle2, Lock, X } from "lucide-react";
import { SearchFilterInput } from "../SearchFilterInput";

const SERIES_ORDER = [
  "The Mastery Series",
  "The Scholar Series",
  "The Profile Series",
  "The Legendary Series",
  "Special Achievements",
  "The Roadmap Series",
];

const TIER_STYLES = {
  bronze: {
    pill: "bg-amber-50 text-amber-800 border-amber-200",
    ring: "from-amber-500 to-orange-600",
  },
  silver: {
    pill: "bg-slate-100 text-slate-700 border-slate-300",
    ring: "from-slate-400 to-slate-600",
  },
  gold: {
    pill: "bg-yellow-50 text-yellow-800 border-yellow-300",
    ring: "from-yellow-400 to-amber-500",
  },
  platinum: {
    pill: "bg-cyan-50 text-cyan-800 border-cyan-300",
    ring: "from-royal-500 via-purple-500 to-cyan-500",
  },
};

function getMedalSrc(badge) {
  if (badge?.image_url) return badge.image_url;
  if (badge?.icon) return `/assets/medals/${badge.icon}.png`;
  return "/assets/medals/careerpilot_pioneer.png";
}

export function BadgesShowcasePanel({ showcase, loading, onRefresh }) {
  const [filter, setFilter] = useState("all"); // all | earned | locked
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [badgeSearch, setBadgeSearch] = useState("");
  const [selectedBadge, setSelectedBadge] = useState(null);

  const badges = showcase?.badges || [];
  const categories = useMemo(() => {
    const present = Array.from(new Set(badges.map((b) => b.category)));
    present.sort((a, b) => {
      const ia = SERIES_ORDER.indexOf(a);
      const ib = SERIES_ORDER.indexOf(b);
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });
    return ["All", ...present];
  }, [badges]);

  const visibleBadges = useMemo(() => {
    const q = badgeSearch.trim().toLowerCase();
    return badges.filter((b) => {
      if (filter === "earned" && !b.earned) return false;
      if (filter === "locked" && b.earned) return false;
      if (categoryFilter !== "All" && b.category !== categoryFilter) return false;
      if (
        q &&
        !b.title.toLowerCase().includes(q) &&
        !b.category.toLowerCase().includes(q) &&
        !(b.description || "").toLowerCase().includes(q) &&
        !(b.criteria_text || "").toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [badges, filter, categoryFilter, badgeSearch]);

  if (loading && !showcase) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Evaluating your CareerPilot achievements...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-navy-900 via-navy-800 to-royal-700 p-6 text-white shadow-soft">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-cyan-300 flex items-center gap-1.5">
              <Award className="h-4 w-4" />
              Achievement Badges
            </p>
            <h2 className="mt-1 font-display text-2xl font-bold">
              {showcase?.earned_count || 0} of {showcase?.total_count || 33} Badges Earned ({showcase?.completion_percent || 0}%)
            </h2>
            <p className="mt-1 text-sm text-blue-100">
              Unlock Bronze, Silver, Gold, and Platinum badges automatically as you complete skills, roadmaps, coding problems, assessments, and quizzes.
            </p>
          </div>
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              className="rounded-xl bg-white/15 px-4 py-2 text-xs font-semibold text-white hover:bg-white/25 transition-colors"
            >
              Check New Badges
            </button>
          )}
        </div>
      </div>

      {/* Filters */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: "all", label: `All (${badges.length})` },
            { id: "earned", label: `Unlocked (${showcase?.earned_count || 0})` },
            {
              id: "locked",
              label: `In Progress (${Math.max(0, badges.length - (showcase?.earned_count || 0))})`,
            },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilter(tab.id)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                filter === tab.id
                  ? "bg-royal-600 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <SearchFilterInput
            value={badgeSearch}
            onChange={setBadgeSearch}
            placeholder="Search badges..."
            resultCount={visibleBadges.length}
            totalCount={badges.length}
            className="w-52"
          />
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-navy-900"
            aria-label="Filter badges by series"
          >
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>
      </div>

      {visibleBadges.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
          No achievement badges match your search or filter.
        </div>
      )}

      {/* Badge Grid matching product card UI/UX with PDF Medal Artwork */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {visibleBadges.map((badge) => {
          const tier = TIER_STYLES[badge.tier] || TIER_STYLES.bronze;
          const pct = Math.min(
            100,
            Math.round((badge.current_value / Math.max(badge.target_value, 1)) * 100)
          );
          const medalSrc = getMedalSrc(badge);

          return (
            <button
              type="button"
              key={badge.code}
              onClick={() => setSelectedBadge(badge)}
              className={`group text-left rounded-2xl border p-5 transition-all focus:outline-none focus:ring-2 focus:ring-royal-500 ${
                badge.earned
                  ? "border-blue-100 bg-white shadow-soft hover:-translate-y-0.5"
                  : "border-slate-200 bg-slate-50/70 opacity-90 hover:border-slate-300"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="relative flex h-16 w-16 shrink-0 items-center justify-center">
                  <img
                    src={medalSrc}
                    alt={`${badge.title} achievement medal`}
                    loading="lazy"
                    className={`h-16 w-16 object-contain select-none transition-transform duration-200 group-hover:scale-105 ${
                      badge.earned
                        ? "drop-shadow-[0_4px_10px_rgba(245,158,11,0.35)]"
                        : "opacity-45 grayscale-[70%] brightness-90"
                    }`}
                  />
                </div>

                <div className="flex items-center gap-1.5">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold uppercase ${tier.pill}`}
                  >
                    {badge.tier}
                  </span>
                  {badge.earned ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3 w-3" />
                      Earned
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">
                      <Lock className="h-3 w-3" />
                      Locked
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-4">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-royal-700">
                  {badge.category}
                </p>
                <h3 className="mt-0.5 font-display text-base font-bold text-navy-900">
                  {badge.title}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">
                  {badge.description}
                </p>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 space-y-2">
                <div className="flex items-center justify-between gap-2 text-[11px] text-slate-500">
                  <span>{badge.criteria_text}</span>
                  <span className="shrink-0 font-semibold text-navy-900">
                    {badge.current_value}/{badge.target_value}
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${
                      badge.earned ? `bg-gradient-to-r ${tier.ring}` : "bg-royal-400"
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                {badge.earned && badge.earned_at && (
                  <p className="text-[10px] text-slate-400">
                    Unlocked on {new Date(badge.earned_at).toLocaleDateString()}
                  </p>
                )}
              </div>
            </button>
          );
        })}
      </div>

      {/* Product-Consistent Detail Modal */}
      {selectedBadge && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/50 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="badge-detail-title"
          onClick={() => setSelectedBadge(null)}
        >
          <div
            className="relative w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={() => setSelectedBadge(null)}
              className="absolute right-4 top-4 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900 transition-colors"
              aria-label="Close badge details"
            >
              <X className="h-4 w-4" />
            </button>

            <div className="flex flex-col items-center text-center">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-royal-700">
                {selectedBadge.category}
              </p>

              <div className="my-4 flex h-36 w-36 items-center justify-center">
                <img
                  src={getMedalSrc(selectedBadge)}
                  alt={`${selectedBadge.title} medal preview`}
                  className={`h-36 w-36 object-contain select-none ${
                    selectedBadge.earned
                      ? "drop-shadow-[0_8px_18px_rgba(245,158,11,0.38)]"
                      : "opacity-45 grayscale-[70%] brightness-90"
                  }`}
                />
              </div>

              <h3 id="badge-detail-title" className="font-display text-xl font-bold text-navy-900">
                {selectedBadge.title}
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                {selectedBadge.description}
              </p>

              <div className="mt-5 w-full rounded-xl border border-slate-200 bg-slate-50 p-4 text-left space-y-2.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-500">Status</span>
                  {selectedBadge.earned ? (
                    <span className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Earned
                      {selectedBadge.earned_at
                        ? ` • ${new Date(selectedBadge.earned_at).toLocaleDateString()}`
                        : ""}
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 font-medium text-slate-600">
                      <Lock className="h-3.5 w-3.5" />
                      Locked
                    </span>
                  )}
                </div>
                <div className="text-xs text-slate-600">
                  <span className="font-semibold text-navy-900">Unlock Criteria: </span>
                  {selectedBadge.criteria_text}
                </div>
                <div className="flex items-center justify-between text-xs text-slate-500 pt-1">
                  <span>Progress</span>
                  <span className="font-semibold text-navy-900">
                    {selectedBadge.current_value} / {selectedBadge.target_value}
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-royal-500 to-cyan-500 transition-all"
                    style={{
                      width: `${Math.min(
                        100,
                        Math.round(
                          (selectedBadge.current_value /
                            Math.max(selectedBadge.target_value, 1)) *
                            100
                        )
                      )}%`,
                    }}
                  />
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
