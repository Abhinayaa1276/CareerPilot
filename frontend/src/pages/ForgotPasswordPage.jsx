import React, { useState } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2, Mail } from "lucide-react";
import { Logo } from "../components/Logo";
import { authApi } from "../services/api";

export function ForgotPasswordPage({ navigate }) {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    setError("");
    setSuccess("");

    if (!email.trim()) {
      setError("Please enter your registered email address.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.forgotPassword(email.trim());
      setSuccess(
        res?.message || "If an account exists for that email, a password reset link has been sent."
      );
      setEmail("");
    } catch (err) {
      setError(err.message || "Unable to send password reset email.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-animated-hero flex flex-col justify-between px-4 py-8 sm:px-6">
      <div className="mx-auto w-full max-w-md">
        <button
          type="button"
          onClick={() => navigate("/student-login")}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-royal-600 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Student Login
        </button>

        <div className="mt-6 rounded-2xl border border-blue-100 bg-white/95 p-7 sm:p-8 shadow-glass backdrop-blur animate-fade-in-up">
          <div className="flex flex-col items-center text-center">
            <Logo onClick={() => navigate("/")} />
            <h1 className="mt-5 font-display text-2xl font-bold tracking-tight text-navy-900">
              Forgot Password
            </h1>
            <p className="mt-1.5 text-sm text-slate-500">
              Enter your registered email address and we will send a single-use reset link (valid
              for 15 minutes).
            </p>
          </div>

          {success && (
            <div
              role="status"
              className="mt-5 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs font-medium text-emerald-700 animate-fade-in-up"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{success}</span>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mt-5 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-xs font-medium text-rose-700 animate-fade-in-up"
            >
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="fp-email" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Registered Email
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="fp-email"
                  type="email"
                  disabled={submitting}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="student@university.edu"
                  className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-4 text-sm text-navy-900 transition-all focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100 disabled:opacity-60"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 py-2.5 text-sm font-semibold text-white shadow-soft transition-all hover:shadow-glow disabled:opacity-60"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Sending Reset Link...
                </>
              ) : (
                "Send Reset Link"
              )}
            </button>
          </form>
        </div>
      </div>

      <p className="mt-8 text-center text-xs text-slate-400">
        Copyright &copy; 2026 CareerPilot.
      </p>
    </div>
  );
}
