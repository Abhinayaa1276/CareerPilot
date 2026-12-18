const EXPLICIT_BACKEND_URL = (import.meta.env.VITE_BACKEND_URL || "").trim().replace(/\/+$/, "");
const EXPLICIT_API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
const BACKEND_BASE_URL = EXPLICIT_BACKEND_URL || "http://127.0.0.1:8000";

const API_BASE_URL = EXPLICIT_API_BASE_URL || `${BACKEND_BASE_URL}/api/v1`;

const MODULE1_API_BASE = `${BACKEND_BASE_URL}/api`;
const TOKEN_STORAGE_KEY = "careerpilot_access_token";

function getFallbackBackendUrls(fullUrl) {
  if (EXPLICIT_BACKEND_URL || EXPLICIT_API_BASE_URL) {
    return [];
  }
  const candidates = [];
  if (typeof window !== "undefined" && import.meta.env?.DEV) {
    try {
      const parsed = new URL(fullUrl);
      if (parsed.hostname === "127.0.0.1" && parsed.port === "8000") {
        // 1) Try same-origin Vite dev proxy (avoids localhost/127.0.0.1 CORS/IPv6 quirks)
        candidates.push(`${window.location.origin}${parsed.pathname}${parsed.search}`);
        // 2) Try localhost:8000 if backend bound specifically to localhost
        candidates.push(`http://localhost:8000${parsed.pathname}${parsed.search}`);
      }
    } catch {
      // Ignore URL parse issues
    }
  }
  return candidates;
}

async function fetchWithFallback(fullUrl, fetchOpts) {
  const urlsToTry = [fullUrl, ...getFallbackBackendUrls(fullUrl)];
  let lastErr = null;
  for (let i = 0; i < urlsToTry.length; i += 1) {
    try {
      return await fetch(urlsToTry[i], fetchOpts);
    } catch (err) {
      lastErr = err;
    }
  }
  // Check whether the backend health probe is alive (indicates a long-request drop or CORS/proxy error vs offline server)
  for (const healthUrl of [`${BACKEND_BASE_URL}/health`, "/health"]) {
    try {
      const healthResp = await fetch(healthUrl, { method: "GET" });
      if (healthResp.ok) {
        throw new Error(
          "The request to the CareerPilot backend was interrupted before finishing. Please try again."
        );
      }
    } catch (probeErr) {
      if (probeErr instanceof Error && probeErr.message.includes("interrupted")) {
        throw probeErr;
      }
    }
  }
  throw new Error(
    "Unable to reach the CareerPilot backend API. Please verify the server is running."
  );
}

export function getStoredToken() {
  return (
    window.localStorage.getItem(TOKEN_STORAGE_KEY) ||
    window.sessionStorage.getItem(TOKEN_STORAGE_KEY)
  );
}

export function setStoredToken(token, rememberMe = true) {
  window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  if (token) {
    const storage = rememberMe ? window.localStorage : window.sessionStorage;
    storage.setItem(TOKEN_STORAGE_KEY, token);
  }
}

function extractErrorMessage(data, status) {
  if (typeof data?.detail === "string") {
    return data.detail;
  }
  if (Array.isArray(data?.detail) && data.detail.length > 0) {
    const first = data.detail[0];
    const field = Array.isArray(first?.loc) ? first.loc[first.loc.length - 1] : null;
    const msg = first?.msg || "Invalid input";
    if (field && field !== "body") {
      return `${String(field).replace(/_/g, " ")}: ${msg}`;
    }
    return msg;
  }
  if (data?.error?.message) {
    return data.error.message;
  }
  return `Request failed (${status})`;
}

async function requestUrl(fullUrl, { method = "GET", body, params, token, includeAuth = true } = {}) {
  const url = new URL(fullUrl);
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    });
  }

  const headers = { Accept: "application/json" };
  if (includeAuth) {
    const authToken = token ?? getStoredToken();
    if (authToken) {
      headers.Authorization = `Bearer ${authToken}`;
    }
  }
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetchWithFallback(url.toString(), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : null;

  if (!response.ok) {
    const err = new Error(extractErrorMessage(data, response.status));
    err.status = response.status;
    throw err;
  }

  return data;
}

function request(path, options = {}) {
  return requestUrl(`${API_BASE_URL}${path}`, options);
}

