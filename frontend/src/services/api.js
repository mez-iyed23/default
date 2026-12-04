/**
 * Client API centralisé du frontend P4.
 *
 * - Base URL : VITE_API_BASE_URL (voir .env.example), http://127.0.0.1:8000/api/v1 par défaut.
 * - Authentification Token DRF  : en-tête `Authorization: Token <token>`.
 * - Authentification Session    : cookies (`credentials: "include"`) + `X-CSRFToken`
 *   sur les requêtes mutantes (jeton lu dans le cookie `csrftoken` posé par Django).
 *
 * Aucun secret ne transite ici : le client ne stocke qu'un jeton d'API éventuel,
 * jamais un mot de passe.
 */

const SERVER_URL_STORAGE_KEY = "r2.server.url";

function normalizeApiBaseUrl(value) {
  const raw = String(value || "").trim().replace(/\/+$/, "");
  if (!raw) return "";
  // Accept either "http://host:8000" or ".../api/v1"
  return /\/api\/v1$/i.test(raw) ? raw : `${raw}/api/v1`;
}

export function getConfiguredServerUrl() {
  try {
    const stored = window.localStorage.getItem(SERVER_URL_STORAGE_KEY);
    if (stored && stored.trim()) return stored.trim();
  } catch {
    /* ignore */
  }
  return (
    import.meta.env.VITE_SERVER_URL ||
    import.meta.env.VITE_API_BASE_URL?.replace(/\/api\/v1\/?$/i, "") ||
    ""
  );
}

export function setConfiguredServerUrl(url) {
  const clean = String(url || "").trim().replace(/\/+$/, "");
  try {
    if (clean) window.localStorage.setItem(SERVER_URL_STORAGE_KEY, clean);
    else window.localStorage.removeItem(SERVER_URL_STORAGE_KEY);
  } catch {
    /* ignore */
  }
  return clean;
}

export function getApiBaseUrl() {
  const configured = getConfiguredServerUrl();
  if (configured) return normalizeApiBaseUrl(configured);
  const envBase = (import.meta.env.VITE_API_BASE_URL || "").trim();
  if (envBase) return normalizeApiBaseUrl(envBase);
  // Mobile (Capacitor) has no Vite dev proxy: default to Android emulator host.
  if (typeof window !== "undefined" && window.location?.protocol === "capacitor:") {
    return "http://10.0.2.2:8000/api/v1";
  }
  return "http://127.0.0.1:8000/api/v1";
}

export const API_BASE_URL = getApiBaseUrl();

/** `auto` | `token` | `session` — voir VITE_AUTH_MODE. */
export const AUTH_MODE = (import.meta.env.VITE_AUTH_MODE || "auto").toLowerCase();

import { extraireMessage } from "./errors.js";

export { extraireMessage };

const TOKEN_STORAGE_KEY = "p4.auth.token";
const SAFE_METHODS = ["GET", "HEAD", "OPTIONS"];

export class ApiError extends Error {
  constructor(message, { status = 0, data = null, url = "" } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
    // Alias : les modules M1 / P3 lisent le corps d'erreur sous ce nom.
    this.payload = data;
    this.url = url;
  }
}

/* -------------------------------------------------------------------------- */
/* Jeton DRF                                                                  */
/* -------------------------------------------------------------------------- */

