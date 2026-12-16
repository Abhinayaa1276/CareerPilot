import React, { useEffect, useState } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2, MailCheck } from "lucide-react";
import { Logo } from "../components/Logo";
import { authApi } from "../services/api";

export function VerifyEmailPage({ navigate }) {
  const token = new URLSearchParams(window.location.search).get("token") || "";
  const [status, setStatus] = useState(token ? "verifying" : "error");
  const [message, setMessage] = useState(
    token ? "Verifying your email address..." : "Verification token is missing from the URL."
  );

  useEffect(() => {
    if (!token) return;
    let active = true;

    authApi
      .verifyEmail(token)
      .then((res) => {
        if (!active) return;
        setStatus("success");
        setMessage(res?.message || "Email verified successfully. You can now log in.");
      })
      .catch((err) => {
        if (!active) return;
        setStatus("error");
        setMessage(err.message || "This verification link is invalid or has expired.");
      });

    return () => {
      active = false;
    };
  }, [token]);

  return (
    <div className="min-h-screen bg-animated-hero flex flex-col justify-between px-4 py-8 sm:px-6">
      <div className="mx-auto w-full max-w-md">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-royal-600 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </button>

        <div className="mt-6 rounded-2xl border border-blue-100 bg-white/95 p-7 sm:p-8 shadow-glass backdrop-blur animate-fade-in-up text-center">
          <div className="flex justify-center">
            <Logo onClick={() => navigate("/")} />
          </div>

          {status === "verifying" && (
            <div className="mt-7 space-y-3">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-royal-50 text-royal-600">
                <Loader2 className="h-7 w-7 animate-spin" />
              </div>
              <h1 className="font-display text-xl font-bold text-navy-900">
                Verifying Email
              </h1>
              <p className="text-sm text-slate-500">{message}</p>
            </div>
          )}

          {status === "success" && (
            <div className="mt-7 space-y-4">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                <CheckCircle2 className="h-7 w-7" />
              </div>
              <h1 className="font-display text-2xl font-bold text-navy-900">
                Email Verified!
              </h1>
              <p className="text-sm text-slate-600">{message}</p>
              <button
                type="button"
                onClick={() => navigate("/student-login")}
                className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 py-3 text-sm font-semibold text-white shadow-soft transition-all hover:shadow-glow"
              >
                <MailCheck className="h-4 w-4" />
                Go to Student Login
              </button>
            </div>
          )}

          {status === "error" && (
            <div className="mt-7 space-y-4">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-50 text-rose-600">
                <AlertCircle className="h-7 w-7" />
              </div>
              <h1 className="font-display text-2xl font-bold text-navy-900">
                Verification Failed
              </h1>
              <p className="text-sm text-rose-700">{message}</p>
              <div className="grid grid-cols-2 gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => navigate("/student-register")}
                  className="rounded-xl border border-blue-200 bg-white py-2.5 text-xs font-semibold text-navy-900 hover:bg-royal-50"
                >
                  Register Again
                </button>
                <button
                  type="button"
                  onClick={() => navigate("/student-login")}
                  className="rounded-xl bg-royal-600 py-2.5 text-xs font-semibold text-white hover:bg-royal-700"
                >
                  Student Login
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      <p className="mt-8 text-center text-xs text-slate-400">
        Copyright &copy; 2026 CareerPilot.
      </p>
    </div>
  );
}
