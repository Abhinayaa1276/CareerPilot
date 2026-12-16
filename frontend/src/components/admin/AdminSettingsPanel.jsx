import React, { useCallback, useEffect, useState } from "react";
import { KeyRound, LogOut, Monitor, Moon, Shield, Sun } from "lucide-react";
import { adminApi, authApi, settingsApi } from "../../services/api";
import { applyThemePreference, getStoredThemePreference } from "../../utils/theme";

export function AdminSettingsPanel({ user, canManageAdmins = false, onLogout, onNotify, onError }) {
  const [theme, setTheme] = useState(getStoredThemePreference());
  const [rbacData, setRbacData] = useState(null);
  const [pwdForm, setPwdForm] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [savingPwd, setSavingPwd] = useState(false);

  const loadRbacAndSettings = useCallback(async () => {
    try {
      const [matrix, userSettings] = await Promise.all([
        adminApi.getRbacMatrix(),
        settingsApi.getSettings().catch(() => null),
      ]);
      setRbacData(matrix);
      if (userSettings?.theme) {
        setTheme(userSettings.theme);
        applyThemePreference(userSettings.theme);
      }
    } catch {
      // RBAC matrix fallback if settings failed
    }
  }, []);

  useEffect(() => {
    loadRbacAndSettings();
  }, [loadRbacAndSettings]);

  const handleThemeChange = async (nextTheme) => {
    setTheme(nextTheme);
    applyThemePreference(nextTheme);
    try {
      await settingsApi.updateSettings({ theme: nextTheme });
      onNotify?.(`Theme preference set to ${nextTheme}.`);
    } catch {
      // Local storage already updated
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    if (pwdForm.new_password.length < 8) {
      onError?.("New password must be at least 8 characters long.");
      return;
    }
    if (pwdForm.new_password !== pwdForm.confirm_password) {
      onError?.("New password and confirm password do not match.");
      return;
    }
    setSavingPwd(true);
    try {
      const res = await authApi.changePassword({
        current_password: pwdForm.current_password,
        new_password: pwdForm.new_password,
        confirm_new_password: pwdForm.confirm_password,
      });
      setPwdForm({ current_password: "", new_password: "", confirm_password: "" });
      onNotify?.(res?.message || "Password updated successfully.");
    } catch (err) {
      onError?.(err.message || "Unable to update password.");
    } finally {
      setSavingPwd(false);
    }
  };

  const handleRoleUpdate = async (adminId, nextRole) => {
    if (!canManageAdmins) return;
    try {
      await adminApi.assignAdminRole(adminId, nextRole);
      onNotify?.("Administrator role updated.");
      loadRbacAndSettings();
    } catch (err) {
      onError?.(err.message || "Unable to update administrator role.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Account & Session Info */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-base font-bold text-navy-900">
              Administrator Account & Session
            </h2>
            <span className="rounded-full bg-royal-50 px-3 py-1 text-xs font-bold text-royal-700">
              {user?.admin_role || rbacData?.current_admin_role || "super_admin"}
            </span>
          </div>
          <div className="rounded-xl bg-slate-50 p-4 text-xs space-y-1.5 text-slate-600">
            <p>Name: <strong className="text-navy-900">{user?.full_name}</strong></p>
            <p>Email: <strong className="text-navy-900">{user?.email}</strong></p>
            <p>
              Granted Permissions:{" "}
              <span className="font-mono text-[11px] text-navy-900">
                {(user?.permissions || rbacData?.current_permissions || []).join(", ") || "full"}
              </span>
            </p>
          </div>
          <p className="text-xs text-slate-500">
            Admin accounts are kept minimal and provisioned strictly via CLI (
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px]">
              python -m app.core.seed_admin
            </code>
            ). Public admin registration is disabled.
          </p>

          {/* Theme Preference */}
          <div className="pt-2 border-t border-slate-100 space-y-2">
            <p className="text-xs font-semibold text-navy-900">Interface Theme</p>
            <div className="flex flex-wrap gap-2">
              {[
                { id: "light", label: "Light", icon: Sun },
                { id: "dark", label: "Dark", icon: Moon },
                { id: "system", label: "System", icon: Monitor },
              ].map((opt) => {
                const Icon = opt.icon;
                const active = theme === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => handleThemeChange(opt.id)}
                    className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                      active
                        ? "bg-navy-900 text-white"
                        : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" /> {opt.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout Session
            </button>
          </div>
        </div>

        {/* Change Password */}
        <form onSubmit={handleChangePassword} className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3.5 h-fit">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-royal-600" />
            <h2 className="font-display text-base font-bold text-navy-900">
              Change Administrator Password
            </h2>
          </div>
          <input
            type="password"
            placeholder="Current Password"
            value={pwdForm.current_password}
            onChange={(e) => setPwdForm({ ...pwdForm, current_password: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            required
          />
          <input
            type="password"
            placeholder="New Password (min 8 characters)"
            value={pwdForm.new_password}
            onChange={(e) => setPwdForm({ ...pwdForm, new_password: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            required
          />
          <input
            type="password"
            placeholder="Confirm New Password"
            value={pwdForm.confirm_password}
            onChange={(e) => setPwdForm({ ...pwdForm, confirm_password: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            required
          />
          <button
            type="submit"
            disabled={savingPwd}
            className="rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
          >
            {savingPwd ? "Updating..." : "Update Password"}
          </button>
        </form>
      </div>

      {/* RBAC Matrix & Minimal Admin List */}
      {rbacData && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-royal-600" />
            <div>
              <h2 className="font-display text-base font-bold text-navy-900">
                Role-Based Access Control (RBAC) Matrix
              </h2>
              <p className="text-xs text-slate-500">
                Granular permission scopes enforced across backend APIs and admin navigation.
              </p>
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {(rbacData.roles || []).map((role) => (
              <div key={role.role} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm text-navy-900">{role.label}</span>
                  <span className="font-mono text-[10px] text-slate-500">{role.role}</span>
                </div>
                <p className="text-xs text-slate-600">{role.description}</p>
                <div className="flex flex-wrap gap-1 pt-1">
                  {(role.permissions || []).map((perm) => (
                    <span key={perm} className="rounded bg-white border border-slate-200 px-1.5 py-0.5 font-mono text-[10px] text-slate-700">
                      {perm}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>

          <div className="pt-4 border-t border-slate-100">
            <h3 className="font-display text-sm font-bold text-navy-900 mb-3">
              Active Administrator Accounts ({(rbacData.admins || []).length})
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 uppercase">
                  <tr>
                    <th className="py-2 pr-4">Name</th>
                    <th className="py-2 pr-4">Email</th>
                    <th className="py-2 pr-4">Assigned Role</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(rbacData.admins || []).map((adm) => (
                    <tr key={adm.id}>
                      <td className="py-2.5 pr-4 font-semibold text-navy-900">{adm.full_name}</td>
                      <td className="py-2.5 pr-4 text-slate-600">{adm.email}</td>
                      <td className="py-2.5 pr-4">
                        {canManageAdmins ? (
                          <select
                            value={adm.admin_role}
                            onChange={(e) => handleRoleUpdate(adm.id, e.target.value)}
                            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold"
                          >
                            {(rbacData.roles || []).map((r) => (
                              <option key={r.role} value={r.role}>{r.label}</option>
                            ))}
                          </select>
                        ) : (
                          <span className="font-semibold text-royal-700">{adm.admin_role}</span>
                        )}
                      </td>
                      <td className="py-2.5">
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${adm.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                          {adm.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
