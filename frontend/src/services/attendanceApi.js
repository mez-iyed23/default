/**
 * Client du module M2 — présences.
 *
 * Routes canoniques : `/api/v1/presences/` (alias `/api/v1/attendance/`).
 * Inclut un repli gracieux en mode aperçu (`VITE_DEMO_MODE`) si le backend
 * n'est pas joignable, sans masquer les erreurs métier/RBAC (400/401/403).
 */
import { m2MockService } from "../mocks/p2MockData";
import { api, getApiBaseUrl, getToken } from "./api";
import { cacheGet, cacheSet } from "./offlineCache";

/** `false` par défaut : aucune erreur d'API n'est masquée par des données fictives. */
const MODE_DEMO = String(import.meta.env.VITE_DEMO_MODE ?? "false")
  .trim()
  .toLowerCase();
const MODE_DEMO_AUTORISE = MODE_DEMO !== "false";
const MODE_DEMO_HORS_LIGNE = MODE_DEMO === "true";
const STATUTS_REPLI = new Set([0, 404, 405, 501, 502, 503, 504]);

let sourceActuelle = MODE_DEMO_HORS_LIGNE ? "demo" : "live";

export function sourceDonneesM2() {
  return sourceActuelle;
}

async function avecRepliM2(appelLive, appelMock) {
  if (MODE_DEMO_HORS_LIGNE) {
    sourceActuelle = "demo";
    return appelMock();
  }
  try {
    const resultat = await appelLive();
    sourceActuelle = "live";
    return resultat;
  } catch (erreur) {
    if (MODE_DEMO_AUTORISE && STATUTS_REPLI.has(erreur?.status ?? 0)) {
      sourceActuelle = "demo";
      return appelMock();
    }
    throw erreur;
  }
}

