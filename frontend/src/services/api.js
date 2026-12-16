const BACKEND_BASE_URL = (
  import.meta.env.VITE_BACKEND_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || `${BACKEND_BASE_URL}/api/v1`
).replace(/\/+$/, "");

const MODULE1_API_BASE = `${BACKEND_BASE_URL}/api`;
const TOKEN_STORAGE_KEY = "careerpilot_access_token";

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

  let response;
  try {
    response = await fetch(url.toString(), {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error(
      "Unable to reach the CareerPilot backend API. Please verify the server is running."
    );
  }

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
  verifyEmail: (token) =>
    requestApi("/auth/verify-email", { params: { token }, includeAuth: false }),
  loginStudent: (payload) =>
    requestApi("/auth/student/login", { method: "POST", body: payload, includeAuth: false }),
  loginAdmin: (payload) =>
    requestApi("/auth/admin/login", { method: "POST", body: payload, includeAuth: false }),
  forgotPassword: (email) =>
    requestApi("/auth/forgot-password", { method: "POST", body: { email }, includeAuth: false }),
  resetPassword: (payload) =>
    requestApi("/auth/reset-password", { method: "POST", body: payload, includeAuth: false }),
  me: (token) => requestApi("/auth/me", { token }),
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

export const adminApi = {
  getDashboardStats: () => requestApi("/admin/dashboard/stats"),
  listStudents: (filters = {}) => requestApi("/admin/students", { params: filters }),
  getStudent: (studentId) => requestApi(`/admin/students/${studentId}`),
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
  listResources: () => request("/resources/"),
  createResource: (payload) =>
    request("/resources/", { method: "POST", params: payload }),
  deleteResource: (id) => request(`/resources/${id}`, { method: "DELETE" }),
};
