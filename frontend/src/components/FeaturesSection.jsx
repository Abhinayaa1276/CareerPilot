import React from "react";
import { Bot, Brain, Map, Target, TrendingUp, UserCheck } from "lucide-react";
import { KEY_FEATURES } from "../data/homepageData";

const FEATURE_ICONS = {
  UserCheck,
  Brain,
  Target,
  Map,
  Bot,
  TrendingUp,
};

export function FeaturesSection() {
  return (
    <section
      id="features"
      className="relative bg-gradient-to-b from-royal-50/60 via-blue-50/40 to-white py-20 lg:py-24"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <span className="inline-flex items-center rounded-full border border-royal-200 bg-white px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-royal-700 shadow-sm">
            Platform Capabilities
          </span>
          <h2 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
            Everything You Need to Move From Learning to Career Readiness
          </h2>
          <p className="mt-4 text-base text-slate-600 sm:text-lg">
            Six integrated modules powered by specialized AI agents to assess, plan, guide, and
            measure every step of your growth.
          </p>
        </div>

        <div className="mt-14 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {KEY_FEATURES.map((feature) => {
            const Icon = FEATURE_ICONS[feature.iconName] || Target;
            return (
              <article
                key={feature.id}
                className="group relative flex flex-col justify-between rounded-2xl border border-blue-100 bg-white p-7 shadow-soft transition-all duration-300 hover:-translate-y-1.5 hover:border-royal-300 hover:shadow-glow"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <div
                      className={`inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br ${feature.accent} text-white shadow-sm transition-transform duration-300 group-hover:scale-110`}
                    >
                      <Icon className="h-6 w-6" />
                    </div>
                    <span className="rounded-full bg-royal-50 px-3 py-1 text-xs font-semibold text-royal-700">
                      {feature.badge}
                    </span>
                  </div>

                  <h3 className="mt-6 font-display text-xl font-bold text-navy-900 group-hover:text-royal-700 transition-colors">
                    {feature.title}
                  </h3>
                  <p className="mt-3 text-sm leading-relaxed text-slate-600 sm:text-base">
                    {feature.description}
                  </p>
                </div>

                <div className="mt-6 pt-4 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-royal-600">
                  <span>Powered by CareerPilot AI</span>
                  <span className="transition-transform duration-300 group-hover:translate-x-1">
                    &rarr;
                  </span>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
