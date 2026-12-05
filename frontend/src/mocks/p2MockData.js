/**
 * Donnees de demonstration partagees (notifications et presences M2), alignees
 * sur `python manage.py seed_demo` (PUI · R2 Pedagogie).
 *
 * Utilisees seulement en mode apercu (`VITE_DEMO_MODE=true`, ou `auto` quand
 * le backend est injoignable). L'emploi du temps (M1) n'a pas de jeu simule :
 * il lit toujours `/api/v1/schedule/` et affiche l'erreur reelle sinon (pas de
 * fausses seances presentees comme reelles).
 */

import { ApiError } from "../services/api";

function ilYA(heures) {
  return new Date(Date.now() - heures * 3_600_000).toISOString();
}

function jourDans(jours) {
  return new Date(Date.now() + jours * 86_400_000).toISOString().slice(0, 10);
}

/** Modules de la demo (GL301-GL306), utilises par les presences simulees. */
export const MODULES_DEMO = [
  { id: 1, code: "GL301", nom: "Architecture logicielle", credits: 6, niveau: "L3", departement: "GL" },
  { id: 2, code: "GL302", nom: "Bases de données avancées", credits: 6, niveau: "L3", departement: "GL" },
  { id: 3, code: "GL303", nom: "Génie logiciel", credits: 5, niveau: "L3", departement: "GL" },
  { id: 4, code: "GL304", nom: "Réseaux et protocoles", credits: 4, niveau: "L3", departement: "GL" },
  { id: 5, code: "GL305", nom: "Systèmes d'exploitation", credits: 5, niveau: "L3", departement: "GL" },
  { id: 6, code: "GL306", nom: "Intelligence artificielle", credits: 4, niveau: "L3", departement: "GL" },
];

const etatP2 = { modules: MODULES_DEMO };


/* -------------------------------------------------------------------------- */
/* Données de repli partagées : Notifications & Présences M2 (démo)           */
/* -------------------------------------------------------------------------- */

export const MOCK_NOTIFICATIONS = [
  {
    id: 901,
    category: "workflow",
    level: "info",
    title: "Emploi du temps S1 validé (N1)",
    message: "L'emploi du temps du département Génie Logiciel est prêt pour publication.",
    created_at: ilYA(4),
    read_at: null,
  },
  {
    id: 902,
    category: "academique",
    level: "warning",
    title: "Seuil d'absences approché — GL301",
    message: "ETU-2026-015 (Karim Bensalem) est à une absence du seuil d'alerte.",
    created_at: ilYA(9),
    read_at: null,
  },
  {
    id: 903,
    category: "academique",
    level: "success",
    title: "Nouvelle ressource publiée — GL301",
    message: "Amine Cherif a déposé « Chapitre 1 — Architecture en couches ».",
    created_at: ilYA(24),
    read_at: ilYA(18),
  },
];

