/**
 * Client des notifications in-app du socle P1.
 *
 * La cloche de navigation et les écrans métier lisent la même boîte de
 * réception (`/api/v1/notifications/`) : publication d'emploi du temps,
 * décision de justificatif, dépassement de seuil d'absences.
 */
import { api } from "./api";

function listeDe(donnees) {
  if (Array.isArray(donnees)) return donnees;
  return Array.isArray(donnees?.results) ? donnees.results : [];
}

export async function listerNotifications({ nonLues = false, limite = 20 } = {}) {
  const donnees = await api.get("/notifications/", {
    query: {
      is_read: nonLues ? "false" : undefined,
      page_size: limite,
    },
  });
  return listeDe(donnees);
}

export async function compterNotificationsNonLues() {
  const donnees = await api.get("/notifications/unread-count/");
  return Number(donnees?.unread ?? 0);
}

export function marquerNotificationLue(notificationId) {
  return api.post(`/notifications/${notificationId}/read/`);
}

export function toutMarquerCommeLu() {
  return api.post("/notifications/read-all/");
}
