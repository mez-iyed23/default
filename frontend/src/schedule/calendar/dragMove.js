/**
 * Logique du glisser-deposer de l'emploi du temps (sans React, testable avec
 * `node --test`).
 *
 * Le serveur reste seul juge : ces fonctions ne servent qu'a proposer les
 * creneaux, signaler les conflits probables visibles dans la semaine affichee
 * et enchainer verification + enregistrement. Le PATCH M1 revalide droits,
 * verrouillage, feuille de presence P3 et conflits sous verrou.
 */

export const DAY_START = "07:00";
export const DAY_END = "20:00";
export const SLOT_STEP = 30;
const BLOCKING = new Set(["DRAFT", "PUBLISHED"]);

export function toMinutes(hhmm) {
  const [hours, minutes] = String(hhmm).slice(0, 5).split(":").map(Number);
  return hours * 60 + minutes;
}

export function fromMinutes(total) {
  const hours = String(Math.floor(total / 60)).padStart(2, "0");
  const minutes = String(total % 60).padStart(2, "0");
  return `${hours}:${minutes}`;
}

export function durationOf(session) {
  return toMinutes(session.end_time) - toMinutes(session.start_time);
}

/** Seance deplacable selon l'indication serveur (``can_move``). */
export function canDrag(session) {
  return Boolean(session?.can_move?.allowed);
}

/** Nouveau placement en conservant la duree d'origine. */
export function moveTarget(session, date, startTime) {
  const start = toMinutes(startTime);
  return { date, start_time: fromMinutes(start), end_time: fromMinutes(start + durationOf(session)) };
}

export function isSamePlacement(session, target) {
  return (
    session.date === target.date &&
    session.start_time.slice(0, 5) === target.start_time &&
    session.end_time.slice(0, 5) === target.end_time
  );
}

/** Heures de debut proposees pour une seance de cette duree dans la journee. */
export function buildSlots(duration, { dayStart = DAY_START, dayEnd = DAY_END, step = SLOT_STEP } = {}) {
  const slots = [];
  for (let start = toMinutes(dayStart); start + duration <= toMinutes(dayEnd); start += step) {
    slots.push(fromMinutes(start));
  }
  return slots;
}

function sameCohort(a, b) {
  if (a.program !== b.program || a.level !== b.level || a.academic_year !== b.academic_year) return false;
  // Promotion entiere (sans sous-groupe) contre tout sous-groupe ; deux sous-groupes seulement si identiques.
  return !a.group_label || !b.group_label || a.group_label === b.group_label;
}

/**
 * Conflits probables parmi les seances deja chargees (meme regle que le
 * serveur : chevauchement strict, creneaux adjacents autorises). Les seances
 * hors du perimetre affiche restent detectees par le serveur.
 */
export function localConflicts(session, target, sessions) {
  const start = toMinutes(target.start_time);
  const end = toMinutes(target.end_time);
  const found = [];
  for (const other of sessions) {
    if (other.id === session.id || other.date !== target.date || !BLOCKING.has(other.status)) continue;
    if (!(toMinutes(other.start_time) < end && start < toMinutes(other.end_time))) continue;
    const types = [];
    if (other.teacher === session.teacher) types.push("teacher");
    if (other.room === session.room) types.push("room");
    if (sameCohort(other, session)) types.push("group");
    if (types.length) found.push({ types, session: other });
  }
  return found;
}

const LABELS = { teacher: "enseignant occupe", room: "salle occupee", group: "groupe occupe" };

export function describeLocalConflicts(conflicts) {
  return conflicts
    .map(({ types, session }) => `${types.map((type) => LABELS[type]).join(", ")} (${session.module_name} ${session.start_time}-${session.end_time})`)
    .join(" ; ");
}

export function conflictPayload(session, target) {
  return {
    module: session.module,
    teacher: session.teacher,
    room: session.room,
    group_label: session.group_label || "",
    date: target.date,
    start_time: target.start_time,
    end_time: target.end_time,
    exclude_session: session.id,
  };
}

/**
 * Verifie puis enregistre un deplacement. ``onPending`` affiche la seance en
 * cours d'enregistrement a sa nouvelle place ; il est toujours remis a ``null``
 * a la fin, ce qui la ramene a sa position d'origine en cas d'echec (la grille
 * n'est rechargee qu'apres confirmation du serveur).
 */
export async function performMove({ api, session, target, reason = "", onPending }) {
  onPending?.({ id: session.id, ...target });
  try {
    const check = await api.checkConflicts(conflictPayload(session, target));
    if (check?.has_conflicts) {
      return { ok: false, conflicts: check.conflicts || [], message: "Deplacement refuse : creneau en conflit." };
    }
    const body = { date: target.date, start_time: target.start_time, end_time: target.end_time };
    if (reason) body.change_reason = reason;
    const updated = await api.updateSession(session.id, body);
    return { ok: true, session: updated };
  } catch (error) {
    const conflicts = error?.status === 409 ? error.payload?.error?.details?.conflicts || [] : [];
    return { ok: false, conflicts, message: error?.message || "Erreur inconnue", status: error?.status };
  } finally {
    onPending?.(null);
  }
}
