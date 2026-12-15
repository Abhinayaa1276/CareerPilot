import React from "react";
import { BarChart3, Bot, CheckCircle2, Compass, GraduationCap, Sparkles } from "lucide-react";

export function HeroIllustration() {
  return (
    <div className="relative mx-auto w-full max-w-xl">
      {/* Ambient gradient glow */}
      <div
        className="pointer-events-none absolute -inset-6 rounded-3xl bg-gradient-to-tr from-royal-200/60 via-cyan-200/40 to-purple-200/50 blur-2xl"
        aria-hidden="true"
      />

      {/* Main SaaS Illustration Card */}
      <div className="relative overflow-hidden rounded-3xl border border-blue-100 bg-white/90 p-5 sm:p-6 shadow-soft backdrop-blur">
        {/* Top bar */}
        <div className="flex items-center justify-between border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-cyan-400" />
            <span className="h-2.5 w-2.5 rounded-full bg-royal-500" />
            <span className="h-2.5 w-2.5 rounded-full bg-purple-500" />
            <span className="ml-2 text-xs font-semibold text-navy-900">
              CareerPilot AI Engine
            </span>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-royal-50 px-3 py-1 text-xs font-semibold text-royal-700">
            <Sparkles className="h-3.5 w-3.5 text-purple-600" />
            Multi-Agent Active
          </span>
        </div>

        {/* Custom vector scene: Student + AI Network + Analytics + Career Trajectory */}
        <div className="mt-4 rounded-2xl bg-gradient-to-br from-navy-900 via-navy-800 to-royal-700 p-4 text-white">
          <svg
            viewBox="0 0 460 220"
            className="h-auto w-full"
            role="img"
            aria-label="Illustration of students using AI analytics and personalized career roadmaps"
          >
            <defs>
              <linearGradient id="heroPathGrad" x1="0" y1="180" x2="420" y2="30" gradientUnits="userSpaceOnUse">
                <stop stopColor="#22D3EE" />
                <stop offset="0.5" stopColor="#60A5FA" />
                <stop offset="1" stopColor="#C084FC" />
              </linearGradient>
              <linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">
                <stop stopColor="#38BDF8" />
                <stop offset="1" stopColor="#2563EB" stopOpacity="0.4" />
              </linearGradient>
            </defs>

            {/* Subtle tech grid */}
            <g stroke="#FFFFFF" strokeOpacity="0.08" strokeWidth="1">
              <line x1="20" y1="40" x2="440" y2="40" />
              <line x1="20" y1="90" x2="440" y2="90" />
              <line x1="20" y1="140" x2="440" y2="140" />
              <line x1="20" y1="190" x2="440" y2="190" />
              <line x1="110" y1="15" x2="110" y2="205" />
              <line x1="230" y1="15" x2="230" y2="205" />
              <line x1="350" y1="15" x2="350" y2="205" />
            </g>

            {/* Rising Career Trajectory Curve */}
            <path
              d="M40 176 C120 170, 155 120, 225 112 C295 104, 330 58, 412 42"
              fill="none"
              stroke="url(#heroPathGrad)"
              strokeWidth="4"
              strokeLinecap="round"
            />

            {/* Milestone Nodes */}
            <circle cx="40" cy="176" r="7" fill="#22D3EE" stroke="#0F172A" strokeWidth="2.5" />
            <circle cx="150" cy="134" r="7" fill="#60A5FA" stroke="#0F172A" strokeWidth="2.5" />
            <circle cx="270" cy="96" r="7" fill="#818CF8" stroke="#0F172A" strokeWidth="2.5" />
            <circle cx="412" cy="42" r="9" fill="#C084FC" stroke="#FFFFFF" strokeWidth="2.5" />

            {/* Analytics Bars (bottom right) */}
            <rect x="290" y="148" width="20" height="42" rx="5" fill="url(#barGrad)" />
            <rect x="320" y="132" width="20" height="58" rx="5" fill="url(#barGrad)" />
            <rect x="350" y="114" width="20" height="76" rx="5" fill="url(#barGrad)" />
            <rect x="380" y="96" width="20" height="94" rx="5" fill="#22D3EE" fillOpacity="0.85" />

            {/* Stylized Student Character with Laptop (bottom left) */}
            <circle cx="82" cy="82" r="18" fill="#BAE6FD" />
            <path d="M64 78 C66 60, 98 60, 100 78" fill="#1E3A8A" />
            <path d="M54 140 C54 114, 110 114, 110 140 Z" fill="#3B82F6" />
            {/* Laptop */}
            <rect x="66" y="124" width="54" height="32" rx="4" fill="#0F172A" stroke="#38BDF8" strokeWidth="2" />
            <line x1="75" y1="135" x2="108" y2="135" stroke="#22D3EE" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="75" y1="143" x2="98" y2="143" stroke="#A78BFA" strokeWidth="2.5" strokeLinecap="round" />

            {/* AI Agent Orbit Badge (top center) */}
            <rect x="168" y="24" width="132" height="36" rx="18" fill="#0F172A" fillOpacity="0.75" stroke="#38BDF8" strokeOpacity="0.6" />
            <circle cx="190" cy="42" r="8" fill="#22D3EE" />
            <text x="206" y="46" fill="#F8FAFC" fontSize="11" fontWeight="600" fontFamily="Inter, sans-serif">
              Skill Gap: -18%
            </text>
          </svg>
        </div>

        {/* Lower Telemetry / Analytics Summary Cards */}
        <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="rounded-xl border border-blue-100 bg-royal-50/70 p-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-royal-700">
              <GraduationCap className="h-4 w-4" />
              Student Fit
            </div>
            <p className="mt-1 font-display text-lg font-bold text-navy-900">94% Match</p>
            <p className="text-[11px] text-slate-600">AI &amp; Data Engineering</p>
          </div>

          <div className="rounded-xl border border-purple-100 bg-purple-50/60 p-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-purple-700">
              <BarChart3 className="h-4 w-4" />
              Skill Readiness
            </div>
            <p className="mt-1 font-display text-lg font-bold text-navy-900">7 / 10 Skills</p>
            <p className="text-[11px] text-slate-600">3 priority gaps mapped</p>
          </div>

          <div className="rounded-xl border border-cyan-100 bg-cyan-50/70 p-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-cyan-700">
              <Compass className="h-4 w-4" />
              Active Roadmap
            </div>
            <p className="mt-1 font-display text-lg font-bold text-navy-900">4 Phases</p>
            <p className="text-[11px] text-slate-600">Guided weekly milestones</p>
          </div>
        </div>

        {/* Floating AI Mentor Pill */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs">
          <div className="flex items-center gap-2 text-slate-700">
            <Bot className="h-4 w-4 text-royal-600 shrink-0" />
            <span>
              <strong className="text-navy-900">Next Milestone:</strong> Complete Python API &amp; SQL Modeling
            </span>
          </div>
          <span className="inline-flex items-center gap-1 font-semibold text-emerald-600">
            <CheckCircle2 className="h-3.5 w-3.5" />
            On Track
          </span>
        </div>
      </div>
    </div>
  );
}
