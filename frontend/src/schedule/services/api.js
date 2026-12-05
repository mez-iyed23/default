/**
 * Client HTTP du module M1 - emploi du temps (``/api/v1/schedule``).
 *
 * Passe par le client partage de la coquille (``services/api.js`` : base
 * ``VITE_API_BASE_URL``, jeton DRF ou session + CSRF, enveloppe d'erreur P1) :
 * une erreur porte ``status``, ``message`` et ``payload`` (corps P1 complet,
 * ex. ``payload.error.details.conflicts`` pour un 409).
 */
import { API_BASE_URL, ApiError, getToken, request } from "../../services/api";
import { cacheGet, cacheSet } from "../../services/offlineCache";

const call = (path, options) => request(path, options);

async function cachedCall(key, path, options) {
  try {
    const data = await request(path, options);
    cacheSet(key, data);
    return data;
  } catch (error) {
    const cached = cacheGet(key);
    if (cached != null) return cached;
    throw error;
  }
}

const qs = (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ""),
  );
  const query = new URLSearchParams(clean).toString();
  return query ? `?${query}` : "";
};

const results = (data) => (Array.isArray(data) ? data : data?.results || []);

/** Telecharge un PDF protege (binaire) : le client JSON ne convient pas. */
async function downloadPdf(path, params, fallbackName) {
  const headers = { Accept: "application/pdf" };
  const token = getToken();
  if (token) headers.Authorization = `Token ${token}`;
  const response = await fetch(`${API_BASE_URL}${path}${qs(params)}`, { headers, credentials: "include" });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ApiError(payload?.error?.message || `Téléchargement impossible (${response.status}).`, {
      status: response.status,
      data: payload,
    });
  }
  const disposition = response.headers.get("Content-Disposition") || "";
  const filename = disposition.match(/filename="?([^";]+)"?/)?.[1] || fallbackName;
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export const scheduleApi = {
  // Vues d'emploi du temps (cache local pour consultation hors-ligne)
  week: (params) => cachedCall(`schedule.week.${qs(params)}`, `/schedule/timetable/week/${qs(params)}`),
  semester: (params) => cachedCall(`schedule.semester.${qs(params)}`, `/schedule/timetable/semester/${qs(params)}`),
  overview: (params) => cachedCall(`schedule.overview.${qs(params)}`, `/schedule/timetable/overview/${qs(params)}`),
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
  /** CDC M1 : rapport des conflits constates sur une periode. */
  conflictReport: (params) => call(`/schedule/conflicts/report/${qs(params)}`),

  // CDC M5 / M6 : rapports et editions PDF (perimetre du role, cote serveur)
  occupancy: (params) => call(`/schedule/reports/occupancy/${qs(params)}`),
  workload: (params) => call(`/schedule/reports/workload/${qs(params)}`),
  departments: (params) => call(`/schedule/reports/departments/${qs(params)}`),
  timetablePdf: (params) => downloadPdf("/schedule/reports/timetable.pdf", params, "emploi-du-temps.pdf"),
  occupancyPdf: (params) => downloadPdf("/schedule/reports/occupancy.pdf", params, "occupation-salles.pdf"),
  workloadPdf: (params) => downloadPdf("/schedule/reports/workload.pdf", params, "charge-enseignante.pdf"),

  // Rattrapages
  requestMakeup: (id, body) => call(`/schedule/sessions/${id}/makeup/`, { method: "POST", body }),
  decideMakeup: (id, action, reason = "") =>
    call(`/schedule/sessions/${id}/makeup-decision/`, { method: "POST", body: { action, reason } }),

  // Cours supplementaires : demande de l'enseignant au departement
  extraClasses: (params) => call(`/schedule/extra-classes/${qs(params)}`),
  requestExtraClass: (body) => call("/schedule/extra-classes/", { method: "POST", body }),
  decideExtraClass: (id, action, reason = "") =>
    call(`/schedule/extra-classes/${id}/decision/`, { method: "POST", body: { action, reason } }),

  // M2/M3 : compteur QR de 5 minutes (absence presumee + notifications)
  qrDeadlines: (params) => call(`/schedule/qr-deadlines/${qs(params)}`),
  qrDeadline: (id) => call(`/schedule/sessions/${id}/qr-deadline/`),
  declareQrNoShow: (id) => call(`/schedule/sessions/${id}/qr-deadline/`, { method: "POST", body: {} }),
  resetQrDeadline: (id) => call(`/schedule/sessions/${id}/qr-deadline/reset/`, { method: "POST", body: {} }),

  // CDC M3 : absences enseignants
  teacherAbsences: () => call("/schedule/teacher-absences/"),
  declareAbsence: (sessionId, reason) =>
    call(`/schedule/sessions/${sessionId}/absence/`, { method: "POST", body: { reason } }),
  regularizeAbsence: (id, reason) =>
    call(`/schedule/teacher-absences/${id}/regularize/`, { method: "POST", body: { reason } }),
  decideAbsence: (id, action, reason = "") =>
    call(`/schedule/teacher-absences/${id}/decision/`, { method: "POST", body: { action, reason } }),

  // CDC M1 / RG-02 : grille horaire officielle (normale ou Ramadan, pause du
  // departement) et calendrier academique. `date` selectionne la grille Ramadan.
  slots: (params) => call(`/schedule/slots/${qs(params)}`),

  // CDC M0 : parametrage du departement (RG-02, RG-15, RG-18)
  departmentSettings: (department, academicYear) =>
    call(`/schedule/department-settings/${qs({ department, academic_year: academicYear })}`),
  updateDepartmentSettings: (department, academicYear, body) =>
    call("/schedule/department-settings/", {
      method: "PUT",
      body: { department, academic_year: academicYear, ...body },
    }),
  calendar: (params) => call(`/schedule/calendar/${qs(params)}`).then(results),
  createCalendarEntry: (body) => call("/schedule/calendar/", { method: "POST", body }),
  updateCalendarEntry: (id, body) => call(`/schedule/calendar/${id}/`, { method: "PUT", body }),
  deleteCalendarEntry: (id) => call(`/schedule/calendar/${id}/`, { method: "DELETE" }),

  // CDC M1 : examens (EMD)
  exams: (params) => call(`/schedule/exams/${qs({ page_size: 100, ...params })}`).then(results),
  createExam: (body) => call("/schedule/exams/", { method: "POST", body }),
  updateExam: (id, body) => call(`/schedule/exams/${id}/`, { method: "PATCH", body }),
  deleteExam: (id) => call(`/schedule/exams/${id}/`, { method: "DELETE" }),
  publishExam: (id) => call(`/schedule/exams/${id}/publish/`, { method: "POST", body: {} }),
  checkExamConflicts: (body) => call("/schedule/exams/conflicts/", { method: "POST", body }),
  examPdf: (params) => downloadPdf("/schedule/reports/emd.pdf", params, "planning-examens.pdf"),

  // Salles et disponibilite
  rooms: (params) => cachedCall(`schedule.rooms.${qs({ page_size: 100, ...params })}`, `/schedule/rooms/${qs({ page_size: 100, ...params })}`).then(results),
  createRoom: (body) => call("/schedule/rooms/", { method: "POST", body }),
  updateRoom: (id, body) => call(`/schedule/rooms/${id}/`, { method: "PATCH", body }),
  availability: (params) => call(`/schedule/rooms/availability/${qs(params)}`),

  // Reservation directe d'une salle par un enseignant (confirmation immediate,
  // notification du departement, aucun circuit d'approbation).
  roomBookings: (params) =>
    call(`/schedule/room-bookings/${qs({ page_size: 200, ...params })}`).then(results),
  createRoomBooking: (body) =>
    call("/schedule/room-bookings/", { method: "POST", body }),

  // Publication
  publications: (params) => call(`/schedule/publications/${qs({ page_size: 100, ...params })}`).then(results),
  requestPublication: (semester, comment = "") =>
    call("/schedule/publications/", { method: "POST", body: { semester, comment } }),
  // CDC §3 : le chef de departement publie lui-meme son emploi du temps.
  publishNow: (semester, comment = "") =>
    call("/schedule/publications/publish/", { method: "POST", body: { semester, comment } }),
  approvePublication: (id, reason = "") =>
    call(`/schedule/publications/${id}/approve/`, { method: "POST", body: { reason } }),
  rejectPublication: (id, reason) =>
    call(`/schedule/publications/${id}/reject/`, { method: "POST", body: { reason } }),
  cancelPublication: (id) => call(`/schedule/publications/${id}/cancel/`, { method: "POST", body: {} }),

  // RG-21 / E-10 : choix de l'etudiant endette en cas de chevauchement
  myDebtChoices: () => call("/schedule/debt-choices/mine/"),
  debtChoice: (debtEnrollmentId) => call(`/schedule/debt-choices/${debtEnrollmentId}/`),
  chooseDebtSession: (debtEnrollmentId, sessionId) =>
    call(`/schedule/debt-choices/${debtEnrollmentId}/`, { method: "POST", body: { session: sessionId } }),

  // Socle P1 (structure academique) pour les listes de choix
  programs: () => call(`/programs/${qs({ page_size: 100 })}`).then(results),
  semesters: (program) => call(`/semesters/${qs({ program, page_size: 100 })}`).then(results),
  modules: (program) => call(`/modules/${qs({ program, page_size: 100 })}`).then(results),
  teachersFor: (module, academicYear) =>
    call(`/teaching-assignments/${qs({ module, academic_year: academicYear, page_size: 100 })}`).then(results),
  /** Modules affectes a l'enseignant connecte (demande de cours supplementaire). */
  myModules: () => call("/teaching-assignments/my-modules/").then(results),
  faculties: () => call(`/faculties/${qs({ page_size: 100 })}`).then(results),
  academicYears: () => call(`/academic-years/${qs({ page_size: 100 })}`).then(results),
};

export default scheduleApi;
