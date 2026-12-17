import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  Edit3,
  Eye,
  GitBranch,
  Layers,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  Menu,
  Plus,
  Search,
  Settings,
  ShieldCheck,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { Logo } from "../components/Logo";
import { ProfileMenuButton } from "../components/ProfileMenuButton";
import { ErrorBoundary } from "../components/ErrorBoundary";
import { useAuth } from "../context/AuthContext";
import { adminApi } from "../services/api";

const AdminAiHealthPanel = lazy(() =>
  import("../components/admin/AdminAiHealthPanel").then((m) => ({ default: m.AdminAiHealthPanel }))
);
const AdminAssessmentResultsPanel = lazy(() =>
  import("../components/admin/AdminAssessmentResultsPanel").then((m) => ({
    default: m.AdminAssessmentResultsPanel,
  }))
);
const AdminAuditLogsPanel = lazy(() =>
  import("../components/admin/AdminAuditLogsPanel").then((m) => ({
    default: m.AdminAuditLogsPanel,
  }))
);
const AdminCatalogsPanel = lazy(() =>
  import("../components/admin/AdminCatalogsPanel").then((m) => ({ default: m.AdminCatalogsPanel }))
);
const AdminCodingPanel = lazy(() =>
  import("../components/admin/AdminCodingPanel").then((m) => ({ default: m.AdminCodingPanel }))
);
const AdminOverviewPanel = lazy(() =>
  import("../components/admin/AdminOverviewPanel").then((m) => ({ default: m.AdminOverviewPanel }))
);
const AdminQuizBankPanel = lazy(() =>
  import("../components/admin/AdminQuizBankPanel").then((m) => ({ default: m.AdminQuizBankPanel }))
);
const AdminPracticalBankPanel = lazy(() =>
  import("../components/admin/AdminPracticalBankPanel").then((m) => ({
    default: m.AdminPracticalBankPanel,
  }))
);
const AdminReportsPanel = lazy(() =>
  import("../components/admin/AdminReportsPanel").then((m) => ({ default: m.AdminReportsPanel }))
);
const AdminResourcesPanel = lazy(() =>
  import("../components/admin/AdminResourcesPanel").then((m) => ({
    default: m.AdminResourcesPanel,
  }))
);
const AdminSettingsPanel = lazy(() =>
  import("../components/admin/AdminSettingsPanel").then((m) => ({ default: m.AdminSettingsPanel }))
);
const AdminStudentProfileView = lazy(() =>
  import("../components/admin/AdminStudentProfileView").then((m) => ({
    default: m.AdminStudentProfileView,
  }))
);
const AdminSupportPanel = lazy(() =>
  import("../components/admin/AdminSupportPanel").then((m) => ({ default: m.AdminSupportPanel }))
);

const ADMIN_SIDEBAR_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard, requiredAny: ["analytics:read"] },
  { id: "students", label: "Student Management", icon: Users, requiredAny: ["students:read"] },
  { id: "support", label: "Support & Contact", icon: LifeBuoy, requiredAny: ["support:read", "support:write"] },
  { id: "careers", label: "Career Management", icon: Briefcase, requiredAny: ["content:read", "content:write"] },
  { id: "skills", label: "Skill Management", icon: Layers, requiredAny: ["content:read", "content:write"] },
  { id: "assessments", label: "Assessment Management", icon: ClipboardList, requiredAny: ["assessments:read", "assessments:write"] },
  { id: "resources", label: "Learning Resources", icon: BookOpen, requiredAny: ["content:read", "content:write"] },
  { id: "catalogs", label: "Branch & Exam Catalog", icon: GitBranch, requiredAny: ["content:read"] },
  { id: "reports", label: "Reports & Analytics", icon: BarChart3, requiredAny: ["analytics:read"] },
  { id: "monitoring", label: "AI & System Health", icon: Activity, requiredAny: ["analytics:read"] },
  { id: "audit", label: "Audit Logs", icon: ShieldCheck, requiredAny: ["audit:read"] },
  { id: "settings", label: "Settings", icon: Settings, requiredAny: [] },
];

