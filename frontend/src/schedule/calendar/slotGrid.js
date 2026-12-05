/**
 * Grille horaire officielle (CDC M1 + RG-02) : les cibles de depot ne sont plus
 * une grille fixe de 30 minutes, mais les creneaux servis par
 * ``GET /schedule/slots/`` (grille du departement, variante Ramadan et pause
 * dejeuner comprises).
 *
 * Regle appliquee : une seance ne peut atterrir que sur le debut d'un creneau
 * officiel, et doit tenir entierement dans ce creneau (elle ne traverse donc
 * jamais la pause ni le creneau suivant). Le serveur reste seul juge des
 * conflits et du calendrier.
 */
import { durationOf, fromMinutes, toMinutes } from "./dragMove.js";

/** Normalise la reponse `/schedule/slots/` en liste `{ start, end }`. */
export function normalizedSlots(payload) {
  const slots = Array.isArray(payload) ? payload : payload?.slots;
  if (!Array.isArray(slots)) return [];
  return slots
    .filter((slot) => slot && typeof slot.start === "string" && typeof slot.end === "string")
    .map((slot) => ({ start: slot.start.slice(0, 5), end: slot.end.slice(0, 5), index: slot.index }))
    .filter((slot) => toMinutes(slot.end) > toMinutes(slot.start));
}

/**
 * Cibles de depot valides pour une seance : un depart par creneau officiel
 * assez long, avec la duree d'origine conservee.
 */
export function gridPlacements(slots, duration) {
  if (!Array.isArray(slots) || !Number.isFinite(duration) || duration <= 0) return [];
  return slots
    .filter((slot) => toMinutes(slot.end) - toMinutes(slot.start) >= duration)
    .map((slot) => ({
      start_time: slot.start,
      end_time: fromMinutes(toMinutes(slot.start) + duration),
      slot_label: `${slot.start}-${slot.end}`,
    }));
}

/** Vrai si l'horaire correspond exactement a un creneau officiel complet. */
export function isOfficialSlot(slots, startTime, endTime) {
  return (slots || []).some(
    (slot) => slot.start === String(startTime).slice(0, 5) && slot.end === String(endTime).slice(0, 5),
  );
}

/** Durée d'une seance, exposée ici pour les composants qui n'importent que ce module. */
export { durationOf };
