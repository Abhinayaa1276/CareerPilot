import React from "react";
import { Bot, Compass, GitBranch, Layers, ShieldCheck, Sparkles } from "lucide-react";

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

export function AboutSection() {
  return (
    <section id="about" className="relative bg-white py-20 lg:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          {/* Left: Narrative */}
          <div className="lg:col-span-6">
            <span className="inline-flex items-center gap-2 rounded-full bg-royal-50 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-royal-700">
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
              <div className="inline-flex items-center gap-2 rounded-xl border border-blue-100 bg-royal-50/60 px-4 py-2.5 text-sm font-medium text-navy-900">
                <ShieldCheck className="h-4 w-4 text-royal-600" />
                Structured, Evidence-Based Guidance
              </div>
              <a
                href="#features"
                className="inline-flex items-center text-sm font-semibold text-royal-600 transition-colors hover:text-navy-800"
              >
                Explore core capabilities &rarr;
              </a>
            </div>
          </div>

          {/* Right: Multi-agent overview cards */}
          <div className="lg:col-span-6">
            <div className="rounded-3xl border border-blue-100 bg-gradient-to-br from-royal-50/70 via-white to-purple-50/50 p-6 sm:p-8 shadow-soft">
              <div className="grid gap-4 sm:grid-cols-2">
                {ARCHITECTURE_HIGHLIGHTS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.title}
                      className="rounded-2xl border border-blue-100/80 bg-white p-5 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
                    >
                      <div
                        className={`inline-flex h-11 w-11 items-center justify-center rounded-xl ${item.color}`}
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
          </div>
        </div>
      </div>
    </section>
  );
}
