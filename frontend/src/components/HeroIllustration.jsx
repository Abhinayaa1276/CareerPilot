import React from "react";
import { BarChart3, Bot, CheckCircle2, Compass, Cpu, GraduationCap, Sparkles } from "lucide-react";

export function HeroIllustration() {
  return (
    <div className="relative mx-auto w-full max-w-xl animate-fade-in-up" style={{ animationDelay: "180ms" }}>
      {/* Ambient gradient glow */}
      <div
        className="pointer-events-none absolute -inset-6 rounded-3xl bg-gradient-to-tr from-royal-200/70 via-cyan-200/45 to-purple-200/60 blur-2xl animate-pulse-soft"
        aria-hidden="true"
      />

      {/* Floating decorative AI pills (desktop) */}
      <div
        className="pointer-events-none hidden sm:flex absolute -top-5 -right-3 z-20 items-center gap-2 rounded-2xl border border-purple-200/80 bg-white/90 px-3.5 py-2 text-xs font-semibold text-navy-900 shadow-soft backdrop-blur-md animate-float-slow"
        aria-hidden="true"
      >
        <Cpu className="h-4 w-4 text-purple-600" />
        <span>AI Roadmap Sync</span>
      </div>

      <div
        className="pointer-events-none hidden sm:flex absolute -bottom-4 -left-4 z-20 items-center gap-2 rounded-2xl border border-cyan-200/80 bg-white/90 px-3.5 py-2 text-xs font-semibold text-navy-900 shadow-soft backdrop-blur-md animate-float-delayed"
        aria-hidden="true"
      >
        <span className="h-2 w-2 rounded-full bg-cyan-500" />
        <span>Skill Gap Analyzer</span>
      </div>

      {/* Main SaaS Illustration Card */}
      <div className="relative overflow-hidden rounded-3xl border border-blue-100/90 bg-white/90 p-5 sm:p-6 shadow-glass backdrop-blur-md transition-transform duration-500 hover:shadow-glow">
        {/* Top bar */}
        <div className="flex items-center justify-between border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-cyan-400" />
            <span className="h-2.5 w-2.5 rounded-full bg-royal-500" />
            <span className="h-2.5 w-2.5 rounded-full bg-purple-500" />
            <span className="ml-2 text-xs font-semibold text-navy-900">
              CareerPilot AI Workspace
            </span>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-royal-50 px-3 py-1 text-xs font-semibold text-royal-700 border border-royal-100">
            <Sparkles className="h-3.5 w-3.5 text-purple-600" />
            Interactive Preview
          </span>
        </div>

        {/* Custom vector scene: Student + AI Network + Analytics + Career Trajectory */}
        <div className="mt-4 rounded-2xl bg-gradient-to-br from-navy-950 via-navy-800 to-royal-700 p-4 text-white">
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

            {/* Connecting AI neural links */}
            <g stroke="#22D3EE" strokeOpacity="0.28" strokeDasharray="4 4" strokeWidth="1.5">
              <line x1="150" y1="134" x2="215" y2="55" />
              <line x1="270" y1="96" x2="215" y2="55" />
              <line x1="270" y1="96" x2="360" y2="108" />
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
            <circle cx="412" cy="42" r="13" fill="#C084FC" fillOpacity="0.25" />
            <circle cx="412" cy="42" r="8.5" fill="#C084FC" stroke="#FFFFFF" strokeWidth="2.5" />

            {/* Analytics Bars */}
            <rect x="290" y="148" width="20" height="42" rx="5" fill="url(#barGrad)" />
            <rect x="320" y="132" width="20" height="58" rx="5" fill="url(#barGrad)" />
            <rect x="350" y="114" width="20" height="76" rx="5" fill="url(#barGrad)" />
            <rect x="380" y="96" width="20" height="94" rx="5" fill="#22D3EE" fillOpacity="0.88" />

            {/* Stylized Student Character with Laptop */}
            <circle cx="82" cy="82" r="18" fill="#BAE6FD" />
            <path d="M64 78 C66 60, 98 60, 100 78" fill="#1E3A8A" />
            <path d="M54 140 C54 114, 110 114, 110 140 Z" fill="#3B82F6" />
            <rect x="66" y="124" width="54" height="32" rx="4" fill="#0F172A" stroke="#38BDF8" strokeWidth="2" />
            <line x1="75" y1="135" x2="108" y2="135" stroke="#22D3EE" strokeWidth="2.5" strokeLinecap="round" />
            <line x1="75" y1="143" x2="98" y2="143" stroke="#A78BFA" strokeWidth="2.5" strokeLinecap="round" />

            {/* AI Agent Orbit Pill */}
            <rect x="158" y="24" width="144" height="34" rx="17" fill="#0F172A" fillOpacity="0.8" stroke="#38BDF8" strokeOpacity="0.6" />
            <circle cx="178" cy="41" r="7" fill="#22D3EE" />
            <text x="193" y="45" fill="#F8FAFC" fontSize="11" fontWeight="600" fontFamily="Inter, sans-serif">
              Roadmap Engine
            </text>
          </svg>
        </div>

        {/* Visual Capability Summary Cards */}
        <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="rounded-xl border border-blue-100 bg-royal-50/70 p-3 transition-colors hover:bg-royal-50">
            <div className="flex items-center gap-2 text-xs font-semibold text-royal-700">
              <GraduationCap className="h-4 w-4" />
              Role Alignment
            </div>
            <p className="mt-1 font-display text-base font-bold text-navy-900">Career Match</p>
            <p className="text-[11px] text-slate-600">Profile &amp; goals</p>
          </div>

          <div className="rounded-xl border border-purple-100 bg-purple-50/60 p-3 transition-colors hover:bg-purple-50">
            <div className="flex items-center gap-2 text-xs font-semibold text-purple-700">
              <BarChart3 className="h-4 w-4" />
              Gap Analysis
            </div>
            <p className="mt-1 font-display text-base font-bold text-navy-900">Skill Matrix</p>
            <p className="text-[11px] text-slate-600">Priority focus areas</p>
          </div>

          <div className="rounded-xl border border-cyan-100 bg-cyan-50/70 p-3 transition-colors hover:bg-cyan-50">
            <div className="flex items-center gap-2 text-xs font-semibold text-cyan-700">
              <Compass className="h-4 w-4" />
              Guided Path
            </div>
            <p className="mt-1 font-display text-base font-bold text-navy-900">Phased Plan</p>
            <p className="text-[11px] text-slate-600">Milestones &amp; projects</p>
          </div>
        </div>

        {/* Bottom capability bar */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/90 px-3.5 py-2.5 text-xs">
          <div className="flex items-center gap-2 text-slate-700">
            <Bot className="h-4 w-4 text-royal-600 shrink-0" />
            <span>
              <strong className="text-navy-900">AI Guidance:</strong> Personalized next-step recommendations
            </span>
          </div>
          <span className="inline-flex items-center gap-1 font-semibold text-emerald-600">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Demo Visual
          </span>
        </div>
      </div>
    </div>
  );
}
