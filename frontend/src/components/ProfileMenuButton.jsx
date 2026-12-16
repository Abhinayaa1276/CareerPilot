import React, { useEffect, useRef, useState } from "react";
import {
  Award,
  ChevronDown,
  LayoutDashboard,
  LogOut,
  Settings,
  User,
} from "lucide-react";

function getInitials(name, email) {
  const clean = (name || "").trim();
  if (clean) {
    const parts = clean.split(/\s+/);
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
    }
    return clean.slice(0, 2).toUpperCase();
  }
  return (email || "CP").slice(0, 2).toUpperCase();
}

export function ProfileMenuButton({
  name,
  subtitle,
  email,
  role = "student",
  badgeSummary = null,
  onOpenDashboard,
  onOpenProfile,
  onOpenBadges,
  onOpenSettings,
  onLogout,
}) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    const onOutsideClick = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    };
    const onEscape = (event) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onOutsideClick);
    document.addEventListener("keydown", onEscape);
    return () => {
      document.removeEventListener("mousedown", onOutsideClick);
      document.removeEventListener("keydown", onEscape);
    };
  }, []);

  const initials = getInitials(name, email);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex items-center gap-2.5 rounded-full border border-slate-200 bg-white py-1.5 pl-1.5 pr-3 text-left shadow-sm transition-all hover:border-royal-300 hover:bg-royal-50/40 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="Open profile menu"
      >
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-royal-600 to-navy-800 text-xs font-bold text-white">
          {initials}
        </span>
        <span className="hidden sm:block leading-tight">
          <span className="block text-xs font-semibold text-navy-900 max-w-[140px] truncate">
            {name || "My Profile"}
          </span>
          <span className="block text-[10px] text-slate-500 max-w-[140px] truncate">
            {subtitle || (role === "admin" ? "Administrator" : "Student Profile")}
          </span>
        </span>
        <ChevronDown
          className={`h-3.5 w-3.5 text-slate-500 transition-transform duration-200 ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 mt-2 w-60 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl z-50 animate-fade-in-up"
        >
          <div className="border-b border-slate-100 px-3 py-2.5 mb-1">
            <p className="text-xs font-bold text-navy-900 truncate">{name || "CareerPilot User"}</p>
            {email && <p className="text-[11px] text-slate-500 truncate">{email}</p>}
            {badgeSummary && role === "student" && (
              <p className="mt-1 inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                <Award className="h-3 w-3 text-amber-600" />
                {badgeSummary.earned_count}/{badgeSummary.total_count} Badges Unlocked
              </p>
            )}
          </div>

          {onOpenProfile && (
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                onOpenProfile();
              }}
              className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-semibold text-navy-900 hover:bg-royal-50 hover:text-royal-700"
            >
              <User className="h-4 w-4 text-royal-600" />
              My Profile
            </button>
          )}

          {onOpenBadges && role === "student" && (
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                onOpenBadges();
              }}
              className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-semibold text-navy-900 hover:bg-royal-50 hover:text-royal-700"
            >
              <span className="inline-flex items-center gap-2.5">
                <Award className="h-4 w-4 text-amber-600" />
                Achievement Badges
              </span>
              {badgeSummary && (
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] text-slate-600">
                  {badgeSummary.earned_count}/{badgeSummary.total_count}
                </span>
              )}
            </button>
          )}

          {onOpenDashboard && (
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                onOpenDashboard();
              }}
              className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900"
            >
              <LayoutDashboard className="h-4 w-4 text-slate-500" />
              Dashboard Overview
            </button>
          )}

          {onOpenSettings && (
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                onOpenSettings();
              }}
              className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900"
            >
              <Settings className="h-4 w-4 text-slate-500" />
              Settings
            </button>
          )}

          {onLogout && (
            <div className="mt-1 border-t border-slate-100 pt-1">
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  onLogout();
                }}
                className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
              >
                <LogOut className="h-4 w-4" />
                Logout
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
