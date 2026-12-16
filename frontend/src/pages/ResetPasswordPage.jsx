import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Lock,
  MailCheck,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { Footer } from "../components/Footer";
import { Navbar } from "../components/Navbar";
import { authApi } from "../services/api";

export function ResetPasswordPage({ navigate }) {
  const token = new URLSearchParams(window.location.search).get("token")?.trim() || "";

  const [linkStatus, setLinkStatus] = useState(token ? "checking" : "restricted");
  const [linkError, setLinkError] = useState(
    token
      ? ""
      : "This page can only be accessed directly from the password reset link sent to your registered email address."
  );
  const [maskedEmail, setMaskedEmail] = useState("");
  const [accountRole, setAccountRole] = useState("student");

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [resetSuccessMessage, setResetSuccessMessage] = useState("");

  useEffect(() => {
    if (!token) return;
    let active = true;

    authApi
      .validateResetToken(token)
      .then((res) => {
        if (!active) return;
        setMaskedEmail(res?.masked_email || "");
        setAccountRole(res?.role || "student");
        setLinkStatus("valid");
      })
      .catch((err) => {
        if (!active) return;
        if (err?.status === 404) {
          // If an older backend process has not reloaded /validate yet, still allow
          // submitting to POST /api/auth/reset-password which enforces token validation.
          setLinkStatus("valid");
          return;
        }
        setLinkStatus("invalid");
        setLinkError(
          err.message ||
            "This password reset link is invalid, expired, or has already been used."
        );
      });

    return () => {
      active = false;
    };
  }, [token]);

  const hasMinLength = newPassword.length >= 8;
  const passwordsMatch = Boolean(newPassword) && newPassword === confirmPassword;

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting || linkStatus !== "valid") return;
    setFormError("");

    if (!hasMinLength) {
      setFormError("New password must be at least 8 characters long.");
      return;
    }
    if (!passwordsMatch) {
      setFormError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.resetPassword({
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      const successMsg =
        res?.message || "Your password has been updated in the database. You can now sign in.";
      window.sessionStorage.setItem("careerpilot_auth_flash", successMsg);
      window.history.replaceState({}, "", "/reset-password");
      setResetSuccessMessage(successMsg);
      setLinkStatus("completed");
    } catch (err) {
      setFormError(err.message || "Unable to reset password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-white text-slate-900">
      <Navbar navigate={navigate} />

      <main className="relative flex-1 overflow-hidden bg-animated-hero py-16 sm:py-24">
        {/* Ambient homepage radial glows */}
        <div
          className="pointer-events-none absolute -top-24 left-1/4 h-96 w-96 rounded-full bg-royal-200/40 blur-3xl animate-pulse-soft"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute top-24 right-8 h-80 w-80 rounded-full bg-cyan-200/35 blur-3xl animate-float-slow"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -bottom-24 left-12 h-72 w-72 rounded-full bg-purple-200/30 blur-3xl animate-float-delayed"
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
                Account Security Recovery
              </span>

              <h1 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-navy-900">
                Reset Your{" "}
                <span className="bg-gradient-to-r from-royal-600 via-purple-600 to-cyan-500 bg-clip-text text-transparent">
                  Password
                </span>
              </h1>
            </div>

            {linkStatus === "checking" && (
              <div className="mt-8 py-8 text-center space-y-3">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-royal-50 text-royal-600">
                  <Loader2 className="h-7 w-7 animate-spin" />
                </div>
                <p className="text-sm font-medium text-slate-600">
                  Validating your emailed reset link...
                </p>
              </div>
            )}

            {(linkStatus === "restricted" || linkStatus === "invalid") && (
              <div className="mt-7 space-y-5 text-center">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-50 text-rose-600 border border-rose-100">
                  <ShieldAlert className="h-7 w-7" />
                </div>
                <div>
                  <h2 className="font-display text-lg font-bold text-navy-900">
                    {linkStatus === "restricted"
                      ? "Email Reset Link Required"
                      : "Reset Link Unavailable"}
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{linkError}</p>
                </div>

                <div className="rounded-2xl border border-blue-100 bg-royal-50/70 p-4 text-xs text-navy-900">
                  Password reset is available only for registered CareerPilot users via the
                  single-use link sent to their email inbox.
                </div>

                <div className="flex flex-col sm:flex-row gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => navigate("/student-login")}
                    className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-5 py-3 text-sm font-semibold text-white shadow-soft transition-all hover:-translate-y-0.5 hover:shadow-glow"
                  >
                    Go to Login
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/")}
                    className="flex-1 rounded-xl border border-blue-200 bg-white px-5 py-3 text-sm font-semibold text-navy-900 hover:bg-royal-50 transition-colors"
                  >
                    Back to Homepage
                  </button>
                </div>
              </div>
            )}

            {linkStatus === "completed" && (
              <div className="mt-7 space-y-5 text-center animate-fade-in-up">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600 border border-emerald-100">
                  <CheckCircle2 className="h-7 w-7" />
                </div>
                <div>
                  <h2 className="font-display text-xl font-bold text-navy-900">
                    Password Updated!
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">
                    {resetSuccessMessage}
                  </p>
                </div>
                <div className="flex flex-col sm:flex-row gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() =>
                      navigate(accountRole === "admin" ? "/admin-login" : "/student-login")
                    }
                    className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-5 py-3 text-sm font-semibold text-white shadow-soft transition-all hover:-translate-y-0.5 hover:shadow-glow"
                  >
                    Sign In with New Password
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/")}
                    className="flex-1 rounded-xl border border-blue-200 bg-white px-5 py-3 text-sm font-semibold text-navy-900 hover:bg-royal-50 transition-colors"
                  >
                    Back to Homepage
                  </button>
                </div>
              </div>
            )}

            {linkStatus === "valid" && (
              <>
                <p className="mt-3 text-center text-sm text-slate-600">
                  {maskedEmail ? (
                    <>
                      Choose a new password for registered account{" "}
                      <strong className="text-navy-900">{maskedEmail}</strong>.
                    </>
                  ) : (
                    "Choose a new password for your registered CareerPilot account."
                  )}
                </p>

                {formError && (
                  <div
                    role="alert"
                    className="mt-5 flex items-start gap-2.5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-800 animate-fade-in-up"
                  >
                    <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
                    <span>{formError}</span>
                  </div>
                )}

                <form onSubmit={handleSubmit} noValidate className="mt-7 space-y-5">
                  <div>
                    <label
                      htmlFor="rp-new"
                      className="block text-sm font-semibold text-navy-900"
                    >
                      New Password
                    </label>
                    <div className="relative mt-1.5">
                      <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                      <input
                        id="rp-new"
                        type={showPassword ? "text" : "password"}
                        disabled={submitting}
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        placeholder="Minimum 8 characters"
                        className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-10 text-sm text-navy-900 transition-all focus:border-royal-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-royal-200 disabled:opacity-60"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((prev) => !prev)}
                        className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                        aria-label={showPassword ? "Hide password" : "Show password"}
                      >
                        {showPassword ? (
                          <EyeOff className="h-4 w-4" />
                        ) : (
                          <Eye className="h-4 w-4" />
                        )}
                      </button>
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="rp-confirm"
                      className="block text-sm font-semibold text-navy-900"
                    >
                      Confirm New Password
                    </label>
                    <div className="relative mt-1.5">
                      <KeyRound className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                      <input
                        id="rp-confirm"
                        type={showPassword ? "text" : "password"}
                        disabled={submitting}
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        placeholder="Re-enter your new password"
                        className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm text-navy-900 transition-all focus:border-royal-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-royal-200 disabled:opacity-60"
                      />
                    </div>
                  </div>

                  {/* Live validation checklist */}
                  <div className="grid grid-cols-2 gap-2 rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
                    <div
                      className={`flex items-center gap-1.5 ${
                        hasMinLength ? "text-emerald-700 font-semibold" : "text-slate-500"
                      }`}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                      8+ characters
                    </div>
                    <div
                      className={`flex items-center gap-1.5 ${
                        passwordsMatch ? "text-emerald-700 font-semibold" : "text-slate-500"
                      }`}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                      Passwords match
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
                        Updating Password...
                      </>
                    ) : (
                      <>
                        <MailCheck className="h-4 w-4" />
                        Reset Password
                      </>
                    )}
                  </button>
                </form>
              </>
            )}
          </div>
        </div>
      </main>

      <Footer navigate={navigate} />
    </div>
  );
}
