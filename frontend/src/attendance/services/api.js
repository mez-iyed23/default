/**
 * Client HTTP du module presences (P3).
 *
 * Integration P1 :
 *  - base URL ``/api/v1/attendance`` (convention du routeur partage) ;
 *  - authentification par jeton DRF ``Authorization: Token <cle>`` (pose par
 *    ``/api/v1/auth/login/``) ou, a defaut, session Django + CSRF ;
 *  - erreurs au format partage ``{error: {code, message, details}}``.
 */
const BASE = "/api/v1/attendance";

//: Cles ou le shell peut deposer le jeton renvoye par /api/v1/auth/login/.
const TOKEN_KEYS = ["r2.token", "authToken", "token"];

function readToken() {
  for (const key of TOKEN_KEYS) {
    try {
      const value = window.localStorage.getItem(key) || window.sessionStorage.getItem(key);
      if (value) return value;
    } catch {
      // stockage indisponible (navigation privee) : on continue.
    }
  }
  return "";
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

function errorMessage(data, status) {
  if (data && typeof data === "object") {
    if (data.error && typeof data.error === "object") {
      const details = data.error.details;
      if (details && typeof details === "object") {
        const first = Object.values(details)[0];
        if (Array.isArray(first) && first.length) return String(first[0]);
        if (typeof first === "string") return first;
      }
      if (data.error.message) return data.error.message;
    }
    if (data.detail) return String(data.detail);
  }
  return `Erreur ${status}`;
}

async function request(path, { method = "GET", body, form } = {}) {
  const headers = { Accept: "application/json" };
  const token = readToken();
  if (token) {
    headers.Authorization = `Token ${token}`;
  } else if (method !== "GET") {
    headers["X-CSRFToken"] = csrfToken();
  }
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const response = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: payload,
    credentials: "same-origin",
  });

  const contentType = response.headers.get("Content-Type") || "";
  const data = contentType.includes("application/json")
    ? await response.json().catch(() => ({}))
    : await response.text();

  if (!response.ok) {
    const error = new Error(errorMessage(data, response.status));
    error.status = response.status;
    error.payload = data;
    throw error;
  }
  return data;
}

export const attendanceApi = {
  listSessions: (params = {}) => request(`/sessions/?${new URLSearchParams(params)}`),
  openSession: (session) => request("/sessions/", { method: "POST", body: session }),
  roster: (sessionId, query = "") =>
    request(`/sessions/${sessionId}/roster/${query ? `?q=${encodeURIComponent(query)}` : ""}`),
  mark: (sessionId, student) =>
    request(`/sessions/${sessionId}/records/`, { method: "POST", body: student }),
  bulkMark: (sessionId, records) =>
    request(`/sessions/${sessionId}/records/bulk/`, { method: "POST", body: { records } }),
  closeSession: (sessionId) =>
    request(`/sessions/${sessionId}/close/`, { method: "POST", body: {} }),

  startQr: (sessionId) => request(`/sessions/${sessionId}/qr/start/`, { method: "POST", body: {} }),
  qrState: (sessionId) => request(`/sessions/${sessionId}/qr/`),
  closeQr: (sessionId) => request(`/sessions/${sessionId}/qr/close/`, { method: "POST", body: {} }),
  scan: (token) => request("/qr/scan/", { method: "POST", body: { token } }),

  myAbsences: () => request("/me/absences/"),
  submitJustification: (recordId, { reason, file }) => {
    const form = new FormData();
    form.append("reason", reason);
    form.append("document", file);
    return request(`/absences/${recordId}/justification/`, { method: "POST", form });
  },
  justifications: (params = {}) => request(`/justifications/?${new URLSearchParams(params)}`),
  decideJustification: (id, action, reason = "") =>
    request(`/justifications/${id}/decision/`, { method: "POST", body: { action, reason } }),
  justificationDocumentUrl: (id) => `${BASE}/justifications/${id}/document/`,

  counters: (params = {}) => request(`/counters/?${new URLSearchParams(params)}`),
  alerts: (params = {}) => request(`/alerts/?${new URLSearchParams(params)}`),

  report: (params = {}) => request(`/reports/?${new URLSearchParams(params)}`),
  reportExportUrl: (params = {}, format = "pdf") =>
    `${BASE}/reports/?${new URLSearchParams({ ...params, export: format })}`,

  exclusions: (params = {}) => request(`/exclusions/?${new URLSearchParams(params)}`),
  proposeExclusion: (payload) => request("/exclusions/", { method: "POST", body: payload }),
  decideExclusion: (id, action, reason = "") =>
    request(`/exclusions/${id}/decision/`, { method: "POST", body: { action, reason } }),
  exclusionDocumentUrl: (id) => `${BASE}/exclusions/${id}/document/`,

  progresStatus: () => request("/progres/status/"),
  syncProgres: () => request("/progres/sync/", { method: "POST", body: {} }),
};

export default attendanceApi;
