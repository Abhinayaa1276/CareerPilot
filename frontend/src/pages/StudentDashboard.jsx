import React, { useCallback, useEffect, useState } from "react";
import {
  Bot,
  CheckCircle2,
  Compass,
  LayoutDashboard,
  Map,
  Plus,
  Send,
  TrendingUp,
  User,
} from "lucide-react";
import { DashboardHeader } from "../components/DashboardHeader";
import { useAuth } from "../context/AuthContext";
import { studentApi } from "../services/api";

const TABS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "profile", label: "Profile", icon: User },
  { id: "careers", label: "Careers & Skills", icon: Compass },
  { id: "roadmaps", label: "Roadmaps & Progress", icon: Map },
  { id: "chat", label: "AI Guidance", icon: Bot },
];

export function StudentDashboard({ navigate }) {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [profile, setProfile] = useState({
    education: "",
    graduation_year: "",
    interests: "",
    career_goal: "",
    bio: "",
  });
  const [careers, setCareers] = useState([]);
  const [skills, setSkills] = useState([]);
  const [roadmaps, setRoadmaps] = useState([]);
  const [progressEntries, setProgressEntries] = useState([]);
  const [chatHistory, setChatHistory] = useState([]);

  const [newRoadmap, setNewRoadmap] = useState({ career_goal: "", title: "", description: "" });
  const [newProgress, setNewProgress] = useState({ activity: "", progress_percent: "25" });
  const [skillLevel, setSkillLevel] = useState({});
  const [chatInput, setChatInput] = useState("");
  const [sendingChat, setSendingChat] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [prof, carList, skillList, rmList, progList, chats] = await Promise.all([
        studentApi.getProfile(),
        studentApi.listCareers(),
        studentApi.listSkills(),
        studentApi.listMyRoadmaps(),
        studentApi.listMyProgress(),
        studentApi.getChatHistory(),
      ]);
      if (prof) {
        setProfile({
          education: prof.education || "",
          graduation_year: prof.graduation_year ? String(prof.graduation_year) : "",
          interests: prof.interests || "",
          career_goal: prof.career_goal || "",
          bio: prof.bio || "",
        });
      }
      setCareers(carList || []);
      setSkills(skillList || []);
      setRoadmaps(rmList || []);
      setProgressEntries(progList || []);
      setChatHistory(chats || []);
    } catch (err) {
      setError(err.message || "Unable to load student workspace.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const showNotice = (msg) => {
    setNotice(msg);
    window.setTimeout(() => setNotice(""), 3500);
  };

  const handleSaveProfile = async (event) => {
    event.preventDefault();
    setError("");
    try {
      const payload = {
        education: profile.education || null,
        graduation_year: profile.graduation_year ? Number(profile.graduation_year) : null,
        interests: profile.interests || null,
        career_goal: profile.career_goal || null,
        bio: profile.bio || null,
      };
      await studentApi.updateProfile(payload);
      showNotice("Profile updated.");
    } catch (err) {
      setError(err.message || "Failed to update profile.");
    }
  };

  const handleSaveSkill = async (skillId) => {
    const level = Number(skillLevel[skillId] || 3);
    try {
      await studentApi.setMySkill(skillId, level);
      showNotice("Skill proficiency saved.");
    } catch (err) {
      setError(err.message || "Failed to save skill proficiency.");
    }
  };

  const handleCreateRoadmap = async (event) => {
    event.preventDefault();
    if (!newRoadmap.career_goal.trim() || !newRoadmap.title.trim()) return;
    try {
      const created = await studentApi.createRoadmap({
        career_goal: newRoadmap.career_goal.trim(),
        title: newRoadmap.title.trim(),
        description: newRoadmap.description.trim() || undefined,
      });
      setRoadmaps((prev) => [created, ...prev]);
      setNewRoadmap({ career_goal: "", title: "", description: "" });
      showNotice("Roadmap created.");
    } catch (err) {
      setError(err.message || "Failed to create roadmap.");
    }
  };

  const handleRecordProgress = async (event) => {
    event.preventDefault();
    if (!newProgress.activity.trim()) return;
    try {
      const entry = await studentApi.recordProgress({
        activity: newProgress.activity.trim(),
        progress_percent: Number(newProgress.progress_percent),
      });
      setProgressEntries((prev) => [entry, ...prev]);
      setNewProgress({ activity: "", progress_percent: "25" });
      showNotice("Progress entry logged.");
    } catch (err) {
      setError(err.message || "Failed to record progress.");
    }
  };

  const handleSendChat = async (event) => {
    event.preventDefault();
    if (!chatInput.trim() || sendingChat) return;
    const text = chatInput.trim();
    setChatInput("");
    setSendingChat(true);
    try {
      const res = await studentApi.sendChatMessage(text);
      setChatHistory((prev) => [
        ...prev,
        { id: Date.now(), role: "user", message: text },
        { id: Date.now() + 1, role: "assistant", message: res.answer },
      ]);
    } catch (err) {
      setError(err.message || "Unable to send message.");
    } finally {
      setSendingChat(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <DashboardHeader navigate={navigate} subtitle="Student Workspace" />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {/* Crisp Top Heading + Navigation Tabs */}
        <div className="flex flex-col gap-4 border-b border-slate-200 pb-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="font-display text-2xl font-bold text-navy-900">
              Welcome, {user?.full_name}
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              {profile.career_goal
                ? `Target Career Goal: ${profile.career_goal}`
                : "Set your career goal and track your personalized learning roadmap."}
            </p>
          </div>

          <nav className="flex flex-wrap gap-1.5" aria-label="Student Dashboard Tabs">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
                    active
                      ? "bg-royal-600 text-white shadow-sm"
                      : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-100"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {tab.label}
                </button>
              );
            })}
          </nav>
        </div>

        {notice && (
          <div className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-700">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {notice}
          </div>
        )}

        {error && (
          <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="mt-8 rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
            Loading your dashboard...
          </div>
        ) : (
          <div className="mt-6">
            {activeTab === "overview" && (
              <div className="space-y-6">
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">Career Goal</p>
                    <p className="mt-2 font-display text-lg font-bold text-navy-900">
                      {profile.career_goal || "Not Set"}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">Available Careers</p>
                    <p className="mt-2 font-display text-2xl font-bold text-royal-600">
                      {careers.length}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">My Roadmaps</p>
                    <p className="mt-2 font-display text-2xl font-bold text-navy-900">
                      {roadmaps.length}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">Progress Logs</p>
                    <p className="mt-2 font-display text-2xl font-bold text-purple-600">
                      {progressEntries.length}
                    </p>
                  </div>
                </div>

                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Quick Actions
                    </h2>
                    <div className="mt-4 grid gap-3 sm:grid-cols-2">
                      <button
                        type="button"
                        onClick={() => setActiveTab("profile")}
                        className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40 transition-colors"
                      >
                        <p className="text-sm font-semibold text-navy-900">Update Profile</p>
                        <p className="mt-1 text-xs text-slate-500">
                          Education, interests &amp; career goal
                        </p>
                      </button>
                      <button
                        type="button"
                        onClick={() => setActiveTab("roadmaps")}
                        className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40 transition-colors"
                      >
                        <p className="text-sm font-semibold text-navy-900">Manage Roadmap</p>
                        <p className="mt-1 text-xs text-slate-500">
                          Plan steps and log progress
                        </p>
                      </button>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Recent Progress
                    </h2>
                    {progressEntries.length === 0 ? (
                      <p className="mt-3 text-sm text-slate-500">
                        No learning activity logged yet.
                      </p>
                    ) : (
                      <ul className="mt-3 space-y-2.5">
                        {progressEntries.slice(0, 4).map((item) => (
                          <li
                            key={item.id}
                            className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-sm"
                          >
                            <span className="font-medium text-navy-900">{item.activity}</span>
                            <span className="font-semibold text-royal-600">
                              {item.progress_percent}%
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              </div>
            )}

            {activeTab === "profile" && (
              <form
                onSubmit={handleSaveProfile}
                className="max-w-2xl rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
              >
                <h2 className="font-display text-lg font-bold text-navy-900">Student Profile</h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600">Education</label>
                    <input
                      type="text"
                      value={profile.education}
                      onChange={(e) => setProfile({ ...profile, education: e.target.value })}
                      placeholder="B.Tech Computer Science"
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600">
                      Graduation Year
                    </label>
                    <input
                      type="number"
                      min="2000"
                      max="2100"
                      value={profile.graduation_year}
                      onChange={(e) =>
                        setProfile({ ...profile, graduation_year: e.target.value })
                      }
                      placeholder="2027"
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-600">Career Goal</label>
                  <input
                    type="text"
                    value={profile.career_goal}
                    onChange={(e) => setProfile({ ...profile, career_goal: e.target.value })}
                    placeholder="Machine Learning Engineer"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-600">Interests</label>
                  <input
                    type="text"
                    value={profile.interests}
                    onChange={(e) => setProfile({ ...profile, interests: e.target.value })}
                    placeholder="AI Agents, Backend APIs, Data Engineering"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-600">Bio</label>
                  <textarea
                    rows={3}
                    value={profile.bio}
                    onChange={(e) => setProfile({ ...profile, bio: e.target.value })}
                    placeholder="Brief summary of your background and goals"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                </div>

                <button
                  type="submit"
                  className="rounded-xl bg-royal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-royal-700 transition-colors"
                >
                  Save Profile
                </button>
              </form>
            )}

            {activeTab === "careers" && (
              <div className="grid gap-6 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-base font-bold text-navy-900">
                    Career Paths
                  </h2>
                  {careers.length === 0 ? (
                    <p className="mt-3 text-sm text-slate-500">
                      No careers published yet by an administrator.
                    </p>
                  ) : (
                    <ul className="mt-4 space-y-3">
                      {careers.map((career) => (
                        <li
                          key={career.id}
                          className="rounded-xl border border-slate-100 bg-slate-50 p-4"
                        >
                          <div className="flex items-center justify-between">
                            <h3 className="text-sm font-bold text-navy-900">{career.title}</h3>
                            {career.industry && (
                              <span className="rounded-full bg-royal-50 px-2.5 py-0.5 text-xs font-medium text-royal-700">
                                {career.industry}
                              </span>
                            )}
                          </div>
                          {career.description && (
                            <p className="mt-1.5 text-xs text-slate-600">{career.description}</p>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-base font-bold text-navy-900">
                    Rate Your Skills (1–5)
                  </h2>
                  {skills.length === 0 ? (
                    <p className="mt-3 text-sm text-slate-500">
                      No skills available yet. Ask an admin to add skills.
                    </p>
                  ) : (
                    <ul className="mt-4 space-y-3">
                      {skills.map((skill) => (
                        <li
                          key={skill.id}
                          className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50 px-4 py-3"
                        >
                          <div>
                            <p className="text-sm font-semibold text-navy-900">{skill.name}</p>
                            {skill.category && (
                              <p className="text-xs text-slate-500">{skill.category}</p>
                            )}
                          </div>
                          <div className="flex items-center gap-2">
                            <select
                              value={skillLevel[skill.id] || "3"}
                              onChange={(e) =>
                                setSkillLevel((prev) => ({
                                  ...prev,
                                  [skill.id]: e.target.value,
                                }))
                              }
                              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
                            >
                              {[1, 2, 3, 4, 5].map((n) => (
                                <option key={n} value={n}>
                                  Level {n}
                                </option>
                              ))}
                            </select>
                            <button
                              type="button"
                              onClick={() => handleSaveSkill(skill.id)}
                              className="rounded-lg bg-royal-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-royal-700"
                            >
                              Save
                            </button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}

            {activeTab === "roadmaps" && (
              <div className="grid gap-6 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-base font-bold text-navy-900">My Roadmaps</h2>
                  <form onSubmit={handleCreateRoadmap} className="mt-4 space-y-3">
                    <input
                      type="text"
                      placeholder="Target Career Goal (e.g. Backend Engineer)"
                      value={newRoadmap.career_goal}
                      onChange={(e) =>
                        setNewRoadmap({ ...newRoadmap, career_goal: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                    />
                    <input
                      type="text"
                      placeholder="Roadmap Title"
                      value={newRoadmap.title}
                      onChange={(e) => setNewRoadmap({ ...newRoadmap, title: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                    />
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700"
                    >
                      <Plus className="h-4 w-4" />
                      Create Roadmap
                    </button>
                  </form>

                  <ul className="mt-5 space-y-2.5">
                    {roadmaps.length === 0 ? (
                      <li className="text-sm text-slate-500">No roadmaps created yet.</li>
                    ) : (
                      roadmaps.map((rm) => (
                        <li
                          key={rm.id}
                          className="rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <p className="text-sm font-bold text-navy-900">{rm.title}</p>
                          <p className="text-xs text-slate-500">Goal: {rm.career_goal}</p>
                        </li>
                      ))
                    )}
                  </ul>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
                    <TrendingUp className="h-4 w-4 text-royal-600" />
                    Log Learning Progress
                  </h2>
                  <form onSubmit={handleRecordProgress} className="mt-4 space-y-3">
                    <input
                      type="text"
                      placeholder="Completed activity (e.g. FastAPI Auth Module)"
                      value={newProgress.activity}
                      onChange={(e) =>
                        setNewProgress({ ...newProgress, activity: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                    />
                    <div className="flex items-center gap-3">
                      <input
                        type="number"
                        min="0"
                        max="100"
                        value={newProgress.progress_percent}
                        onChange={(e) =>
                          setNewProgress({ ...newProgress, progress_percent: e.target.value })
                        }
                        className="w-28 rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                      />
                      <span className="text-xs text-slate-500">% Complete</span>
                    </div>
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                    >
                      Record Progress
                    </button>
                  </form>

                  <ul className="mt-5 space-y-2">
                    {progressEntries.map((entry) => (
                      <li
                        key={entry.id}
                        className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-sm"
                      >
                        <span className="text-navy-900">{entry.activity}</span>
                        <span className="font-semibold text-royal-600">
                          {entry.progress_percent}%
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {activeTab === "chat" && (
              <div className="max-w-3xl rounded-2xl border border-slate-200 bg-white p-6">
                <h2 className="font-display text-base font-bold text-navy-900">
                  AI Career Guidance Assistant
                </h2>
                <div className="mt-4 h-72 overflow-y-auto space-y-3 rounded-xl border border-slate-100 bg-slate-50 p-4">
                  {chatHistory.length === 0 ? (
                    <p className="text-sm text-slate-500">
                      Ask a question about careers, skill gaps, or your next learning milestone.
                    </p>
                  ) : (
                    chatHistory.map((msg) => (
                      <div
                        key={msg.id}
                        className={`rounded-xl px-4 py-2.5 text-sm ${
                          msg.role === "user"
                            ? "ml-auto max-w-md bg-royal-600 text-white"
                            : "mr-auto max-w-lg border border-slate-200 bg-white text-slate-800"
                        }`}
                      >
                        {msg.message}
                      </div>
                    ))
                  )}
                </div>

                <form onSubmit={handleSendChat} className="mt-4 flex gap-2">
                  <input
                    type="text"
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    placeholder="Ask CareerPilot for guidance..."
                    className="flex-1 rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={sendingChat}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-royal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-royal-700 disabled:opacity-60"
                  >
                    <Send className="h-4 w-4" />
                    Send
                  </button>
                </form>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
