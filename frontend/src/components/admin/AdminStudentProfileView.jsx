import React, { useEffect, useState } from "react";
import { Activity, Award, BookOpen, ClipboardCheck, Code2, Layers, Map, X } from "lucide-react";
import { adminApi } from "../../services/api";

export function AdminStudentProfileView({ studentId, onClose, onError }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!studentId) return;
    let active = true;
    setLoading(true);
    adminApi
      .getStudentFullProfile(studentId)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) onError?.(err.message || "Unable to load complete student profile.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [studentId, onError]);

  if (!studentId) return null;

  const s = data?.student;
  const prof = s?.profile || {};
  const skills = data?.recorded_skills || [];
  const gaps = data?.skill_analysis?.gaps || [];
  const written = data?.assessment_history?.written_results || [];
  const coding = data?.assessment_history?.coding_attempts || [];
  const quizzes = data?.assessment_history?.quiz_attempts || [];
  const roadmaps = data?.learning_roadmaps || [];
  const activity = data?.study_activity || [];
  const progress = data?.progress || {};

  return (
    <div className="rounded-2xl border border-royal-200 bg-white p-6 shadow-soft space-y-6">
      <div className="flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div>
          <span className="rounded-full bg-royal-50 px-2.5 py-0.5 text-[11px] font-semibold text-royal-700">
            Integrated Student Profile
          </span>
          <h2 className="mt-1.5 font-display text-xl font-bold text-navy-900">
            {loading ? "Loading student profile..." : s?.full_name}
          </h2>
          {s && (
            <p className="text-xs text-slate-500 mt-0.5">
              {s.email} &bull; {s.phone_number || "No phone"} &bull; Status:{" "}
              <strong className={s.is_active ? "text-emerald-700" : "text-rose-700"}>
                {s.is_active ? "Active" : "Inactive"}
              </strong>
            </p>
          )}
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-xl border border-slate-200 p-2 text-slate-500 hover:bg-slate-50 hover:text-navy-900"
          aria-label="Close student profile"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {loading ? (
        <p className="py-8 text-center text-xs text-slate-500">Loading academic, skill, assessment, and progress records...</p>
      ) : (
        <>
          {/* Personal & Academic Details */}
          <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 text-xs bg-slate-50/80 rounded-xl p-4 border border-slate-100">
            <div>
              <dt className="text-slate-500">College &amp; University</dt>
              <dd className="mt-0.5 font-semibold text-navy-900">
                {[prof.college_name, prof.university].filter(Boolean).join(" • ") || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Degree &amp; Branch</dt>
              <dd className="mt-0.5 font-semibold text-navy-900">
                {[prof.degree, prof.department, prof.specialization].filter(Boolean).join(" • ") || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Academic / Grad Year &amp; CGPA</dt>
              <dd className="mt-0.5 font-semibold text-navy-900">
                {[prof.academic_year, prof.graduation_year, prof.cgpa != null ? `CGPA ${prof.cgpa}` : null]
                  .filter(Boolean)
                  .join(" • ") || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Target Role &amp; Preferred Domain</dt>
              <dd className="mt-0.5 font-semibold text-navy-900">
                {[prof.target_job_role || prof.career_goal, prof.preferred_domain].filter(Boolean).join(" • ") || "—"}
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-slate-500">Career Interests</dt>
              <dd className="mt-0.5 font-medium text-navy-900">{prof.interests || "—"}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Technical Skills (Profile)</dt>
              <dd className="mt-0.5 font-medium text-navy-900">{prof.technical_skills || "—"}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Non-Technical Skills</dt>
              <dd className="mt-0.5 font-medium text-navy-900">{prof.non_technical_skills || "—"}</dd>
            </div>
          </dl>

          {/* Progress Summary KPIs */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            <div className="rounded-xl border border-slate-200 p-3.5">
              <p className="text-slate-500 flex items-center gap-1.5">
                <Award className="h-3.5 w-3.5 text-royal-600" /> Overall Progress
              </p>
              <p className="mt-1 font-display text-xl font-bold text-navy-900">
                {progress.overall_progress_percent ?? 0}%
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 p-3.5">
              <p className="text-slate-500 flex items-center gap-1.5">
                <ClipboardCheck className="h-3.5 w-3.5 text-purple-600" /> Assessments Avg
              </p>
              <p className="mt-1 font-display text-xl font-bold text-navy-900">
                {progress.assessments_completed ?? 0} ({progress.avg_assessment_score ?? 0}%)
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 p-3.5">
              <p className="text-slate-500 flex items-center gap-1.5">
                <Map className="h-3.5 w-3.5 text-cyan-600" /> Roadmap Completion
              </p>
              <p className="mt-1 font-display text-xl font-bold text-navy-900">
                {progress.roadmap_completion_percent ?? 0}%
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 p-3.5">
              <p className="text-slate-500 flex items-center gap-1.5">
                <Activity className="h-3.5 w-3.5 text-emerald-600" /> Study Activities
              </p>
              <p className="mt-1 font-display text-xl font-bold text-navy-900">
                {activity.length} logged ({progress.weekly_activity_count ?? 0} weekly)
              </p>
            </div>
          </div>

          {/* Recorded Skills & Skill Gap Analysis */}
          <div className="grid gap-5 lg:grid-cols-2 text-xs">
            <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
              <h3 className="font-display text-sm font-bold text-navy-900 flex items-center gap-1.5">
                <Layers className="h-4 w-4 text-royal-600" /> Recorded Skills ({skills.length})
              </h3>
              {skills.length === 0 ? (
                <p className="text-slate-500">No recorded skills synced yet.</p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {skills.map((sk) => (
                    <span
                      key={sk.skill_id}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-navy-900"
                    >
                      {sk.name} · {sk.proficiency}/5
                    </span>
                  ))}
                </div>
              )}
              <p className="text-[11px] text-slate-500 pt-1">
                Skill Dev Modules completed: {data?.skill_analysis?.development_modules_completed ?? 0}/
                {data?.skill_analysis?.development_modules_total ?? 0}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
              <h3 className="font-display text-sm font-bold text-navy-900 flex items-center gap-1.5">
                <BookOpen className="h-4 w-4 text-amber-600" /> Identified Skill Gaps ({gaps.length})
              </h3>
              {gaps.length === 0 ? (
                <p className="text-slate-500">No open skill gaps recorded.</p>
              ) : (
                <ul className="space-y-1.5 max-h-40 overflow-y-auto">
                  {gaps.map((g) => (
                    <li key={g.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-1.5">
                      <span className="font-semibold text-navy-900">{g.skill_name}</span>
                      <span className="text-slate-600">
                        Lvl {g.current_level}/{g.target_level} · {g.priority}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Learning Roadmaps & Assessment History */}
          <div className="grid gap-5 lg:grid-cols-2 text-xs">
            <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
              <h3 className="font-display text-sm font-bold text-navy-900">
                Learning Roadmaps ({roadmaps.length})
              </h3>
              {roadmaps.length === 0 ? (
                <p className="text-slate-500">No personalized learning roadmaps generated yet.</p>
              ) : (
                <ul className="space-y-2 max-h-44 overflow-y-auto">
                  {roadmaps.map((rm) => (
                    <li key={rm.id} className="rounded-lg bg-slate-50 p-2.5 space-y-1">
                      <div className="flex justify-between font-semibold text-navy-900">
                        <span>{rm.title}</span>
                        <span>{rm.completion_percent}%</span>
                      </div>
                      <p className="text-slate-500">
                        Target: {rm.target} · {rm.completed_tasks}/{rm.total_tasks} tasks ({rm.completion_status})
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
              <h3 className="font-display text-sm font-bold text-navy-900 flex items-center gap-1.5">
                <Code2 className="h-4 w-4 text-indigo-600" /> Recent Assessment History
              </h3>
              {written.length + coding.length + quizzes.length === 0 ? (
                <p className="text-slate-500">No written, coding, or quiz attempts yet.</p>
              ) : (
                <ul className="space-y-1.5 max-h-44 overflow-y-auto">
                  {coding.slice(0, 4).map((ca) => (
                    <li key={`c-${ca.id}`} className="flex justify-between rounded-lg bg-indigo-50/60 px-3 py-1.5">
                      <span className="font-semibold text-navy-900">Coding: {ca.title} ({ca.language})</span>
                      <span className="font-bold text-indigo-700">{ca.percentage}%</span>
                    </li>
                  ))}
                  {written.slice(0, 4).map((wr) => (
                    <li key={`w-${wr.id}`} className="flex justify-between rounded-lg bg-slate-50 px-3 py-1.5">
                      <span className="font-semibold text-navy-900">Assessment: {wr.topic}</span>
                      <span className="font-bold text-royal-700">{wr.percentage}%</span>
                    </li>
                  ))}
                  {quizzes.slice(0, 4).map((qa) => (
                    <li key={`q-${qa.id}`} className="flex justify-between rounded-lg bg-slate-50 px-3 py-1.5">
                      <span className="font-semibold text-navy-900">Quiz: {qa.topic}</span>
                      <span className="font-bold text-emerald-700">{qa.percentage}%</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Study Activity */}
          {activity.length > 0 && (
            <div className="rounded-xl border border-slate-200 p-4 space-y-2 text-xs">
              <h3 className="font-display text-sm font-bold text-navy-900">Recent Study Activity</h3>
              <div className="grid gap-2 sm:grid-cols-2">
                {activity.slice(0, 6).map((act) => (
                  <div key={act.id} className="flex justify-between rounded-lg bg-slate-50 px-3 py-2">
                    <span className="font-medium text-navy-900 truncate pr-2">{act.activity}</span>
                    <span className="shrink-0 text-slate-500">{act.activity_date || act.status}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