function requestApi(path, options = {}) {
  return requestUrl(`${MODULE1_API_BASE}${path}`, options);
}

export async function submitContactInquiry(payload) {
  const result = await requestApi("/contact", {
    method: "POST",
    body: payload,
    includeAuth: false,
  });

  if (!result || result.success !== true || !result.data?.id) {
    throw new Error("Unexpected response received from the server.");
  }

  return result;
}

export const authApi = {
  registerStudent: (payload) =>
    requestApi("/auth/student/register", { method: "POST", body: payload, includeAuth: false }),
  loginStudent: (payload) =>
    requestApi("/auth/student/login", { method: "POST", body: payload, includeAuth: false }),
  loginAdmin: (payload) =>
    requestApi("/auth/admin/login", { method: "POST", body: payload, includeAuth: false }),
  forgotPassword: (email) =>
    requestApi("/auth/forgot-password", { method: "POST", body: { email }, includeAuth: false }),
  validateResetToken: (token) =>
    requestApi("/auth/reset-password/validate", { params: { token }, includeAuth: false }),
  resetPassword: (payload) =>
    requestApi("/auth/reset-password", { method: "POST", body: payload, includeAuth: false }),
  me: (token) => requestApi("/auth/me", { token }),
  changePassword: (payload) =>
    requestApi("/auth/change-password", { method: "POST", body: payload }),
  logout: (token) => requestApi("/auth/logout", { method: "POST", token }),
};

export const studentApi = {
  getProfile: () => requestApi("/student/profile"),
  updateProfile: (payload) =>
    requestApi("/student/profile", { method: "PUT", body: payload }),
  getDashboardStats: () => requestApi("/student/dashboard/stats"),
  listCareers: () => request("/careers/"),
  listSkills: () => request("/skills/"),
  listMySkills: () => request("/skills/mine"),
  setMySkill: (skillId, proficiency) =>
    request(`/skills/mine/${skillId}`, {
      method: "PUT",
      params: { proficiency },
    }),
  listAssessments: () => request("/assessments/"),
  getAssessmentQuestions: (assessmentId) =>
    request(`/assessments/${assessmentId}/questions`),
  submitAssessment: (assessmentId, answers) =>
    request(`/assessments/${assessmentId}/submit`, {
      method: "POST",
      body: { answers },
    }),
  listMyAttempts: () => request("/assessments/attempts/mine"),
  listMyRoadmaps: () => request("/roadmaps/mine"),
  createRoadmap: (payload) =>
    request("/roadmaps/", { method: "POST", params: payload }),
  addRoadmapStep: (roadmapId, payload) =>
    request(`/roadmaps/${roadmapId}/steps`, { method: "POST", params: payload }),
  completeRoadmapStep: (stepId) =>
    request(`/roadmaps/steps/${stepId}/complete`, { method: "PATCH" }),
  listResources: (skillId) =>
    request("/resources/", { params: skillId ? { skill_id: skillId } : undefined }),
  listMyProgress: () => request("/progress/mine"),
  recordProgress: (payload) =>
    request("/progress/", { method: "POST", params: payload }),
  sendChatMessage: (message) =>
    request("/chatbot/message", { method: "POST", body: { message } }),
  getChatHistory: () => request("/chatbot/history"),
};

