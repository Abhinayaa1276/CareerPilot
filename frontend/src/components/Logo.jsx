import React from "react";
import careerpilotLogo from "../assets/careerpilot-logo.jpg";

export function Logo({ lightText = false, onClick }) {
  const handleClick = (event) => {
    if (onClick) {
      event.preventDefault();
      onClick();
    }
  };

  return (
    <a
      href="#home"
      onClick={handleClick}
      className="inline-flex items-center gap-2.5 group focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500 rounded-lg"
      aria-label="CareerPilot Home"
    >
      <span className="relative flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-blue-200/70 bg-navy-900 shadow-glow transition-transform duration-300 group-hover:scale-105">
        <img
          src={careerpilotLogo}
          alt="CareerPilot logo"
          className="h-full w-full object-cover"
        />
      </span>
      <span className="flex flex-col leading-none">
        <span
          className={`font-display text-lg font-extrabold tracking-tight ${
            lightText ? "text-white" : "text-navy-900"
          }`}
        >
          Career<span className="text-royal-600">Pilot</span>
        </span>
        <span
          className={`text-[10px] font-medium tracking-wider uppercase ${
            lightText ? "text-blue-200/80" : "text-slate-500"
          }`}
        >
          AI Career Roadmap
        </span>
      </span>
    </a>
  );
}
