import React, { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  LayoutDashboard,
  Layers,
  LogOut,
  Map,
  Menu,
  Plus,
  Send,
  Settings,
  Target,
  TrendingUp,
  User,
  X,
} from "lucide-react";
import { Logo } from "../components/Logo";
import { useAuth } from "../context/AuthContext";
import { studentApi } from "../services/api";

const SIDEBAR_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "profile", label: "My Profile", icon: User },
  { id: "goals", label: "Career Goals", icon: Compass },
  { id: "skills", label: "My Skills", icon: Layers },
  { id: "assessments", label: "Skill Assessment", icon: ClipboardCheck },
  { id: "gaps", label: "Skill Gap Analysis", icon: Target },
  { id: "roadmap", label: "Learning Roadmap", icon: Map },
  { id: "chatbot", label: "AI Career Chatbot", icon: Bot },
  { id: "progress", label: "Progress Tracking", icon: TrendingUp },
  { id: "settings", label: "Settings", icon: Settings },
];

export function StudentDashboard({ navigate }) {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [stats, setStats] = useState({
    student_name: user?.full_name || "",
    total_skills: 0,
    completed_assessments: 0,
    identified_skill_gaps: 0,
    roadmap_completion_percent: 0,
    total_roadmaps: 0,
    completed_roadmap_steps: 0,
    total_roadmap_steps: 0,
  });

  const [profile, setProfile] = useState({
    full_name: "",
    email: "",
    phone_number: "",
    college_name: "",
    university: "",
    degree: "",
    department: "",
    academic_year: "",
    graduation_year: "",
    cgpa: "",
    interests: "",
    career_goal: "",
    target_job_role: "",
    technical_skills: "",
    non_technical_skills: "",
    bio: "",
  });

  const [careers, setCareers] = useState([]);
  const [skills, setSkills] = useState([]);
  const [mySkills, setMySkills] = useState([]);
  const [assessments, setAssessments] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [activeAssessment, setActiveAssessment] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [roadmaps, setRoadmaps] = useState([]);
  const [progressEntries, setProgressEntries] = useState([]);
  const [resources, setResources] = useState([]);
  const [chatHistory, setChatHistory] = useState([]);

  const [skillLevel, setSkillLevel] = useState({});
  const [newRoadmap, setNewRoadmap] = useState({ career_goal: "", title: "" });
  const [newStep, setNewStep] = useState({ roadmapId: "", title: "", sequence: "1" });
  const [newProgress, setNewProgress] = useState({ activity: "", progress_percent: "25" });
  const [chatInput, setChatInput] = useState("");
  const [sendingChat, setSendingChat] = useState(false);

  const showNotice = (msg) => {
    setNotice(msg);
    window.setTimeout(() => setNotice(""), 3500);
  };

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [
        summary,
        prof,
        carList,
        skillList,
        mineSkills,
        assessList,
        attemptList,
        rmList,
        progList,
        resList,
        chats,
      ] = await Promise.all([
        studentApi.getDashboardStats(),
        studentApi.getProfile(),
        studentApi.listCareers(),
        studentApi.listSkills(),
        studentApi.listMySkills(),
        studentApi.listAssessments(),
        studentApi.listMyAttempts(),
        studentApi.listMyRoadmaps(),
        studentApi.listMyProgress(),
        studentApi.listResources(),
        studentApi.getChatHistory(),
      ]);

      if (summary) setStats(summary);
      if (prof) {
        setProfile({
          full_name: prof.full_name || user?.full_name || "",
          email: prof.email || user?.email || "",
          phone_number: prof.phone_number || "",
          college_name: prof.college_name || "",
          university: prof.university || "",
          degree: prof.degree || "",
          department: prof.department || "",
          academic_year: prof.academic_year || "",
          graduation_year: prof.graduation_year ? String(prof.graduation_year) : "",
          cgpa: prof.cgpa !== null && prof.cgpa !== undefined ? String(prof.cgpa) : "",
          interests: prof.interests || "",
          career_goal: prof.career_goal || "",
          target_job_role: prof.target_job_role || "",
          technical_skills: prof.technical_skills || "",
          non_technical_skills: prof.non_technical_skills || "",
          bio: prof.bio || "",
        });
      }
      setCareers(carList || []);
      setSkills(skillList || []);
      setMySkills(mineSkills || []);
      setAssessments(assessList || []);
      setAttempts(attemptList || []);
      setRoadmaps(rmList || []);
      setProgressEntries(progList || []);
      setResources(resList || []);
      setChatHistory(chats || []);
    } catch (err) {
      setError(err.message || "Unable to load student workspace.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  const refreshStats = async () => {
    try {
      const summary = await studentApi.getDashboardStats();
      if (summary) setStats(summary);
    } catch {
      // Ignore silent stat refresh error
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/student-login");
  };

  const handleSaveProfile = async (event) => {
    event.preventDefault();
    setError("");
    try {
      const updated = await studentApi.updateProfile({
        full_name: profile.full_name.trim() || undefined,
        phone_number: profile.phone_number.trim() || null,
        college_name: profile.college_name.trim() || null,
        university: profile.university.trim() || null,
        degree: profile.degree.trim() || null,
        department: profile.department.trim() || null,
        academic_year: profile.academic_year.trim() || null,
        graduation_year: profile.graduation_year ? Number(profile.graduation_year) : null,
        cgpa: profile.cgpa !== "" ? Number(profile.cgpa) : null,
        interests: profile.interests.trim() || null,
        career_goal: profile.career_goal.trim() || null,
        target_job_role: profile.target_job_role.trim() || null,
        technical_skills: profile.technical_skills.trim() || null,
        non_technical_skills: profile.non_technical_skills.trim() || null,
        bio: profile.bio.trim() || null,
      });
      if (updated) {
        await refreshStats();
      }
      showNotice("Student profile saved to SQLite.");
    } catch (err) {
      setError(err.message || "Failed to save profile.");
    }
  };

  const handleSelectCareerGoal = async (careerTitle) => {
    setProfile((prev) => ({
      ...prev,
      career_goal: careerTitle,
      target_job_role: careerTitle,
    }));
    try {
      await studentApi.updateProfile({
        career_goal: careerTitle,
        target_job_role: careerTitle,
      });
      showNotice(`Target career goal set to ${careerTitle}.`);
    } catch (err) {
      setError(err.message || "Failed to update career goal.");
    }
  };

  const handleSaveSkill = async (skillId) => {
    const proficiency = Number(skillLevel[skillId] || 3);
    try {
      await studentApi.setMySkill(skillId, proficiency);
      const updatedMine = await studentApi.listMySkills();
      setMySkills(updatedMine || []);
      await refreshStats();
      showNotice("Skill proficiency updated.");
    } catch (err) {
      setError(err.message || "Failed to save skill proficiency.");
    }
  };

  const handleOpenAssessment = async (assessment) => {
    setError("");
    try {
      const qList = await studentApi.getAssessmentQuestions(assessment.id);
      setActiveAssessment(assessment);
      setQuestions(qList || []);
      setAnswers({});
    } catch (err) {
      setError(err.message || "Unable to load assessment questions.");
    }
  };

  const handleSubmitAssessment = async (event) => {
    event.preventDefault();
    if (!activeAssessment) return;
    const payload = questions
      .filter((q) => answers[q.id]?.trim())
      .map((q) => ({ question_id: q.id, answer: answers[q.id].trim() }));
    if (payload.length === 0) {
      setError("Please answer at least one question before submitting.");
      return;
    }
    try {
      const result = await studentApi.submitAssessment(activeAssessment.id, payload);
      const updatedAttempts = await studentApi.listMyAttempts();
      setAttempts(updatedAttempts || []);
      setActiveAssessment(null);
      setQuestions([]);
      await refreshStats();
      showNotice(`Assessment submitted: ${result.score}/${result.total} (${result.percentage}%).`);
    } catch (err) {
      setError(err.message || "Failed to submit assessment.");
    }
  };

  const handleCreateRoadmap = async (event) => {
    event.preventDefault();
    if (!newRoadmap.career_goal.trim() || !newRoadmap.title.trim()) return;
    try {
      const created = await studentApi.createRoadmap({
        career_goal: newRoadmap.career_goal.trim(),
        title: newRoadmap.title.trim(),
      });
      setRoadmaps((prev) => [created, ...prev]);
      setNewRoadmap({ career_goal: "", title: "" });
      await refreshStats();
      showNotice("Roadmap created.");
    } catch (err) {
      setError(err.message || "Failed to create roadmap.");
    }
  };

  const handleAddStep = async (event) => {
    event.preventDefault();
    if (!newStep.roadmapId || !newStep.title.trim()) return;
    try {
      await studentApi.addRoadmapStep(Number(newStep.roadmapId), {
        title: newStep.title.trim(),
        sequence: Number(newStep.sequence || 1),
      });
      setNewStep({ roadmapId: newStep.roadmapId, title: "", sequence: "1" });
      await refreshStats();
      showNotice("Roadmap step added.");
    } catch (err) {
      setError(err.message || "Failed to add roadmap step.");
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
      showNotice("Progress recorded.");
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
      setError(err.message || "Unable to send chat message.");
    } finally {
      setSendingChat(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-navy-950/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Responsive Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-white border-r border-slate-200 flex flex-col justify-between transition-transform duration-300 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div>
          <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5">
            <Logo onClick={() => navigate("/")} />
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              className="lg:hidden rounded-lg p-1 text-slate-500 hover:bg-slate-100"
              aria-label="Close sidebar"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <nav className="p-3 space-y-1 overflow-y-auto" aria-label="Student Sidebar">
            {SIDEBAR_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setActiveTab(item.id);
                    setSidebarOpen(false);
                  }}
                  className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    active
                      ? "bg-royal-50 text-royal-700 font-semibold"
                      : "text-slate-600 hover:bg-slate-100 hover:text-navy-900"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? "text-royal-600" : "text-slate-400"}`} />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-100 p-3">
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold text-rose-600 hover:bg-rose-50 transition-colors"
          >
            <LogOut className="h-4 w-4" />
            Logout
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 sm:px-6 backdrop-blur">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
              aria-label="Open sidebar"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="font-display text-lg font-bold text-navy-900">
              {SIDEBAR_ITEMS.find((i) => i.id === activeTab)?.label || "Student Dashboard"}
            </h1>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden sm:block text-right">
              <p className="text-xs font-semibold text-navy-900">{profile.full_name || user?.full_name}</p>
              <p className="text-[11px] text-slate-500">{profile.department || "Student"}</p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
          {notice && (
            <div className="mb-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {notice}
            </div>
          )}

          {error && (
            <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
              {error}
            </div>
          )}

          {loading ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              Loading your dashboard...
            </div>
          ) : (
            <>
              {activeTab === "dashboard" && (
                <div className="space-y-6">
                  <div className="rounded-2xl bg-gradient-to-r from-navy-900 via-navy-800 to-royal-700 p-6 text-white shadow-soft">
                    <p className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
                      Student Workspace
                    </p>
                    <h2 className="mt-1 font-display text-2xl font-bold">
                      Welcome back, {stats.student_name || user?.full_name}!
                    </h2>
                    <p className="mt-1 text-sm text-blue-100">
                      {profile.target_job_role || profile.career_goal
                        ? `Target Role: ${profile.target_job_role || profile.career_goal}`
                        : "Complete your profile and choose a target job role to personalize your roadmap."}
                    </p>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Total Skills</p>
                      <p className="mt-2 font-display text-2xl font-bold text-royal-600">
                        {stats.total_skills}
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Completed Assessments</p>
                      <p className="mt-2 font-display text-2xl font-bold text-navy-900">
                        {stats.completed_assessments}
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Identified Skill Gaps</p>
                      <p className="mt-2 font-display text-2xl font-bold text-purple-600">
                        {stats.identified_skill_gaps}
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Roadmap Completion</p>
                      <p className="mt-2 font-display text-2xl font-bold text-cyan-600">
                        {stats.roadmap_completion_percent}%
                      </p>
                    </div>
                  </div>

                  <div className="grid gap-6 lg:grid-cols-2">
                    <div className="rounded-2xl border border-slate-200 bg-white p-6">
                      <h3 className="font-display text-base font-bold text-navy-900">
                        Academic Snapshot
                      </h3>
                      <dl className="mt-4 space-y-2.5 text-sm">
                        <div className="flex justify-between">
                          <dt className="text-slate-500">College</dt>
                          <dd className="font-medium text-navy-900">{profile.college_name || "—"}</dd>
                        </div>
                        <div className="flex justify-between">
                          <dt className="text-slate-500">Degree &amp; Department</dt>
                          <dd className="font-medium text-navy-900">
                            {[profile.degree, profile.department].filter(Boolean).join(" • ") || "—"}
                          </dd>
                        </div>
                        <div className="flex justify-between">
                          <dt className="text-slate-500">Graduation Year</dt>
                          <dd className="font-medium text-navy-900">{profile.graduation_year || "—"}</dd>
                        </div>
                        <div className="flex justify-between">
                          <dt className="text-slate-500">CGPA</dt>
                          <dd className="font-medium text-navy-900">{profile.cgpa || "—"}</dd>
                        </div>
                      </dl>
                    </div>

                    <div className="rounded-2xl border border-slate-200 bg-white p-6">
                      <h3 className="font-display text-base font-bold text-navy-900">
                        Quick Navigation
                      </h3>
                      <div className="mt-4 grid gap-3 sm:grid-cols-2">
                        <button
                          type="button"
                          onClick={() => setActiveTab("profile")}
                          className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40"
                        >
                          <p className="text-sm font-semibold text-navy-900">Update Profile</p>
                          <p className="mt-1 text-xs text-slate-500">Edit academic &amp; skill details</p>
                        </button>
                        <button
                          type="button"
                          onClick={() => setActiveTab("chatbot")}
                          className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40"
                        >
                          <p className="text-sm font-semibold text-navy-900">AI Career Chatbot</p>
                          <p className="mt-1 text-xs text-slate-500">Ask Gemini-powered guidance</p>
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === "profile" && (
                <form
                  onSubmit={handleSaveProfile}
                  className="rounded-2xl border border-slate-200 bg-white p-6 space-y-6"
                >
                  <div>
                    <h2 className="font-display text-lg font-bold text-navy-900">
                      Personal Information
                    </h2>
                    <div className="mt-4 grid gap-4 sm:grid-cols-3">
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">Full Name</label>
                        <input
                          type="text"
                          value={profile.full_name}
                          onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">Email</label>
                        <input
                          type="email"
                          disabled
                          value={profile.email}
                          className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2 text-sm text-slate-500"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">Phone Number</label>
                        <input
                          type="tel"
                          value={profile.phone_number}
                          onChange={(e) => setProfile({ ...profile, phone_number: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                    </div>
                  </div>

                  <div>
                    <h2 className="font-display text-lg font-bold text-navy-900 border-t border-slate-100 pt-5">
                      Academic Information
                    </h2>
                    <div className="mt-4 grid gap-4 sm:grid-cols-3">
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">College Name</label>
                        <input
                          type="text"
                          value={profile.college_name}
                          onChange={(e) => setProfile({ ...profile, college_name: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">University</label>
                        <input
                          type="text"
                          value={profile.university}
                          onChange={(e) => setProfile({ ...profile, university: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">Degree</label>
                        <input
                          type="text"
                          value={profile.degree}
                          onChange={(e) => setProfile({ ...profile, degree: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">Department</label>
                        <input
                          type="text"
                          value={profile.department}
                          onChange={(e) => setProfile({ ...profile, department: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">Academic Year</label>
                        <input
                          type="text"
                          value={profile.academic_year}
                          onChange={(e) => setProfile({ ...profile, academic_year: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs font-semibold text-slate-600">Grad Year</label>
                          <input
                            type="number"
                            min="2000"
                            max="2100"
                            value={profile.graduation_year}
                            onChange={(e) =>
                              setProfile({ ...profile, graduation_year: e.target.value })
                            }
                            className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-royal-500 focus:outline-none"
                          />
                        </div>
                        <div>
                          <label className="block text-xs font-semibold text-slate-600">CGPA</label>
                          <input
                            type="number"
                            step="0.01"
                            min="0"
                            max="10"
                            value={profile.cgpa}
                            onChange={(e) => setProfile({ ...profile, cgpa: e.target.value })}
                            className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-royal-500 focus:outline-none"
                          />
                        </div>
                      </div>
                    </div>
                  </div>

                  <div>
                    <h2 className="font-display text-lg font-bold text-navy-900 border-t border-slate-100 pt-5">
                      Career Interests, Target Role &amp; Skills
                    </h2>
                    <div className="mt-4 grid gap-4 sm:grid-cols-2">
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">
                          Target Job Role
                        </label>
                        <input
                          type="text"
                          value={profile.target_job_role}
                          onChange={(e) =>
                            setProfile({ ...profile, target_job_role: e.target.value })
                          }
                          placeholder="Backend Software Engineer"
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">
                          Career Goal
                        </label>
                        <input
                          type="text"
                          value={profile.career_goal}
                          onChange={(e) => setProfile({ ...profile, career_goal: e.target.value })}
                          placeholder="Java / Cloud Developer"
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">
                          Career Interests
                        </label>
                        <input
                          type="text"
                          value={profile.interests}
                          onChange={(e) => setProfile({ ...profile, interests: e.target.value })}
                          placeholder="AI Systems, Distributed Backends"
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">
                          Technical Skills (comma-separated)
                        </label>
                        <input
                          type="text"
                          value={profile.technical_skills}
                          onChange={(e) =>
                            setProfile({ ...profile, technical_skills: e.target.value })
                          }
                          placeholder="Java, Python, SQL, React"
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="block text-xs font-semibold text-slate-600">
                          Non-Technical Skills (comma-separated)
                        </label>
                        <input
                          type="text"
                          value={profile.non_technical_skills}
                          onChange={(e) =>
                            setProfile({ ...profile, non_technical_skills: e.target.value })
                          }
                          placeholder="Communication, Problem Solving, Team Leadership"
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="block text-xs font-semibold text-slate-600">Bio</label>
                        <textarea
                          rows={3}
                          value={profile.bio}
                          onChange={(e) => setProfile({ ...profile, bio: e.target.value })}
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                    </div>
                  </div>

                  <button
                    type="submit"
                    className="rounded-xl bg-royal-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-royal-700"
                  >
                    Save Profile
                  </button>
                </form>
              )}

              {activeTab === "goals" && (
                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-lg font-bold text-navy-900">Career Goals</h2>
                  <p className="mt-1 text-sm text-slate-500">
                    Current goal:{" "}
                    <strong className="text-navy-900">
                      {profile.career_goal || profile.target_job_role || "Not selected yet"}
                    </strong>
                  </p>
                  <div className="mt-5 grid gap-4 sm:grid-cols-2">
                    {careers.length === 0 ? (
                      <p className="text-sm text-slate-500">
                        No careers published by an administrator yet.
                      </p>
                    ) : (
                      careers.map((career) => (
                        <div
                          key={career.id}
                          className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50 p-4"
                        >
                          <div>
                            <div className="flex items-center justify-between gap-2">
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
                          </div>
                          <button
                            type="button"
                            onClick={() => handleSelectCareerGoal(career.title)}
                            className="mt-4 w-fit rounded-lg bg-royal-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-royal-700"
                          >
                            Select as Career Goal
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}

              {activeTab === "skills" && (
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Rate Catalog Skills (1–5)
                    </h2>
                    {skills.length === 0 ? (
                      <p className="mt-3 text-sm text-slate-500">
                        No skills added by admin yet. You can also list technical/non-technical
                        skills in My Profile.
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

                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      My Recorded Skills
                    </h2>
                    {mySkills.length === 0 ? (
                      <p className="mt-3 text-sm text-slate-500">
                        No rated catalog skills yet.
                      </p>
                    ) : (
                      <ul className="mt-4 space-y-2.5">
                        {mySkills.map((item) => (
                          <li
                            key={item.skill_id}
                            className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-4 py-2.5 text-sm"
                          >
                            <span className="font-medium text-navy-900">{item.name}</span>
                            <span className="font-semibold text-royal-600">
                              {item.proficiency} / 5
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}

              {activeTab === "assessments" && (
                <div className="space-y-6">
                  {activeAssessment ? (
                    <form
                      onSubmit={handleSubmitAssessment}
                      className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5"
                    >
                      <div className="flex items-center justify-between">
                        <h2 className="font-display text-lg font-bold text-navy-900">
                          {activeAssessment.title}
                        </h2>
                        <button
                          type="button"
                          onClick={() => setActiveAssessment(null)}
                          className="text-xs font-semibold text-slate-500 hover:text-navy-900"
                        >
                          Cancel
                        </button>
                      </div>
                      {questions.length === 0 ? (
                        <p className="text-sm text-slate-500">
                          No questions added to this assessment yet.
                        </p>
                      ) : (
                        questions.map((q, idx) => (
                          <div
                            key={q.id}
                            className="rounded-xl border border-slate-100 bg-slate-50 p-4 space-y-2"
                          >
                            <p className="text-sm font-semibold text-navy-900">
                              {idx + 1}. {q.question}
                            </p>
                            {q.options?.length > 0 ? (
                              <div className="space-y-1.5">
                                {q.options.map((opt) => (
                                  <label
                                    key={opt}
                                    className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer"
                                  >
                                    <input
                                      type="radio"
                                      name={`q_${q.id}`}
                                      value={opt}
                                      checked={answers[q.id] === opt}
                                      onChange={() =>
                                        setAnswers((prev) => ({ ...prev, [q.id]: opt }))
                                      }
                                    />
                                    {opt}
                                  </label>
                                ))}
                              </div>
                            ) : (
                              <input
                                type="text"
                                value={answers[q.id] || ""}
                                onChange={(e) =>
                                  setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                                }
                                placeholder="Type your answer"
                                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
                              />
                            )}
                          </div>
                        ))
                      )}
                      {questions.length > 0 && (
                        <button
                          type="submit"
                          className="rounded-xl bg-royal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-royal-700"
                        >
                          Submit Assessment
                        </button>
                      )}
                    </form>
                  ) : (
                    <div className="grid gap-6 lg:grid-cols-2">
                      <div className="rounded-2xl border border-slate-200 bg-white p-6">
                        <h2 className="font-display text-base font-bold text-navy-900">
                          Available Skill Assessments
                        </h2>
                        {assessments.length === 0 ? (
                          <p className="mt-3 text-sm text-slate-500">
                            No assessments published yet.
                          </p>
                        ) : (
                          <ul className="mt-4 space-y-3">
                            {assessments.map((a) => (
                              <li
                                key={a.id}
                                className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50 p-4"
                              >
                                <div>
                                  <p className="text-sm font-bold text-navy-900">{a.title}</p>
                                  {a.description && (
                                    <p className="mt-0.5 text-xs text-slate-500">{a.description}</p>
                                  )}
                                </div>
                                <button
                                  type="button"
                                  onClick={() => handleOpenAssessment(a)}
                                  className="rounded-lg bg-royal-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-royal-700"
                                >
                                  Start
                                </button>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>

                      <div className="rounded-2xl border border-slate-200 bg-white p-6">
                        <h2 className="font-display text-base font-bold text-navy-900">
                          Assessment History
                        </h2>
                        {attempts.length === 0 ? (
                          <p className="mt-3 text-sm text-slate-500">No attempts submitted yet.</p>
                        ) : (
                          <ul className="mt-4 space-y-2.5">
                            {attempts.map((att) => (
                              <li
                                key={att.id}
                                className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-4 py-2.5 text-sm"
                              >
                                <span className="font-medium text-navy-900">
                                  Assessment #{att.assessment_id}
                                </span>
                                <span className="font-semibold text-royal-600">
                                  {att.score}/{att.total_questions}
                                </span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {activeTab === "gaps" && (
                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <div className="flex items-center gap-2">
                    <BarChart3 className="h-5 w-5 text-royal-600" />
                    <h2 className="font-display text-lg font-bold text-navy-900">
                      Skill Gap Analysis
                    </h2>
                  </div>
                  <p className="mt-2 text-sm text-slate-600">
                    Identified skill gaps stored in SQLite:{" "}
                    <strong className="text-navy-900">{stats.identified_skill_gaps}</strong>.
                  </p>
                  <p className="mt-2 text-sm text-slate-500">
                    Target Job Role:{" "}
                    <strong className="text-navy-900">
                      {profile.target_job_role || profile.career_goal || "Not set yet"}
                    </strong>{" "}
                    &bull; Rated Skills:{" "}
                    <strong className="text-navy-900">{stats.total_skills}</strong> &bull;
                    Completed Assessments:{" "}
                    <strong className="text-navy-900">{stats.completed_assessments}</strong>.
                  </p>
                </div>
              )}

              {activeTab === "roadmap" && (
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Create Learning Roadmap
                    </h2>
                    <form onSubmit={handleCreateRoadmap} className="mt-4 space-y-3">
                      <input
                        type="text"
                        placeholder="Career Goal (e.g. Java Developer)"
                        value={newRoadmap.career_goal}
                        onChange={(e) =>
                          setNewRoadmap({ ...newRoadmap, career_goal: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                      />
                      <input
                        type="text"
                        placeholder="Roadmap Title"
                        value={newRoadmap.title}
                        onChange={(e) => setNewRoadmap({ ...newRoadmap, title: e.target.value })}
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                      />
                      <button
                        type="submit"
                        className="inline-flex items-center gap-1.5 rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700"
                      >
                        <Plus className="h-4 w-4" />
                        Create Roadmap
                      </button>
                    </form>

                    {roadmaps.length > 0 && (
                      <form onSubmit={handleAddStep} className="mt-6 border-t border-slate-100 pt-5 space-y-3">
                        <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                          Add Step to Roadmap
                        </h3>
                        <select
                          value={newStep.roadmapId}
                          onChange={(e) => setNewStep({ ...newStep, roadmapId: e.target.value })}
                          className="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm"
                        >
                          <option value="">Select Roadmap</option>
                          {roadmaps.map((rm) => (
                            <option key={rm.id} value={rm.id}>
                              {rm.title}
                            </option>
                          ))}
                        </select>
                        <div className="flex gap-2">
                          <input
                            type="text"
                            placeholder="Step title"
                            value={newStep.title}
                            onChange={(e) => setNewStep({ ...newStep, title: e.target.value })}
                            className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                          />
                          <input
                            type="number"
                            min="1"
                            value={newStep.sequence}
                            onChange={(e) => setNewStep({ ...newStep, sequence: e.target.value })}
                            className="w-20 rounded-xl border border-slate-200 px-3 py-2 text-sm"
                          />
                        </div>
                        <button
                          type="submit"
                          className="rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                        >
                          Add Step
                        </button>
                      </form>
                    )}
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      My Roadmaps ({roadmaps.length})
                    </h2>
                    <ul className="mt-4 space-y-2.5">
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
                </div>
              )}

              {activeTab === "chatbot" && (
                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-base font-bold text-navy-900">
                    AI Career Guidance Chatbot
                  </h2>
                  <div className="mt-4 h-80 overflow-y-auto space-y-3 rounded-xl border border-slate-100 bg-slate-50 p-4">
                    {chatHistory.length === 0 ? (
                      <p className="text-sm text-slate-500">
                        Ask CareerPilot about careers, skill gaps, projects, or your roadmap.
                      </p>
                    ) : (
                      chatHistory.map((msg) => (
                        <div
                          key={msg.id}
                          className={`rounded-xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                            msg.role === "user"
                              ? "ml-auto max-w-md bg-royal-600 text-white"
                              : "mr-auto max-w-xl border border-slate-200 bg-white text-slate-800"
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
                      {sendingChat ? "Sending..." : "Send"}
                    </button>
                  </form>
                </div>
              )}

              {activeTab === "progress" && (
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Record Learning Progress
                    </h2>
                    <form onSubmit={handleRecordProgress} className="mt-4 space-y-3">
                      <input
                        type="text"
                        placeholder="Completed activity"
                        value={newProgress.activity}
                        onChange={(e) =>
                          setNewProgress({ ...newProgress, activity: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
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
                          className="w-28 rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                        />
                        <span className="text-xs text-slate-500">% Complete</span>
                      </div>
                      <button
                        type="submit"
                        className="rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700"
                      >
                        Save Progress
                      </button>
                    </form>

                    <ul className="mt-5 space-y-2">
                      {progressEntries.map((entry) => (
                        <li
                          key={entry.id}
                          className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-sm"
                        >
                          <span>{entry.activity}</span>
                          <span className="font-semibold text-royal-600">
                            {entry.progress_percent}%
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Learning Resources ({resources.length})
                    </h2>
                    <ul className="mt-4 space-y-2.5">
                      {resources.length === 0 ? (
                        <li className="text-sm text-slate-500">
                          No learning resources published yet.
                        </li>
                      ) : (
                        resources.map((item) => (
                          <li
                            key={item.id}
                            className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 p-3"
                          >
                            <a
                              href={item.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-sm font-semibold text-royal-600 hover:underline"
                            >
                              {item.title}
                            </a>
                            <span className="text-xs text-slate-500">{item.resource_type}</span>
                          </li>
                        ))
                      )}
                    </ul>
                  </div>
                </div>
              )}

              {activeTab === "settings" && (
                <div className="max-w-xl rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                  <h2 className="font-display text-lg font-bold text-navy-900">
                    Account Settings
                  </h2>
                  <p className="text-sm text-slate-600">
                    Signed in as <strong>{profile.email}</strong> (Role: <strong>student</strong>).
                  </p>
                  <div className="flex flex-wrap gap-3 pt-2">
                    <button
                      type="button"
                      onClick={() => navigate("/forgot-password")}
                      className="rounded-xl border border-blue-200 bg-royal-50 px-4 py-2 text-xs font-semibold text-royal-700 hover:bg-royal-100"
                    >
                      Reset Password via Email
                    </button>
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                    >
                      Logout
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
