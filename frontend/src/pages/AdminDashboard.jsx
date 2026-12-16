import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  BookOpen,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  Edit3,
  Eye,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Search,
  Settings,
  Trash2,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { Logo } from "../components/Logo";
import { ProfileMenuButton } from "../components/ProfileMenuButton";
import { AdminCodingPanel } from "../components/admin/AdminCodingPanel";
import { useAuth } from "../context/AuthContext";
import { adminApi } from "../services/api";

const ADMIN_SIDEBAR_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "students", label: "Student Management", icon: Users },
  { id: "profiles", label: "Student Profiles", icon: UserCheck },
  { id: "careers", label: "Career Management", icon: Briefcase },
  { id: "skills", label: "Skill Management", icon: Layers },
  { id: "assessments", label: "Assessment Management", icon: ClipboardList },
  { id: "resources", label: "Learning Resources", icon: BookOpen },
  { id: "reports", label: "Reports and Analytics", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
];

export function AdminDashboard({ navigate }) {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState("dashboard");
  const [assessmentSubTab, setAssessmentSubTab] = useState("written"); // written | coding
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [stats, setStats] = useState({
    total_registered_students: 0,
    active_students: 0,
    inactive_students: 0,
    total_career_goals: 0,
    total_assessments: 0,
    completed_roadmaps: 0,
    total_careers: 0,
    total_skills: 0,
    total_resources: 0,
    department_breakdown: [],
    graduation_year_breakdown: [],
  });

  const [students, setStudents] = useState([]);
  const [selectedStudent, setSelectedStudent] = useState(null);
  const [editingStudent, setEditingStudent] = useState(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [gradYearFilter, setGradYearFilter] = useState("");

  const [careers, setCareers] = useState([]);
  const [skills, setSkills] = useState([]);
  const [assessments, setAssessments] = useState([]);
  const [resources, setResources] = useState([]);

  const [careerForm, setCareerForm] = useState({ title: "", industry: "", description: "" });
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
  const [resourceForm, setResourceForm] = useState({
    title: "",
    url: "",
    resource_type: "article",
    skill_id: "",
  });

  const showNotice = (msg) => {
    setNotice(msg);
    window.setTimeout(() => setNotice(""), 3500);
  };

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [statsRes, studList, carList, skillList, assessList, resList] = await Promise.all([
        adminApi.getDashboardStats(),
        adminApi.listStudents(),
        adminApi.listCareers(),
        adminApi.listSkills(),
        adminApi.listAssessments(),
        adminApi.listResources(),
      ]);
      if (statsRes) setStats(statsRes);
      setStudents(studList || []);
      if (studList?.length && !selectedStudent) {
        setSelectedStudent(studList[0]);
      }
      setCareers(carList || []);
      setSkills(skillList || []);
      setAssessments(assessList || []);
      setResources(resList || []);
    } catch (err) {
      setError(err.message || "Unable to load admin data.");
    } finally {
      setLoading(false);
    }
  }, [selectedStudent]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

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
    try {
      await adminApi.deleteCareer(id);
      setCareers((prev) => prev.filter((c) => c.id !== id));
      showNotice("Career removed.");
    } catch (err) {
      setError(err.message || "Failed to delete career.");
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
    try {
      await adminApi.deleteAssessment(id);
      setAssessments((prev) => prev.filter((a) => a.id !== id));
      showNotice("Assessment deleted.");
    } catch (err) {
      setError(err.message || "Failed to delete assessment.");
    }
  };

  const handleCreateResource = async (event) => {
    event.preventDefault();
    if (!resourceForm.title.trim() || !resourceForm.url.trim()) return;
    try {
      const created = await adminApi.createResource({
        title: resourceForm.title.trim(),
        url: resourceForm.url.trim(),
        resource_type: resourceForm.resource_type,
        skill_id: resourceForm.skill_id ? Number(resourceForm.skill_id) : undefined,
      });
      setResources((prev) => [created, ...prev]);
      setResourceForm({ title: "", url: "", resource_type: "article", skill_id: "" });
      showNotice("Learning resource added.");
    } catch (err) {
      setError(err.message || "Failed to add learning resource.");
    }
  };

  const handleDeleteResource = async (id) => {
    try {
      await adminApi.deleteResource(id);
      setResources((prev) => prev.filter((r) => r.id !== id));
      showNotice("Learning resource deleted.");
    } catch (err) {
      setError(err.message || "Failed to delete resource.");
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
            {ADMIN_SIDEBAR_ITEMS.map((item) => {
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
              subtitle="Administrator"
              email={user?.email}
              role="admin"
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
              Loading admin console...
            </div>
          ) : (
            <>
              {activeTab === "dashboard" && (
                <div className="space-y-6">
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Total Registered Students</p>
                      <p className="mt-2 font-display text-2xl font-bold text-navy-900">
                        {stats.total_registered_students}
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Active Students</p>
                      <p className="mt-2 font-display text-2xl font-bold text-emerald-600">
                        {stats.active_students}
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Total Career Goals</p>
                      <p className="mt-2 font-display text-2xl font-bold text-royal-600">
                        {stats.total_career_goals}
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Total Assessments</p>
                      <p className="mt-2 font-display text-2xl font-bold text-purple-600">
                        {stats.total_assessments}
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-200 bg-white p-5">
                      <p className="text-xs font-medium text-slate-500">Completed Roadmaps</p>
                      <p className="mt-2 font-display text-2xl font-bold text-cyan-600">
                        {stats.completed_roadmaps}
                      </p>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Recent Registered Students
                    </h2>
                    <div className="mt-4 overflow-x-auto">
                      <table className="w-full text-left text-sm">
                        <thead>
                          <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                            <th className="py-2 pr-4">Name</th>
                            <th className="py-2 pr-4">Email</th>
                            <th className="py-2 pr-4">Department</th>
                            <th className="py-2 pr-4">Grad Year</th>
                            <th className="py-2">Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {students.slice(0, 6).map((s) => (
                            <tr key={s.id} className="border-b border-slate-100">
                              <td className="py-2.5 pr-4 font-medium text-navy-900">{s.full_name}</td>
                              <td className="py-2.5 pr-4 text-slate-600">{s.email}</td>
                              <td className="py-2.5 pr-4 text-slate-600">
                                {s.profile?.department || "—"}
                              </td>
                              <td className="py-2.5 pr-4 text-slate-600">
                                {s.profile?.graduation_year || "—"}
                              </td>
                              <td className="py-2.5">
                                <span
                                  className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                    s.is_active
                                      ? "bg-emerald-50 text-emerald-700"
                                      : "bg-rose-50 text-rose-700"
                                  }`}
                                >
                                  {s.is_active ? "Active" : "Inactive"}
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
                                    setActiveTab("profiles");
                                  }}
                                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                                >
                                  <Eye className="h-3.5 w-3.5" />
                                  Profile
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
                </div>
              )}

              {activeTab === "profiles" && (
                <div className="grid gap-6 lg:grid-cols-12">
                  <div className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-5">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Students ({students.length})
                    </h2>
                    <ul className="mt-3 space-y-1.5 max-h-[480px] overflow-y-auto">
                      {students.map((s) => (
                        <li key={s.id}>
                          <button
                            type="button"
                            onClick={() => setSelectedStudent(s)}
                            className={`w-full rounded-xl px-3.5 py-2.5 text-left text-sm transition-colors ${
                              selectedStudent?.id === s.id
                                ? "bg-royal-50 text-royal-700 font-semibold"
                                : "hover:bg-slate-50 text-slate-700"
                            }`}
                          >
                            <p>{s.full_name}</p>
                            <p className="text-xs text-slate-500">{s.email}</p>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="lg:col-span-8 rounded-2xl border border-slate-200 bg-white p-6">
                    {!selectedStudent ? (
                      <p className="text-sm text-slate-500">Select a student to view profile.</p>
                    ) : (
                      <div className="space-y-4">
                        <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                          <div>
                            <h2 className="font-display text-xl font-bold text-navy-900">
                              {selectedStudent.full_name}
                            </h2>
                            <p className="text-xs text-slate-500">
                              {selectedStudent.email} &bull; {selectedStudent.phone_number || "No phone"}
                            </p>
                          </div>
                          <span
                            className={`rounded-full px-3 py-1 text-xs font-semibold ${
                              selectedStudent.is_active
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-rose-50 text-rose-700"
                            }`}
                          >
                            {selectedStudent.is_active ? "Active" : "Inactive"}
                          </span>
                        </div>

                        <dl className="grid gap-4 sm:grid-cols-2 text-sm">
                          <div>
                            <dt className="text-xs text-slate-500">College Name</dt>
                            <dd className="font-medium text-navy-900">
                              {selectedStudent.profile?.college_name || "—"}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-xs text-slate-500">University</dt>
                            <dd className="font-medium text-navy-900">
                              {selectedStudent.profile?.university || "—"}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-xs text-slate-500">Degree &amp; Department</dt>
                            <dd className="font-medium text-navy-900">
                              {[selectedStudent.profile?.degree, selectedStudent.profile?.department]
                                .filter(Boolean)
                                .join(" • ") || "—"}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-xs text-slate-500">Academic / Grad Year</dt>
                            <dd className="font-medium text-navy-900">
                              {[
                                selectedStudent.profile?.academic_year,
                                selectedStudent.profile?.graduation_year,
                              ]
                                .filter(Boolean)
                                .join(" • ") || "—"}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-xs text-slate-500">CGPA</dt>
                            <dd className="font-medium text-navy-900">
                              {selectedStudent.profile?.cgpa ?? "—"}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-xs text-slate-500">Target Job Role / Goal</dt>
                            <dd className="font-medium text-navy-900">
                              {selectedStudent.profile?.target_job_role ||
                                selectedStudent.profile?.career_goal ||
                                "—"}
                            </dd>
                          </div>
                          <div className="sm:col-span-2">
                            <dt className="text-xs text-slate-500">Technical Skills</dt>
                            <dd className="font-medium text-navy-900">
                              {selectedStudent.profile?.technical_skills || "—"}
                            </dd>
                          </div>
                          <div className="sm:col-span-2">
                            <dt className="text-xs text-slate-500">Non-Technical Skills</dt>
                            <dd className="font-medium text-navy-900">
                              {selectedStudent.profile?.non_technical_skills || "—"}
                            </dd>
                          </div>
                        </dl>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {activeTab === "careers" && (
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

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Careers ({careers.length})
                    </h2>
                    <ul className="mt-4 space-y-2.5">
                      {careers.map((item) => (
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

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Skill Catalog ({skills.length})
                    </h2>
                    <ul className="mt-4 space-y-2.5">
                      {skills.map((item) => (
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
                  <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 text-xs">
                    <button
                      type="button"
                      onClick={() => setAssessmentSubTab("written")}
                      className={`rounded-lg px-4 py-2 font-semibold ${
                        assessmentSubTab === "written"
                          ? "bg-navy-900 text-white"
                          : "text-slate-600 hover:text-navy-900"
                      }`}
                    >
                      Written Assessments
                    </button>
                    <button
                      type="button"
                      onClick={() => setAssessmentSubTab("coding")}
                      className={`rounded-lg px-4 py-2 font-semibold ${
                        assessmentSubTab === "coding"
                          ? "bg-navy-900 text-white"
                          : "text-slate-600 hover:text-navy-900"
                      }`}
                    >
                      Coding IDE Questions &amp; Test Cases
                    </button>
                  </div>

                  {assessmentSubTab === "coding" ? (
                    <AdminCodingPanel onNotify={showNotice} onError={setError} />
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

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Assessments ({assessments.length})
                    </h2>
                    <ul className="mt-4 space-y-2.5">
                      {assessments.map((item) => (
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

              {activeTab === "resources" && (
                <div className="grid gap-6 lg:grid-cols-12">
                  <form
                    onSubmit={handleCreateResource}
                    className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-4 h-fit"
                  >
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Add Learning Resource
                    </h2>
                    <input
                      type="text"
                      placeholder="Resource Title"
                      value={resourceForm.title}
                      onChange={(e) =>
                        setResourceForm({ ...resourceForm, title: e.target.value })
                      }
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <input
                      type="url"
                      placeholder="https://docs.python.org/3/"
                      value={resourceForm.url}
                      onChange={(e) => setResourceForm({ ...resourceForm, url: e.target.value })}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                    <div className="grid grid-cols-2 gap-3">
                      <select
                        value={resourceForm.resource_type}
                        onChange={(e) =>
                          setResourceForm({ ...resourceForm, resource_type: e.target.value })
                        }
                        className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                      >
                        <option value="article">Article</option>
                        <option value="course">Course</option>
                        <option value="documentation">Documentation</option>
                        <option value="video">Video</option>
                        <option value="project">Project</option>
                      </select>
                      <select
                        value={resourceForm.skill_id}
                        onChange={(e) =>
                          setResourceForm({ ...resourceForm, skill_id: e.target.value })
                        }
                        className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
                      >
                        <option value="">Optional Skill</option>
                        {skills.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                    >
                      <Plus className="h-4 w-4" />
                      Add Resource
                    </button>
                  </form>

                  <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Learning Resources ({resources.length})
                    </h2>
                    <ul className="mt-4 space-y-2.5">
                      {resources.map((item) => (
                        <li
                          key={item.id}
                          className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <div>
                            <a
                              href={item.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-sm font-bold text-royal-600 hover:underline"
                            >
                              {item.title}
                            </a>
                            <p className="text-xs text-slate-500">{item.resource_type}</p>
                          </div>
                          <button
                            type="button"
                            onClick={() => handleDeleteResource(item.id)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            aria-label="Delete resource"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              {activeTab === "reports" && (
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Students by Department
                    </h2>
                    {stats.department_breakdown.length === 0 ? (
                      <p className="mt-3 text-sm text-slate-500">No department records yet.</p>
                    ) : (
                      <ul className="mt-4 space-y-3">
                        {stats.department_breakdown.map((item) => (
                          <li key={item.label} className="space-y-1">
                            <div className="flex justify-between text-xs font-semibold text-navy-900">
                              <span>{item.label}</span>
                              <span>{item.count}</span>
                            </div>
                            <div className="h-2 rounded-full bg-slate-100">
                              <div
                                className="h-2 rounded-full bg-royal-600"
                                style={{
                                  width: `${Math.min(
                                    100,
                                    (item.count / Math.max(stats.total_registered_students, 1)) * 100
                                  )}%`,
                                }}
                              />
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-6">
                    <h2 className="font-display text-base font-bold text-navy-900">
                      Students by Graduation Year
                    </h2>
                    {stats.graduation_year_breakdown.length === 0 ? (
                      <p className="mt-3 text-sm text-slate-500">
                        No graduation year records yet.
                      </p>
                    ) : (
                      <ul className="mt-4 space-y-2.5">
                        {stats.graduation_year_breakdown.map((item) => (
                          <li
                            key={item.label}
                            className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-4 py-2.5 text-sm"
                          >
                            <span className="font-medium text-navy-900">Class of {item.label}</span>
                            <span className="font-semibold text-royal-600">{item.count}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}

              {activeTab === "settings" && (
                <div className="max-w-xl rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
                  <h2 className="font-display text-lg font-bold text-navy-900">
                    Administrator Settings
                  </h2>
                  <p className="text-sm text-slate-600">
                    Signed in as <strong>{user?.email}</strong>. Public administrator registration
                    is disabled; provision new admins via{" "}
                    <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
                      python -m app.core.seed_admin
                    </code>
                    .
                  </p>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                  >
                    Logout
                  </button>
                </div>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
