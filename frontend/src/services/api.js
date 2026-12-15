const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/+$/, "");

const TOKEN_STORAGE_KEY = "careerpilot_access_token";

export function getStoredToken() {
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token) {
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request(path, { method = "GET", body, params, token } = {}) {
  const url = new URL(`${API_BASE_URL}${path}`);
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    });
  }

  const headers = { Accept: "application/json" };
  const authToken = token ?? getStoredToken();
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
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
      "Unable to reach the CareerPilot backend API. Confirm the FastAPI server is running."
    );
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : null;

  if (!response.ok) {
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : data?.error?.message || `Request failed (${response.status})`;
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }

  return data;
}

export const authApi = {
  registerStudent: (payload) =>
    request("/auth/register", { method: "POST", body: payload }),
  login: (payload) =>
    request("/auth/login", { method: "POST", body: payload }),
  me: (token) => request("/auth/me", { token }),
  logout: (token) => request("/auth/logout", { method: "POST", token }),
};

export const studentApi = {
  getProfile: () => request("/students/profile"),
  updateProfile: (payload) =>
    request("/students/profile", { method: "PUT", body: payload }),
  listCareers: () => request("/careers/"),
  listSkills: () => request("/skills/"),
  setMySkill: (skillId, proficiency) =>
    request(`/skills/mine/${skillId}`, {
      method: "PUT",
      params: { proficiency },
    }),
  listAssessments: () => request("/assessments/"),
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
  listCareers: () => request("/careers/"),
  createCareer: (payload) =>
    request("/careers/", { method: "POST", body: payload }),
  listSkills: () => request("/skills/"),
  createSkill: (payload) =>
    request("/skills/", { method: "POST", body: payload }),
  listAssessments: () => request("/assessments/"),
  createAssessment: (payload) =>
    request("/assessments/", { method: "POST", body: payload }),
  addQuestion: (assessmentId, payload) =>
    request(`/assessments/${assessmentId}/questions`, {
      method: "POST",
      body: payload,
    }),
  listResources: () => request("/resources/"),
  createResource: (payload) =>
    request("/resources/", { method: "POST", params: payload }),
};
