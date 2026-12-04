/**
 * Client HTTP du module M1 - emploi du temps (``/api/v1/schedule``).
 *
 * Passe par le client partage de la coquille (``services/api.js`` : base
 * ``VITE_API_BASE_URL``, jeton DRF ou session + CSRF, enveloppe d'erreur P1) :
 * une erreur porte ``status``, ``message`` et ``payload`` (corps P1 complet,
 * ex. ``payload.error.details.conflicts`` pour un 409).
 */
import { request } from "../../services/api";

const call = (path, options) => request(path, options);

const qs = (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ""),
  );
  const query = new URLSearchParams(clean).toString();
  return query ? `?${query}` : "";
};

const results = (data) => (Array.isArray(data) ? data : data?.results || []);

export const scheduleApi = {
  // Vues d'emploi du temps
  week: (params) => call(`/schedule/timetable/week/${qs(params)}`),
  semester: (params) => call(`/schedule/timetable/semester/${qs(params)}`),
  overview: (params) => call(`/schedule/timetable/overview/${qs(params)}`),
  /** Telecharge l'emploi du temps au format iCalendar (agenda telephone, Outlook, Google). */
  async exportIcs(params) {
    const text = await call(`/schedule/timetable/ics/${qs(params)}`);
    const url = URL.createObjectURL(new Blob([text], { type: "text/calendar;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "emploi-du-temps.ics";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
  sessions: (params) => call(`/schedule/sessions/${qs({ page_size: 100, ...params })}`),
  session: (id) => call(`/schedule/sessions/${id}/`),

  // Seances
  createSession: (body) => call("/schedule/sessions/", { method: "POST", body }),
  updateSession: (id, body) => call(`/schedule/sessions/${id}/`, { method: "PATCH", body }),
  deleteSession: (id) => call(`/schedule/sessions/${id}/`, { method: "DELETE" }),
  cancelSession: (id, reason) => call(`/schedule/sessions/${id}/cancel/`, { method: "POST", body: { reason } }),
  checkConflicts: (body) => call("/schedule/sessions/conflicts/", { method: "POST", body }),

  // Rattrapages
  requestMakeup: (id, body) => call(`/schedule/sessions/${id}/makeup/`, { method: "POST", body }),
  decideMakeup: (id, action, reason = "") =>
    call(`/schedule/sessions/${id}/makeup-decision/`, { method: "POST", body: { action, reason } }),

  // Salles et disponibilite
  rooms: (params) => call(`/schedule/rooms/${qs({ page_size: 100, ...params })}`).then(results),
  createRoom: (body) => call("/schedule/rooms/", { method: "POST", body }),
  updateRoom: (id, body) => call(`/schedule/rooms/${id}/`, { method: "PATCH", body }),
  availability: (params) => call(`/schedule/rooms/availability/${qs(params)}`),

  // Publication
  publications: (params) => call(`/schedule/publications/${qs({ page_size: 100, ...params })}`).then(results),
  requestPublication: (semester, comment = "") =>
    call("/schedule/publications/", { method: "POST", body: { semester, comment } }),
  approvePublication: (id, reason = "") =>
    call(`/schedule/publications/${id}/approve/`, { method: "POST", body: { reason } }),
  rejectPublication: (id, reason) =>
    call(`/schedule/publications/${id}/reject/`, { method: "POST", body: { reason } }),
  cancelPublication: (id) => call(`/schedule/publications/${id}/cancel/`, { method: "POST", body: {} }),

  // Socle P1 (structure academique) pour les listes de choix
  programs: () => call(`/programs/${qs({ page_size: 100 })}`).then(results),
  semesters: (program) => call(`/semesters/${qs({ program, page_size: 100 })}`).then(results),
  modules: (program) => call(`/modules/${qs({ program, page_size: 100 })}`).then(results),
  teachersFor: (module, academicYear) =>
    call(`/teaching-assignments/${qs({ module, academic_year: academicYear, page_size: 100 })}`).then(results),
  faculties: () => call(`/faculties/${qs({ page_size: 100 })}`).then(results),
};

export default scheduleApi;
