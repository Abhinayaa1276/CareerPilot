import React from "react";
import { ArrowRight, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { Reveal } from "./Reveal";

export function CTASection({ navigate }) {
  const { user, isAuthenticated } = useAuth();

  const handleGetStarted = () => {
    if (isAuthenticated) {
      navigate(user?.role === "admin" ? "/admin/dashboard" : "/student/dashboard");
    } else {
      navigate("/student-register");
    }
  };

  return (
    <section id="get-started" className="relative py-16 lg:py-20 bg-white">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <Reveal variant="fade-up">
          <div className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-navy-950 via-navy-800 to-royal-600 px-6 py-14 sm:px-12 sm:py-16 text-center text-white shadow-glow">
            <div
              className="pointer-events-none absolute -top-20 -left-20 h-64 w-64 rounded-full bg-cyan-400/20 blur-3xl animate-pulse-soft"
              aria-hidden="true"
            />
            <div
              className="pointer-events-none absolute -bottom-20 -right-20 h-64 w-64 rounded-full bg-purple-500/25 blur-3xl animate-float-slow"
              aria-hidden="true"
            />

            <div className="relative mx-auto max-w-2xl">
              <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-4 py-1 text-xs font-semibold uppercase tracking-wider text-cyan-200 backdrop-blur">
                <Sparkles className="h-3.5 w-3.5" />
                Start Exploring Today
              </span>

              <h2 className="mt-5 font-display text-3xl font-extrabold tracking-tight text-white sm:text-4xl lg:text-5xl">
                Your Career Journey Starts Here!
              </h2>

              <p className="mt-5 text-base leading-relaxed text-blue-100 sm:text-lg">
                Take control of your future. Discover your skills, explore your career goals, and
                start building the skills that matter.
              </p>

              <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
                <button
                  type="button"
                  onClick={handleGetStarted}
                  className="group inline-flex items-center gap-2 rounded-xl bg-white px-8 py-4 text-base font-bold text-navy-900 shadow-lg transition-all duration-200 hover:-translate-y-0.5 hover:scale-[1.02] hover:bg-royal-50 active:scale-[0.98] focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300"
                >
                  {isAuthenticated ? "Open Dashboard" : "Get Started"}
                  <ArrowRight className="h-5 w-5 text-royal-600 transition-transform duration-200 group-hover:translate-x-1" />
                </button>
                <a
                  href="#how-it-works"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-7 py-4 text-base font-semibold text-white backdrop-blur transition-all duration-200 hover:bg-white/20 hover:scale-[1.02] active:scale-[0.98] focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300"
                >
                  View 6-Step Workflow
                </a>
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