let etatM2 = {
  sessions: [
    {
      id: 1,
      module: 1,
      module_label: "Architecture logicielle (GL301)",
      program: 1,
      group_id: 1,
      group_label: "GL L3 — Groupe 1",
      level: 3,
      slot: "TD mardi 10:15",
      teacher_name: "Amine Cherif",
      method: "QR",
      status: "OPEN",
      session_date: new Date().toISOString().slice(0, 10),
      is_open: true,
      qr_active: false,
      students: [
        { student_id: 14, matricule: "ETU-2026-014", name: "Lina Haddad", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 15, matricule: "ETU-2026-015", name: "Karim Bensalem", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 21, matricule: "ETU-2026-021", name: "Sami Bouzid", status: "PRESENT", absence_state: "NONE" },
        { student_id: 33, matricule: "ETU-2026-033", name: "Nora Kaci", status: "PRESENT", absence_state: "NONE" },
        { student_id: 47, matricule: "ETU-2026-047", name: "Yanis Amrani", status: "PRESENT", absence_state: "NONE" },
      ],
    },
    {
      id: 2,
      module: 1,
      module_label: "Architecture logicielle (GL301)",
      program: 1,
      group_id: 1,
      group_label: "GL L3 — Groupe 1",
      level: 3,
      slot: "TP jeudi 13:30",
      teacher_name: "Amine Cherif",
      method: "MANUAL",
      status: "CLOSED",
      session_date: jourDans(-7),
      is_open: false,
      qr_active: false,
      students: [
        { student_id: 14, matricule: "ETU-2026-014", name: "Lina Haddad", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 15, matricule: "ETU-2026-015", name: "Karim Bensalem", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 21, matricule: "ETU-2026-021", name: "Sami Bouzid", status: "ABSENT", absence_state: "PENDING" },
        { student_id: 33, matricule: "ETU-2026-033", name: "Nora Kaci", status: "PRESENT", absence_state: "NONE" },
        { student_id: 47, matricule: "ETU-2026-047", name: "Yanis Amrani", status: "PRESENT", absence_state: "NONE" },
      ],
    },
  ],
  absences: [
    {
      record_id: 101,
      session_id: 2,
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-7),
      absence_state: "NONE",
      can_submit: true,
      justification: null,
      timeline: [
        { etape: "ABSENCE_ENREGISTREE", libelle: "Absence enregistrée", horodatage: ilYA(168), acteur: "Amine Cherif", fait: true },
        { etape: "JUSTIFICATIF_DEPOSE", libelle: "Justificatif déposé", horodatage: null, acteur: "Lina Haddad", fait: false },
        { etape: "DECISION_N1", libelle: "Décision N1", horodatage: null, acteur: "", fait: false },
      ],
    },
    {
      record_id: 102,
      session_id: 1,
      module_id: 2,
      module_label: "GL302 — Bases de données avancées",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-14),
      absence_state: "JUSTIFIED",
      can_submit: false,
      justification: { id: 50, reason: "Convocation administrative scolarité", status: "ACCEPTED" },
      timeline: [
        { etape: "ABSENCE_ENREGISTREE", libelle: "Absence enregistrée", horodatage: ilYA(336), acteur: "Amine Cherif", fait: true },
        { etape: "JUSTIFICATIF_DEPOSE", libelle: "Justificatif déposé", horodatage: ilYA(320), acteur: "Lina Haddad", fait: true },
        { etape: "DECISION_N1", libelle: "Décision N1", horodatage: ilYA(300), acteur: "Amina Trabelsi", fait: true },
      ],
    },
  ],
  justificatifs: [
    {
      id: 1,
      student_id: 21,
      student_name: "Sami Bouzid",
      matricule: "ETU-2026-021",
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-7),
      reason: "Certificat médical — grippe saisonnière (CHU Mustapha Pacha)",
      status: "PENDING",
      original_filename: "certificat-medical-etu021.pdf",
      rejection_reason: "",
      decided_by_name: "",
      decided_at: null,
    },
    {
      id: 2,
      student_id: 15,
      student_name: "Karim Bensalem",
      matricule: "ETU-2026-015",
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-3),
      reason: "Retard transport universitaire (attestation de ligne)",
      status: "PENDING",
      original_filename: "attestation-transport-etu015.pdf",
      rejection_reason: "",
      decided_by_name: "",
      decided_at: null,
    },
  ],
  compteurs: [
    {
      id: 1,
      module: 1,
      module_label: "GL301 — Architecture logicielle",
      total_sessions: 10,
      present_count: 8,
      absent_count: 2,
      justified_count: 0,
      unjustified_count: 1,
      pending_count: 1,
      attendance_rate: "80.00",
      absence_rate: "20.00",
      threshold_value: 2,
      threshold_reached: false,
    },
    {
      id: 2,
      module: 2,
      module_label: "GL302 — Bases de données avancées",
      total_sessions: 8,
      present_count: 7,
      absent_count: 1,
      justified_count: 1,
      unjustified_count: 0,
      pending_count: 0,
      attendance_rate: "87.50",
      absence_rate: "12.50",
      threshold_value: 2,
      threshold_reached: false,
    },
  ],
  alertes: [
    {
      id: 1,
      student_id: 15,
      student_name: "Karim Bensalem",
      matricule: "ETU-2026-015",
      module: 1,
      module_id: 1,
      module_code: "GL301",
      module_label: "GL301 — Architecture logicielle",
      audience: "DEPARTMENT",
      level: "UNJUSTIFIED_ALERT",
      message: "3 absence(s) non justifiée(s) sur 10 séance(s) pour GL301 (seuil 3/3).",
      review_status: "PENDING",
      reviewed_by_name: "",
      reviewed_at: null,
      review_reason: "",
      created_at: ilYA(8),
    },
    {
      id: 2,
      student_id: 14,
      student_name: "Lina Haddad",
      matricule: "ETU-2026-014",
      module: 1,
      module_id: 1,
      module_code: "GL301",
      module_label: "GL301 — Architecture logicielle",
      audience: "STUDENT",
      level: "UNJUSTIFIED_WARNING",
      message: "2 absence(s) non justifiée(s) sur 10 séance(s) pour GL301 (seuil 2/3).",
      review_status: "PENDING",
      reviewed_by_name: "",
      reviewed_at: null,
      review_reason: "",
      created_at: ilYA(14),
    },
  ],
  exclusions: [
    {
      id: 1,
      reference: "EXC-2026-001",
      student_id: 15,
      student_name: "Karim Bensalem",
      matricule: "ETU-2026-015",
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      status: "PROPOSED",
      reason: "Seuil de 3 absences non justifiées dépassé en TD GL301.",
      total_sessions: 10,
      absent_count: 3,
      justified_count: 0,
      unjustified_count: 3,
      attendance_rate: "70.00",
      decision_reason: "",
    },
  ],
};

