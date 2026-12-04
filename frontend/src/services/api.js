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

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/+$/, "");

/** `auto` | `token` | `session` — voir VITE_AUTH_MODE. */
export const AUTH_MODE = (import.meta.env.VITE_AUTH_MODE || "auto").toLowerCase();

const TOKEN_STORAGE_KEY = "p4.auth.token";
const SAFE_METHODS = ["GET", "HEAD", "OPTIONS"];

export class ApiError extends Error {
  constructor(message, { status = 0, data = null, url = "" } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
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
    await fetch(`${API_BASE_URL}/auth/csrf/`, { credentials: "include" });
  } catch {
    /* endpoint facultatif : Django peut déjà avoir posé le cookie. */
  }
  return getCookie("csrftoken");
}

/* -------------------------------------------------------------------------- */
/* Requête                                                                    */
/* -------------------------------------------------------------------------- */

function construireUrl(path, query) {
  const url = /^https?:\/\//i.test(path)
    ? path
    : `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;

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

function extraireMessage(data, fallback) {
  if (!data) return fallback;
  if (typeof data === "string") return data;
  if (typeof data.detail === "string") return data.detail;
  if (typeof data.message === "string") return data.message;
  if (typeof data === "object") {
    const premiere = Object.entries(data)[0];
    if (premiere) {
      const [, valeur] = premiere;
      const texte = Array.isArray(valeur) ? valeur[0] : valeur;
      if (typeof texte === "string") return `${premiere[0]} : ${texte}`;
    }
  }
  return fallback;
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
};

export default api;