export function AdminDashboard({ navigate }) {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState("dashboard");
  const [assessmentSubTab, setAssessmentSubTab] = useState("written"); // written | coding
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const userPerms = useMemo(() => {
    if (Array.isArray(user?.permissions) && user.permissions.length > 0) {
      return new Set(user.permissions);
    }
    return new Set([
      "students:read",
      "students:write",
      "content:read",
      "content:write",
      "assessments:read",
      "assessments:write",
      "support:read",
      "support:write",
      "analytics:read",
      "audit:read",
      "admin:manage",
    ]);
  }, [user]);

  const can = useCallback((perm) => userPerms.has(perm), [userPerms]);

  const visibleSidebarItems = useMemo(
    () =>
      ADMIN_SIDEBAR_ITEMS.filter(
        (item) =>
          !item.requiredAny.length || item.requiredAny.some((perm) => userPerms.has(perm))
      ),
    [userPerms]
  );

  useEffect(() => {
    if (visibleSidebarItems.length > 0 && !visibleSidebarItems.some((i) => i.id === activeTab)) {
      setActiveTab(visibleSidebarItems[0].id);
    }
  }, [visibleSidebarItems, activeTab]);

  const [stats, setStats] = useState({
    total_registered_students: 0,
    active_students: 0,
    inactive_students: 0,
    total_career_goals: 0,
    total_assessments: 0,
    completed_roadmaps: 0,
    completed_learning_roadmaps: 0,
    daily_assessment_completions: 0,
    coding_assessment_attempts: 0,
    coding_pass_rate: 0,
    open_support_tickets: 0,
    ai_agent_executions: 0,
    ai_fallback_rate: 0,
    total_careers: 0,
    total_skills: 0,
    total_resources: 0,
    department_breakdown: [],
    graduation_year_breakdown: [],
  });
  const [analytics, setAnalytics] = useState(null);

  const [students, setStudents] = useState([]);
  const [selectedStudent, setSelectedStudent] = useState(null);
  const [editingStudent, setEditingStudent] = useState(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [gradYearFilter, setGradYearFilter] = useState("");
  const [careerSearch, setCareerSearch] = useState("");
  const [skillSearch, setSkillSearch] = useState("");
  const [assessmentSearch, setAssessmentSearch] = useState("");

  const [careers, setCareers] = useState([]);
  const [skills, setSkills] = useState([]);
  const [careerSkills, setCareerSkills] = useState([]);
  const [assessments, setAssessments] = useState([]);
  const [profileStudentId, setProfileStudentId] = useState(null);

  const [careerForm, setCareerForm] = useState({ title: "", industry: "", description: "" });
  const [careerSkillForm, setCareerSkillForm] = useState({
    career_id: "",
    skill_id: "",
    importance: 3,
    required_level: 3,
  });
  const [skillForm, setSkillForm] = useState({ name: "", category: "", description: "" });
  const [assessmentForm, setAssessmentForm] = useState({
    title: "",
    description: "",
    career_id: "",
  });
  const [questionForm, setQuestionForm] = useState({
    assessment_id: "",
    question: "",
    options: "",
    correct_answer: "",
  });

  const showNotice = useCallback((msg) => {
    setNotice(msg);
    window.setTimeout(() => setNotice(""), 3500);
  }, []);

  const loadedSectionsRef = useRef(new Set());

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const tasks = [];
      if (can("analytics:read")) {
        tasks.push(
          adminApi.getDashboardStats().then((res) => res && setStats(res))
        );
        // Fetch detailed overview charts in background without blocking critical paint
        adminApi.getAnalyticsOverview().then((res) => setAnalytics(res)).catch(() => null);
      }
      if (can("students:read")) {
        tasks.push(
          adminApi.listStudents().then((studList) => {
            setStudents(studList || []);
            if (studList?.length) {
              setSelectedStudent((prev) => prev || studList[0]);
            }
          })
        );
      }
      await Promise.all(tasks);
    } catch (err) {
      setError(err.message || "Unable to load admin data.");
    } finally {
      setLoading(false);
    }
  }, [can]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    const needsCatalogs =
      activeTab === "careers" || activeTab === "skills" || activeTab === "resources";
    if (
      needsCatalogs &&
      !loadedSectionsRef.current.has("catalogs") &&
      (can("content:read") || can("content:write") || can("assessments:read"))
    ) {
      loadedSectionsRef.current.add("catalogs");
      Promise.all([
        adminApi.listCareers().then((list) => setCareers(list || [])),
        adminApi.listSkills().then((list) => setSkills(list || [])),
        adminApi.listCareerSkills().then((list) => setCareerSkills(list || [])).catch(() => []),
      ]).catch(() => {
        loadedSectionsRef.current.delete("catalogs");
      });
    }
    if (
      activeTab === "assessments" &&
      !loadedSectionsRef.current.has("assessments") &&
      (can("assessments:read") || can("assessments:write"))
    ) {
      loadedSectionsRef.current.add("assessments");
      adminApi
        .listAssessments()
        .then((list) => setAssessments(list || []))
        .catch(() => {
          loadedSectionsRef.current.delete("assessments");
        });
    }
  }, [activeTab, can]);

  const refreshStudentsAndStats = async () => {
    const [statsRes, studList] = await Promise.all([
      adminApi.getDashboardStats(),
      adminApi.listStudents({
        search: searchQuery || undefined,
        department: departmentFilter || undefined,
        graduation_year: gradYearFilter || undefined,
      }),
    ]);
    if (statsRes) setStats(statsRes);
    setStudents(studList || []);
  };

  const handleFilterStudents = async (event) => {
    event?.preventDefault();
    setError("");
    try {
      const filtered = await adminApi.listStudents({
        search: searchQuery.trim() || undefined,
        department: departmentFilter || undefined,
        graduation_year: gradYearFilter || undefined,
      });
      setStudents(filtered || []);
    } catch (err) {
      setError(err.message || "Unable to filter students.");
    }
  };

  const departments = useMemo(() => {
    const set = new Set();
    students.forEach((s) => {
      if (s.profile?.department) set.add(s.profile.department);
    });
    return Array.from(set).sort();
  }, [students]);

  const gradYears = useMemo(() => {
    const set = new Set();
    students.forEach((s) => {
      if (s.profile?.graduation_year) set.add(s.profile.graduation_year);
    });
    return Array.from(set).sort();
  }, [students]);

  const handleToggleStudentStatus = async (student) => {
    setError("");
    try {
      const updated = await adminApi.updateStudentStatus(student.id, !student.is_active);
      setStudents((prev) => prev.map((s) => (s.id === student.id ? updated : s)));
      if (selectedStudent?.id === student.id) setSelectedStudent(updated);
      const statsRes = await adminApi.getDashboardStats();
      if (statsRes) setStats(statsRes);
      showNotice(
        `${updated.full_name} is now ${updated.is_active ? "Active" : "Inactive"}.`
      );
    } catch (err) {
      setError(err.message || "Failed to update account status.");
    }
  };

  const handleSaveStudentEdit = async (event) => {
    event.preventDefault();
    if (!editingStudent) return;
    try {
      const updated = await adminApi.updateStudent(editingStudent.id, {
        full_name: editingStudent.full_name,
        phone_number: editingStudent.phone_number || null,
        college_name: editingStudent.college_name || null,
        university: editingStudent.university || null,
        degree: editingStudent.degree || null,
        department: editingStudent.department || null,
        academic_year: editingStudent.academic_year || null,
        graduation_year: editingStudent.graduation_year
          ? Number(editingStudent.graduation_year)
          : null,
        cgpa: editingStudent.cgpa !== "" ? Number(editingStudent.cgpa) : null,
        career_goal: editingStudent.career_goal || null,
        target_job_role: editingStudent.target_job_role || null,
      });
      setStudents((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      if (selectedStudent?.id === updated.id) setSelectedStudent(updated);
      setEditingStudent(null);
      await refreshStudentsAndStats();
      showNotice("Student record updated.");
    } catch (err) {
      setError(err.message || "Failed to update student.");
    }
  };

  const handleCreateCareer = async (event) => {
    event.preventDefault();
    if (!careerForm.title.trim()) return;
    try {
      const created = await adminApi.createCareer({
        title: careerForm.title.trim(),
        industry: careerForm.industry.trim() || null,
        description: careerForm.description.trim() || null,
      });
      setCareers((prev) => [...prev, created]);
      setCareerForm({ title: "", industry: "", description: "" });
      showNotice("Career added.");
    } catch (err) {
      setError(err.message || "Failed to create career.");
    }
  };

  const handleDeleteCareer = async (id) => {
    if (!window.confirm("Delete this career entry?")) return;
    try {
      await adminApi.deleteCareer(id);
      setCareers((prev) => prev.filter((c) => c.id !== id));
      setCareerSkills((prev) => prev.filter((cs) => cs.career_id !== id));
      showNotice("Career removed.");
    } catch (err) {
      setError(err.message || "Failed to delete career.");
    }
  };

  const handleLinkCareerSkill = async (event) => {
    event.preventDefault();
    if (!careerSkillForm.career_id || !careerSkillForm.skill_id) return;
    setError("");
    try {
      const saved = await adminApi.createCareerSkill({
        career_id: Number(careerSkillForm.career_id),
        skill_id: Number(careerSkillForm.skill_id),
        importance: Number(careerSkillForm.importance || 3),
        required_level: Number(careerSkillForm.required_level || 3),
      });
      setCareerSkills((prev) => {
        const filtered = prev.filter((item) => item.id !== saved.id);
        return [...filtered, saved];
      });
      setCareerSkillForm({ career_id: careerSkillForm.career_id, skill_id: "", importance: 3, required_level: 3 });
      showNotice(`Linked skill "${saved.skill_name}" to "${saved.career_title}".`);
    } catch (err) {
      setError(err.message || "Failed to link skill to career.");
    }
  };

  const handleDeleteCareerSkill = async (mappingId) => {
    if (!window.confirm("Remove this skill requirement from the career?")) return;
    try {
      await adminApi.deleteCareerSkill(mappingId);
      setCareerSkills((prev) => prev.filter((item) => item.id !== mappingId));
      showNotice("Career-skill mapping removed.");
    } catch (err) {
      setError(err.message || "Failed to remove career-skill mapping.");
    }
  };

  const handleCreateSkill = async (event) => {
    event.preventDefault();
    if (!skillForm.name.trim()) return;
    try {
      const created = await adminApi.createSkill({
        name: skillForm.name.trim(),
        category: skillForm.category.trim() || null,
        description: skillForm.description.trim() || null,
      });
      setSkills((prev) => [...prev, created]);
      setSkillForm({ name: "", category: "", description: "" });
      showNotice("Skill added.");
    } catch (err) {
      setError(err.message || "Failed to create skill.");
    }
  };

  const handleDeleteSkill = async (id) => {
    if (!window.confirm("Delete this skill from the catalog?")) return;
    try {
      await adminApi.deleteSkill(id);
      setSkills((prev) => prev.filter((s) => s.id !== id));
      showNotice("Skill removed.");
    } catch (err) {
      setError(err.message || "Failed to delete skill.");
    }
  };

  const handleCreateAssessment = async (event) => {
    event.preventDefault();
    if (!assessmentForm.title.trim()) return;
    try {
      const created = await adminApi.createAssessment({
        title: assessmentForm.title.trim(),
        description: assessmentForm.description.trim() || null,
        career_id: assessmentForm.career_id ? Number(assessmentForm.career_id) : null,
      });
      setAssessments((prev) => [created, ...prev]);
      setAssessmentForm({ title: "", description: "", career_id: "" });
      showNotice("Assessment created.");
    } catch (err) {
      setError(err.message || "Failed to create assessment.");
    }
  };

  const handleAddQuestion = async (event) => {
    event.preventDefault();
    if (!questionForm.assessment_id || !questionForm.question.trim()) return;
    try {
      const opts = questionForm.options
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      await adminApi.addQuestion(Number(questionForm.assessment_id), {
        question: questionForm.question.trim(),
        options: opts,
        correct_answer: questionForm.correct_answer.trim() || null,
      });
      setQuestionForm({
        assessment_id: questionForm.assessment_id,
        question: "",
        options: "",
        correct_answer: "",
      });
      showNotice("Question added to assessment.");
    } catch (err) {
      setError(err.message || "Failed to add question.");
    }
  };

  const handleDeleteAssessment = async (id) => {
    if (!window.confirm("Delete this written assessment and its questions?")) return;
    try {
      await adminApi.deleteAssessment(id);
      setAssessments((prev) => prev.filter((a) => a.id !== id));
      showNotice("Assessment deleted.");
    } catch (err) {
      setError(err.message || "Failed to delete assessment.");
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/admin-login");
  };

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-navy-950/40 backdrop-blur-[1px] transition-opacity"
          onClick={() => setSidebarOpen(false)}
        />
      )}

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

          <nav className="flex-1 p-3 space-y-1 overflow-y-auto" aria-label="Admin Sidebar">
            {visibleSidebarItems.map((item) => {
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
                      ? "bg-navy-900 text-white font-semibold"
                      : "text-slate-600 hover:bg-slate-100 hover:text-navy-900"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? "text-cyan-300" : "text-slate-400"}`} />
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
              {ADMIN_SIDEBAR_ITEMS.find((i) => i.id === activeTab)?.label || "Admin Dashboard"}
            </h1>
          </div>

          <div className="flex items-center gap-3">
            <ProfileMenuButton
              name={user?.full_name}
              subtitle={user?.admin_role ? `Admin (${user.admin_role})` : "Administrator"}
              email={user?.email}
              role="admin"
              onOpenDashboard={() => setActiveTab(visibleSidebarItems[0]?.id || "dashboard")}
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
              Loading admin console...
            </div>
          ) : (
            <ErrorBoundary resetKey={activeTab}>
              <Suspense
                fallback={
                  <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                    Loading module...
                  </div>
                }
              >
              {activeTab === "dashboard" && (
                <AdminOverviewPanel
                  stats={stats}
                  analytics={analytics}
                  students={students}
                  canViewStudents={can("students:read")}
                  onNavigateTab={setActiveTab}
                />
              )}

              {activeTab === "students" && (
                <div className="space-y-6">
                  <form
                    onSubmit={handleFilterStudents}
                    className="rounded-2xl border border-slate-200 bg-white p-4 grid gap-3 sm:grid-cols-4"
                  >
                    <div className="relative sm:col-span-2">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        placeholder="Search by name, email, college, phone..."
                        className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-sm"
                      />
                    </div>
                    <select
                      value={departmentFilter}
                      onChange={(e) => setDepartmentFilter(e.target.value)}
                      className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                    >
                      <option value="">All Departments</option>
                      {departments.map((d) => (
                        <option key={d} value={d}>
                          {d}
                        </option>
                      ))}
                    </select>
                    <div className="flex gap-2">
                      <select
                        value={gradYearFilter}
                        onChange={(e) => setGradYearFilter(e.target.value)}
                        className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                      >
                        <option value="">All Years</option>
                        {gradYears.map((y) => (
                          <option key={y} value={y}>
                            {y}
                          </option>
                        ))}
                      </select>
                      <button
                        type="submit"
                        className="rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                      >
                        Filter
                      </button>
                    </div>
                  </form>

                  {editingStudent && (
                    <form
                      onSubmit={handleSaveStudentEdit}
                      className="rounded-2xl border border-royal-200 bg-white p-6 space-y-4 shadow-soft"
                    >
                      <div className="flex items-center justify-between">
                        <h3 className="font-display text-base font-bold text-navy-900">
                          Edit Student: {editingStudent.email}
                        </h3>
                        <button
                          type="button"
                          onClick={() => setEditingStudent(null)}
                          className="text-xs font-semibold text-slate-500 hover:text-navy-900"
                        >
                          Cancel
                        </button>
                      </div>
                      <div className="grid gap-3 sm:grid-cols-3">
                        <input
                          type="text"
                          placeholder="Full Name"
                          value={editingStudent.full_name}
                          onChange={(e) =>
                            setEditingStudent({ ...editingStudent, full_name: e.target.value })
                          }
                          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <input
                          type="text"
                          placeholder="Phone"
                          value={editingStudent.phone_number}
                          onChange={(e) =>
                            setEditingStudent({ ...editingStudent, phone_number: e.target.value })
                          }
                          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <input
                          type="text"
                          placeholder="Department"
                          value={editingStudent.department}
                          onChange={(e) =>
                            setEditingStudent({ ...editingStudent, department: e.target.value })
                          }
                          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <input
                          type="text"
                          placeholder="College Name"
                          value={editingStudent.college_name}
                          onChange={(e) =>
                            setEditingStudent({ ...editingStudent, college_name: e.target.value })
                          }
                          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <input
                          type="number"
                          placeholder="Graduation Year"
                          value={editingStudent.graduation_year}
                          onChange={(e) =>
                            setEditingStudent({
                              ...editingStudent,
                              graduation_year: e.target.value,
                            })
                          }
                          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <input
                          type="text"
                          placeholder="Target Job Role"
                          value={editingStudent.target_job_role}
                          onChange={(e) =>
                            setEditingStudent({
                              ...editingStudent,
                              target_job_role: e.target.value,
                            })
                          }
                          className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                      </div>
                      <button
                        type="submit"
                        className="rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700"
                      >
                        Save Student Updates
                      </button>
                    </form>
                  )}

                  <div className="rounded-2xl border border-slate-200 bg-white p-6 overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                          <th className="py-2 pr-4">Student</th>
                          <th className="py-2 pr-4">Academic</th>
                          <th className="py-2 pr-4">CGPA</th>
                          <th className="py-2 pr-4">Status</th>
                          <th className="py-2 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {students.length === 0 ? (
                          <tr>
                            <td colSpan={5} className="py-6 text-center text-slate-500">
                              No matching students found.
                            </td>
                          </tr>
                        ) : (
                          students.map((s) => (
                            <tr key={s.id} className="border-b border-slate-100">
                              <td className="py-3 pr-4">
                                <p className="font-semibold text-navy-900">{s.full_name}</p>
                                <p className="text-xs text-slate-500">{s.email}</p>
                              </td>
                              <td className="py-3 pr-4 text-xs text-slate-600">
                                <p>{s.profile?.college_name || "—"}</p>
                                <p>
                                  {[s.profile?.degree, s.profile?.department, s.profile?.graduation_year]
                                    .filter(Boolean)
                                    .join(" • ") || "—"}
                                </p>
                              </td>
                              <td className="py-3 pr-4 text-slate-700">
                                {s.profile?.cgpa ?? "—"}
                              </td>
                              <td className="py-3 pr-4">
                                <button
                                  type="button"
                                  onClick={() => handleToggleStudentStatus(s)}
                                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                                    s.is_active
                                      ? "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                                      : "bg-rose-50 text-rose-700 hover:bg-rose-100"
                                  }`}
                                >
                                  {s.is_active ? "Active (Deactivate)" : "Inactive (Activate)"}
                                </button>
                              </td>
                              <td className="py-3 text-right space-x-2">
                                <button
                                  type="button"
                                  onClick={() => {
                                    setSelectedStudent(s);
                                    setProfileStudentId((prev) => (prev === s.id ? null : s.id));
                                  }}
                                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                                >
                                  <Eye className="h-3.5 w-3.5" />
                                  {profileStudentId === s.id ? "Hide Profile" : "Profile"}
                                </button>
                                <button
                                  type="button"
                                  onClick={() =>
                                    setEditingStudent({
                                      id: s.id,
                                      email: s.email,
                                      full_name: s.full_name,
                                      phone_number: s.phone_number || "",
                                      college_name: s.profile?.college_name || "",
                                      university: s.profile?.university || "",
                                      degree: s.profile?.degree || "",
                                      department: s.profile?.department || "",
                                      academic_year: s.profile?.academic_year || "",
                                      graduation_year: s.profile?.graduation_year
                                        ? String(s.profile.graduation_year)
                                        : "",
                                      cgpa:
                                        s.profile?.cgpa !== null && s.profile?.cgpa !== undefined
                                          ? String(s.profile.cgpa)
                                          : "",
                                      career_goal: s.profile?.career_goal || "",
                                      target_job_role: s.profile?.target_job_role || "",
                                    })
                                  }
                                  className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-royal-50 px-2.5 py-1 text-xs font-medium text-royal-700 hover:bg-royal-100"
                                >
                                  <Edit3 className="h-3.5 w-3.5" />
                                  Edit
                                </button>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>

                  {profileStudentId && (
                    <AdminStudentProfileView
                      studentId={profileStudentId}
                      onClose={() => setProfileStudentId(null)}
                      onError={setError}
                    />
                  )}
                </div>
              )}

              {activeTab === "careers" && (
                <div className="space-y-6">
                <div className="grid gap-6 lg:grid-cols-12">
                  <form
                    onSubmit={handleCreateCareer}
                    className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-4 h-fit"
                  >
                    <h2 className="font-display text-base font-bold text-navy-900">Add Career</h2>
                    <input
                      type="text"
                      placeholder="Career Title"
                      value={careerForm.title}
                      onChange={(e) => setCareerForm({ ...careerForm, title: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <input
                      type="text"
                      placeholder="Industry"
                      value={careerForm.industry}
                      onChange={(e) => setCareerForm({ ...careerForm, industry: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <textarea
                      rows={3}
                      placeholder="Description"
                      value={careerForm.description}
                      onChange={(e) =>
                        setCareerForm({ ...careerForm, description: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                    >
                      <Plus className="h-4 w-4" />
                      Add Career
                    </button>
                  </form>

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="font-display text-base font-bold text-navy-900">
                        Careers ({careers.length})
                      </h2>
                      <input
                        type="text"
                        placeholder="Search careers..."
                        value={careerSearch}
                        onChange={(e) => setCareerSearch(e.target.value)}
                        className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                      />
                    </div>
                    <ul className="space-y-2.5">
                      {careers
                        .filter(
                          (c) =>
                            !careerSearch.trim() ||
                            c.title.toLowerCase().includes(careerSearch.trim().toLowerCase()) ||
                            (c.industry || "").toLowerCase().includes(careerSearch.trim().toLowerCase())
                        )
                        .map((item) => (
                        <li
                          key={item.id}
                          className="flex items-start justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <div>
                            <p className="text-sm font-bold text-navy-900">{item.title}</p>
                            {item.description && (
                              <p className="mt-1 text-xs text-slate-600">{item.description}</p>
                            )}
                          </div>
                          <button
                            type="button"
                            onClick={() => handleDeleteCareer(item.id)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            aria-label="Delete career"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                {/* Central Career-to-Skill Mappings */}
                <div className="grid gap-6 lg:grid-cols-12">
                  <form
                    onSubmit={handleLinkCareerSkill}
                    className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-3 h-fit"
                  >
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Map Existing Skill to Career
                    </h2>
                    <p className="text-xs text-slate-500">
                      Careers reference standardized skills from the central skill catalog to prevent duplicates.
                    </p>
                    <select
                      value={careerSkillForm.career_id}
                      onChange={(e) => setCareerSkillForm({ ...careerSkillForm, career_id: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                      required
                    >
                      <option value="">Select Career</option>
                      {careers.map((c) => (
                        <option key={c.id} value={c.id}>{c.title}</option>
                      ))}
                    </select>
                    <select
                      value={careerSkillForm.skill_id}
                      onChange={(e) => setCareerSkillForm({ ...careerSkillForm, skill_id: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                      required
                    >
                      <option value="">Select Central Skill</option>
                      {skills.map((sk) => (
                        <option key={sk.id} value={sk.id}>
                          {sk.name}{sk.category ? ` (${sk.category})` : ""}
                        </option>
                      ))}
                    </select>
                    <div className="grid grid-cols-2 gap-3 text-xs">
                      <div>
                        <label className="block font-semibold text-slate-600 mb-1">Importance (1-5)</label>
                        <input
                          type="number"
                          min={1}
                          max={5}
                          value={careerSkillForm.importance}
                          onChange={(e) => setCareerSkillForm({ ...careerSkillForm, importance: e.target.value })}
                          className="w-full rounded-xl border border-slate-200 px-3 py-1.5"
                        />
                      </div>
                      <div>
                        <label className="block font-semibold text-slate-600 mb-1">Required Level (1-5)</label>
                        <input
                          type="number"
                          min={1}
                          max={5}
                          value={careerSkillForm.required_level}
                          onChange={(e) => setCareerSkillForm({ ...careerSkillForm, required_level: e.target.value })}
                          className="w-full rounded-xl border border-slate-200 px-3 py-1.5"
                        />
                      </div>
                    </div>
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700"
                    >
                      <Plus className="h-4 w-4" /> Link Skill to Career
                    </button>
                  </form>

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Career-Skill Mappings ({careerSkills.length})
                    </h2>
                    {careerSkills.length === 0 ? (
                      <p className="text-xs text-slate-500">No career-skill links configured yet.</p>
                    ) : (
                      <ul className="space-y-2 max-h-72 overflow-y-auto pr-1">
                        {careerSkills.map((cs) => (
                          <li key={cs.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs">
                            <div>
                              <span className="font-bold text-navy-900">{cs.career_title}</span>{" "}
                              <span className="text-slate-400">{"->"}</span>{" "}
                              <span className="font-semibold text-royal-700">{cs.skill_name}</span>
                              <p className="text-[11px] text-slate-500">
                                Importance: {cs.importance}/5 · Target Level: {cs.required_level}/5
                              </p>
                            </div>
                            <button
                              type="button"
                              onClick={() => handleDeleteCareerSkill(cs.id)}
                              className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                              aria-label="Remove mapping"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
                </div>
              )}

              {activeTab === "skills" && (
                <div className="grid gap-6 lg:grid-cols-12">
                  <form
                    onSubmit={handleCreateSkill}
                    className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-4 h-fit"
                  >
                    <h2 className="font-display text-base font-bold text-navy-900">Add Skill</h2>
                    <input
                      type="text"
                      placeholder="Skill Name"
                      value={skillForm.name}
                      onChange={(e) => setSkillForm({ ...skillForm, name: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <input
                      type="text"
                      placeholder="Category"
                      value={skillForm.category}
                      onChange={(e) => setSkillForm({ ...skillForm, category: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <textarea
                      rows={3}
                      placeholder="Description"
                      value={skillForm.description}
                      onChange={(e) =>
                        setSkillForm({ ...skillForm, description: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                    >
                      <Plus className="h-4 w-4" />
                      Add Skill
                    </button>
                  </form>

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="font-display text-base font-bold text-navy-900">
                        Skill Catalog ({skills.length})
                      </h2>
                      <input
                        type="text"
                        placeholder="Search skills..."
                        value={skillSearch}
                        onChange={(e) => setSkillSearch(e.target.value)}
                        className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                      />
                    </div>
                    <ul className="space-y-2.5">
                      {skills
                        .filter(
                          (s) =>
                            !skillSearch.trim() ||
                            s.name.toLowerCase().includes(skillSearch.trim().toLowerCase()) ||
                            (s.category || "").toLowerCase().includes(skillSearch.trim().toLowerCase())
                        )
                        .map((item) => (
                        <li
                          key={item.id}
                          className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <div>
                            <p className="text-sm font-bold text-navy-900">{item.name}</p>
                            {item.category && (
                              <p className="text-xs text-slate-500">{item.category}</p>
                            )}
                          </div>
                          <button
                            type="button"
                            onClick={() => handleDeleteSkill(item.id)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            aria-label="Delete skill"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              {activeTab === "assessments" && (
                <div className="space-y-6">
                  <div className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-white p-1 text-xs">
                    {[
                      { id: "written", label: "Practical Assessments" },
                      { id: "practical_bank", label: "Practical Bank & AI Review" },
                      { id: "coding", label: "Coding Assessments" },
                      { id: "quiz_bank", label: "Daily Quiz Bank" },
                      { id: "results", label: "Results & Review" },
                    ].map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setAssessmentSubTab(tab.id)}
                        className={`rounded-lg px-4 py-2 font-semibold ${
                          assessmentSubTab === tab.id
                            ? "bg-navy-900 text-white"
                            : "text-slate-600 hover:text-navy-900"
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>

                  {assessmentSubTab === "practical_bank" ? (
                    <AdminPracticalBankPanel
                      canWrite={can("assessments:write")}
                      onNotify={showNotice}
                      onError={setError}
                    />
                  ) : assessmentSubTab === "coding" ? (
                    <AdminCodingPanel onNotify={showNotice} onError={setError} />
                  ) : assessmentSubTab === "quiz_bank" ? (
                    <AdminQuizBankPanel
                      canWrite={can("assessments:write")}
                      onNotify={showNotice}
                      onError={setError}
                    />
                  ) : assessmentSubTab === "results" ? (
                    <AdminAssessmentResultsPanel onError={setError} />
                  ) : (
                    <div className="grid gap-6 lg:grid-cols-12">
                  <div className="lg:col-span-5 space-y-6">
                    <form
                      onSubmit={handleCreateAssessment}
                      className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
                    >
                      <h2 className="font-display text-base font-bold text-navy-900">
                        Create Assessment
                      </h2>
                      <input
                        type="text"
                        placeholder="Assessment Title"
                        value={assessmentForm.title}
                        onChange={(e) =>
                          setAssessmentForm({ ...assessmentForm, title: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                      />
                      <select
                        value={assessmentForm.career_id}
                        onChange={(e) =>
                          setAssessmentForm({ ...assessmentForm, career_id: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm"
                      >
                        <option value="">Optional Career Link</option>
                        {careers.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.title}
                          </option>
                        ))}
                      </select>
                      <textarea
                        rows={2}
                        placeholder="Description"
                        value={assessmentForm.description}
                        onChange={(e) =>
                          setAssessmentForm({ ...assessmentForm, description: e.target.value })
                        }
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                      />
                      <button
                        type="submit"
                        className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                      >
                        <Plus className="h-4 w-4" />
                        Create Assessment
                      </button>
                    </form>

                    {assessments.length > 0 && (
                      <form
                        onSubmit={handleAddQuestion}
                        className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3"
                      >
                        <h3 className="font-display text-sm font-bold text-navy-900">
                          Add Question
                        </h3>
                        <select
                          value={questionForm.assessment_id}
                          onChange={(e) =>
                            setQuestionForm({ ...questionForm, assessment_id: e.target.value })
                          }
                          className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                        >
                          <option value="">Select Assessment</option>
                          {assessments.map((a) => (
                            <option key={a.id} value={a.id}>
                              {a.title}
                            </option>
                          ))}
                        </select>
                        <input
                          type="text"
                          placeholder="Question text"
                          value={questionForm.question}
                          onChange={(e) =>
                            setQuestionForm({ ...questionForm, question: e.target.value })
                          }
                          className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <input
                          type="text"
                          placeholder="Options (comma-separated)"
                          value={questionForm.options}
                          onChange={(e) =>
                            setQuestionForm({ ...questionForm, options: e.target.value })
                          }
                          className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <input
                          type="text"
                          placeholder="Correct answer"
                          value={questionForm.correct_answer}
                          onChange={(e) =>
                            setQuestionForm({ ...questionForm, correct_answer: e.target.value })
                          }
                          className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                        />
                        <button
                          type="submit"
                          className="rounded-xl bg-royal-600 px-4 py-2 text-xs font-semibold text-white hover:bg-royal-700"
                        >
                          Add Question
                        </button>
                      </form>
                    )}
                  </div>

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="font-display text-base font-bold text-navy-900">
                        Assessments ({assessments.length})
                      </h2>
                      <input
                        type="text"
                        placeholder="Search assessments..."
                        value={assessmentSearch}
                        onChange={(e) => setAssessmentSearch(e.target.value)}
                        className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                      />
                    </div>
                    <ul className="space-y-2.5">
                      {assessments
                        .filter(
                          (a) =>
                            !assessmentSearch.trim() ||
                            a.title.toLowerCase().includes(assessmentSearch.trim().toLowerCase())
                        )
                        .map((item) => (
                        <li
                          key={item.id}
                          className="flex items-start justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <div>
                            <p className="text-sm font-bold text-navy-900">{item.title}</p>
                            {item.description && (
                              <p className="mt-1 text-xs text-slate-600">{item.description}</p>
                            )}
                          </div>
                          <button
                            type="button"
                            onClick={() => handleDeleteAssessment(item.id)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            aria-label="Delete assessment"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                    </div>
                  )}
                </div>
              )}

              {activeTab === "support" && (
                <AdminSupportPanel
                  canWrite={can("support:write")}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "resources" && (
                <AdminResourcesPanel
                  skills={skills}
                  canWrite={can("content:write")}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "catalogs" && (
                <AdminCatalogsPanel
                  canContentRead={can("content:read")}
                  canContentWrite={can("content:write")}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}

              {activeTab === "reports" && (
                <AdminReportsPanel onNotify={showNotice} onError={setError} />
              )}

              {activeTab === "monitoring" && <AdminAiHealthPanel onError={setError} />}

              {activeTab === "audit" && <AdminAuditLogsPanel onError={setError} />}

              {activeTab === "settings" && (
                <AdminSettingsPanel
                  user={user}
                  canManageAdmins={can("admin:manage")}
                  onLogout={handleLogout}
                  onNotify={showNotice}
                  onError={setError}
                />
              )}
              </Suspense>
            </ErrorBoundary>
          )}
        </main>
      </div>
    </div>
  );
}