function genererSvgQrDemo(texte) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="208" height="208">
    <rect width="120" height="120" fill="#ffffff"/>
    <rect x="8" y="8" width="28" height="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <rect x="16" y="16" width="12" height="12" fill="#0f766e"/>
    <rect x="84" y="8" width="28" height="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <rect x="92" y="16" width="12" height="12" fill="#1e293b"/>
    <rect x="8" y="84" width="28" height="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <rect x="16" y="92" width="12" height="12" fill="#1e293b"/>
    <path d="M46 12h10v10H46zm18 0h10v10H64zm-18 18h10v10H46zm18 8h10v10H64zM12 46h10v10H12zm18 0h10v10H30zm16 4h12v12H46zm18 0h10v10H64zm18 0h10v10H82zm18 0h8v10h-8zM46 68h10v10H46zm20 0h10v10H66zm18 4h10v10H84zm-38 14h10v10H46zm18 0h10v10H64zm18 14h20v8H82z" fill="#1e293b"/>
    <text x="60" y="116" text-anchor="middle" font-size="6" fill="#64748b">${texte.slice(0, 20)}</text>
  </svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function roleActifLocal() {
  try {
    const role = window.localStorage.getItem("p4.activeRole");
    if (role) return String(role).trim().toUpperCase();
  } catch {
    /* ignore */
  }
  return "N1";
}