export const module2Api = {
  orchestrate: (payload) =>
    requestApi("/agents/orchestrate", { method: "POST", body: payload }),
  getAgentStatus: () => requestApi("/agents/status"),
  listJobs: (options) =>
    requestApi("/jobs", {
      params: typeof options === "string" ? { category: options } : options,
    }),
  getJob: (jobId) => requestApi(`/jobs/${jobId}`),
  getJobPrepRoles: (params = {}) =>
    requestApi("/job-preparation/roles", { params }),
  getJobPrepResources: (params = {}) =>
    requestApi("/job-preparation/resources", { params }),
  prepareJob: (payload) =>
    requestApi("/jobs/prepare", { method: "POST", body: payload }),
  getPendingApprovals: () => requestApi("/agents/approvals/pending"),
  confirmAgentApproval: (payload) =>
    requestApi("/agents/approvals/confirm", { method: "POST", body: payload }),
  listExams: () => requestApi("/exams"),
  getExamPrepOverview: (params = {}) =>
    requestApi("/exam-preparation/exams", { params }),
  getExamPrepResources: (params = {}) =>
    requestApi("/exam-preparation/resources", { params }),
  getPersonalizedResources: (params = {}) =>
    requestApi("/resources/personalized", { params }),
  prepareExam: (payload) =>
    requestApi("/exams/prepare", { method: "POST", body: payload }),
  listSkills: (category) =>
    requestApi("/skills", { params: category ? { category } : undefined }),
  searchSkills: (params = {}) => requestApi("/skills/search", { params }),
  getSkillAnalysisSummary: (params = {}) =>
    requestApi("/skills/analysis", { params }),
  getSkillDevelopmentOverview: (params = {}) =>
    requestApi("/skills/development", { params }),
  analyzeSkills: (payload) =>
    requestApi("/skills/analyze", { method: "POST", body: payload }),
  developSkill: (payload) =>
    requestApi("/skills/develop", { method: "POST", body: payload }),
  toggleSkillModule: (moduleId, completed) =>
    requestApi(`/skills/modules/${moduleId}`, {
      method: "PATCH",
      params: { completed },
    }),
  generateRoadmap: (payload) =>
    requestApi("/roadmaps/generate", { method: "POST", body: payload }),
  listRoadmaps: () => requestApi("/roadmaps"),
  getRoadmap: (roadmapId) => requestApi(`/roadmaps/${roadmapId}`),
  updateRoadmapTask: (taskId, payload) =>
    requestApi(`/roadmaps/tasks/${taskId}`, { method: "PUT", body: payload }),
  getAssessmentContext: (params = {}) =>
    requestApi("/assessments/context", { params }),
  generateAssessment: (payload) =>
    requestApi("/assessments/generate", { method: "POST", body: payload }),
  listAssessments: () => requestApi("/assessments"),
  submitAssessment: (payload) =>
    requestApi("/assessments/submit", { method: "POST", body: payload }),
  generateQuiz: (payload) =>
    requestApi("/quizzes/generate", { method: "POST", body: payload }),
  getDailyQuiz: () => requestApi("/quizzes/daily"),
  submitQuiz: (payload) =>
    requestApi("/quizzes/submit", { method: "POST", body: payload }),
  getProgress: () => requestApi("/progress"),
  getProgressAnalytics: () => requestApi("/progress/analytics"),
};

export const codingApi = {
  getEngineStatus: () => requestApi("/coding/engine/status"),
  listQuestions: (filters = {}) => requestApi("/coding/questions", { params: filters }),
  getQuestion: (questionId) => requestApi(`/coding/questions/${questionId}`),
  runCode: (payload) => requestApi("/coding/run", { method: "POST", body: payload }),
  submitSolution: (payload) =>
    requestApi("/coding/submit", { method: "POST", body: payload }),
  listSubmissions: (questionId) =>
    requestApi("/coding/submissions", {
      params: questionId ? { question_id: questionId } : undefined,
    }),
  getSubmission: (submissionId) => requestApi(`/coding/submissions/${submissionId}`),
  getAssessmentConfig: () => requestApi("/coding/assessment/configuration"),
  startAssessment: (payload) =>
    requestApi("/coding/assessment/start", { method: "POST", body: payload }),
  listAssessmentAttempts: () => requestApi("/coding/assessment/attempts"),
  getAssessmentAttempt: (attemptId) => requestApi(`/coding/assessment/${attemptId}`),
  getAssessmentQuestions: (attemptId) =>
    requestApi(`/coding/assessment/${attemptId}/questions`),
  saveQuestionDraft: (attemptId, questionId, payload) =>
    requestApi(`/coding/assessment/${attemptId}/questions/${questionId}/draft`, {
      method: "PUT",
      body: payload,
    }),
  runAttemptCode: (attemptId, payload) =>
    requestApi(`/coding/assessment/${attemptId}/run`, { method: "POST", body: payload }),
  submitAttemptCode: (attemptId, payload) =>
    requestApi(`/coding/assessment/${attemptId}/submit-code`, {
      method: "POST",
      body: payload,
    }),
  finalSubmitAssessment: (attemptId, autoSubmitted = false) =>
    requestApi(`/coding/assessment/${attemptId}/final-submit`, {
      method: "POST",
      body: { auto_submitted: autoSubmitted },
    }),
  getAssessmentResult: (attemptId) =>
    requestApi(`/coding/assessment/${attemptId}/result`),
};