async function telechargerProtege(path, fallbackName) {
  const headers = { Accept: "*/*" };
  const token = getToken();
  if (token) headers.Authorization = `Token ${token}`;
  const url = `${getApiBaseUrl()}${path.startsWith("/") ? path : `/${path}`}`;
  const response = await fetch(url, { headers, credentials: "include" });
  if (!response.ok) {
    throw new Error(`Téléchargement impossible (${response.status}).`);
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

/* --- Feuilles de présence ------------------------------------------------- */

export function listerSessions(params = {}) {
  return avecRepliM2(
    () => api.get("/presences/sessions/", { query: params }),
    () => m2MockService.listerSessions(),
  );
}

export function ouvrirSession(corps) {
  return avecRepliM2(
    () => api.post("/presences/sessions/", corps),
    () => m2MockService.ouvrirSession(corps),
  );
}

export function lireRoster(sessionId) {
  return avecRepliM2(
    () => api.get(`/presences/sessions/${sessionId}/roster/`),
    () => m2MockService.lireRoster(sessionId),
  );
}

export function marquerEtudiant(sessionId, corps) {
  return avecRepliM2(
    () => api.post(`/presences/sessions/${sessionId}/records/`, corps),
    () => m2MockService.marquerEtudiant(sessionId, corps),
  );
}

export function marquerGroupe(sessionId, records) {
  return avecRepliM2(
    () => api.post(`/presences/sessions/${sessionId}/records/bulk/`, { records }),
    () => m2MockService.marquerGroupe(sessionId, records),
  );
}

export function fermerSession(sessionId) {
  return avecRepliM2(
    () => api.post(`/presences/sessions/${sessionId}/close/`),
    () => m2MockService.fermerSession(sessionId),
  );
}

/* --- QR dynamique --------------------------------------------------------- */

export function demarrerQr(sessionId) {
  return avecRepliM2(
    () => api.post(`/presences/sessions/${sessionId}/qr/start/`),
    () => m2MockService.demarrerQr(sessionId),
  );
}

export function etatQr(sessionId) {
  return avecRepliM2(
    () => api.get(`/presences/sessions/${sessionId}/qr/`),
    () => m2MockService.etatQr(sessionId),
  );
}

export function fermerQr(sessionId) {
  return avecRepliM2(
    () => api.post(`/presences/sessions/${sessionId}/qr/close/`),
    () => m2MockService.fermerQr(sessionId),
  );
}

export function scannerQr(token) {
  return avecRepliM2(
    () => api.post("/presences/qr/scan/", { token }),
    () => m2MockService.scannerQr(token),
  );
}

/* --- Justificatifs -------------------------------------------------------- */

export async function mesAbsences() {
  try {
    const data = await avecRepliM2(
      () => api.get("/presences/me/absences/"),
      () => m2MockService.mesAbsences(),
    );
    cacheSet("attendance.myAbsences", data);
    return data;
  } catch (e) {
    const cached = cacheGet("attendance.myAbsences");
    if (cached != null) return cached;
    throw e;
  }
}

export function deposerJustificatif(recordId, { reason, document } = {}) {
  const corps = new FormData();
  corps.append("reason", reason ?? "");
  if (document) corps.append("document", document);
  return avecRepliM2(
    () => api.post(`/presences/absences/${recordId}/justification/`, corps),
    () => m2MockService.deposerJustificatif(recordId, { reason, document }),
  );
}

export function listerJustificatifs(params = {}) {
  return avecRepliM2(
    () => api.get("/presences/justifications/", { query: params }),
    () => m2MockService.listerJustificatifs(params),
  );
}

export function deciderJustificatif(justificationId, action, reason = "") {
  return avecRepliM2(
    () =>
      api.post(`/presences/justifications/${justificationId}/decision/`, {
        action,
        reason,
      }),
    () => m2MockService.deciderJustificatif(justificationId, action, reason),
  );
}

export function telechargerDocumentJustificatif(justificationId) {
  if (sourceActuelle === "demo" || MODE_DEMO_HORS_LIGNE) {
    throw new Error("Document PDF de démonstration non généré hors ligne.");
  }
  return telechargerProtege(
    `/presences/justifications/${justificationId}/document/`,
    `justificatif-${justificationId}.pdf`,
  );
}

/* --- Suivi des absences (P-04 / P-05) ------------------------------------ */

export async function mesCompteurs() {
  try {
    const data = await avecRepliM2(
      () => api.get("/presences/counters/"),
      () => m2MockService.mesCompteurs(),
    );
    cacheSet("attendance.myCounters", data);
    return data;
  } catch (e) {
    const cached = cacheGet("attendance.myCounters");
    if (cached != null) return cached;
    throw e;
  }
}

export function mesAlertes() {
  return avecRepliM2(
    () => api.get("/presences/alerts/"),
    () => m2MockService.mesAlertes(),
  );
}

/** TB-01 : compteurs d'absences du perimetre (N1/N2/N3), filtrables. */
export function listerCompteurs(params = {}) {
  return api.get("/presences/counters/", { query: params });
}

/* --- Reglage N1 du comptage des absences (RG-11 / RG-12) ------------------ */
/* Pas de repli demo : un reglage de seuil ne peut pas etre simule. */

export function lirePolitiqueAbsences(moduleId) {
  return api.get(`/presences/modules/${moduleId}/absence-policy/`);
}

export function majPolitiqueAbsences(moduleId, corps) {
  return api.put(`/presences/modules/${moduleId}/absence-policy/`, corps);
}

/* --- Rapports, Exclusions & PROGRES (B1 / B2 / B3) ------------------------ */

export function rapportPresences(params = {}) {
  return avecRepliM2(
    () => api.get("/presences/reports/", { query: params }),
    () => m2MockService.rapport(params),
  );
}

export function deciderAlerte(alertId, action, reason = "") {
  return avecRepliM2(
    () =>
      api.post(`/presences/alerts/${alertId}/decision/`, {
        action,
        reason,
      }),
    () => m2MockService.deciderAlerte(alertId, action, reason),
  );
}

export function deciderRapportItem({ item_type, item_id, action, reason = "" }) {
  return avecRepliM2(
    () =>
      api.post("/presences/reports/decision/", {
        item_type,
        item_id,
        action,
        reason,
      }),
    () => m2MockService.deciderRapport({ item_type, item_id, action, reason }),
  );
}

export function telechargerRapportPresences(params = {}, format = "pdf") {
  if (sourceActuelle === "demo" || MODE_DEMO_HORS_LIGNE) {
    const contenu = JSON.stringify(m2MockService.rapport(params), null, 2);
    const blob = new Blob([contenu], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const lien = document.createElement("a");
    lien.href = url;
    lien.download = `rapport_presences_demo.${format === "csv" ? "csv" : "txt"}`;
    document.body.appendChild(lien);
    lien.click();
    lien.remove();
    URL.revokeObjectURL(url);
    return Promise.resolve();
  }
  const qs = new URLSearchParams({ ...params, export: format }).toString();
  return telechargerProtege(`/presences/reports/?${qs}`, `rapport_presences.${format}`);
}

export function listerExclusions(params = {}) {
  return avecRepliM2(
    () => api.get("/presences/exclusions/", { query: params }),
    () => m2MockService.listerExclusions(),
  );
}

export function previsualiserExclusion(studentId, moduleId) {
  return avecRepliM2(
    () =>
      api.get("/presences/exclusions/preview/", {
        query: { student_id: studentId, module_id: moduleId },
      }),
    () => ({
      student: { id: studentId, name: `Étudiant #${studentId}`, matricule: "" },
      module: { id: moduleId, code: `M${moduleId}`, name: `Module #${moduleId}` },
      summary: {
        total_sessions: 0,
        absent_count: 0,
        justified_count: 0,
        unjustified_count: 0,
        attendance_rate: "0",
      },
      history: [],
    }),
  );
}

export function proposerExclusion(payload) {
  return avecRepliM2(
    () => api.post("/presences/exclusions/", payload),
    () => m2MockService.proposerExclusion(payload),
  );
}

export function deciderExclusion(id, action, reason = "") {
  return avecRepliM2(
    () => api.post(`/presences/exclusions/${id}/decision/`, { action, reason }),
    () => m2MockService.deciderExclusion(id, action, reason),
  );
}

export function telechargerDocumentExclusion(id) {
  if (sourceActuelle === "demo" || MODE_DEMO_HORS_LIGNE) {
    throw new Error("Document officiel PDF disponible uniquement avec le backend actif.");
  }
  return telechargerProtege(`/presences/exclusions/${id}/document/`, `exclusion-${id}.pdf`);
}

export function statutProgres() {
  return avecRepliM2(
    () => api.get("/presences/progres/status/"),
    () => m2MockService.progresStatus(),
  );
}

export function synchroniserProgres() {
  return avecRepliM2(
    () => api.post("/presences/progres/sync/", {}),
    () => ({ synced: 2, failed: 0 }),
  );
}