export const m2MockService = {
  listerSessions() {
    return etatM2.sessions.map(({ students, ...meta }) => meta);
  },
  ouvrirSession(corps) {
    const id = etatM2.sessions.length + 1;
    const mod = etatP2.modules.find((m) => m.id === Number(corps.module)) ?? etatP2.modules[0];
    const nouvelle = {
      id,
      module: mod.id,
      module_label: `${mod.nom} (${mod.code})`,
      program: 1,
      group_id: 1,
      group_label: `GL L${corps.level || 3} — Groupe 1`,
      level: Number(corps.level) || 3,
      slot: corps.slot || "Séance manuelle",
      teacher_name: "Amine Cherif",
      method: corps.method || "MANUAL",
      status: "OPEN",
      session_date: corps.session_date || new Date().toISOString().slice(0, 10),
      is_open: true,
      qr_active: false,
      students: etatM2.sessions[0].students.map((s) => ({ ...s, status: null, absence_state: null })),
    };
    etatM2.sessions.unshift(nouvelle);
    const { students, ...meta } = nouvelle;
    return meta;
  },
  lireRoster(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId)) ?? etatM2.sessions[0];
    const { students, ...meta } = session;
    return {
      session: meta,
      students: students.map((s) => ({ ...s })),
      registered: students.filter((s) => s.status).length,
    };
  },
  marquerEtudiant(sessionId, { student_id, status }) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId));
    if (!session) throw new ApiError("Feuille introuvable.", { status: 404 });
    const etu = session.students.find((s) => s.student_id === Number(student_id));
    if (etu) {
      etu.status = status;
      etu.absence_state = status === "ABSENT" ? "UNJUSTIFIED" : "NONE";
    }
    return { ok: true };
  },
  marquerGroupe(sessionId, records = []) {
    records.forEach((r) => this.marquerEtudiant(sessionId, r));
    return { created: records.length };
  },
  fermerSession(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId));
    if (!session) throw new ApiError("Feuille introuvable.", { status: 404 });
    let createdAbsent = 0;
    session.students.forEach((s) => {
      if (!s.status) {
        s.status = "ABSENT";
        s.absence_state = "UNJUSTIFIED";
        createdAbsent += 1;
      }
    });
    session.status = "CLOSED";
    session.is_open = false;
    session.qr_active = false;
    return { already_closed: false, created_absent: createdAbsent, registered: session.students.length };
  },
  demarrerQr(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId)) ?? etatM2.sessions[0];
    session.qr_active = true;
    const token = `${session.id}.DEMO.${Math.floor(Date.now() / 15000)}`;
    return {
      session_id: session.id,
      module_label: session.module_label,
      group_label: session.group_label,
      token,
      registered: session.students.filter((s) => s.status === "PRESENT").length,
      rotation_seconds: 15,
      data_url: genererSvgQrDemo(token),
    };
  },
  etatQr(sessionId) {
    return this.demarrerQr(sessionId);
  },
  fermerQr(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId));
    if (session) session.qr_active = false;
    return { ok: true };
  },
  scannerQr(token) {
    if (!String(token || "").trim()) {
      throw new ApiError("Jeton QR invalide.", { status: 400 });
    }
    return {
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      status: "PRESENT",
      detail: "Présence enregistrée en mode démonstration.",
    };
  },
  mesAbsences() {
    return { absences: etatM2.absences.map((a) => ({ ...a })), total: etatM2.absences.length };
  },
  deposerJustificatif(recordId, { reason, document } = {}) {
    const cible = etatM2.absences.find((a) => a.record_id === Number(recordId));
    if (cible) {
      cible.absence_state = "PENDING";
      cible.can_submit = false;
      cible.justification = {
        id: Date.now(),
        reason: reason || "Justificatif déposé",
        status: "PENDING",
        original_filename: document?.name || "justificatif.pdf",
      };
      cible.timeline[1] = {
        ...cible.timeline[1],
        horodatage: new Date().toISOString(),
        fait: true,
      };
      etatM2.justificatifs.unshift({
        id: Date.now(),
        student_name: "Lina Haddad",
        matricule: "ETU-2026-014",
        module_label: cible.module_label,
        session_date: cible.session_date,
        reason: reason || "Justificatif déposé",
        status: "PENDING",
        original_filename: document?.name || "justificatif.pdf",
        rejection_reason: "",
      });
    }
    return { ok: true };
  },
  listerJustificatifs({ status } = {}) {
    return etatM2.justificatifs
      .filter((j) => !status || j.status === String(status).toUpperCase())
      .map((j) => ({ ...j }));
  },
  deciderJustificatif(id, action, reason = "") {
    const role = roleActifLocal();
    if (role !== "N1") {
      throw new ApiError("Seul le chef de département (N1) peut instruire ce justificatif.", {
        status: 403,
      });
    }
    const normalise = String(action || "").trim().toUpperCase();
    const estRejet = normalise === "REJECT" || normalise === "REJECTED" || normalise === "REJETER";
    if (estRejet && !String(reason || "").trim()) {
      throw new ApiError("Le motif de rejet est obligatoire.", { status: 400 });
    }
    const item = etatM2.justificatifs.find((j) => j.id === Number(id));
    if (!item) throw new ApiError("Justificatif introuvable.", { status: 404 });
    item.status = estRejet ? "REJECTED" : "ACCEPTED";
    item.rejection_reason = estRejet ? String(reason).trim() : "";
    item.decided_by_name = "Amina Trabelsi";
    item.decided_at = new Date().toISOString();
    return { ...item };
  },
  deciderAlerte(id, action, reason = "") {
    const role = roleActifLocal();
    if (role !== "N1") {
      throw new ApiError("Seul le chef de département (N1) peut statuer sur cette alerte.", {
        status: 403,
      });
    }
    const normalise = String(action || "").trim().toUpperCase();
    const estRejet = normalise === "REJECT" || normalise === "REJECTED" || normalise === "REJETER";
    if (estRejet && !String(reason || "").trim()) {
      throw new ApiError("Le motif de rejet est obligatoire.", { status: 400 });
    }
    const alerte = etatM2.alertes.find((a) => a.id === Number(id));
    if (!alerte) throw new ApiError("Alerte introuvable.", { status: 404 });
    alerte.review_status = estRejet ? "REJECTED" : "APPROVED";
    alerte.review_reason = String(reason || "").trim();
    alerte.reviewed_by_name = "Amina Trabelsi";
    alerte.reviewed_at = new Date().toISOString();
    return { ...alerte };
  },
  deciderRapport({ item_type, item_id, action, reason = "" }) {
    if (item_type === "justification") {
      return this.deciderJustificatif(item_id, action, reason);
    }
    return this.deciderAlerte(item_id, action, reason);
  },
  mesCompteurs() {
    return etatM2.compteurs.map((c) => ({ ...c }));
  },
  mesAlertes() {
    return etatM2.alertes.map((a) => ({ ...a }));
  },
  rapport(params = {}) {
    const role = roleActifLocal();
    if (!["A2", "N1", "N2", "N3"].includes(role)) {
      throw new ApiError("Accès refusé : vous n'avez pas accès aux rapports de présence.", {
        status: 403,
      });
    }

    const modulesAutorises =
      role === "A2"
        ? [
            { id: 1, code: "GL301", name: "Architecture logicielle", program_id: 1 },
            { id: 2, code: "GL302", name: "Bases de données avancées", program_id: 1 },
          ]
        : etatP2.modules.map((m) => ({
            id: m.id,
            code: m.code,
            name: m.nom,
            program_id: 1,
          }));

    const groupesAutorises = [
      { id: 1, code: "GL", name: "Licence Génie logiciel", department: "Génie logiciel" },
    ];

    if (
      params.module_id &&
      !modulesAutorises.some((m) => m.id === Number(params.module_id))
    ) {
      throw new ApiError(
        "Accès refusé : vous ne pouvez consulter que les rapports de vos propres modules.",
        { status: 403 },
      );
    }
    if (
      params.group_id &&
      !groupesAutorises.some((g) => g.id === Number(params.group_id))
    ) {
      throw new ApiError(
        "Accès refusé : vous ne pouvez consulter que les rapports de vos propres groupes.",
        { status: 403 },
      );
    }

    const etudiantsBase = [
      { student_id: 14, matricule: "ETU-2026-014", name: "Lina Haddad", module_id: 1, group_id: 1, total_sessions: 10, present: 8, absent: 2, justified: 1, unjustified: 1, pending: 0, attendance_rate: "80.00" },
      { student_id: 15, matricule: "ETU-2026-015", name: "Karim Bensalem", module_id: 1, group_id: 1, total_sessions: 10, present: 7, absent: 3, justified: 0, unjustified: 2, pending: 1, attendance_rate: "70.00" },
      { student_id: 21, matricule: "ETU-2026-021", name: "Sami Bouzid", module_id: 1, group_id: 1, total_sessions: 10, present: 9, absent: 1, justified: 0, unjustified: 0, pending: 1, attendance_rate: "90.00" },
      { student_id: 33, matricule: "ETU-2026-033", name: "Nora Kaci", module_id: 2, group_id: 1, total_sessions: 10, present: 9, absent: 1, justified: 1, unjustified: 0, pending: 0, attendance_rate: "90.00" },
      { student_id: 47, matricule: "ETU-2026-047", name: "Yanis Amrani", module_id: 2, group_id: 1, total_sessions: 10, present: 8, absent: 2, justified: 1, unjustified: 1, pending: 0, attendance_rate: "80.00" },
    ];

    const students = etudiantsBase.filter((row) => {
      if (params.module_id && row.module_id !== Number(params.module_id)) return false;
      if (params.group_id && row.group_id !== Number(params.group_id)) return false;
      return true;
    });

    const totalSessions = students.reduce((s, r) => s + r.total_sessions, 0);
    const totalPresent = students.reduce((s, r) => s + r.present, 0);
    const totalAbsent = students.reduce((s, r) => s + r.absent, 0);
    const rate = totalSessions ? ((totalPresent * 100) / totalSessions).toFixed(2) : "0.00";

    const allowedIds = new Set(modulesAutorises.map((m) => m.id));
    const alerts = etatM2.alertes
      .filter((a) => allowedIds.has(a.module_id ?? a.module))
      .filter((a) => !params.module_id || (a.module_id ?? a.module) === Number(params.module_id))
      .map((a) => ({ ...a }));

    const justifications = etatM2.justificatifs
      .filter((j) => allowedIds.has(j.module_id ?? 1))
      .filter((j) => !params.module_id || (j.module_id ?? 1) === Number(params.module_id))
      .map((j) => ({ ...j }));

    return {
      permissions: {
        can_decide: role === "N1",
        read_only: role !== "N1",
      },
      available_modules: modulesAutorises,
      available_groups: groupesAutorises,
      totals: {
        students: students.length,
        sessions: totalSessions,
        present: totalPresent,
        absent: totalAbsent,
        attendance_rate: rate,
      },
      students,
      alerts,
      justifications,
      decisions: etatM2.exclusions.map((e) => ({ ...e })),
    };
  },
  listerExclusions() {
    return etatM2.exclusions.map((e) => ({ ...e }));
  },
  proposerExclusion(payload) {
    const mod = etatP2.modules.find((m) => m.id === Number(payload.module_id)) ?? etatP2.modules[0];
    const nouveau = {
      id: Date.now(),
      reference: `EXC-2026-00${etatM2.exclusions.length + 1}`,
      student_id: Number(payload.student_id) || 15,
      student_name: `Étudiant #${payload.student_id || 15}`,
      matricule: `ETU-2026-0${payload.student_id || 15}`,
      module_id: mod.id,
      module_label: `${mod.code} — ${mod.nom}`,
      group_label: payload.group_label || "GL L3 — Groupe 1",
      status: "PROPOSED",
      reason: payload.reason,
      total_sessions: 10,
      absent_count: 3,
      justified_count: 0,
      unjustified_count: 3,
      attendance_rate: "70.00",
      decision_reason: "",
    };
    etatM2.exclusions.unshift(nouveau);
    return nouveau;
  },
  deciderExclusion(id, action, reason = "") {
    const item = etatM2.exclusions.find((e) => e.id === Number(id));
    if (!item) throw new ApiError("Dossier introuvable.", { status: 404 });
    item.status = action === "CONFIRM" ? "CONFIRMED" : "REJECTED";
    item.decision_reason = reason;
    return { ...item };
  },
  progresStatus() {
    return {
      configured: false,
      counts: { PENDING: 2, SENT: 7, FAILED: 0 },
    };
  },
};
