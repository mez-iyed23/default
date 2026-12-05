/**
 * Client des notifications in-app du socle P1.
 *
 * La cloche de navigation et les écrans métier lisent la même boîte de
 * réception (`/api/v1/notifications/`) : publication d'emploi du temps,
 * décision de justificatif, dépassement de seuil d'absences.
 * En mode aperçu ou si l'API est indisponible, un repli local évite toute erreur console.
 */
import { MOCK_NOTIFICATIONS } from "../mocks/p2MockData";
import { api } from "./api";

/** `false` par défaut : une notification ne peut pas être simulée pendant la démo. */
const MODE_DEMO = String(import.meta.env.VITE_DEMO_MODE ?? "false")
  .trim()
  .toLowerCase();
const MODE_DEMO_AUTORISE = MODE_DEMO !== "false";
const MODE_DEMO_HORS_LIGNE = MODE_DEMO === "true";
const STATUTS_REPLI = new Set([0, 404, 405, 501, 502, 503, 504]);

let mockNotifications = MOCK_NOTIFICATIONS.map((n) => ({ ...n }));

function listeDe(donnees) {
  if (Array.isArray(donnees)) return donnees;
  return Array.isArray(donnees?.results) ? donnees.results : [];
}

async function avecRepli(appelLive, appelMock) {
  if (MODE_DEMO_HORS_LIGNE) return appelMock();
  try {
    return await appelLive();
  } catch (erreur) {
    if (MODE_DEMO_AUTORISE && STATUTS_REPLI.has(erreur?.status ?? 0)) {
      return appelMock();
    }
    throw erreur;
  }
}

export async function listerNotifications({ nonLues = false, limite = 20 } = {}) {
  return avecRepli(
    async () => {
      const donnees = await api.get("/notifications/", {
        query: {
          is_read: nonLues ? "false" : undefined,
          page_size: limite,
        },
      });
      return listeDe(donnees);
    },
    () =>
      mockNotifications
        .filter((n) => (nonLues ? !n.read_at : true))
        .slice(0, limite)
        .map((n) => ({ ...n })),
  );
}

export async function compterNotificationsNonLues() {
  return avecRepli(
    async () => {
      const donnees = await api.get("/notifications/unread-count/");
      return Number(donnees?.unread ?? 0);
    },
    () => mockNotifications.filter((n) => !n.read_at).length,
  );
}

export function marquerNotificationLue(notificationId) {
  return avecRepli(
    () => api.post(`/notifications/${notificationId}/read/`),
    () => {
      mockNotifications = mockNotifications.map((n) =>
        n.id === notificationId ? { ...n, read_at: n.read_at ?? new Date().toISOString() } : n,
      );
      return { ok: true };
    },
  );
}

export function toutMarquerCommeLu() {
  return avecRepli(
    () => api.post("/notifications/read-all/"),
    () => {
      const maintenant = new Date().toISOString();
      mockNotifications = mockNotifications.map((n) => ({ ...n, read_at: n.read_at ?? maintenant }));
      return { ok: true };
    },
  );
}
