import React, { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import {
  Award,
  BookOpen,
  Bot,
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  GraduationCap,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Map,
  Menu,
  Send,
  Settings,
  Target,
  TrendingUp,
  User,
  X,
} from "lucide-react";
import { Logo } from "../components/Logo";
import { ProfileMenuButton } from "../components/ProfileMenuButton";
import { SearchFilterInput } from "../components/SearchFilterInput";
import { useAuth } from "../context/AuthContext";
import {
  badgesApi,
  careerRecommendationsApi,
  module2Api,
  settingsApi,
  studentApi,
} from "../services/api";
import { applyThemePreference } from "../utils/theme";

const AdvancedChatbotPanel = lazy(() =>
  import("../components/student/AdvancedChatbotPanel").then((m) => ({
    default: m.AdvancedChatbotPanel,
  }))
);
const BadgesShowcasePanel = lazy(() =>
  import("../components/student/BadgesShowcasePanel").then((m) => ({
    default: m.BadgesShowcasePanel,
  }))
);
const CareerRecommendationsPanel = lazy(() =>
  import("../components/student/CareerRecommendationsPanel").then((m) => ({
    default: m.CareerRecommendationsPanel,
  }))
);
const ExamPreparationPanel = lazy(() =>
  import("../components/student/JobExamPrepPanels").then((m) => ({
    default: m.ExamPreparationPanel,
  }))
);
const JobPreparationPanel = lazy(() =>
  import("../components/student/JobExamPrepPanels").then((m) => ({
    default: m.JobPreparationPanel,
  }))
);
const MultiAgentOrchestratorPanel = lazy(() =>
  import("../components/student/ProgressOrchestratorPanels").then((m) => ({
    default: m.MultiAgentOrchestratorPanel,
  }))
);
const ProgressTrackingPanel = lazy(() =>
  import("../components/student/ProgressOrchestratorPanels").then((m) => ({
    default: m.ProgressTrackingPanel,
  }))
);
const DailyAssessmentsPanel = lazy(() =>
  import("../components/student/RoadmapQuizAssessmentPanels").then((m) => ({
    default: m.DailyAssessmentsPanel,
  }))
);
const DailyQuizzesPanel = lazy(() =>
  import("../components/student/RoadmapQuizAssessmentPanels").then((m) => ({
    default: m.DailyQuizzesPanel,
  }))
);
const PersonalizedRoadmapPanel = lazy(() =>
  import("../components/student/RoadmapQuizAssessmentPanels").then((m) => ({
    default: m.PersonalizedRoadmapPanel,
  }))
);
const SkillAnalysisPanel = lazy(() =>
  import("../components/student/SkillPanels").then((m) => ({
    default: m.SkillAnalysisPanel,
  }))
);
const SkillDevelopmentPanel = lazy(() =>
  import("../components/student/SkillPanels").then((m) => ({
    default: m.SkillDevelopmentPanel,
  }))
);
const StudentSettingsPanel = lazy(() =>
  import("../components/student/StudentSettingsPanel").then((m) => ({
    default: m.StudentSettingsPanel,
  }))
);

const SIDEBAR_ITEMS = [
  { id: "dashboard", label: "Career Overview", icon: LayoutDashboard },
  { id: "recommendations", label: "Career Recommendations", icon: Compass },
  { id: "profile", label: "My Profile", icon: User },
  { id: "badges", label: "Achievement Badges", icon: Award },
  { id: "jobs", label: "Job Preparation", icon: Briefcase },
  { id: "exams", label: "Exam Preparation", icon: GraduationCap },
  { id: "gaps", label: "Skill Analysis", icon: Target },
  { id: "skill_dev", label: "Skill Development", icon: BookOpen },
  { id: "roadmap", label: "Personalized Roadmap", icon: Map },
  { id: "assessments", label: "Daily Assessments", icon: ClipboardCheck },
  { id: "quizzes", label: "Daily Quizzes", icon: HelpCircle },
  { id: "progress", label: "Progress Tracking", icon: TrendingUp },
  { id: "chatbot", label: "AI Career Chatbot", icon: Bot },
  { id: "settings", label: "Settings", icon: Settings },
];

export function StudentDashboard({ navigate }) {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState(
    () => new URLSearchParams(window.location.search).get("tab") || "dashboard"
  );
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
    specialization: "",
    academic_year: "",
    graduation_year: "",
    cgpa: "",
    interests: "",
    career_goal: "",
    target_job_role: "",
    preferred_domain: "",
    skill_level: "Beginner",
    technical_skills: "",
    non_technical_skills: "",
    bio: "",
  });
  const [careerOverviewRec, setCareerOverviewRec] = useState(null);

  const [careers, setCareers] = useState([]);
  const [skills, setSkills] = useState([]);
  const [jobRoles, setJobRoles] = useState([]);
  const [examsCatalog, setExamsCatalog] = useState([]);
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
  const [codingQuestionTarget, setCodingQuestionTarget] = useState(null);
  const [badgeShowcase, setBadgeShowcase] = useState(null);
  const [careerListSearch, setCareerListSearch] = useState("");
  const [catalogSkillSearch, setCatalogSkillSearch] = useState("");
  const [mySkillListSearch, setMySkillListSearch] = useState("");
  const [progressResourceSearch, setProgressResourceSearch] = useState("");

  const showNotice = (msg) => {
    setNotice(msg);
    window.setTimeout(() => setNotice(""), 3500);
  };

  const loadedGroupsRef = useRef(new Set());

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [summary, prof] = await Promise.all([
        studentApi.getDashboardStats(),
        studentApi.getProfile(),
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
          specialization: prof.specialization || "",
          academic_year: prof.academic_year || "",
          graduation_year: prof.graduation_year ? String(prof.graduation_year) : "",
          cgpa: prof.cgpa !== null && prof.cgpa !== undefined ? String(prof.cgpa) : "",
          interests: prof.interests || "",
          career_goal: prof.career_goal || "",
          target_job_role: prof.target_job_role || "",
          preferred_domain: prof.preferred_domain || "",
          skill_level: prof.skill_level || "Beginner",
          technical_skills: prof.technical_skills || "",
          non_technical_skills: prof.non_technical_skills || "",
          bio: prof.bio || "",
        });
      }
      setLoading(false);

      // Load non-blocking Overview cards and user theme asynchronously after initial paint
      Promise.all([
        settingsApi
          .getSettings()
          .then((sRes) => {
            if (sRes?.theme) applyThemePreference(sRes.theme);
          })
          .catch(() => {}),
        badgesApi
          .getMyBadges()
          .then((badgeData) => badgeData && setBadgeShowcase(badgeData))
          .catch(() => null),
        careerRecommendationsApi
          .getRecommendations()
          .then((recOverview) => recOverview && setCareerOverviewRec(recOverview))
          .catch(() => null),
      ]);
    } catch (err) {
      setError(err.message || "Unable to load student workspace.");
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  // Progressive on-demand tab loading with local cache so unused tabs pay zero API overhead
  useEffect(() => {
    const groups = loadedGroupsRef.current;
    if ((activeTab === "jobs" || activeTab === "gaps" || activeTab === "roadmap") && !groups.has("jobs")) {
      groups.add("jobs");
      module2Api
        .listJobs({ include_all: true })
        .then((m2Jobs) => setJobRoles(m2Jobs || []))
        .catch(() => groups.delete("jobs"));
    }
    if (
      (activeTab === "gaps" || activeTab === "skill_dev" || activeTab === "roadmap" || activeTab === "skills") &&
      !groups.has("skills")
    ) {
      groups.add("skills");
      Promise.all([
        module2Api.listSkills().catch(() => []),
        studentApi.listSkills().catch(() => []),
        studentApi.listMySkills().catch(() => []),
      ])
        .then(([m2Skills, skillList, mineSkills]) => {
          setSkills(m2Skills?.length ? m2Skills : skillList || []);
          setMySkills(mineSkills || []);
        })
        .catch(() => groups.delete("skills"));
    }
    if (activeTab === "exams" && !groups.has("exams")) {
      groups.add("exams");
      module2Api
        .listExams()
        .then((m2Exams) => setExamsCatalog(m2Exams || []))
        .catch(() => groups.delete("exams"));
    }
    if (activeTab === "progress" && !groups.has("progress")) {
      groups.add("progress");
      Promise.all([
        studentApi.listMyProgress().catch(() => []),
        studentApi.listResources().catch(() => []),
      ])
        .then(([progList, resList]) => {
          setProgressEntries(progList || []);
          setResources(resList || []);
        })
        .catch(() => groups.delete("progress"));
    }
    if ((activeTab === "goals" || activeTab === "skills") && !groups.has("legacy")) {
      groups.add("legacy");
      Promise.all([
        studentApi.listCareers().catch(() => []),
        studentApi.listMyRoadmaps().catch(() => []),
        studentApi.listMyAttempts().catch(() => []),
        studentApi.listAssessments().catch(() => []),
        studentApi.getChatHistory().catch(() => []),
      ])
        .then(([carList, rmList, attemptList, assessList, chats]) => {
          setCareers(carList || []);
          setRoadmaps(rmList || []);
          setAttempts(attemptList || []);
          setAssessments(assessList || []);
          setChatHistory(chats || []);
        })
        .catch(() => groups.delete("legacy"));
    }
  }, [activeTab]);

  const refreshStats = async () => {
    try {
      const [summary, bData, recData, mineSkills] = await Promise.all([
        studentApi.getDashboardStats(),
        badgesApi.getMyBadges().catch(() => null),
        careerRecommendationsApi.getRecommendations().catch(() => null),
        studentApi.listMySkills().catch(() => null),
      ]);
      if (summary) setStats(summary);
      if (recData) setCareerOverviewRec(recData);
      if (mineSkills) setMySkills(mineSkills);
      if (bData) {
        setBadgeShowcase(bData);
        if (bData.newly_unlocked?.length > 0) {
          showNotice(`Achievement Unlocked! ${bData.newly_unlocked.length} new badge(s) earned.`);
        }
      }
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
        specialization: profile.specialization.trim() || null,
        academic_year: profile.academic_year.trim() || null,
        graduation_year: profile.graduation_year ? Number(profile.graduation_year) : null,
        cgpa: profile.cgpa !== "" ? Number(profile.cgpa) : null,
        interests: profile.interests.trim() || null,
        career_goal: profile.career_goal.trim() || null,
        target_job_role: profile.target_job_role.trim() || null,
        preferred_domain: profile.preferred_domain.trim() || null,
        skill_level: profile.skill_level || "Beginner",
        technical_skills: profile.technical_skills.trim() || null,
        non_technical_skills: profile.non_technical_skills.trim() || null,
        bio: profile.bio.trim() || null,
      });
      if (updated) {
        const [updatedMine, updatedSkillsCatalog, updatedRoadmaps] = await Promise.all([
          studentApi.listMySkills().catch(() => null),
          module2Api.listSkills().catch(() => null),
          module2Api.listRoadmaps().catch(() => null),
        ]);
        if (updatedMine) setMySkills(updatedMine);
        if (updatedSkillsCatalog?.length) setSkills(updatedSkillsCatalog);
        if (updatedRoadmaps) setRoadmaps(updatedRoadmaps);
        await refreshStats();
      }
      showNotice(
        "Student profile saved. Skills synced to Skill Analysis & personalized Roadmap ready."
      );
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
      {/* Sidebar Drawer Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-navy-950/40 backdrop-blur-[1px] transition-opacity"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Collapsible Navigation Drawer (opened from top-left menu icon) */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-72 bg-white border-r border-slate-200 shadow-2xl flex flex-col justify-between transition-transform duration-300 ease-out ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex-1 flex flex-col min-h-0">
          <div className="flex h-16 shrink-0 items-center justify-between border-b border-slate-100 px-5">
            <Logo onClick={() => navigate("/")} />
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900 transition-colors"
              aria-label="Close sidebar"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <nav className="flex-1 p-3 space-y-1 overflow-y-auto" aria-label="Student Sidebar">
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
              onClick={() => setSidebarOpen((prev) => !prev)}
              className="rounded-xl border border-slate-200 bg-white p-2 text-slate-700 hover:border-royal-300 hover:bg-royal-50 hover:text-royal-700 transition-colors"
              aria-label="Toggle navigation menu"
              aria-expanded={sidebarOpen}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:block">
              <Logo onClick={() => setActiveTab("dashboard")} />
            </div>
            <span className="hidden sm:inline-block h-5 w-px bg-slate-200 mx-1" aria-hidden="true" />
            <h1 className="font-display text-base sm:text-lg font-bold text-navy-900">
              {SIDEBAR_ITEMS.find((i) => i.id === activeTab)?.label || "Student Dashboard"}
            </h1>
          </div>

          <div className="flex items-center gap-3">
            <ProfileMenuButton
              name={profile.full_name || user?.full_name}
              subtitle={profile.department || profile.target_job_role || "Student Profile"}
              email={profile.email || user?.email}
              role="student"
              badgeSummary={badgeShowcase}
              onOpenProfile={() => setActiveTab("profile")}
              onOpenBadges={() => setActiveTab("badges")}
              onOpenDashboard={() => setActiveTab("dashboard")}
              onOpenSettings={() => setActiveTab("settings")}
              onLogout={handleLogout}
            />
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
            <Suspense
              fallback={
                <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                  Loading workspace panel...
                </div>
              }
            >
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
                          onClick={() => setActiveTab("jobs")}
                          className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40"
                        >
                          <p className="text-sm font-semibold text-navy-900">Job Preparation</p>
                          <p className="mt-1 text-xs text-slate-500">Explore 15 tech roles &amp; plans</p>
                        </button>
                        <button
                          type="button"
                          onClick={() => setActiveTab("quizzes")}
                          className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40"
                        >
                          <p className="text-sm font-semibold text-navy-900">Daily Quiz</p>
                          <p className="mt-1 text-xs text-slate-500">Practice today&apos;s randomized quiz</p>
                        </button>
                        <button
                          type="button"
                          onClick={() => setActiveTab("gaps")}
                          className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40"
                        >
                          <p className="text-sm font-semibold text-navy-900">Skill Analysis</p>
                          <p className="mt-1 text-xs text-slate-500">Compare skills &amp; gaps</p>
                        </button>
                        <button
                          type="button"
                          onClick={() => setActiveTab("chatbot")}
                          className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-royal-300 hover:bg-royal-50/40"
                        >
                          <p className="text-sm font-semibold text-navy-900">AI Career Chatbot</p>
                          <p className="mt-1 text-xs text-slate-500">Ask multi-agent guidance</p>
                        </button>
                      </div>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                    <div>
                      <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
                        <Award className="h-5 w-5 text-amber-500" />
                        Achievement Badges ({badgeShowcase?.earned_count || 0}/{badgeShowcase?.total_count || 33} Unlocked)
                      </h3>
                      <div className="mt-2.5 flex flex-wrap gap-2">
                        {(badgeShowcase?.badges || [])
                          .filter((b) => b.earned)
                          .slice(0, 5)
                          .map((b) => (
                            <span
                              key={b.code}
                              className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-900"
                            >
                              <img
                                src={b.image_url || `/assets/medals/${b.icon}.png`}
                                alt=""
                                className="h-4 w-4 object-contain"
                              />
                              {b.title}
                            </span>
                          ))}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveTab("badges")}
                      className="shrink-0 rounded-xl border border-royal-200 bg-royal-50 px-4 py-2 text-xs font-semibold text-royal-700 hover:bg-royal-100"
                    >
                      View All {badgeShowcase?.total_count || 33} Badges →
                    </button>
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                      <div>
                        <h3 className="font-display text-base font-bold text-navy-900 flex items-center gap-2">
                          <Compass className="h-5 w-5 text-royal-600" />
                          Your Career Recommendations
                        </h3>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {careerOverviewRec?.career_readiness?.recommendation_summary ||
                            "Personalized job roles, missing skills, and readiness tailored to your branch."}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setActiveTab("recommendations")}
                        className="shrink-0 rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700"
                      >
                        Explore Opportunities →
                      </button>
                    </div>

                    {careerOverviewRec?.recommended_job_roles?.length > 0 && (
                      <div className="grid gap-3 md:grid-cols-3">
                        {careerOverviewRec.recommended_job_roles.slice(0, 3).map((recRole) => (
                          <div
                            key={recRole.id}
                            className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 flex flex-col justify-between gap-2"
                          >
                            <div>
                              <div className="flex items-center justify-between gap-2">
                                <span className="text-[11px] font-semibold text-royal-700">
                                  {recRole.category}
                                </span>
                                <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-bold text-emerald-700">
                                  {recRole.skill_match_percent}% match
                                </span>
                              </div>
                              <p className="mt-1 font-display text-sm font-bold text-navy-900">
                                {recRole.title}
                              </p>
                              <p className="mt-1 text-[11px] text-slate-500 line-clamp-2">
                                {recRole.missing_skills?.length
                                  ? `Learn next: ${recRole.missing_skills.slice(0, 3).join(", ")}`
                                  : "Strong skill coverage ready for mock interviews."}
                              </p>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <MultiAgentOrchestratorPanel
                    defaultRole={profile.target_job_role || profile.career_goal}
                    onWorkspaceRefresh={refreshStats}
                    onError={setError}
                  />
                </div>
              )}

              {activeTab === "recommendations" && (
                <CareerRecommendationsPanel
                  profileDepartment={profile.department}
                  onGoalUpdated={async (title, domain) => {
                    setProfile((prev) => ({
                      ...prev,
                      target_job_role: title,
                      career_goal: prev.career_goal || `Become a ${title}`,
                      preferred_domain: domain || prev.preferred_domain,
                    }));
                    const [updatedMine, updatedRoadmaps] = await Promise.all([
                      studentApi.listMySkills().catch(() => null),
                      module2Api.listRoadmaps().catch(() => null),
                    ]);
                    if (updatedMine) setMySkills(updatedMine);
                    if (updatedRoadmaps) setRoadmaps(updatedRoadmaps);
                  }}
                  onOpenProfile={() => setActiveTab("profile")}
                  onOpenTab={(tabId) => setActiveTab(tabId)}
                  onStatsRefresh={refreshStats}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "badges" && (
                <BadgesShowcasePanel
                  showcase={badgeShowcase}
                  loading={loading}
                  onRefresh={refreshStats}
                />
              )}

              {activeTab === "jobs" && (
                <JobPreparationPanel
                  jobs={jobRoles}
                  defaultRole={profile.target_job_role || profile.career_goal}
                  profileDepartment={profile.department}
                  onGoalUpdated={(title) =>
                    setProfile((prev) => ({ ...prev, target_job_role: title, career_goal: title }))
                  }
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "exams" && (
                <ExamPreparationPanel
                  exams={examsCatalog}
                  profileDepartment={profile.department}
                  onOpenCodingIde={(questionId) => {
                    setCodingQuestionTarget(questionId);
                    setActiveTab("assessments");
                  }}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "skill_dev" && (
                <SkillDevelopmentPanel
                  skillsCatalog={skills}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "quizzes" && (
                <DailyQuizzesPanel
                  onStatsRefresh={refreshStats}
                  onNotify={showNotice}
                  onError={setError}
                />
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
                        <label className="block text-xs font-semibold text-slate-600">
                          Department / Branch (CSE, IT, ECE, EEE, ME, CE, AIML)
                        </label>
                        <input
                          type="text"
                          value={profile.department}
                          onChange={(e) => setProfile({ ...profile, department: e.target.value })}
                          placeholder="e.g. CSE, ECE, EEE, Mechanical, Civil, AIML"
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">
                          Specialization
                        </label>
                        <input
                          type="text"
                          value={profile.specialization}
                          onChange={(e) => setProfile({ ...profile, specialization: e.target.value })}
                          placeholder="e.g. Embedded Systems, Data Engineering, Cloud"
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
                          Preferred Domain
                        </label>
                        <input
                          type="text"
                          value={profile.preferred_domain}
                          onChange={(e) =>
                            setProfile({ ...profile, preferred_domain: e.target.value })
                          }
                          placeholder="Software, Embedded Systems, Data Analytics, CAD"
                          className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-600">
                          Current Skill Level
                        </label>
                        <select
                          value={profile.skill_level}
                          onChange={(e) =>
                            setProfile({ ...profile, skill_level: e.target.value })
                          }
                          className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                        >
                          <option value="Beginner">Beginner</option>
                          <option value="Intermediate">Intermediate</option>
                          <option value="Advanced">Advanced</option>
                        </select>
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

              {activeTab === "goals" && (() => {
                const filteredCareers = careers.filter((c) => {
                  const q = careerListSearch.trim().toLowerCase();
                  if (!q) return true;
                  return (
                    c.title.toLowerCase().includes(q) ||
                    (c.industry || "").toLowerCase().includes(q) ||
                    (c.description || "").toLowerCase().includes(q)
                  );
                });
                return (
                <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                    <div>
                      <h2 className="font-display text-lg font-bold text-navy-900">Career Goals</h2>
                      <p className="mt-1 text-sm text-slate-500">
                        Current goal:{" "}
                        <strong className="text-navy-900">
                          {profile.career_goal || profile.target_job_role || "Not selected yet"}
                        </strong>
                      </p>
                    </div>
                    <SearchFilterInput
                      value={careerListSearch}
                      onChange={setCareerListSearch}
                      placeholder="Search career goals..."
                      resultCount={filteredCareers.length}
                      totalCount={careers.length}
                      className="sm:w-64"
                    />
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    {filteredCareers.length === 0 ? (
                      <p className="text-sm text-slate-500 sm:col-span-2">
                        {careers.length === 0
                          ? "No careers published by an administrator yet."
                          : "No career goals match your search."}
                      </p>
                    ) : (
                      filteredCareers.map((career) => (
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
                );
              })()}

              {activeTab === "skills" && (() => {
                const filteredCatalogSkills = skills.filter((s) => {
                  const q = catalogSkillSearch.trim().toLowerCase();
                  if (!q) return true;
                  return (
                    s.name.toLowerCase().includes(q) ||
                    (s.category || "").toLowerCase().includes(q)
                  );
                });
                const filteredMySkills = mySkills.filter((s) => {
                  const q = mySkillListSearch.trim().toLowerCase();
                  if (!q) return true;
                  return s.name.toLowerCase().includes(q);
                });
                return (
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                      <h2 className="font-display text-base font-bold text-navy-900">
                        Rate Catalog Skills ({filteredCatalogSkills.length})
                      </h2>
                      <SearchFilterInput
                        value={catalogSkillSearch}
                        onChange={setCatalogSkillSearch}
                        placeholder="Search catalog skills..."
                        resultCount={filteredCatalogSkills.length}
                        totalCount={skills.length}
                        className="sm:w-52"
                      />
                    </div>
                    {filteredCatalogSkills.length === 0 ? (
                      <p className="text-sm text-slate-500">
                        {skills.length === 0
                          ? "No skills added by admin yet. You can also list technical/non-technical skills in My Profile."
                          : "No catalog skills match your search."}
                      </p>
                    ) : (
                      <ul className="space-y-3 max-h-[28rem] overflow-y-auto pr-1">
                        {filteredCatalogSkills.map((skill) => (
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

                  <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                      <h2 className="font-display text-base font-bold text-navy-900">
                        My Recorded Skills ({filteredMySkills.length})
                      </h2>
                      <SearchFilterInput
                        value={mySkillListSearch}
                        onChange={setMySkillListSearch}
                        placeholder="Search recorded skills..."
                        resultCount={filteredMySkills.length}
                        totalCount={mySkills.length}
                        className="sm:w-52"
                      />
                    </div>
                    {filteredMySkills.length === 0 ? (
                      <p className="text-sm text-slate-500">
                        {mySkills.length === 0
                          ? "No rated catalog skills yet."
                          : "No recorded skills match your search."}
                      </p>
                    ) : (
                      <ul className="space-y-2.5 max-h-[28rem] overflow-y-auto pr-1">
                        {filteredMySkills.map((item) => (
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
                );
              })()}

              {activeTab === "assessments" && (
                <DailyAssessmentsPanel
                  defaultRole={profile.target_job_role || profile.career_goal}
                  initialView="coding"
                  initialCodingQuestionId={codingQuestionTarget}
                  onStatsRefresh={refreshStats}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "gaps" && (
                <SkillAnalysisPanel
                  jobs={jobRoles}
                  skillsCatalog={skills}
                  mySkills={mySkills}
                  defaultRole={profile.target_job_role || profile.career_goal}
                  onSkillsUpdated={async () => {
                    const updatedMine = await studentApi.listMySkills();
                    setMySkills(updatedMine || []);
                  }}
                  onStatsRefresh={refreshStats}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "roadmap" && (
                <PersonalizedRoadmapPanel
                  jobs={jobRoles}
                  skillsCatalog={skills}
                  defaultRole={profile.target_job_role || profile.career_goal}
                  careerGoal={profile.career_goal}
                  onStatsRefresh={refreshStats}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "chatbot" && (
                <AdvancedChatbotPanel
                  studentName={profile.full_name || user?.full_name}
                />
              )}

              {activeTab === "progress" && (
                <div className="space-y-6">
                  <ProgressTrackingPanel onError={setError} />

                  <div className="grid gap-6 lg:grid-cols-2">
                    <div className="rounded-2xl border border-slate-200 bg-white p-6">
                      <h2 className="font-display text-base font-bold text-navy-900">
                        Log Manual Study Activity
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

                    <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
                      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                        <h2 className="font-display text-base font-bold text-navy-900">
                          Verified Learning Resources ({resources.length})
                        </h2>
                        <SearchFilterInput
                          value={progressResourceSearch}
                          onChange={setProgressResourceSearch}
                          placeholder="Search resources..."
                          className="sm:w-52"
                        />
                      </div>
                      {(() => {
                        const q = progressResourceSearch.trim().toLowerCase();
                        const filteredProgressRes = resources.filter(
                          (item) =>
                            !q ||
                            item.title.toLowerCase().includes(q) ||
                            (item.resource_type || "").toLowerCase().includes(q) ||
                            (item.related_branch || "").toLowerCase().includes(q) ||
                            (item.topic || "").toLowerCase().includes(q)
                        );
                        return (
                      <ul className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                        {filteredProgressRes.length === 0 ? (
                          <li className="text-sm text-slate-500">
                            {resources.length === 0
                              ? "No learning resources published yet."
                              : "No learning resources match your search."}
                          </li>
                        ) : (
                          filteredProgressRes.map((item) => (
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
                        );
                      })()}
                    </div>
                  </div>
                </div>
              )}

              {activeTab === "settings" && (
                <StudentSettingsPanel
                  profile={profile}
                  onProfileUpdated={async (updated) => {
                    if (updated) {
                      setProfile((prev) => ({
                        ...prev,
                        full_name: updated.full_name ?? prev.full_name,
                        department: updated.department ?? "",
                        degree: updated.degree ?? "",
                        specialization: updated.specialization ?? "",
                        graduation_year: updated.graduation_year
                          ? String(updated.graduation_year)
                          : "",
                        target_job_role: updated.target_job_role ?? "",
                        career_goal: updated.career_goal ?? "",
                      }));
                    }
                    await refreshStats();
                  }}
                  onOpenForgotPassword={() => navigate("/forgot-password")}
                  onLogout={handleLogout}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}
            </Suspense>
          )}
        </main>
      </div>
    </div>
  );
}
