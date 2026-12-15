import React, { useState } from "react";
import { ArrowLeft, Eye, EyeOff, Lock, Mail, ShieldCheck, GraduationCap } from "lucide-react";
import { Logo } from "../components/Logo";
import { useAuth } from "../context/AuthContext";

export function LoginPage({ navigate }) {
  const { login } = useAuth();
  const [mode, setMode] = useState("student"); // "student" | "admin"
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleModeChange = (nextMode) => {
    setMode(nextMode);
    setError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (!email.trim() || !password) {
      setError("Please enter both your email address and password.");
      return;
    }

    setSubmitting(true);
    try {
      const user = await login({
        email: email.trim(),
        password,
        requiredRole: mode,
      });
      navigate(user.role === "admin" ? "/admin/dashboard" : "/student/dashboard");
    } catch (err) {
      setError(err.message || "Sign in failed. Please check your credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-between px-4 py-8 sm:px-6">
      <div className="mx-auto w-full max-w-md">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-royal-600 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </button>

        <div className="mt-6 rounded-2xl border border-slate-200/90 bg-white p-7 sm:p-8 shadow-soft">
          <div className="flex justify-center">
            <Logo />
          </div>

          <div className="mt-6 text-center">
            <h1 className="font-display text-2xl font-bold tracking-tight text-navy-900">
              {mode === "admin" ? "Admin Sign In" : "Student Sign In"}
            </h1>
            <p className="mt-1.5 text-sm text-slate-500">
              {mode === "admin"
                ? "Sign in with your administrator credentials."
                : "Access your skills, roadmaps, and AI career guidance."}
            </p>
          </div>

          {/* Minimal Role Switcher */}
          <div
            className="mt-6 grid grid-cols-2 rounded-xl bg-slate-100 p-1"
            role="tablist"
            aria-label="Login role selector"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === "student"}
              onClick={() => handleModeChange("student")}
              className={`inline-flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-semibold transition-all ${
                mode === "student"
                  ? "bg-white text-navy-900 shadow-sm"
                  : "text-slate-500 hover:text-navy-900"
              }`}
            >
              <GraduationCap className="h-4 w-4 text-royal-600" />
              Student
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "admin"}
              onClick={() => handleModeChange("admin")}
              className={`inline-flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-semibold transition-all ${
                mode === "admin"
                  ? "bg-white text-navy-900 shadow-sm"
                  : "text-slate-500 hover:text-navy-900"
              }`}
            >
              <ShieldCheck className="h-4 w-4 text-navy-800" />
              Admin
            </button>
          </div>

          {mode === "admin" && (
            <div className="mt-4 rounded-xl border border-blue-100 bg-royal-50/70 px-3.5 py-2.5 text-xs text-navy-800">
              Admin accounts cannot self-register. Use an existing administrator account.
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Email Address
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder={mode === "admin" ? "admin@careerpilot.ai" : "student@university.edu"}
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-4 text-sm text-navy-900 placeholder:text-slate-400 focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-10 text-sm text-navy-900 placeholder:text-slate-400 focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-royal-600 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-royal-700 disabled:opacity-60 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
            >
              {submitting
                ? "Signing in..."
                : mode === "admin"
                ? "Sign In to Admin Dashboard"
                : "Sign In to Student Dashboard"}
            </button>
          </form>

          {mode === "student" && (
            <p className="mt-6 text-center text-xs text-slate-500">
              Don&apos;t have a student account?{" "}
              <button
                type="button"
                onClick={() => navigate("/register")}
                className="font-semibold text-royal-600 hover:text-royal-700 hover:underline"
              >
                Register as Student
              </button>
            </p>
          )}
        </div>
      </div>

      <p className="mt-8 text-center text-xs text-slate-400">
        Copyright &copy; 2026 CareerPilot.
      </p>
    </div>
  );
}
