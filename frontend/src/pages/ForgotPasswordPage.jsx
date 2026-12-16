import React, { useState } from "react";
import { AlertCircle, ArrowRight, CheckCircle2, Loader2, Mail, Sparkles } from "lucide-react";
import { Footer } from "../components/Footer";
import { Navbar } from "../components/Navbar";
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
        res?.message ||
          "If a registered account exists for that email, a password reset link has been sent."
      );
      setEmail("");
    } catch (err) {
      setError(err.message || "Unable to send password reset email.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-white text-slate-900">
      <Navbar navigate={navigate} />

      <main className="relative flex-1 overflow-hidden bg-animated-hero py-16 sm:py-24">
        <div
          className="pointer-events-none absolute -top-24 left-1/4 h-96 w-96 rounded-full bg-royal-200/40 blur-3xl animate-pulse-soft"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute top-24 right-8 h-80 w-80 rounded-full bg-cyan-200/35 blur-3xl animate-float-slow"
          aria-hidden="true"
        />

        <div className="relative mx-auto max-w-xl px-4 sm:px-6">
          <div className="relative overflow-hidden rounded-3xl border border-blue-100/90 bg-white/95 p-7 sm:p-10 shadow-glass backdrop-blur-md animate-fade-in-up">
            <div
              className="pointer-events-none absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-royal-600 via-purple-500 to-cyan-400"
              aria-hidden="true"
            />

            <div className="text-center">
              <span className="inline-flex items-center gap-2 rounded-full border border-royal-200 bg-royal-50/90 px-3.5 py-1 text-xs font-semibold text-royal-700">
                <Sparkles className="h-3.5 w-3.5 text-purple-600" />
                Registered Users Only
              </span>
              <h1 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-navy-900">
                Forgot{" "}
                <span className="bg-gradient-to-r from-royal-600 via-purple-600 to-cyan-500 bg-clip-text text-transparent">
                  Password
                </span>
              </h1>
              <p className="mt-2 text-sm text-slate-600">
                Enter your registered CareerPilot email address. We will send a single-use reset
                link (valid for 15 minutes) to open the Reset Password page.
              </p>
            </div>

            {success && (
              <div
                role="status"
                className="mt-6 flex items-start gap-2.5 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs font-medium text-emerald-800 animate-fade-in-up"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
                <span>{success}</span>
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="mt-6 flex items-start gap-2.5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-800 animate-fade-in-up"
              >
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate className="mt-7 space-y-5">
              <div>
                <label htmlFor="fp-email" className="block text-sm font-semibold text-navy-900">
                  Registered Email Address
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
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm text-navy-900 transition-all focus:border-royal-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-royal-200 disabled:opacity-60"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="group inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 py-3.5 text-sm font-semibold text-white shadow-soft transition-all duration-200 hover:-translate-y-0.5 hover:scale-[1.01] hover:shadow-glow active:scale-[0.99] disabled:opacity-60"
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Sending Reset Link...
                  </>
                ) : (
                  <>
                    Send Reset Link
                    <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
                  </>
                )}
              </button>
            </form>

            <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-5 text-xs text-slate-500">
              <button
                type="button"
                onClick={() => navigate("/student-login")}
                className="font-semibold text-royal-600 hover:underline"
              >
                Back to Student Login
              </button>
              <button
                type="button"
                onClick={() => navigate("/admin-login")}
                className="font-semibold text-navy-800 hover:underline"
              >
                Admin Login
              </button>
            </div>
          </div>
        </div>
      </main>

      <Footer navigate={navigate} />
    </div>
  );
}
