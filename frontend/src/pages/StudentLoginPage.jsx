import React, { useEffect, useState } from "react";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, GraduationCap, Lock, Mail } from "lucide-react";
import { Logo } from "../components/Logo";
import { useAuth } from "../context/AuthContext";

export function StudentLoginPage({ navigate }) {
  const { loginStudent } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [flash, setFlash] = useState("");

  useEffect(() => {
    const msg = window.sessionStorage.getItem("careerpilot_auth_flash");
    if (msg) {
      setFlash(msg);
      window.sessionStorage.removeItem("careerpilot_auth_flash");
    }
  }, []);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    setError("");
    setFlash("");

    if (!email.trim() || !password) {
      setError("Please enter both your email address and password.");
      return;
    }

    setSubmitting(true);
    try {
      await loginStudent({
        email: email.trim(),
        password,
        remember_me: rememberMe,
      });
      navigate("/student/dashboard");
    } catch (err) {
      setError(err.message || "Login failed. Please verify your credentials.");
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

        <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-7 sm:p-8 shadow-soft">
          <div className="flex flex-col items-center text-center">
            <Logo onClick={() => navigate("/")} />
            <div className="mt-5 inline-flex items-center gap-2 rounded-full bg-royal-50 px-3 py-1 text-xs font-semibold text-royal-700">
              <GraduationCap className="h-3.5 w-3.5" />
              Student Portal
            </div>
            <h1 className="mt-3 font-display text-2xl font-bold tracking-tight text-navy-900">
              Student Login
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Sign in to access your profile, skill gaps, and learning roadmap.
            </p>
          </div>

          {flash && (
            <div
              role="status"
              className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-700"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {flash}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="sl-email" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Email
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="sl-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="student@university.edu"
                  className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-4 text-sm text-navy-900 focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
            </div>

            <div>
              <label htmlFor="sl-password" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="sl-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-10 text-sm text-navy-900 focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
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

            <div className="flex items-center justify-between text-xs">
              <label className="inline-flex items-center gap-2 text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-royal-600 focus:ring-royal-500"
                />
                Remember Me
              </label>
              <button
                type="button"
                onClick={() => navigate("/forgot-password")}
                className="font-semibold text-royal-600 hover:text-royal-700 hover:underline"
              >
                Forgot Password?
              </button>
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
              className="w-full rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 py-2.5 text-sm font-semibold text-white shadow-soft transition-all hover:shadow-glow disabled:opacity-60"
            >
              {submitting ? "Signing in..." : "Login"}
            </button>
          </form>

          <div className="mt-6 space-y-2 border-t border-slate-100 pt-5 text-center text-xs text-slate-500">
            <p>
              New student?{" "}
              <button
                type="button"
                onClick={() => navigate("/student-register")}
                className="font-semibold text-royal-600 hover:underline"
              >
                Create Student Account
              </button>
            </p>
            <p>
              Administrator?{" "}
              <button
                type="button"
                onClick={() => navigate("/admin-login")}
                className="font-semibold text-navy-800 hover:underline"
              >
                Go to Admin Login
              </button>
            </p>
          </div>
        </div>
      </div>

      <p className="mt-8 text-center text-xs text-slate-400">
        Copyright &copy; 2026 CareerPilot.
      </p>
    </div>
  );
}
