import React, { useState } from "react";
import {
  Award,
  BarChart3,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  Route,
  UserPlus,
} from "lucide-react";
import { WORKFLOW_STEPS } from "../data/homepageData";
import { Reveal } from "./Reveal";

const STEP_ICONS = {
  UserPlus,
  Compass,
  ClipboardCheck,
  BarChart3,
  Route,
  Award,
};

export function HowItWorksSection() {
  const [activeStep, setActiveStep] = useState(1);
  const current = WORKFLOW_STEPS.find((item) => item.step === activeStep) || WORKFLOW_STEPS[0];
  const CurrentIcon = STEP_ICONS[current.iconName] || Compass;
  const progressWidth = ((activeStep - 1) / Math.max(WORKFLOW_STEPS.length - 1, 1)) * 100;

  return (
    <section id="how-it-works" className="relative bg-white py-20 lg:py-24 overflow-hidden">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <Reveal variant="fade-up" className="mx-auto max-w-2xl text-center">
          <span className="inline-flex items-center rounded-full bg-purple-50 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-purple-700 border border-purple-100">
            How It Works
          </span>
          <h2 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
            From Student Profile to Career Readiness in 6 Clear Steps
          </h2>
          <p className="mt-4 text-base text-slate-600 sm:text-lg">
            Select any step below to see how CareerPilot guides you through a structured,
            end-to-end learning workflow.
          </p>
        </Reveal>

        {/* Connected Timeline Grid */}
        <div className="relative mt-14">
          {/* Desktop base connector track */}
          <div
            className="pointer-events-none hidden lg:block absolute top-8 left-[8%] right-[8%] h-1 rounded-full bg-slate-100"
            aria-hidden="true"
          >
            <div
              className="h-full rounded-full bg-gradient-to-r from-cyan-400 via-royal-600 to-purple-500 transition-all duration-500 ease-out"
              style={{ width: `${progressWidth}%` }}
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
            {WORKFLOW_STEPS.map((item, idx) => {
              const Icon = STEP_ICONS[item.iconName] || Compass;
              const isActive = item.step === activeStep;
              const isCompleted = item.step < activeStep;

              return (
                <Reveal key={item.step} variant="fade-up" delay={idx * 70}>
                  <button
                    type="button"
                    onClick={() => setActiveStep(item.step)}
                    aria-pressed={isActive}
                    className={`group relative flex h-full w-full flex-col items-center rounded-2xl border p-5 text-center transition-all duration-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500 active:scale-[0.98] ${
                      isActive
                        ? "border-royal-500 bg-gradient-to-b from-royal-50 to-white shadow-glow -translate-y-1.5"
                        : isCompleted
                        ? "border-royal-200 bg-royal-50/30 hover:border-royal-300 hover:-translate-y-0.5 shadow-sm"
                        : "border-blue-100 bg-white hover:border-royal-300 hover:bg-royal-50/40 hover:-translate-y-0.5 shadow-sm"
                    }`}
                  >
                    <div
                      className={`relative z-10 flex h-14 w-14 items-center justify-center rounded-2xl transition-all duration-300 ${
                        isActive
                          ? "bg-gradient-to-br from-royal-600 to-navy-800 text-white shadow-md scale-110"
                          : isCompleted
                          ? "bg-royal-600 text-white"
                          : "bg-royal-50 text-royal-700 group-hover:bg-royal-100 group-hover:scale-105"
                      }`}
                    >
                      <Icon className="h-6 w-6 transition-transform duration-300 group-hover:scale-105" />
                      <span
                        className={`absolute -top-2 -right-2 flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold shadow-sm ${
                          isActive
                            ? "bg-cyan-400 text-navy-950"
                            : "bg-navy-900 text-white"
                        }`}
                      >
                        {item.step}
                      </span>
                    </div>

                    <p className="mt-4 text-xs font-semibold uppercase tracking-wider text-royal-600">
                      Step {item.step}
                    </p>
                    <h3 className="mt-1 font-display text-sm font-bold text-navy-900">
                      {item.title}
                    </h3>
                  </button>
                </Reveal>
              );
            })}
          </div>
        </div>

        {/* Interactive Selected Step Detail Panel */}
        <Reveal variant="fade-up" delay={160}>
          <div className="mt-10 rounded-3xl border border-blue-100 bg-gradient-to-r from-navy-950 via-navy-800 to-royal-700 p-6 sm:p-8 text-white shadow-soft transition-all duration-300">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
              <div className="flex items-start gap-4">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/15 text-cyan-300 backdrop-blur">
                  <CurrentIcon className="h-6 w-6" />
                </div>
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
                    {current.shortTitle}
                  </span>
                  <h3 className="mt-1 font-display text-xl sm:text-2xl font-bold text-white">
                    {current.title}
                  </h3>
                  <p className="mt-2 max-w-2xl text-sm sm:text-base text-blue-100 leading-relaxed">
                    {current.summary}
                  </p>
                </div>
              </div>

              <div className="shrink-0 rounded-2xl border border-white/15 bg-white/10 px-5 py-4 backdrop-blur md:max-w-xs">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-300">
                  <CheckCircle2 className="h-4 w-4" />
                  Stage Outcome
                </div>
                <p className="mt-1.5 text-sm font-medium text-white">{current.outcome}</p>
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