export function getToken() {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setToken(token) {
  try {
    if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    /* localStorage indisponible (mode privé) : la session reste utilisable. */
  }
}

export function clearToken() {
  setToken(null);
}

/** Jeton effectif : `token` force l'en-tête, `session` l'ignore, `auto` le déduit. */
function jetonEffectif() {
  if (AUTH_MODE === "session") return null;
  const token = getToken();
  if (AUTH_MODE === "token") return token;
  return token || null;
}

/* -------------------------------------------------------------------------- */
/* CSRF                                                                       */
/* -------------------------------------------------------------------------- */

export function getCookie(name) {
  if (typeof document === "undefined") return null;
  const cible = `${name}=`;
  const trouve = document.cookie
    .split(";")
    .map((partie) => partie.trim())
    .find((partie) => partie.startsWith(cible));
  return trouve ? decodeURIComponent(trouve.slice(cible.length)) : null;
}

/** Récupère le cookie CSRF avant une première requête mutante (si absent). */
export async function ensureCsrfCookie() {
  if (getCookie("csrftoken")) return getCookie("csrftoken");
  try {
    await fetch(`${getApiBaseUrl()}/auth/csrf/`, { credentials: "include" });
  } catch {
    /* endpoint facultatif : Django peut déjà avoir posé le cookie. */
  }
  return getCookie("csrftoken");
}

/* -------------------------------------------------------------------------- */
/* Requête                                                                    */
/* -------------------------------------------------------------------------- */

function construireUrl(path, query) {
  const base = getApiBaseUrl();
  const url = /^https?:\/\//i.test(path)
    ? path
    : `${base}${path.startsWith("/") ? path : `/${path}`}`;

  if (!query) return url;

  const parametres = new URLSearchParams();
  for (const [cle, valeur] of Object.entries(query)) {
    if (valeur === undefined || valeur === null || valeur === "") continue;
    if (Array.isArray(valeur)) valeur.forEach((item) => parametres.append(cle, item));
    else parametres.append(cle, valeur);
  }

  const chaine = parametres.toString();
  if (!chaine) return url;
  return `${url}${url.includes("?") ? "&" : "?"}${chaine}`;
}

/**
 * Envoie une requête et renvoie le corps décodé (JSON si possible).
 * @param {string} path Chemin relatif à l'API (ex. "/resources/").
 * @param {object} options { method, body, query, headers, signal, auth }
 */
export async function request(
  path,
  { method = "GET", body, query, headers = {}, signal, auth = true } = {},
) {
  const url = construireUrl(path, query);
  const entetes = { Accept: "application/json", ...headers };
  const token = auth ? jetonEffectif() : null;

  if (token) entetes.Authorization = `Token ${token}`;

  let payload = body;
  if (body !== undefined && body !== null && !(body instanceof FormData)) {
    if (typeof body === "string" || body instanceof Blob) {
      payload = body;
    } else {
      entetes["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
  }

  const methode = method.toUpperCase();
  // Le CSRF ne concerne que l'authentification par session : le jeton DRF
  // (utilisé par défaut) n'en a pas besoin.
  if (!SAFE_METHODS.includes(methode) && !token && AUTH_MODE === "session") {
    const csrf = (await ensureCsrfCookie()) || getCookie("csrftoken");
    if (csrf) entetes["X-CSRFToken"] = csrf;
  }

  let reponse;
  try {
    reponse = await fetch(url, {
      method: methode,
      headers: entetes,
      body: payload,
      credentials: "include",
      signal,
    });
  } catch (erreur) {
    if (erreur?.name === "AbortError") throw erreur;
    throw new ApiError("Impossible de joindre le serveur.", { url });
  }

  let donnees = null;
  if (reponse.status !== 204 && reponse.status !== 205) {
    const type = reponse.headers.get("content-type") || "";
    try {
      donnees = type.includes("application/json")
        ? await reponse.json()
        : await reponse.text();
    } catch {
      donnees = null;
    }
  }

  if (!reponse.ok) {
    if (reponse.status === 401) clearToken();
    throw new ApiError(
      extraireMessage(donnees, `Erreur ${reponse.status} (${reponse.statusText}).`),
      { status: reponse.status, data: donnees, url },
    );
  }

  return donnees;
}

/* -------------------------------------------------------------------------- */
/* Raccourcis                                                                 */
/* -------------------------------------------------------------------------- */

export const api = {
  request,
  get: (path, options) => request(path, { ...options, method: "GET" }),
  post: (path, body, options) => request(path, { ...options, method: "POST", body }),
  put: (path, body, options) => request(path, { ...options, method: "PUT", body }),
  patch: (path, body, options) => request(path, { ...options, method: "PATCH", body }),
  delete: (path, options) => request(path, { ...options, method: "DELETE" }),
  getToken,
  setToken,
  clearToken,
  getCookie,
  getApiBaseUrl,
  getConfiguredServerUrl,
  setConfiguredServerUrl,
};

export default api;
