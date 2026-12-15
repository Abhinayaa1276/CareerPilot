import React, { useState } from "react";
import { LogOut, ShieldCheck, GraduationCap } from "lucide-react";
import { Logo } from "./Logo";
import { useAuth } from "../context/AuthContext";

export function DashboardHeader({ navigate, subtitle }) {
  const { user, logout } = useAuth();
  const [loggingOut, setLoggingOut] = useState(false);

  const handleLogout = async () => {
    setLoggingOut(true);
    await logout();
    navigate("/login");
  };

  const isAdmin = user?.role === "admin";

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-4">
          <Logo onClick={() => navigate("/")} />
          {subtitle && (
            <span className="hidden sm:inline-block border-l border-slate-200 pl-4 text-xs font-medium text-slate-500">
              {subtitle}
            </span>
          )}
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden sm:flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5">
            {isAdmin ? (
              <ShieldCheck className="h-4 w-4 text-navy-800" />
            ) : (
              <GraduationCap className="h-4 w-4 text-royal-600" />
            )}
            <div className="text-left leading-tight">
              <p className="text-xs font-semibold text-navy-900">{user?.full_name}</p>
              <p className="text-[10px] uppercase tracking-wider text-slate-500">
                {user?.role}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            disabled={loggingOut}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition-colors hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700 disabled:opacity-60 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
          >
            <LogOut className="h-4 w-4" />
            <span>{loggingOut ? "Logging out..." : "Logout"}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
