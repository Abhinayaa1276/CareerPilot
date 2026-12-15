import React from "react";
import { ArrowRight, Compass, Layers, Sparkles } from "lucide-react";
import { HeroIllustration } from "./HeroIllustration";

export function HeroSection() {
  return (
    <section
      id="home"
      className="relative overflow-hidden bg-gradient-to-b from-royal-50/80 via-white to-white pt-12 pb-20 lg:pt-20 lg:pb-28"
    >
      {/* Decorative soft radial backgrounds */}
      <div
        className="pointer-events-none absolute -top-24 left-1/4 h-96 w-96 rounded-full bg-royal-200/35 blur-3xl"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute top-20 right-10 h-80 w-80 rounded-full bg-cyan-200/30 blur-3xl"
        aria-hidden="true"
      />

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-10">
          {/* Left column: Hero Copy */}
          <div className="lg:col-span-6 text-center lg:text-left">
            <div className="inline-flex items-center gap-2 rounded-full border border-royal-200 bg-white/90 px-4 py-1.5 text-xs font-semibold text-royal-700 shadow-sm">
              <Sparkles className="h-3.5 w-3.5 text-purple-600" />
              AI-Powered Career Guidance &amp; Skill Roadmap System
            </div>

            <h1 className="mt-6 font-display text-4xl font-extrabold tracking-tight text-navy-900 sm:text-5xl lg:text-[3.35rem] lg:leading-[1.12]">
              Navigate Your Future with{" "}
              <span className="bg-gradient-to-r from-royal-600 via-purple-600 to-cyan-500 bg-clip-text text-transparent">
                CareerPilot
              </span>
            </h1>

            <p className="mt-6 text-lg leading-relaxed text-slate-600 sm:text-xl max-w-2xl mx-auto lg:mx-0">
              Discover your strengths, identify skill gaps, and build a personalized learning
              roadmap with AI-powered career guidance.
            </p>

            <div className="mt-8 flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-4">
              <a
                href="#how-it-works"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-7 py-3.5 text-base font-semibold text-white shadow-glow transition-all duration-200 hover:-translate-y-0.5 hover:from-royal-700 hover:to-navy-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
              >
                <Compass className="h-5 w-5" />
                Explore CareerPilot
              </a>

              <a
                href="#features"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl border border-blue-200 bg-white px-7 py-3.5 text-base font-semibold text-navy-900 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-royal-400 hover:bg-royal-50/70 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
              >
                <Layers className="h-5 w-5 text-royal-600" />
                Discover Features
                <ArrowRight className="h-4 w-4 text-royal-600" />
              </a>
            </div>

            {/* Trust / Architectural Highlights */}
            <div className="mt-10 grid grid-cols-3 gap-4 border-t border-blue-100 pt-7 text-left max-w-lg mx-auto lg:mx-0">
              <div>
                <p className="font-display text-2xl font-extrabold text-navy-900">6-Step</p>
                <p className="text-xs font-medium text-slate-500">Guided Career Journey</p>
              </div>
              <div>
                <p className="font-display text-2xl font-extrabold text-royal-600">Multi-Agent</p>
                <p className="text-xs font-medium text-slate-500">AI Advisory System</p>
              </div>
              <div>
                <p className="font-display text-2xl font-extrabold text-purple-600">100%</p>
                <p className="text-xs font-medium text-slate-500">Personalized Roadmaps</p>
              </div>
            </div>
          </div>

          {/* Right column: Illustration */}
          <div className="lg:col-span-6">
            <HeroIllustration />
          </div>
        </div>
      </div>
    </section>
  );
}
