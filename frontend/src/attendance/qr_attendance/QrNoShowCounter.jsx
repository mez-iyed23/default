import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Clock, QrCode, RotateCcw } from "lucide-react";

import { apiRequest } from "../services/api";

/**
 * M2/M3 - compteur QR de 5 minutes.
 *
 * Pour chaque seance du jour de l'enseignant, le serveur renvoie l'echeance
 * reelle (debut + 5 min) et l'etat du QR. Tant qu'aucun QR n'est genere, le
 * decompte tourne ; a l'echeance la page demande au serveur de declarer
 * l'absence (le serveur reste l'autorite : il refuse avant l'heure et
 * n'cree jamais deux fois la meme absence). Le departement et les etudiants
 * sont notifies par le serveur. Une fois declare absent, le serveur refuse
 * aussi de demarrer un nouveau QR tant que le bouton "Reinitialiser" n'a pas
 * ete utilise.
 */
export default function QrNoShowCounter({ qrActive = false, refreshTrigger = null }) {
  const [rows, setRows] = useState([]);
  const [now, setNow] = useState(() => Date.now());
  const [error, setError] = useState(null);
  const [resetting, setResetting] = useState(null);
  const previous = useRef(new Map());
  const declared = useRef(new Set());

  const load = useCallback(async () => {
    try {
      const data = await apiRequest("/schedule/qr-deadlines/");
      setRows(Array.isArray(data?.results) ? data.results : []);
      setError(null);
    } catch (err) {
      // Etudiant / role sans seance : le compteur est simplement masque.
      setRows([]);
      if (err?.status && err.status !== 401 && err.status !== 403) setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshTrigger, qrActive]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  // A l'echeance reelle (cote serveur), le serveur declare l'absence (une
  // seule fois par seance) : chaque ligne utilise sa propre echeance.
  useEffect(() => {
    rows.forEach((row) => {
      const deadline = new Date(row.deadline_at).getTime();
      const left = Math.max(0, Math.round((deadline - now) / 1000));
      const was = previous.current.get(row.session_id);
      previous.current.set(row.session_id, left);
      if (
        qrActive ||
        row.declared ||
        declared.current.has(row.session_id) ||
        left > 0 ||
        was === undefined ||
        was <= 0
      ) {
        return;
      }
      declared.current.add(row.session_id);
      apiRequest(`/schedule/sessions/${row.session_id}/qr-deadline/`, { method: "POST", body: {} })
        .then((result) => {
          setRows((current) =>
            current.map((item) =>
              item.session_id === row.session_id
                ? { ...item, declared: Boolean(result?.declared), absence_status: result?.absence_status || "PRESUMED" }
                : item,
            ),
          );
        })
        .catch((err) => setError(err.message));
    });
  }, [now, rows, qrActive]);

  async function reinitialiser(sessionId) {
    setResetting(sessionId);
    setError(null);
    try {
      const result = await apiRequest(`/schedule/sessions/${sessionId}/qr-deadline/reset/`, {
        method: "POST",
        body: {},
      });
      declared.current.delete(sessionId);
      previous.current.delete(sessionId);
      setRows((current) =>
        current.map((item) => (item.session_id === sessionId ? { ...item, ...result } : item)),
      );
    } catch (err) {
      setError(err?.message ?? "Impossible de reinitialiser le compteur.");
    } finally {
      setResetting(null);
    }
  }

  const visible = rows.slice(0, 4);
  if (!visible.length) return null;

  return (
    <div className="mb-4 rounded-2xl border-2 border-amber-300 bg-amber-50/70 p-4 shadow-xs">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <Clock aria-hidden="true" className="size-5 text-amber-600" />
            Compteur 5 minutes — 1er QR code
          </h2>
          <p className="mt-0.5 text-xs text-slate-600">
            Le compte à rebours s&apos;arrête dès que le premier QR code est généré. Sans QR à
            l&apos;échéance, l&apos;enseignant est déclaré absent, le département ainsi que les
            étudiants sont notifiés, et il ne peut plus démarrer de QR tant que le compteur n&apos;est
            pas réinitialisé.
          </p>
        </div>
      </div>

      {error ? (
        <p role="alert" className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          {error}
        </p>
      ) : null}

      <ul className="mt-3 flex flex-col gap-2">
        {visible.map((row) => {
          const session = row.session || {};
          const deadline = new Date(row.deadline_at).getTime();
          const left = Math.max(0, Math.round((deadline - now) / 1000));
          const minutes = String(Math.floor(left / 60)).padStart(2, "0");
          const seconds = String(left % 60).padStart(2, "0");
          const stopped = Boolean(qrActive);
          return (
            <li
              key={row.session_id}
              className={`flex flex-col gap-3 rounded-xl border-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between ${
                row.declared
                  ? "border-rose-400 bg-rose-50"
                  : stopped
                    ? "border-emerald-400 bg-emerald-50"
                    : "border-amber-300 bg-white"
              }`}
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-900">
                  {session.module_name} - {session.start_time}-{session.end_time}
                </p>
                <p className="truncate text-xs text-slate-600">
                  {session.group} {session.room_code ? `- salle ${session.room_code}` : ""}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                {row.declared ? (
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-600 px-3 py-1 text-xs font-bold text-white">
                    <AlertTriangle aria-hidden="true" className="size-4" />
                    00:00 — Absent (département et étudiants notifiés)
                  </span>
                ) : stopped ? (
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3 py-1 text-xs font-bold text-white">
                    <QrCode aria-hidden="true" className="size-4" />
                    1er QR généré — compteur arrêté
                  </span>
                ) : (
                  <div
                    className="inline-flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-100 px-3.5 py-1.5 font-mono text-2xl font-extrabold tabular-nums text-amber-950"
                    aria-live="polite"
                  >
                    <Clock aria-hidden="true" className="size-5 text-amber-700" />
                    <span>{minutes}:{seconds}</span>
                  </div>
                )}
                {/* Toujours disponible : rejoue la demo sans attendre
                    l'echeance, meme apres un QR genere avec succes. */}
                <button
                  type="button"
                  onClick={() => reinitialiser(row.session_id)}
                  disabled={resetting === row.session_id}
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-bold text-slate-700 transition hover:bg-slate-100 disabled:opacity-60"
                >
                  <RotateCcw aria-hidden="true" className="size-3.5" />
                  {resetting === row.session_id ? "Réinitialisation..." : "Réinitialiser le compteur"}
                </button>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
