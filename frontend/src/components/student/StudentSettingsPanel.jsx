import React, { useCallback, useEffect, useState } from "react";
import {
  Bell,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  HelpCircle,
  LifeBuoy,
  Loader2,
  Lock,
  LogOut,
  Monitor,
  Moon,
  Paperclip,
  Send,
  Shield,
  Sliders,
  Sun,
  User,
} from "lucide-react";
import { authApi, settingsApi, studentApi } from "../../services/api";
import { applyThemePreference } from "../../utils/theme";

const SETTINGS_SECTIONS = [
  { id: "profile", label: "Profile Settings", icon: User },
  { id: "security", label: "Account & Security", icon: Lock },
  { id: "appearance", label: "Appearance", icon: Sun },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "preferences", label: "Learning Preferences", icon: Sliders },
  { id: "support", label: "Support & Contact", icon: LifeBuoy },
];

const SUPPORT_CATEGORIES = [
  "Technical Issue",
  "Login or Account Problem",
  "Assessment Issue",
  "Learning Resources",
  "AI Chatbot",
  "General Feedback",
  "Other",
];

const STUDY_CATEGORIES = [
  "Job Preparation",
  "GATE Papers",
  "Skill Development",
  "Daily Coding IDE",
  "Placement Aptitude",
];

const FAQ_ITEMS = [
  {
    q: "How does CareerPilot choose my recommended GATE paper and job roles?",
    a: "CareerPilot reads your stored Department / Academic Branch, Specialization, Technical Skills, and Target Job Role to prioritize matching GATE papers (including CS, DA, EC, EE, ME, CE, IN, etc.) and career paths, while letting you freely explore any branch.",
  },
  {
    q: "Can I update my academic branch or career goal anytime?",
    a: "Yes. Updating your Department/Branch or Target Job Role in Profile Settings immediately updates your Career Recommendations, Job Preparation priority, GATE paper default, Verified Learning Resources, and Roadmap.",
  },
  {
    q: "How do I practice coding assessments inside CareerPilot?",
    a: "Open Daily Assessments from the sidebar to launch the built-in Monaco Coding IDE supporting Python, C, and Java with real-time execution and multi-question timed attempts.",
  },
  {
    q: "How does Forgot Password and Change Password work?",
    a: "You can update your password directly under Account & Security by verifying your current password, or use Reset Password via Email if you are signed out.",
  },
];