export const adminCodingApi = {
  listQuestions: () => requestApi("/admin/coding/questions"),
  createQuestion: (payload) =>
    requestApi("/admin/coding/questions", { method: "POST", body: payload }),
  bulkImportQuestions: (questions) =>
    requestApi("/admin/coding/questions/bulk-import", {
      method: "POST",
      body: { questions },
    }),
  updateQuestion: (questionId, payload) =>
    requestApi(`/admin/coding/questions/${questionId}`, { method: "PUT", body: payload }),
  togglePublish: (questionId, is_published) =>
    requestApi(`/admin/coding/questions/${questionId}/publish`, {
      method: "PATCH",
      body: { is_published },
    }),
  deleteQuestion: (questionId) =>
    requestApi(`/admin/coding/questions/${questionId}`, { method: "DELETE" }),
};

export const chatbotApi = {
  listConversations: () => requestApi("/chatbot/conversations"),
  createConversation: (title) =>
    requestApi("/chatbot/conversations", { method: "POST", body: { title } }),
  getConversation: (conversationId) =>
    requestApi(`/chatbot/conversations/${conversationId}`),
  deleteConversation: (conversationId) =>
    requestApi(`/chatbot/conversations/${conversationId}`, { method: "DELETE" }),
  sendChat: (payload) => requestApi("/chatbot/chat", { method: "POST", body: payload }),
  regenerate: (payload) =>
    requestApi("/chatbot/regenerate", { method: "POST", body: payload }),
  submitFeedback: (messageId, feedback) =>
    requestApi("/chatbot/feedback", {
      method: "POST",
      body: { message_id: messageId, feedback },
    }),
  streamChat: async (payload, onDelta) => {
    const token = getStoredToken();
    const headers = {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    };
    if (token) headers.Authorization = `Bearer ${token}`;

    const response = await fetch(`${MODULE1_API_BASE}/chatbot/chat/stream`, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      throw new Error(`Chat stream request failed (${response.status})`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      return chatbotApi.sendChat(payload);
    }

    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let doneEvent = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";

      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith("data:")) continue;
        const jsonText = line.slice(5).trim();
        if (!jsonText) continue;
        const evt = JSON.parse(jsonText);
        if (evt.type === "delta" && evt.content) {
          onDelta?.(evt.content);
        } else if (evt.type === "done") {
          doneEvent = evt;
        } else if (evt.type === "error") {
          throw new Error(evt.detail || "Chat request failed.");
        }
      }
    }
    return doneEvent;
  },
};

export const settingsApi = {
  getSettings: () => requestApi("/settings"),
  updateSettings: (payload) =>
    requestApi("/settings", { method: "PUT", body: payload }),
  listSupportTickets: () => requestApi("/support"),
  submitSupportTicket: (payload) =>
    requestApi("/support", { method: "POST", body: payload }),
};

export const badgesApi = {
  getMyBadges: () => requestApi("/badges/mine"),
};

