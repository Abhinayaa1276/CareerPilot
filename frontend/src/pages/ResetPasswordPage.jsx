import React, { useState } from "react";
import { AlertCircle, ArrowLeft, Eye, EyeOff, KeyRound, Loader2, Lock } from "lucide-react";
import { Logo } from "../components/Logo";
import { authApi } from "../services/api";

export function ResetPasswordPage({ navigate }) {
  const initialToken = new URLSearchParams(window.location.search).get("token") || "";
  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    setError("");

    if (!token.trim()) {
      setError("Reset token is missing. Open the link from your password reset email.");
      return;
    }
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.resetPassword({
        token: token.trim(),
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      window.sessionStorage.setItem(
        "careerpilot_auth_flash",
        res?.message || "Password reset successfully. Please sign in."
      );
      navigate("/student-login");
    } catch (err) {
      setError(err.message || "Unable to reset password.");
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
              Reset Password
            </h1>
            <p className="mt-1.5 text-sm text-slate-500">
              Choose a new password (minimum 8 characters) for your CareerPilot account.
            </p>
          </div>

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
            {!initialToken && (
              <div>
                <label htmlFor="rp-token" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Reset Token
                </label>
                <div className="relative mt-1.5">
                  <KeyRound className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="rp-token"
                    type="text"
                    disabled={submitting}
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    placeholder="Paste token from reset email"
                    className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-4 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100 disabled:opacity-60"
                  />
                </div>
              </div>
            )}

            <div>
              <label htmlFor="rp-new" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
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
                  className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-10 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100 disabled:opacity-60"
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

            <div>
              <label htmlFor="rp-confirm" className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Confirm New Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="rp-confirm"
                  type={showPassword ? "text" : "password"}
                  disabled={submitting}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Re-enter new password"
                  className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-4 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100 disabled:opacity-60"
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
                  Updating Password...
                </>
              ) : (
                "Reset Password"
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
