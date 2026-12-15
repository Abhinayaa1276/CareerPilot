import React from "react";
import { NAV_LINKS } from "../data/homepageData";
import { Logo } from "./Logo";

export function Footer() {
  return (
    <footer className="bg-navy-950 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-10 md:flex-row md:items-start md:justify-between">
          <div className="max-w-sm">
            <Logo lightText />
            <p className="mt-4 text-sm leading-relaxed text-slate-400">
              CareerPilot is an AI-powered career guidance and skill roadmap platform helping
              students discover strengths, close skill gaps, and track their growth.
            </p>
          </div>

          <div>
            <h3 className="font-display text-sm font-bold uppercase tracking-wider text-white">
              Navigation
            </h3>
            <ul className="mt-4 flex flex-wrap gap-x-8 gap-y-3">
              {NAV_LINKS.map((link) => (
                <li key={link.href}>
                  <a
                    href={link.href}
                    className="text-sm text-slate-300 transition-colors hover:text-cyan-300"
                  >
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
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
