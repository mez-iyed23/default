/**
 * Client du module M2 — présences.
 *
 * Routes canoniques : `/api/v1/presences/` (alias `/api/v1/attendance/`).
 */
import { api } from "./api";

/* --- Feuilles de présence ------------------------------------------------- */

export function listerSessions(params = {}) {
  return api.get("/presences/sessions/", { query: params });
}

export function ouvrirSession(corps) {
  return api.post("/presences/sessions/", corps);
}

export function lireRoster(sessionId) {
  return api.get(`/presences/sessions/${sessionId}/roster/`);
}

export function marquerEtudiant(sessionId, corps) {
  return api.post(`/presences/sessions/${sessionId}/records/`, corps);
}

export function marquerGroupe(sessionId, records) {
  return api.post(`/presences/sessions/${sessionId}/records/bulk/`, { records });
}

export function fermerSession(sessionId) {
  return api.post(`/presences/sessions/${sessionId}/close/`);
}

/* --- QR dynamique --------------------------------------------------------- */

export function demarrerQr(sessionId) {
  return api.post(`/presences/sessions/${sessionId}/qr/start/`);
}

export function etatQr(sessionId) {
  return api.get(`/presences/sessions/${sessionId}/qr/`);
}

export function fermerQr(sessionId) {
  return api.post(`/presences/sessions/${sessionId}/qr/close/`);
}

export function scannerQr(token) {
  return api.post("/presences/qr/scan/", { token });
}

/* --- Justificatifs -------------------------------------------------------- */

export function mesAbsences() {
  return api.get("/presences/me/absences/");
}

export function deposerJustificatif(recordId, { reason, document } = {}) {
  const corps = new FormData();
  corps.append("reason", reason ?? "");
  if (document) corps.append("document", document);
  return api.post(`/presences/absences/${recordId}/justification/`, corps);
}

export function listerJustificatifs(params = {}) {
  return api.get("/presences/justifications/", { query: params });
}

export function deciderJustificatif(justificationId, action, reason = "") {
  return api.post(`/presences/justifications/${justificationId}/decision/`, {
    action,
    reason,
  });
}

/* --- Suivi des absences (P-04 / P-05) ------------------------------------ */

export function mesCompteurs() {
  return api.get("/presences/counters/");
}

export function mesAlertes() {
  return api.get("/presences/alerts/");
}
