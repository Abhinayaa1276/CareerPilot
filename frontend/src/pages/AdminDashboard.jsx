import React, { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  Layers,
  LayoutDashboard,
  Plus,
} from "lucide-react";
import { DashboardHeader } from "../components/DashboardHeader";
import { useAuth } from "../context/AuthContext";
import { adminApi } from "../services/api";

const ADMIN_TABS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "careers", label: "Careers", icon: Briefcase },
  { id: "skills", label: "Skills", icon: Layers },
  { id: "assessments", label: "Assessments", icon: ClipboardList },
  { id: "resources", label: "Resources", icon: BookOpen },
];

export function AdminDashboard({ navigate }) {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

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
  const [resourceForm, setResourceForm] = useState({
    title: "",
    url: "",
    resource_type: "article",
    skill_id: "",
    description: "",
  });

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [carList, skillList, assessList, resList] = await Promise.all([
        adminApi.listCareers(),
        adminApi.listSkills(),
        adminApi.listAssessments(),
        adminApi.listResources(),
      ]);
      setCareers(carList || []);
      setSkills(skillList || []);
      setAssessments(assessList || []);
      setResources(resList || []);
    } catch (err) {
      setError(err.message || "Unable to load admin catalog data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCatalog();
  }, [loadCatalog]);

  const showNotice = (msg) => {
    setNotice(msg);
    window.setTimeout(() => setNotice(""), 3500);
  };

  const handleCreateCareer = async (event) => {
    event.preventDefault();
    if (!careerForm.title.trim()) return;
    setError("");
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

  const handleCreateSkill = async (event) => {
    event.preventDefault();
    if (!skillForm.name.trim()) return;
    setError("");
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

  const handleCreateAssessment = async (event) => {
    event.preventDefault();
    if (!assessmentForm.title.trim()) return;
    setError("");
    try {
      const created = await adminApi.createAssessment({
        title: assessmentForm.title.trim(),
        description: assessmentForm.description.trim() || null,
        career_id: assessmentForm.career_id ? Number(assessmentForm.career_id) : null,
      });
      setAssessments((prev) => [...prev, created]);
      setAssessmentForm({ title: "", description: "", career_id: "" });
      showNotice("Assessment created.");
    } catch (err) {
      setError(err.message || "Failed to create assessment.");
    }
  };

  const handleCreateResource = async (event) => {
    event.preventDefault();
    if (!resourceForm.title.trim() || !resourceForm.url.trim()) return;
    setError("");
    try {
      const created = await adminApi.createResource({
        title: resourceForm.title.trim(),
        url: resourceForm.url.trim(),
        resource_type: resourceForm.resource_type,
        skill_id: resourceForm.skill_id ? Number(resourceForm.skill_id) : undefined,
        description: resourceForm.description.trim() || undefined,
      });
      setResources((prev) => [...prev, created]);
      setResourceForm({
        title: "",
        url: "",
        resource_type: "article",
        skill_id: "",
        description: "",
      });
      showNotice("Learning resource added.");
    } catch (err) {
      setError(err.message || "Failed to create learning resource.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <DashboardHeader navigate={navigate} subtitle="Admin Console" />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 border-b border-slate-200 pb-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="font-display text-2xl font-bold text-navy-900">
              Admin Dashboard
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Signed in as {user?.full_name} ({user?.email}). Manage careers, skills,
              assessments, and resources.
            </p>
          </div>

          <nav className="flex flex-wrap gap-1.5" aria-label="Admin Dashboard Tabs">
            {ADMIN_TABS.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
                    active
                      ? "bg-navy-900 text-white shadow-sm"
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
            Loading admin workspace...
          </div>
        ) : (
          <div className="mt-6">
            {activeTab === "overview" && (
              <div className="space-y-6">
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">Total Careers</p>
                    <p className="mt-2 font-display text-2xl font-bold text-navy-900">
                      {careers.length}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">Total Skills</p>
                    <p className="mt-2 font-display text-2xl font-bold text-royal-600">
                      {skills.length}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">Assessments</p>
                    <p className="mt-2 font-display text-2xl font-bold text-purple-600">
                      {assessments.length}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <p className="text-xs font-medium text-slate-500">Learning Resources</p>
                    <p className="mt-2 font-display text-2xl font-bold text-cyan-600">
                      {resources.length}
                    </p>
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-base font-bold text-navy-900">
                    Administrator Access Policy
                  </h2>
                  <p className="mt-2 text-sm text-slate-600">
                    Public registration is restricted strictly to students. Administrator accounts
                    authenticate via existing credentials and have exclusive access to manage the
                    platform&apos;s career, skill, assessment, and resource catalogs.
                  </p>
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
                    placeholder="Career Title (e.g. Cloud Architect)"
                    value={careerForm.title}
                    onChange={(e) => setCareerForm({ ...careerForm, title: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <input
                    type="text"
                    placeholder="Industry (e.g. Software & Cloud)"
                    value={careerForm.industry}
                    onChange={(e) => setCareerForm({ ...careerForm, industry: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <textarea
                    rows={3}
                    placeholder="Role description"
                    value={careerForm.description}
                    onChange={(e) =>
                      setCareerForm({ ...careerForm, description: e.target.value })
                    }
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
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
                    Existing Careers ({careers.length})
                  </h2>
                  <ul className="mt-4 space-y-2.5">
                    {careers.length === 0 ? (
                      <li className="text-sm text-slate-500">No careers created yet.</li>
                    ) : (
                      careers.map((item) => (
                        <li
                          key={item.id}
                          className="rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-sm font-bold text-navy-900">{item.title}</span>
                            {item.industry && (
                              <span className="text-xs text-royal-600 font-medium">
                                {item.industry}
                              </span>
                            )}
                          </div>
                          {item.description && (
                            <p className="mt-1 text-xs text-slate-600">{item.description}</p>
                          )}
                        </li>
                      ))
                    )}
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
                    placeholder="Skill Name (e.g. Python)"
                    value={skillForm.name}
                    onChange={(e) => setSkillForm({ ...skillForm, name: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <input
                    type="text"
                    placeholder="Category (e.g. Programming)"
                    value={skillForm.category}
                    onChange={(e) => setSkillForm({ ...skillForm, category: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <textarea
                    rows={3}
                    placeholder="Skill description"
                    value={skillForm.description}
                    onChange={(e) => setSkillForm({ ...skillForm, description: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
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
                    {skills.length === 0 ? (
                      <li className="text-sm text-slate-500">No skills created yet.</li>
                    ) : (
                      skills.map((item) => (
                        <li
                          key={item.id}
                          className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <div>
                            <p className="text-sm font-bold text-navy-900">{item.name}</p>
                            {item.description && (
                              <p className="text-xs text-slate-600">{item.description}</p>
                            )}
                          </div>
                          {item.category && (
                            <span className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-slate-600 border border-slate-200">
                              {item.category}
                            </span>
                          )}
                        </li>
                      ))
                    )}
                  </ul>
                </div>
              </div>
            )}

            {activeTab === "assessments" && (
              <div className="grid gap-6 lg:grid-cols-12">
                <form
                  onSubmit={handleCreateAssessment}
                  className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-4 h-fit"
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
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <select
                    value={assessmentForm.career_id}
                    onChange={(e) =>
                      setAssessmentForm({ ...assessmentForm, career_id: e.target.value })
                    }
                    className="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  >
                    <option value="">Optional Career Link</option>
                    {careers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.title}
                      </option>
                    ))}
                  </select>
                  <textarea
                    rows={3}
                    placeholder="Description"
                    value={assessmentForm.description}
                    onChange={(e) =>
                      setAssessmentForm({ ...assessmentForm, description: e.target.value })
                    }
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                  >
                    <Plus className="h-4 w-4" />
                    Create Assessment
                  </button>
                </form>

                <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6">
                  <h2 className="font-display text-base font-bold text-navy-900">
                    Assessments ({assessments.length})
                  </h2>
                  <ul className="mt-4 space-y-2.5">
                    {assessments.length === 0 ? (
                      <li className="text-sm text-slate-500">No assessments created yet.</li>
                    ) : (
                      assessments.map((item) => (
                        <li
                          key={item.id}
                          className="rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <p className="text-sm font-bold text-navy-900">{item.title}</p>
                          {item.description && (
                            <p className="mt-1 text-xs text-slate-600">{item.description}</p>
                          )}
                        </li>
                      ))
                    )}
                  </ul>
                </div>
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
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <input
                    type="url"
                    placeholder="https://docs.python.org/3/"
                    value={resourceForm.url}
                    onChange={(e) => setResourceForm({ ...resourceForm, url: e.target.value })}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-royal-500 focus:outline-none"
                  />
                  <div className="grid grid-cols-2 gap-3">
                    <select
                      value={resourceForm.resource_type}
                      onChange={(e) =>
                        setResourceForm({ ...resourceForm, resource_type: e.target.value })
                      }
                      className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm focus:border-royal-500 focus:outline-none"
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
                      className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm focus:border-royal-500 focus:outline-none"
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
                    {resources.length === 0 ? (
                      <li className="text-sm text-slate-500">No resources added yet.</li>
                    ) : (
                      resources.map((item) => (
                        <li
                          key={item.id}
                          className="rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <a
                              href={item.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-sm font-bold text-royal-600 hover:underline"
                            >
                              {item.title}
                            </a>
                            <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-medium text-slate-600 border border-slate-200">
                              {item.resource_type}
                            </span>
                          </div>
                        </li>
                      ))
                    )}
                  </ul>
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
