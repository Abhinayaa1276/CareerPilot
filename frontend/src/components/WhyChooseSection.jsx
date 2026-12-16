import React from "react";
import { Activity, BookOpen, Check, Crosshair, Layers, Network, Sparkles } from "lucide-react";
import { WHY_CHOOSE_ITEMS } from "../data/homepageData";
import { Reveal } from "./Reveal";

const WHY_ICONS = {
  Sparkles,
  BookOpen,
  Layers,
  Crosshair,
  Activity,
  Network,
};

export function WhyChooseSection() {
  return (
    <section className="relative bg-gradient-to-b from-royal-50/70 via-blue-50/40 to-white py-20 lg:py-24 overflow-hidden">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid gap-12 lg:grid-cols-12 lg:items-center">
          {/* Left summary */}
          <Reveal variant="slide-left" className="lg:col-span-5">
            <span className="inline-flex items-center gap-2 rounded-full border border-cyan-200 bg-cyan-50 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-cyan-700">
              Why Choose CareerPilot?
            </span>
            <h2 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
              Built for Clarity, Depth, and Real Student Momentum
            </h2>
            <p className="mt-4 text-base leading-relaxed text-slate-600 sm:text-lg">
              Instead of generic advice, CareerPilot combines multi-agent AI reasoning with
              structured skill metrics so every learning hour moves you closer to your goal.
            </p>

            <div className="mt-8 rounded-2xl border border-blue-100/90 bg-white/90 p-5 shadow-glass backdrop-blur">
              <p className="text-xs font-semibold uppercase tracking-wider text-royal-600">
                Integrated Full-Stack Architecture
              </p>
              <p className="mt-1.5 text-sm text-slate-600">
                React &amp; Tailwind CSS frontend connected to a Python FastAPI backend,
                SQLAlchemy ORM, and SQLite persistence.
              </p>
            </div>
          </Reveal>

          {/* Right 6-card grid */}
          <div className="lg:col-span-7 grid gap-4 sm:grid-cols-2">
            {WHY_CHOOSE_ITEMS.map((item, idx) => {
              const Icon = WHY_ICONS[item.iconName] || Check;
              return (
                <Reveal key={item.title} variant="fade-up" delay={idx * 65} className="h-full">
                  <div className="group h-full rounded-2xl border border-blue-100/90 bg-white/90 p-6 shadow-sm backdrop-blur transition-all duration-300 hover:-translate-y-1 hover:border-royal-300 hover:bg-white hover:shadow-soft">
                    <div className="flex items-start gap-4">
                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-royal-600 to-purple-600 text-white shadow-sm transition-transform duration-300 group-hover:scale-110 group-hover:rotate-3">
                        <Icon className="h-5 w-5" />
                      </div>
                      <div>
                        <h3 className="font-display text-base font-bold text-navy-900 group-hover:text-royal-700 transition-colors">
                          {item.title}
                        </h3>
                        <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                          {item.detail}
                        </p>
                      </div>
                    </div>
                  </div>
                </Reveal>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
