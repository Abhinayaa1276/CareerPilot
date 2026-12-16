import React, { useEffect, useState } from "react";
import { GraduationCap, LayoutDashboard, LogOut, Menu, ShieldCheck, User, X } from "lucide-react";
import { NAV_LINKS } from "../data/homepageData";
import { useAuth } from "../context/AuthContext";
import { Logo } from "./Logo";
import { ProfileMenuButton } from "./ProfileMenuButton";

export function Navbar({ navigate }) {
  const { user, isAuthenticated, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [activeSection, setActiveSection] = useState("#home");

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 16);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const sectionIds = NAV_LINKS.map((link) => link.href.replace("#", ""));
    const elements = sectionIds.map((id) => document.getElementById(id)).filter(Boolean);
    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible.length > 0) {
          setActiveSection(`#${visible[0].target.id}`);
        }
      },
      { rootMargin: "-25% 0px -55% 0px", threshold: [0.1, 0.35, 0.6] }
    );

    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  const dashboardPath = user?.role === "admin" ? "/admin/dashboard" : "/student/dashboard";

  const handleLinkClick = (event, href) => {
    setActiveSection(href);
    setMobileOpen(false);
    if (window.location.pathname !== "/" && navigate) {
      event.preventDefault();
      navigate("/");
      window.setTimeout(() => {
        const el = document.getElementById(href.replace("#", ""));
        if (el) el.scrollIntoView({ behavior: "smooth" });
      }, 60);
    }
  };

  const handleLogout = async () => {
    const wasAdmin = user?.role === "admin";
    setMobileOpen(false);
    await logout();
    navigate(wasAdmin ? "/admin-login" : "/student-login");
  };

  return (
    <header
      className={`sticky top-0 z-50 transition-all duration-300 ${
        scrolled
          ? "bg-white/95 backdrop-blur-lg border-b border-blue-100/90 shadow-soft"
          : "bg-transparent backdrop-blur-sm border-b border-transparent"
      }`}
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex h-16 md:h-20 items-center justify-between">
          <Logo onClick={() => navigate("/")} />

          <nav className="hidden lg:flex items-center gap-7" aria-label="Primary Navigation">
            {NAV_LINKS.map((link) => {
              const isActive = activeSection === link.href;
              return (
                <a
                  key={link.href}
                  href={link.href}
                  onClick={(e) => handleLinkClick(e, link.href)}
                  aria-current={isActive ? "page" : undefined}
                  className={`relative py-1.5 text-sm font-medium transition-colors duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500 rounded-md after:content-[''] after:absolute after:left-0 after:bottom-0 after:h-0.5 after:rounded-full after:bg-gradient-to-r after:from-royal-600 after:to-cyan-500 after:transition-all after:duration-300 ${
                    isActive
                      ? "text-royal-700 font-semibold after:w-full"
                      : "text-slate-600 hover:text-royal-600 after:w-0 hover:after:w-full"
                  }`}
                >
                  {link.label}
                </a>
              );
            })}
          </nav>

          <div className="hidden md:flex items-center gap-2.5">
            {isAuthenticated ? (
              <ProfileMenuButton
                name={user?.full_name}
                subtitle={user?.role === "admin" ? "Administrator" : "Student Profile"}
                email={user?.email}
                role={user?.role || "student"}
                onOpenDashboard={() => navigate(dashboardPath)}
                onOpenProfile={() =>
                  navigate(
                    user?.role === "admin"
                      ? "/admin/dashboard"
                      : "/student/dashboard?tab=profile"
                  )
                }
                onOpenBadges={
                  user?.role === "student"
                    ? () => navigate("/student/dashboard?tab=badges")
                    : undefined
                }
                onOpenSettings={() =>
                  navigate(
                    user?.role === "admin"
                      ? "/admin/dashboard"
                      : "/student/dashboard?tab=settings"
                  )
                }
                onLogout={handleLogout}
              />
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => navigate("/student-login")}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-4 py-2.5 text-sm font-semibold text-white shadow-soft transition-all duration-200 hover:-translate-y-0.5 hover:scale-[1.02] hover:shadow-glow active:scale-[0.98] focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
                >
                  <GraduationCap className="h-4 w-4" />
                  Student Login
                </button>
                <button
                  type="button"
                  onClick={() => navigate("/admin-login")}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-white/95 px-4 py-2.5 text-sm font-semibold text-navy-900 shadow-sm transition-all duration-200 hover:border-royal-400 hover:bg-royal-50 hover:scale-[1.02] active:scale-[0.98] focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
                >
                  <ShieldCheck className="h-4 w-4 text-navy-800" />
                  Admin Login
                </button>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex lg:hidden items-center justify-center rounded-xl border border-blue-100 bg-white/90 p-2 text-navy-900 shadow-sm transition-colors hover:bg-royal-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
          </button>
        </div>
      </div>

      <div
        className={`lg:hidden overflow-hidden border-t border-blue-100 bg-white/95 backdrop-blur-lg transition-all duration-300 ease-out ${
          mobileOpen
            ? "max-h-[420px] opacity-100 shadow-lg"
            : "max-h-0 opacity-0 border-t-transparent pointer-events-none"
        }`}
      >
        <div className="px-4 pb-6 pt-3">
          <nav className="flex flex-col space-y-1" aria-label="Mobile Navigation">
            {NAV_LINKS.map((link) => {
              const isActive = activeSection === link.href;
              return (
                <a
                  key={link.href}
                  href={link.href}
                  onClick={(e) => handleLinkClick(e, link.href)}
                  className={`rounded-lg px-3 py-2.5 text-base font-medium transition-colors ${
                    isActive
                      ? "bg-royal-50 text-royal-700 font-semibold"
                      : "text-slate-700 hover:bg-royal-50 hover:text-royal-700"
                  }`}
                >
                  {link.label}
                </a>
              );
            })}

            {isAuthenticated ? (
              <div className="mt-3 grid grid-cols-2 gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    navigate(
                      user?.role === "admin"
                        ? "/admin/dashboard"
                        : "/student/dashboard?tab=profile"
                    );
                  }}
                  className="inline-flex items-center justify-center gap-2 rounded-xl border border-blue-200 bg-royal-50 px-4 py-2.5 text-sm font-semibold text-navy-900"
                >
                  <User className="h-4 w-4 text-royal-600" />
                  My Profile
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    navigate(dashboardPath);
                  }}
                  className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-navy-900"
                >
                  <LayoutDashboard className="h-4 w-4 text-royal-600" />
                  Dashboard
                </button>
              </div>
            ) : (
              <div className="mt-3 grid grid-cols-2 gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    navigate("/student-login");
                  }}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-3 py-2.5 text-sm font-semibold text-white"
                >
                  <GraduationCap className="h-4 w-4" />
                  Student Login
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    navigate("/admin-login");
                  }}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-blue-200 bg-white px-3 py-2.5 text-sm font-semibold text-navy-900"
                >
                  <ShieldCheck className="h-4 w-4 text-navy-800" />
                  Admin Login
                </button>
              </div>
            )}
          </nav>
        </div>
      </div>
    </header>
  );
}
