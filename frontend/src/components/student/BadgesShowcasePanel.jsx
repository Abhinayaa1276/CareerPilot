import React, { useMemo, useState } from "react";
import {
  Award,
  BookOpen,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  Compass,
  Crown,
  Flame,
  GraduationCap,
  Layers,
  Lock,
  Map,
  Medal,
  Rocket,
  Sparkles,
  Star,
  Target,
  Trophy,
  UserCheck,
  Zap,
} from "lucide-react";
import { SearchFilterInput } from "../SearchFilterInput";

const ICON_MAP = {
  rocket: Rocket,
  user_check: UserCheck,
  compass: Compass,
  layers: Layers,
  sparkles: Sparkles,
  crown: Crown,
  target: Target,
  book_open: BookOpen,
  graduation_cap: GraduationCap,
  map: Map,
  flame: Flame,
  trophy: Trophy,
  clipboard_check: ClipboardCheck,
  medal: Medal,
  zap: Zap,
  star: Star,
  code: Code2,
  bot: Bot,
};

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

export function BadgesShowcasePanel({ showcase, loading, onRefresh }) {
  const [filter, setFilter] = useState("all"); // all | earned | locked
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [badgeSearch, setBadgeSearch] = useState("");

  const badges = showcase?.badges || [];
  const categories = useMemo(
    () => ["All", ...Array.from(new Set(badges.map((b) => b.category)))],
    [badges]
  );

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
              {showcase?.earned_count || 0} of {showcase?.total_count || 18} Badges Earned ({showcase?.completion_percent || 0}%)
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
        <div className="flex gap-2">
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
            aria-label="Filter badges by category"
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

      {/* Badge Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {visibleBadges.map((badge) => {
          const IconComp = ICON_MAP[badge.icon] || Award;
          const tier = TIER_STYLES[badge.tier] || TIER_STYLES.bronze;
          const pct = Math.min(
            100,
            Math.round((badge.current_value / Math.max(badge.target_value, 1)) * 100)
          );

          return (
            <div
              key={badge.code}
              className={`rounded-2xl border p-5 transition-all ${
                badge.earned
                  ? "border-blue-100 bg-white shadow-soft hover:-translate-y-0.5"
                  : "border-slate-200 bg-slate-50/70 opacity-90"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div
                  className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl ${
                    badge.earned
                      ? `bg-gradient-to-br ${tier.ring} text-white shadow-sm`
                      : "bg-slate-200 text-slate-500"
                  }`}
                >
                  <IconComp className="h-6 w-6" />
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
                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span>{badge.criteria_text}</span>
                  <span className="font-semibold text-navy-900">
                    {badge.current_value}/{badge.target_value}
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${
                      badge.earned
                        ? `bg-gradient-to-r ${tier.ring}`
                        : "bg-royal-400"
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
            </div>
          );
        })}
      </div>
    </div>
  );
}