export function StudentSettingsPanel({
  profile,
  onProfileUpdated,
  onOpenForgotPassword,
  onLogout,
  onNotify,
  onError,
}) {
  const [activeSection, setActiveSection] = useState("profile");
  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [changingPwd, setChangingPwd] = useState(false);
  const [submittingSupport, setSubmittingSupport] = useState(false);
  const [openFaqIdx, setOpenFaqIdx] = useState(0);

  const [profileForm, setProfileForm] = useState({
    full_name: profile?.full_name || "",
    department: profile?.department || "",
    degree: profile?.degree || "",
    specialization: profile?.specialization || "",
    graduation_year: profile?.graduation_year || "",
    target_job_role: profile?.target_job_role || "",
    career_goal: profile?.career_goal || "",
  });

  useEffect(() => {
    setProfileForm({
      full_name: profile?.full_name || "",
      department: profile?.department || "",
      degree: profile?.degree || "",
      specialization: profile?.specialization || "",
      graduation_year: profile?.graduation_year || "",
      target_job_role: profile?.target_job_role || "",
      career_goal: profile?.career_goal || "",
    });
  }, [profile]);

  const [pwdForm, setPwdForm] = useState({
    current_password: "",
    new_password: "",
    confirm_new_password: "",
  });

  const [settings, setSettings] = useState({
    theme: "light",
    learning_reminders: true,
    assessment_reminders: true,
    quiz_reminders: true,
    roadmap_notifications: true,
    account_notifications: true,
    preferred_learning_language: "Python",
    preferred_difficulty: "intermediate",
    career_interests: profile?.interests || "",
    preferred_study_categories: [],
  });

  const [tickets, setTickets] = useState([]);
  const [supportForm, setSupportForm] = useState({
    subject: "",
    category: "Technical Issue",
    description: "",
    attachment_name: "",
  });

  const loadSettingsAndTickets = useCallback(async () => {
    setLoading(true);
    try {
      const [sRes, tRes] = await Promise.all([
        settingsApi.getSettings(),
        settingsApi.listSupportTickets().catch(() => []),
      ]);
      if (sRes) {
        setSettings(sRes);
        applyThemePreference(sRes.theme || "light");
      }
      setTickets(tRes || []);
    } catch (err) {
      onError?.(err.message || "Unable to load settings.");
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    loadSettingsAndTickets();
  }, [loadSettingsAndTickets]);

  const handleSaveProfileInline = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    onError?.("");
    try {
      const updated = await studentApi.updateProfile({
        full_name: profileForm.full_name.trim() || undefined,
        department: profileForm.department.trim() || null,
        degree: profileForm.degree.trim() || null,
        specialization: profileForm.specialization.trim() || null,
        graduation_year: profileForm.graduation_year ? Number(profileForm.graduation_year) : null,
        target_job_role: profileForm.target_job_role.trim() || null,
        career_goal: profileForm.career_goal.trim() || null,
      });
      await onProfileUpdated?.(updated);
      onNotify?.("Profile settings updated and synced across CareerPilot.");
    } catch (err) {
      onError?.(err.message || "Failed to update profile settings.");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    onError?.("");
    if (pwdForm.new_password.length < 8) {
      onError?.("New password must be at least 8 characters long.");
      return;
    }
    if (pwdForm.new_password !== pwdForm.confirm_new_password) {
      onError?.("New password and confirmation do not match.");
      return;
    }
    setChangingPwd(true);
    try {
      const res = await authApi.changePassword(pwdForm);
      setPwdForm({ current_password: "", new_password: "", confirm_new_password: "" });
      onNotify?.(res?.message || "Password updated successfully.");
    } catch (err) {
      onError?.(err.message || "Unable to update password.");
    } finally {
      setChangingPwd(false);
    }
  };

  const persistSettings = async (patch, successMessage = "Settings saved.") => {
    setSavingPrefs(true);
    onError?.("");
    try {
      const updated = await settingsApi.updateSettings(patch);
      setSettings(updated);
      if (updated?.theme) {
        applyThemePreference(updated.theme);
      }
      onNotify?.(successMessage);
    } catch (err) {
      onError?.(err.message || "Failed to save settings.");
    } finally {
      setSavingPrefs(false);
    }
  };

  const toggleStudyCategory = (cat) => {
    setSettings((prev) => {
      const exists = (prev.preferred_study_categories || []).includes(cat);
      const next = exists
        ? prev.preferred_study_categories.filter((c) => c !== cat)
        : [...(prev.preferred_study_categories || []), cat];
      return { ...prev, preferred_study_categories: next };
    });
  };

  const handleSubmitSupport = async (e) => {
    e.preventDefault();
    onError?.("");
    if (!supportForm.subject.trim() || supportForm.subject.trim().length < 2) {
      onError?.("Please enter a support subject.");
      return;
    }
    if (!supportForm.description.trim() || supportForm.description.trim().length < 5) {
      onError?.("Please describe the issue or feedback (at least 5 characters).");
      return;
    }
    setSubmittingSupport(true);
    try {
      const created = await settingsApi.submitSupportTicket({
        subject: supportForm.subject.trim(),
        category: supportForm.category,
        description: supportForm.description.trim(),
        attachment_name: supportForm.attachment_name || null,
      });
      setTickets((prev) => [created, ...prev]);
      setSupportForm({
        subject: "",
        category: "Technical Issue",
        description: "",
        attachment_name: "",
      });
      onNotify?.(`Support request #${created.id} submitted and saved.`);
    } catch (err) {
      onError?.(err.message || "Unable to submit support request.");
    } finally {
      setSubmittingSupport(false);
    }
  };

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 flex items-center justify-center gap-2">
        <Loader2 className="h-4 w-4 animate-spin text-royal-600" />
        Loading your Settings &amp; Preferences...
      </div>
    );
  }

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Left Settings Section Navigation */}
      <aside className="lg:col-span-3 rounded-2xl border border-slate-200 bg-white p-3 space-y-1 self-start">
        <p className="px-3 py-2 text-[11px] font-bold uppercase tracking-wider text-slate-400">
          Settings Sections
        </p>
        {SETTINGS_SECTIONS.map((sec) => {
          const Icon = sec.icon;
          const active = activeSection === sec.id;
          return (
            <button
              key={sec.id}
              type="button"
              onClick={() => setActiveSection(sec.id)}
              className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold transition ${
                active
                  ? "bg-royal-50 text-royal-700"
                  : "text-slate-600 hover:bg-slate-50 hover:text-navy-900"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{sec.label}</span>
            </button>
          );
        })}
      </aside>

      {/* Main Active Settings Pane */}
      <div className="lg:col-span-9 space-y-6">
        {activeSection === "profile" && (
          <form
            onSubmit={handleSaveProfileInline}
            className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5"
          >
            <div>
              <h2 className="font-display text-lg font-bold text-navy-900">Profile Settings</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Keep your academic branch, specialization, and career goal accurate to drive branch-specific jobs, GATE papers, and roadmaps.
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-600">Full Name</label>
                <input
                  type="text"
                  value={profileForm.full_name}
                  onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">
                  Academic Branch / Department
                </label>
                <input
                  type="text"
                  value={profileForm.department}
                  onChange={(e) => setProfileForm({ ...profileForm, department: e.target.value })}
                  placeholder="CSE, IT, ECE, EEE, Mechanical, Civil"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Degree</label>
                <input
                  type="text"
                  value={profileForm.degree}
                  onChange={(e) => setProfileForm({ ...profileForm, degree: e.target.value })}
                  placeholder="B.Tech / B.E."
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Specialization</label>
                <input
                  type="text"
                  value={profileForm.specialization}
                  onChange={(e) => setProfileForm({ ...profileForm, specialization: e.target.value })}
                  placeholder="e.g., Embedded Systems, AI/ML"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Graduation Year</label>
                <input
                  type="number"
                  min="2000"
                  max="2100"
                  value={profileForm.graduation_year}
                  onChange={(e) => setProfileForm({ ...profileForm, graduation_year: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Target Job Role</label>
                <input
                  type="text"
                  value={profileForm.target_job_role}
                  onChange={(e) => setProfileForm({ ...profileForm, target_job_role: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-600">Career Goal</label>
                <input
                  type="text"
                  value={profileForm.career_goal}
                  onChange={(e) => setProfileForm({ ...profileForm, career_goal: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={savingProfile}
              className="rounded-xl bg-royal-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
            >
              {savingProfile ? "Saving Profile..." : "Save Profile Settings"}
            </button>
          </form>
        )}

        {activeSection === "security" && (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-6">
            <div>
              <h2 className="font-display text-lg font-bold text-navy-900 flex items-center gap-2">
                <Shield className="h-5 w-5 text-royal-600" />
                Account &amp; Security
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                Signed in as <strong className="text-navy-900">{profile?.email}</strong> (Student Account).
              </p>
            </div>

            <form onSubmit={handleChangePassword} className="space-y-4 border-t border-slate-100 pt-5 max-w-md">
              <h3 className="font-display text-sm font-bold text-navy-900">Change Password</h3>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Current Password</label>
                <input
                  type="password"
                  required
                  value={pwdForm.current_password}
                  onChange={(e) => setPwdForm({ ...pwdForm, current_password: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">
                  New Password (min 8 characters)
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={pwdForm.new_password}
                  onChange={(e) => setPwdForm({ ...pwdForm, new_password: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Confirm New Password</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={pwdForm.confirm_new_password}
                  onChange={(e) => setPwdForm({ ...pwdForm, confirm_new_password: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={changingPwd}
                className="rounded-xl bg-royal-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
              >
                {changingPwd ? "Updating..." : "Update Password"}
              </button>
            </form>

            <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-5">
              <button
                type="button"
                onClick={onOpenForgotPassword}
                className="rounded-xl border border-blue-200 bg-royal-50 px-4 py-2 text-xs font-semibold text-royal-700 hover:bg-royal-100"
              >
                Reset Password via Email
              </button>
              <button
                type="button"
                onClick={onLogout}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
              >
                <LogOut className="h-3.5 w-3.5" />
                Logout
              </button>
            </div>
          </div>
        )}

        {activeSection === "appearance" && (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-navy-900">Appearance Settings</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Choose Light Mode, Dark Mode, or System Default. Saved cleanly to your profile and persisted across reloads.
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-3">
              {[
                { id: "light", label: "Light Mode", desc: "Bright clean workspace", icon: Sun },
                { id: "dark", label: "Dark Mode", desc: "Low-glare night workspace", icon: Moon },
                { id: "system", label: "System Default", desc: "Follows OS setting", icon: Monitor },
              ].map((opt) => {
                const Icon = opt.icon;
                const active = settings.theme === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    disabled={savingPrefs}
                    onClick={() => persistSettings({ theme: opt.id }, `Theme switched to ${opt.label}.`)}
                    className={`rounded-2xl border p-4 text-left transition ${
                      active
                        ? "border-royal-500 bg-royal-50/70 ring-2 ring-royal-100"
                        : "border-slate-200 bg-slate-50/60 hover:border-royal-300"
                    }`}
                  >
                    <Icon className="h-5 w-5 text-royal-600" />
                    <p className="mt-2 font-display text-sm font-bold text-navy-900">{opt.label}</p>
                    <p className="text-xs text-slate-500 mt-0.5">{opt.desc}</p>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {activeSection === "notifications" && (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-navy-900">Notification Settings</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Manage reminders connected to your CareerPilot workspace activity.
              </p>
            </div>
            <div className="space-y-3">
              {[
                { key: "learning_reminders", title: "Learning Reminders", desc: "Daily prompt for Skill Development modules and profile study goals." },
                { key: "assessment_reminders", title: "Daily Assessment Reminders", desc: "Highlights pending coding & skill-gap assessments in your dashboard." },
                { key: "quiz_reminders", title: "Daily Quiz Reminders", desc: "Prompt when a new Daily Practice Quiz set is available." },
                { key: "roadmap_notifications", title: "Roadmap Progress Notifications", desc: "Milestone & phase completion highlights as you complete tasks." },
                { key: "account_notifications", title: "Account & Security Notifications", desc: "Email confirmations when password changes or resets occur." },
              ].map((item) => (
                <label
                  key={item.key}
                  className="flex items-center justify-between gap-4 rounded-xl border border-slate-200 bg-slate-50/60 p-4 cursor-pointer"
                >
                  <div>
                    <p className="text-sm font-bold text-navy-900">{item.title}</p>
                    <p className="text-xs text-slate-500 mt-0.5">{item.desc}</p>
                  </div>
                  <input
                    type="checkbox"
                    checked={Boolean(settings[item.key])}
                    onChange={(e) =>
                      setSettings((prev) => ({ ...prev, [item.key]: e.target.checked }))
                    }
                    className="h-4 w-4 rounded border-slate-300 text-royal-600 focus:ring-royal-500"
                  />
                </label>
              ))}
            </div>
            <button
              type="button"
              disabled={savingPrefs}
              onClick={() =>
                persistSettings(
                  {
                    learning_reminders: settings.learning_reminders,
                    assessment_reminders: settings.assessment_reminders,
                    quiz_reminders: settings.quiz_reminders,
                    roadmap_notifications: settings.roadmap_notifications,
                    account_notifications: settings.account_notifications,
                  },
                  "Notification preferences saved."
                )
              }
              className="rounded-xl bg-royal-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
            >
              {savingPrefs ? "Saving..." : "Save Notification Settings"}
            </button>
          </div>
        )}

        {activeSection === "preferences" && (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-navy-900">Learning Preferences</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Tailor coding defaults, difficulty level, career interests, and priority study tracks.
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-600">
                  Preferred Programming / Learning Language
                </label>
                <select
                  value={settings.preferred_learning_language}
                  onChange={(e) =>
                    setSettings({ ...settings, preferred_learning_language: e.target.value })
                  }
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm"
                >
                  <option value="Python">Python</option>
                  <option value="Java">Java</option>
                  <option value="C">C</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">
                  Preferred Difficulty Level
                </label>
                <select
                  value={settings.preferred_difficulty}
                  onChange={(e) =>
                    setSettings({ ...settings, preferred_difficulty: e.target.value })
                  }
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-600">
                  Career Interests
                </label>
                <input
                  type="text"
                  value={settings.career_interests || ""}
                  onChange={(e) => setSettings({ ...settings, career_interests: e.target.value })}
                  placeholder="e.g., Embedded firmware, backend APIs, robotics, GATE CS"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
            </div>
            <div>
              <p className="text-xs font-semibold text-slate-600 mb-2">Preferred Study Categories</p>
              <div className="flex flex-wrap gap-2">
                {STUDY_CATEGORIES.map((cat) => {
                  const active = (settings.preferred_study_categories || []).includes(cat);
                  return (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => toggleStudyCategory(cat)}
                      className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                        active
                          ? "border-royal-500 bg-royal-600 text-white"
                          : "border-slate-200 bg-slate-50 text-slate-600 hover:border-royal-300"
                      }`}
                    >
                      {cat}
                    </button>
                  );
                })}
              </div>
            </div>
            <button
              type="button"
              disabled={savingPrefs}
              onClick={() =>
                persistSettings(
                  {
                    preferred_learning_language: settings.preferred_learning_language,
                    preferred_difficulty: settings.preferred_difficulty,
                    career_interests: settings.career_interests || null,
                    preferred_study_categories: settings.preferred_study_categories || [],
                  },
                  "Learning preferences saved and applied."
                )
              }
              className="rounded-xl bg-royal-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
            >
              {savingPrefs ? "Saving..." : "Save Learning Preferences"}
            </button>
          </div>
        )}

        {activeSection === "support" && (
          <div className="space-y-6">
            {/* Help Center & FAQ */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
              <div className="flex items-center gap-2">
                <BookOpen className="h-5 w-5 text-royal-600" />
                <h2 className="font-display text-lg font-bold text-navy-900">
                  Help Center &amp; Frequently Asked Questions
                </h2>
              </div>
              <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
                {FAQ_ITEMS.map((item, idx) => {
                  const isOpen = openFaqIdx === idx;
                  return (
                    <div key={idx} className="bg-white">
                      <button
                        type="button"
                        onClick={() => setOpenFaqIdx(isOpen ? -1 : idx)}
                        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left text-xs font-bold text-navy-900 hover:bg-slate-50"
                      >
                        <span className="flex items-center gap-2">
                          <HelpCircle className="h-4 w-4 text-royal-600 shrink-0" />
                          {item.q}
                        </span>
                        {isOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                      </button>
                      {isOpen && (
                        <p className="px-4 pb-3.5 pt-1 text-xs text-slate-600 leading-relaxed bg-slate-50/70">
                          {item.a}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Contact Support / Report Problem / Submit Feedback */}
            <form
              onSubmit={handleSubmitSupport}
              className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
            >
              <div>
                <h3 className="font-display text-base font-bold text-navy-900">
                  Contact Support / Report a Problem / Submit Feedback
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Requests are saved directly to SQLite linked to your CareerPilot account.
                </p>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-600">Issue Category</label>
                  <select
                    value={supportForm.category}
                    onChange={(e) => setSupportForm({ ...supportForm, category: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm"
                  >
                    {SUPPORT_CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600">Subject</label>
                  <input
                    type="text"
                    required
                    value={supportForm.subject}
                    onChange={(e) => setSupportForm({ ...supportForm, subject: e.target.value })}
                    placeholder="Brief summary of your question or issue"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-600">Description</label>
                  <textarea
                    rows={4}
                    required
                    value={supportForm.description}
                    onChange={(e) => setSupportForm({ ...supportForm, description: e.target.value })}
                    placeholder="Share steps to reproduce, module name, or general feedback..."
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-600 cursor-pointer">
                    <Paperclip className="h-3.5 w-3.5 text-slate-400" />
                    <span>Optional screenshot/log reference:</span>
                    <input
                      type="file"
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        setSupportForm({ ...supportForm, attachment_name: file ? file.name : "" });
                      }}
                      className="text-xs text-slate-500"
                    />
                  </label>
                </div>
              </div>
              <button
                type="submit"
                disabled={submittingSupport}
                className="inline-flex items-center gap-2 rounded-xl bg-royal-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
              >
                {submittingSupport ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Send className="h-3.5 w-3.5" />
                )}
                {submittingSupport ? "Submitting..." : "Submit Support Request"}
              </button>
            </form>

            {/* Student's Submitted Support Requests */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
              <h3 className="font-display text-sm font-bold text-navy-900">
                My Support Requests ({tickets.length})
              </h3>
              {tickets.length === 0 ? (
                <p className="text-xs text-slate-500">No support requests submitted yet.</p>
              ) : (
                <ul className="space-y-2.5">
                  {tickets.map((t) => (
                    <li
                      key={t.id}
                      className="rounded-xl border border-slate-100 bg-slate-50 p-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-navy-900">#{t.id} • {t.subject}</span>
                          <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-royal-700">
                            {t.category}
                          </span>
                        </div>
                        <p className="text-slate-600 mt-1">{t.description}</p>
                        {t.attachment_name && (
                          <p className="text-[11px] text-slate-400 mt-0.5">Attachment: {t.attachment_name}</p>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 self-start rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700 uppercase">
                        <CheckCircle2 className="h-3 w-3" />
                        {t.status}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
