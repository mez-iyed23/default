/**
 * Client HTTP du module presences (P3).
 *
 * Integration P1 :
 *  - base URL ``/api/v1/attendance`` (convention du routeur partage) ;
 *  - authentification par jeton DRF ``Authorization: Token <cle>`` (pose par
 *    ``/api/v1/auth/login/``) ou, a defaut, session Django + CSRF ;
 *  - erreurs au format partage ``{error: {code, message, details}}``.
 */
import { getApiBaseUrl } from "../../services/api";

// Base relative ("/api/v1") en dev : le serveur Vite la proxy vers le
// backend local. En production (sites statiques séparés, ex. Render), il
// n'y a pas de proxy : il faut l'URL absolue configurée (VITE_API_BASE_URL /
// "Configurer le serveur API"), sinon la requête part vers l'origine du
// frontend lui-même et retombe sur la page HTML de l'appli (404 silencieux).
function apiRoot() {
  return getApiBaseUrl();
}

function base() {
  return `${apiRoot()}/attendance`;
}

const TOKEN_KEY = "r2.token";

/** Evenement emis quand le serveur repond 401 (jeton expire ou invalide). */
export const UNAUTHORIZED_EVENT = "r2:unauthorized";

//: Cles ou le shell peut deposer le jeton renvoye par /api/v1/auth/login/.
const TOKEN_KEYS = ["p4.auth.token", "r2.token", "authToken", "token"];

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

export function storeToken(token) {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else TOKEN_KEYS.forEach((key) => {
      window.localStorage.removeItem(key);
      window.sessionStorage.removeItem(key);
    });
  } catch {
    // stockage indisponible : la session Django prend le relais.
  }
}

export function hasToken() {
  return Boolean(readToken());
}

async function request(path, { method = "GET", body, form, root } = {}) {
  root = root ?? base();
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

  const response = await fetch(`${root}${path}`, {
    method,
    headers,
    body: payload,
    credentials: "same-origin",
  });
  if (response.status === 401 && root === base()) {
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }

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

/**
 * Telechargement authentifie d'un fichier (PDF, CSV).
 *
 * Un simple `<a href>` ne transmet pas le jeton DRF : on passe par fetch
 * avec l'en-tete `Authorization` puis on declenche le telechargement du blob.
 * Fonctionne aussi en authentification par session (cookies).
 */
async function download(path, fallbackName) {
  const headers = { Accept: "*/*" };
  const token = readToken();
  if (token) headers.Authorization = `Token ${token}`;
  const response = await fetch(`${base()}${path}`, { headers, credentials: "same-origin" });
  if (!response.ok) {
    const contentType = response.headers.get("Content-Type") || "";
    const data = contentType.includes("application/json")
      ? await response.json().catch(() => ({}))
      : {};
    throw new Error(errorMessage(data, response.status));
  }
  const disposition = response.headers.get("Content-Disposition") || "";
  const filename = disposition.match(/filename="?([^";]+)"?/)?.[1] || fallbackName;
  const blobUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(blobUrl);
}

/**
 * Requete authentifiee vers n'importe quelle route ``/api/v1`` (meme jeton,
 * meme format d'erreur). Reutilisee par les autres modules (ex. emploi du
 * temps M1) pour ne pas dupliquer la gestion du jeton.
 */
export function apiRequest(path, options = {}) {
  return request(path, { root: apiRoot(), ...options });
}

/** Socle P1 : authentification et structure academique. */
export const authApi = {
  async login(matricule, password) {
    const data = await request("/auth/login/", {
      method: "POST",
      body: { matricule, password },
      root: apiRoot(),
    });
    storeToken(data.token);
    return data;
  },
  async logout() {
    try {
      await request("/auth/logout/", { method: "POST", body: {}, root: apiRoot() });
    } finally {
      storeToken("");
    }
  },
  me: () => request("/auth/me/", { root: apiRoot() }),
  /** Modules affectes a l'enseignant connecte pour l'annee courante. */
  myModules: () => request("/teaching-assignments/my-modules/", { root: apiRoot() }),
};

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
  /// URL directe : valable uniquement en authentification par session.
  justificationDocumentUrl: (id) => `${base()}/justifications/${id}/document/`,
  downloadJustificationDocument: (id) =>
    download(`/justifications/${id}/document/`, "justificatif.pdf"),

  counters: (params = {}) => request(`/counters/?${new URLSearchParams(params)}`),
  alerts: (params = {}) => request(`/alerts/?${new URLSearchParams(params)}`),

  report: (params = {}) => request(`/reports/?${new URLSearchParams(params)}`),
  reportExportUrl: (params = {}, format = "pdf") =>
    `${base()}/reports/?${new URLSearchParams({ ...params, export: format })}`,
  downloadReport: (params = {}, format = "pdf") =>
    download(
      `/reports/?${new URLSearchParams({ ...params, export: format })}`,
      `rapport_presences.${format}`,
    ),

  exclusions: (params = {}) => request(`/exclusions/?${new URLSearchParams(params)}`),
  proposeExclusion: (payload) => request("/exclusions/", { method: "POST", body: payload }),
  decideExclusion: (id, action, reason = "") =>
    request(`/exclusions/${id}/decision/`, { method: "POST", body: { action, reason } }),
  exclusionDocumentUrl: (id) => `${base()}/exclusions/${id}/document/`,
  downloadExclusionDocument: (id) => download(`/exclusions/${id}/document/`, "exclusion.pdf"),

  progresStatus: () => request("/progres/status/"),
  syncProgres: () => request("/progres/sync/", { method: "POST", body: {} }),
};

export default attendanceApi;
