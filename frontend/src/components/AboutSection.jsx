import React from "react";
import { Bot, Compass, GitBranch, Layers, ShieldCheck, Sparkles } from "lucide-react";
import { Reveal } from "./Reveal";

const ARCHITECTURE_HIGHLIGHTS = [
  {
    icon: Compass,
    title: "Goal-Aligned Discovery",
    text: "Connects academic profiles and personal interests directly to structured industry career paths.",
    color: "text-royal-600 bg-royal-50",
  },
  {
    icon: GitBranch,
    title: "Multi-Agent Collaboration",
    text: "Dedicated assessment, skill-gap, roadmap, and mentoring agents reason over unified student context.",
    color: "text-purple-600 bg-purple-50",
  },
  {
    icon: Layers,
    title: "Actionable Roadmaps",
    text: "Breaks complex learning goals into achievable phases, practical projects, and verified milestones.",
    color: "text-cyan-600 bg-cyan-50",
  },
  {
    icon: Bot,
    title: "Interactive Guidance",
    text: "Supports continuous student questions, skill checks, and progress-driven next-step advice.",
    color: "text-navy-800 bg-blue-50",
  },
];

const VISUAL_RINGS = [
  { label: "Core Foundations", category: "Programming & Logic", pct: 78, color: "#2563EB" },
  { label: "Applied Architecture", category: "APIs & Databases", pct: 64, color: "#7C3AED" },
  { label: "Career Readiness", category: "Projects & Practice", pct: 85, color: "#06B6D4" },
];

export function AboutSection() {
  return (
    <section id="about" className="relative bg-white py-20 lg:py-24 overflow-hidden">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          {/* Left: Narrative */}
          <Reveal variant="slide-left" className="lg:col-span-6">
            <span className="inline-flex items-center gap-2 rounded-full bg-royal-50 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-royal-700 border border-royal-100">
              <Sparkles className="h-3.5 w-3.5 text-purple-600" />
              About CareerPilot
            </span>

            <h2 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
              Empowering Students to Build Their Future
            </h2>

            <p className="mt-6 text-base leading-relaxed text-slate-600 sm:text-lg">
              CareerPilot is an AI-powered career guidance platform designed to help students
              identify their skills, understand their career goals, analyze skill gaps, and follow
              personalized learning roadmaps.
            </p>

            <p className="mt-4 text-base leading-relaxed text-slate-600 sm:text-lg">
              Using intelligent AI-driven analysis and multi-agent technology, CareerPilot provides
              structured career guidance and helps students track their learning progress.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <div className="inline-flex items-center gap-2 rounded-xl border border-blue-100 bg-royal-50/70 px-4 py-2.5 text-sm font-medium text-navy-900 shadow-sm">
                <ShieldCheck className="h-4 w-4 text-royal-600" />
                Structured, Evidence-Based Guidance
              </div>
              <a
                href="#features"
                className="group inline-flex items-center gap-1 text-sm font-semibold text-royal-600 transition-colors hover:text-navy-800"
              >
                Explore core capabilities
                <span className="transition-transform duration-200 group-hover:translate-x-1">
                  &rarr;
                </span>
              </a>
            </div>
          </Reveal>

          {/* Right: Multi-agent overview cards */}
          <Reveal variant="slide-right" className="lg:col-span-6">
            <div className="rounded-3xl border border-blue-100/90 bg-gradient-to-br from-royal-50/80 via-white to-purple-50/60 p-6 sm:p-8 shadow-glass">
              <div className="grid gap-4 sm:grid-cols-2">
                {ARCHITECTURE_HIGHLIGHTS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.title}
                      className="group rounded-2xl border border-blue-100/80 bg-white/90 p-5 shadow-sm backdrop-blur transition-all duration-300 hover:-translate-y-1 hover:border-royal-200 hover:shadow-soft"
                    >
                      <div
                        className={`inline-flex h-11 w-11 items-center justify-center rounded-xl transition-transform duration-300 group-hover:scale-110 ${item.color}`}
                      >
                        <Icon className="h-5 w-5" />
                      </div>
                      <h3 className="mt-4 font-display text-base font-bold text-navy-900">
                        {item.title}
                      </h3>
                      <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{item.text}</p>
                    </div>
                  );
                })}
              </div>
            </div>
          </Reveal>
        </div>

        {/* Visual Demonstration: Skill Progress Rings & AI Roadmap Visualization */}
        <Reveal variant="fade-up" delay={120} className="mt-14">
          <div className="rounded-3xl border border-blue-100 bg-gradient-to-r from-slate-50 via-royal-50/50 to-purple-50/40 p-6 sm:p-8 shadow-sm">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-blue-100/80 pb-4">
              <div>
                <h3 className="font-display text-base font-bold text-navy-900">
                  Visual Capability Overview
                </h3>
                <p className="text-xs text-slate-500">
                  Illustrative preview of skill category rings and connected roadmap stages
                </p>
              </div>
              <span className="inline-flex w-fit items-center rounded-full border border-blue-200 bg-white px-3 py-1 text-[11px] font-semibold text-royal-700">
                Sample Visualization
              </span>
            </div>

            <div className="mt-6 grid gap-6 md:grid-cols-3">
              {VISUAL_RINGS.map((ring) => {
                const radius = 26;
                const circumference = 2 * Math.PI * radius;
                const dashOffset = circumference - (ring.pct / 100) * circumference;

                return (
                  <div
                    key={ring.label}
                    className="flex items-center gap-4 rounded-2xl border border-white bg-white/90 p-4 shadow-sm transition-transform duration-300 hover:-translate-y-0.5"
                  >
                    <svg className="h-16 w-16 shrink-0 -rotate-90" viewBox="0 0 64 64" aria-hidden="true">
                      <circle
                        cx="32"
                        cy="32"
                        r={radius}
                        fill="none"
                        stroke="#E2E8F0"
                        strokeWidth="6"
                      />
                      <circle
                        cx="32"
                        cy="32"
                        r={radius}
                        fill="none"
                        stroke={ring.color}
                        strokeWidth="6"
                        strokeLinecap="round"
                        strokeDasharray={circumference}
                        strokeDashoffset={dashOffset}
                      />
                    </svg>
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                        {ring.category}
                      </p>
                      <p className="font-display text-sm font-bold text-navy-900">{ring.label}</p>
                      <p className="mt-0.5 text-xs font-semibold" style={{ color: ring.color }}>
                        Skill Category Focus
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
