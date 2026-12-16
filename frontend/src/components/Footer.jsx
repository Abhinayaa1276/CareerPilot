import React from "react";
import { ArrowUp } from "lucide-react";
import { NAV_LINKS } from "../data/homepageData";
import { Logo } from "./Logo";

export function Footer({ navigate }) {
  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleNavClick = (event, href) => {
    if (window.location.pathname !== "/" && navigate) {
      event.preventDefault();
      navigate("/");
      window.setTimeout(() => {
        const el = document.getElementById(href.replace("#", ""));
        if (el) el.scrollIntoView({ behavior: "smooth" });
      }, 60);
    }
  };

  return (
    <footer className="relative bg-navy-950 text-slate-300">
      <div
        className="h-1 w-full bg-gradient-to-r from-royal-600 via-purple-500 to-cyan-400"
        aria-hidden="true"
      />

      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-10 md:flex-row md:items-start md:justify-between">
          <div className="max-w-sm">
            <Logo lightText onClick={navigate ? () => navigate("/") : undefined} />
            <p className="mt-4 text-sm leading-relaxed text-slate-400">
              CareerPilot is an AI-powered career guidance and skill roadmap platform helping
              students discover strengths, close skill gaps, and track their growth.
            </p>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-start gap-8">
            <div>
              <h3 className="font-display text-sm font-bold uppercase tracking-wider text-white">
                Navigation
              </h3>
              <ul className="mt-4 flex flex-wrap gap-x-7 gap-y-3">
                {NAV_LINKS.map((link) => (
                  <li key={link.href}>
                    <a
                      href={link.href}
                      onClick={(e) => handleNavClick(e, link.href)}
                      className="text-sm text-slate-300 transition-all duration-200 hover:text-cyan-300 hover:underline underline-offset-4 focus:outline-none focus-visible:text-cyan-300"
                    >
                      {link.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>

            <button
              type="button"
              onClick={scrollToTop}
              aria-label="Back to top"
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white/15 bg-white/5 text-slate-300 transition-all duration-200 hover:-translate-y-0.5 hover:border-cyan-400/50 hover:bg-white/10 hover:text-cyan-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300"
            >
              <ArrowUp className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="mt-12 flex flex-col sm:flex-row items-center justify-between gap-4 border-t border-white/10 pt-8 text-xs text-slate-400">
          <p>Copyright &copy; 2026 CareerPilot.</p>
          <p>AI-Powered Career Guidance &amp; Skill Roadmap System</p>
        </div>
      </div>
    </footer>
  );
}
