import React from "react";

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
      <span className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-royal-600 via-royal-700 to-navy-900 shadow-glow transition-transform duration-300 group-hover:scale-105">
        <svg
          viewBox="0 0 36 36"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="h-6 w-6"
          aria-hidden="true"
        >
          <path
            d="M18 4L30 16L18 32L6 16L18 4Z"
            stroke="url(#cp-ring)"
            strokeWidth="2.2"
            strokeLinejoin="round"
          />
          <path
            d="M18 9L23.5 18L18 27L12.5 18L18 9Z"
            fill="url(#cp-core)"
          />
          <circle cx="18" cy="18" r="2.2" fill="#FFFFFF" />
          <defs>
            <linearGradient id="cp-ring" x1="6" y1="4" x2="30" y2="32" gradientUnits="userSpaceOnUse">
              <stop stopColor="#22D3EE" />
              <stop offset="1" stopColor="#C4B5FD" />
            </linearGradient>
            <linearGradient id="cp-core" x1="12.5" y1="9" x2="23.5" y2="27" gradientUnits="userSpaceOnUse">
              <stop stopColor="#38BDF8" />
              <stop offset="1" stopColor="#8B5CF6" />
            </linearGradient>
          </defs>
        </svg>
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