export const adminApi = {
  getDashboardStats: () => requestApi("/admin/dashboard/stats"),
  getAnalyticsOverview: () => requestApi("/admin/analytics/overview"),
  listStudents: (filters = {}) => requestApi("/admin/students", { params: filters }),
  getStudent: (studentId) => requestApi(`/admin/students/${studentId}`),
  getStudentFullProfile: (studentId) =>
    requestApi(`/admin/students/${studentId}/full-profile`),
  updateStudent: (studentId, payload) =>
    requestApi(`/admin/students/${studentId}`, { method: "PUT", body: payload }),
  updateStudentStatus: (studentId, is_active) =>
    requestApi(`/admin/students/${studentId}/status`, {
      method: "PATCH",
      body: { is_active },
    }),
  listCareers: () => request("/careers/"),
  createCareer: (payload) =>
    request("/careers/", { method: "POST", body: payload }),
  updateCareer: (id, payload) =>
    request(`/careers/${id}`, { method: "PUT", body: payload }),
  deleteCareer: (id) => request(`/careers/${id}`, { method: "DELETE" }),
  listSkills: () => request("/skills/"),
  createSkill: (payload) =>
    request("/skills/", { method: "POST", body: payload }),
  updateSkill: (id, payload) =>
    request(`/skills/${id}`, { method: "PUT", body: payload }),
  deleteSkill: (id) => request(`/skills/${id}`, { method: "DELETE" }),
  listAssessments: () => request("/assessments/"),
  createAssessment: (payload) =>
    request("/assessments/", { method: "POST", body: payload }),
  deleteAssessment: (id) => request(`/assessments/${id}`, { method: "DELETE" }),
  addQuestion: (assessmentId, payload) =>
    request(`/assessments/${assessmentId}/questions`, {
      method: "POST",
      body: payload,
    }),
  // Resource Verification Manager
  listResources: (params = {}) => requestApi("/admin/resources", { params }),
  createResource: (payload) =>
    requestApi("/admin/resources", { method: "POST", body: payload }),
  updateResource: (id, payload) =>
    requestApi(`/admin/resources/${id}`, { method: "PUT", body: payload }),
  verifyResource: (id, payload) =>
    requestApi(`/admin/resources/${id}/verify`, { method: "PATCH", body: payload }),
  checkResourceLink: (id) =>
    requestApi(`/admin/resources/${id}/check-link`, { method: "POST" }),
  deleteResource: (id) => requestApi(`/admin/resources/${id}`, { method: "DELETE" }),
  listCareerSkills: (params = {}) => requestApi("/admin/career-skills", { params }),
  createCareerSkill: (payload) =>
    requestApi("/admin/career-skills", { method: "POST", body: payload }),
  deleteCareerSkill: (id) => requestApi(`/admin/career-skills/${id}`, { method: "DELETE" }),
  listAssessmentResults: (params = {}) =>
    requestApi("/admin/assessments/results", { params }),
  getDetailedReports: (params = {}) =>
    requestApi("/admin/reports/detailed", { params }),
  exportDetailedReports: async (format = "csv", params = {}) => {
    const url = new URL(`${MODULE1_API_BASE}/admin/reports/export`);
    url.searchParams.set("format", format);
    Object.entries(params || {}).forEach(([key, value]) => {
      if (value !== undefined && value !== null && String(value).trim() !== "") {
        url.searchParams.set(key, String(value));
      }
    });
    const token = getStoredToken();
    const res = await fetch(url.toString(), {
      method: "GET",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error(`Export failed (${res.status})`);
    }
    const blob = await res.blob();
    const filename =
      format === "xlsx"
        ? "careerpilot-analytics-report.xlsx"
        : "careerpilot-analytics-report.csv";
    return { blob, filename };
  },
  // Support & Contact Inbox
  listSupportRequests: (params = {}) =>
    requestApi("/admin/support-requests", { params }),
  updateSupportRequest: (source, itemId, payload) =>
    requestApi(`/admin/support-requests/${source}/${itemId}`, {
      method: "PATCH",
      body: payload,
    }),
  // Catalogs: Branches, Mappings, Role Skills, Exams & Quiz Bank
  listBranches: () => requestApi("/admin/branches"),
  createBranch: (payload) =>
    requestApi("/admin/branches", { method: "POST", body: payload }),
  updateBranch: (id, payload) =>
    requestApi(`/admin/branches/${id}`, { method: "PUT", body: payload }),
  toggleBranchStatus: (id, is_active) =>
    requestApi(`/admin/branches/${id}/status`, {
      method: "PATCH",
      body: { is_active },
    }),
  listBranchMappings: (params = {}) =>
    requestApi("/admin/branch-mappings", { params }),
  createBranchMapping: (payload) =>
    requestApi("/admin/branch-mappings", { method: "POST", body: payload }),
  updateBranchMapping: (id, payload) =>
    requestApi(`/admin/branch-mappings/${id}`, { method: "PUT", body: payload }),
  deleteBranchMapping: (id) =>
    requestApi(`/admin/branch-mappings/${id}`, { method: "DELETE" }),
  listRoleSkills: (params = {}) => requestApi("/admin/role-skills", { params }),
  createRoleSkill: (payload) =>
    requestApi("/admin/role-skills", { method: "POST", body: payload }),
  updateRoleSkill: (id, payload) =>
    requestApi(`/admin/role-skills/${id}`, { method: "PUT", body: payload }),
  deleteRoleSkill: (id) =>
    requestApi(`/admin/role-skills/${id}`, { method: "DELETE" }),
  listExams: (params = {}) => requestApi("/admin/exams", { params }),
  createExam: (payload) =>
    requestApi("/admin/exams", { method: "POST", body: payload }),
  updateExam: (id, payload) =>
    requestApi(`/admin/exams/${id}`, { method: "PUT", body: payload }),
  toggleExamStatus: (id, is_active) =>
    requestApi(`/admin/exams/${id}/status`, {
      method: "PATCH",
      body: { is_active },
    }),
  listQuizQuestions: (params = {}) =>
    requestApi("/admin/quiz-questions", { params }),
  createQuizQuestion: (payload) =>
    requestApi("/admin/quiz-questions", { method: "POST", body: payload }),
  updateQuizQuestion: (id, payload) =>
    requestApi(`/admin/quiz-questions/${id}`, { method: "PUT", body: payload }),
  toggleQuizQuestionStatus: (id, is_active) =>
    requestApi(`/admin/quiz-questions/${id}/status`, {
      method: "PATCH",
      body: { is_active },
    }),
  deleteQuizQuestion: (id) =>
    requestApi(`/admin/quiz-questions/${id}`, { method: "DELETE" }),
  // Practical Question Bank, AI Review & Practical Assessments
  listPracticalQuestions: (params = {}) =>
    requestApi("/admin/practical-questions", { params }),
  createPracticalQuestion: (payload) =>
    requestApi("/admin/practical-questions", { method: "POST", body: payload }),
  updatePracticalQuestion: (id, payload) =>
    requestApi(`/admin/practical-questions/${id}`, { method: "PUT", body: payload }),
  verifyPracticalQuestion: (id, payload) =>
    requestApi(`/admin/practical-questions/${id}/verify`, { method: "PATCH", body: payload }),
  deletePracticalQuestion: (id) =>
    requestApi(`/admin/practical-questions/${id}`, { method: "DELETE" }),
  generateAiQuestions: (payload) =>
    requestApi("/admin/practical-questions/generate-ai", { method: "POST", body: payload }),
  listPracticalAssessments: (params = {}) =>
    requestApi("/admin/practical-assessments", { params }),
  createPracticalAssessment: (payload) =>
    requestApi("/admin/practical-assessments", { method: "POST", body: payload }),
  reviewAssessmentAnswer: (answerId, payload) =>
    requestApi(`/admin/assessment-answers/${answerId}/review`, { method: "PATCH", body: payload }),
  // AI & System Health Monitoring
  getAiHealth: () => requestApi("/admin/monitoring/ai-health"),
  getSystemHealth: () => requestApi("/admin/monitoring/system-health"),
  // Audit Logs
  listAuditLogs: (params = {}) => requestApi("/admin/audit-logs", { params }),
  // RBAC Matrix & Role Assignment
  getRbacMatrix: () => requestApi("/admin/rbac/roles"),
  assignAdminRole: (adminId, admin_role) =>
    requestApi(`/admin/rbac/admins/${adminId}`, {
      method: "PATCH",
      body: { admin_role },
    }),
};

export const careerRecommendationsApi = {
  getBranches: () => requestApi("/careers/branches"),
  getRecommendations: (params = {}) =>
    requestApi("/careers/recommendations", { params }),
  listRoles: (params = {}) => requestApi("/careers/roles", { params }),
  getRoleDetails: (roleId) => requestApi(`/careers/roles/${roleId}`),
  getRoleSkills: (roleId) => requestApi(`/careers/roles/${roleId}/skills`),
  getSkillGaps: (params = {}) => requestApi("/careers/skill-gaps", { params }),
  compareRoles: (roleIds) =>
    requestApi("/careers/roles/compare", {
      params: { role_ids: roleIds.join(",") },
    }),
  setTargetRole: (payload) =>
    requestApi("/careers/target-role", { method: "POST", body: payload }),
  updateSkillStatus: (payload) =>
    requestApi("/careers/skills/status", { method: "POST", body: payload }),
  getReadiness: () => requestApi("/careers/readiness"),
};
