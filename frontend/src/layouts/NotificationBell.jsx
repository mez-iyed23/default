import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, BellRing, CheckCheck } from "lucide-react";

import { formatDateHeure } from "../components/resources/format";
import {
  compterNotificationsNonLues,
  listerNotifications,
  marquerNotificationLue,
  toutMarquerCommeLu,
} from "../services/notificationsApi";

const TONS = {
  info: "bg-slate-400",
  success: "bg-emerald-500",
  warning: "bg-amber-500",
  error: "bg-rose-500",
};

function pastille(notification) {
  return TONS[notification?.level] ?? TONS.info;
}

/**
 * Cloche de notifications in-app.
 *
 * Liste horodatée des messages du socle P1 (publication EDT, justificatif
 * instruit, seuil d'absences dépassé), avec compteur de non-lues et action
 * « tout marquer comme lu ».
 */
export default function NotificationBell({ className = "" }) {
  const [ouvert, setOuvert] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [nonLues, setNonLues] = useState(0);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState(null);
  const conteneur = useRef(null);

  const rafraichir = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      const liste = await listerNotifications();
      setNotifications(liste);
      setNonLues(liste.filter((item) => !item.read_at).length);
    } catch (error) {
      setErreur(error?.message ?? "Notifications indisponibles.");
      setNotifications([]);
      setNonLues(0);
    } finally {
      setChargement(false);
    }
  }, []);

  // Compteur initial (sans ouvrir le panneau).
  useEffect(() => {
    let annule = false;
    compterNotificationsNonLues()
      .then((valeur) => {
        if (!annule) setNonLues(valeur);
      })
      .catch(() => {});
    return () => {
      annule = true;
    };
  }, []);

  useEffect(() => {
    if (ouvert) rafraichir();
  }, [ouvert, rafraichir]);

  useEffect(() => {
    if (!ouvert) return undefined;

    function fermer(event) {
      if (conteneur.current && !conteneur.current.contains(event.target)) {
        setOuvert(false);
      }
    }
    function echapper(event) {
      if (event.key === "Escape") setOuvert(false);
    }

    document.addEventListener("mousedown", fermer);
    document.addEventListener("keydown", echapper);
    return () => {
      document.removeEventListener("mousedown", fermer);
      document.removeEventListener("keydown", echapper);
    };
  }, [ouvert]);

  async function basculer() {
    setOuvert((valeur) => !valeur);
  }

  async function lire(notification) {
    if (notification.read_at) return;
    setNotifications((liste) =>
      liste.map((item) =>
        item.id === notification.id
          ? { ...item, read_at: new Date().toISOString() }
          : item,
      ),
    );
    setNonLues((valeur) => Math.max(0, valeur - 1));
    try {
      await marquerNotificationLue(notification.id);
    } catch {
      /* l'état local reste cohérent ; le prochain rafraîchissement corrige. */
    }
  }

  async function toutLire() {
    try {
      await toutMarquerCommeLu();
      setNotifications((liste) =>
        liste.map((item) => ({ ...item, read_at: item.read_at ?? new Date().toISOString() })),
      );
      setNonLues(0);
    } catch (error) {
      setErreur(error?.message ?? "Action impossible.");
    }
  }

  const Icone = nonLues > 0 ? BellRing : Bell;

  return (
    <div ref={conteneur} className={`relative ${className}`}>
      <button
        type="button"
        onClick={basculer}
        aria-label={
          nonLues > 0
            ? `Notifications — ${nonLues} non lue(s)`
            : "Notifications"
        }
        aria-haspopup="true"
        aria-expanded={ouvert}
        className="relative inline-flex size-10 items-center justify-center rounded-lg border border-hairline text-slate-500 transition hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
      >
        <Icone aria-hidden="true" className="size-5" />
        {nonLues > 0 ? (
          <span className="absolute -top-1 -right-1 inline-flex min-w-4 items-center justify-center rounded-full bg-brand-600 px-1 text-[10px] font-semibold leading-4 text-white">
            {nonLues > 9 ? "9+" : nonLues}
          </span>
        ) : null}
      </button>

      {ouvert ? (
        <div
          role="dialog"
          aria-label="Notifications"
          className="absolute right-0 z-40 mt-2 w-[min(22rem,calc(100vw-1.5rem))] overflow-hidden rounded-card border border-hairline bg-white shadow-lg"
        >
          <div className="flex items-center justify-between border-b border-hairline px-3 py-2">
            <p className="text-sm font-semibold text-ink">Notifications</p>
            <button
              type="button"
              onClick={toutLire}
              disabled={nonLues === 0}
              className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[11px] font-medium text-slate-500 transition hover:bg-canvas hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
            >
              <CheckCheck aria-hidden="true" className="size-3.5" />
              Tout marquer comme lu
            </button>
          </div>

          <div className="max-h-80 overflow-y-auto">
            {chargement ? (
              <p className="px-3 py-6 text-center text-xs text-slate-500">Chargement…</p>
            ) : erreur ? (
              <p className="px-3 py-6 text-center text-xs text-rose-700">{erreur}</p>
            ) : notifications.length === 0 ? (
              <p className="px-3 py-6 text-center text-xs text-slate-500">
                Aucune notification pour le moment.
              </p>
            ) : (
              <ul className="divide-y divide-hairline">
                {notifications.map((notification) => (
                  <li key={notification.id}>
                    <button
                      type="button"
                      onClick={() => lire(notification)}
                      className={[
                        "flex w-full items-start gap-2.5 px-3 py-2.5 text-left transition hover:bg-canvas",
                        notification.read_at ? "opacity-70" : "bg-brand-50/40",
                      ].join(" ")}
                    >
                      <span
                        aria-hidden="true"
                        className={`mt-1.5 size-2 shrink-0 rounded-full ${pastille(notification)}`}
                      />
                      <span className="min-w-0">
                        <span className="block truncate text-xs font-semibold text-ink">
                          {notification.title}
                        </span>
                        <span className="mt-0.5 block text-[11px] leading-relaxed text-slate-600">
                          {notification.message}
                        </span>
                        <span className="mt-1 block text-[10px] text-slate-400">
                          {formatDateHeure(notification.created_at)}
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
