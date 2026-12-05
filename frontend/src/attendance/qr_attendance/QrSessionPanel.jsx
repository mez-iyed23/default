import { useCallback, useEffect, useRef, useState } from "react";
import attendanceApi from "../services/api";
import { EmptyState, ErrorBanner } from "../components/Feedback";

/**
 * M2 - Le QR code est regenere par le serveur toutes les 10 secondes.
 * Le composant interroge l'etat courant et affiche le compteur d'inscrits.
 */
export default function QrSessionPanel({ sessionId }) {
  const [state, setState] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [remaining, setRemaining] = useState(0);
  const timerRef = useRef(null);

  const refresh = useCallback(async () => {
    if (!sessionId) return;
    try {
      const data = await attendanceApi.qrState(sessionId);
      setState(data);
      setRemaining(Math.max(0, Math.round(data.expires_in)));
      setError(null);
    } catch (err) {
      // 409 : QR non demarre ou ferme (ex. feuille cloturee) -> panneau inactif.
      if (err.status === 409) setState(null);
      else setError(err.message);
    }
  }, [sessionId]);

  // Reprise apres rechargement : si un QR est deja actif, on l'affiche.
  useEffect(() => {
    setState(null);
    refresh();
  }, [refresh]);

  const start = useCallback(async () => {
    if (!sessionId) return;
    setBusy(true);
    try {
      const data = await attendanceApi.startQr(sessionId);
      setState(data);
      setRemaining(Math.max(0, Math.round(data.expires_in)));
      setError(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, [sessionId]);

  const close = useCallback(async () => {
    if (!sessionId) return;
    setBusy(true);
    try {
      await attendanceApi.closeQr(sessionId);
      setState(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, [sessionId]);

  useEffect(() => {
    if (!state) return undefined;
    refresh();
    timerRef.current = setInterval(refresh, 2000);
    return () => clearInterval(timerRef.current);
  }, [refresh, Boolean(state)]);

  useEffect(() => {
    if (!state) return undefined;
    const tick = setInterval(() => setRemaining((value) => Math.max(0, value - 1)), 1000);
    return () => clearInterval(tick);
  }, [state]);

  if (!sessionId) {
    return <EmptyState title="Aucune séance" description="Ouvrez d'abord la feuille de presence." />;
  }

  return (
    <section className="flex w-full flex-col gap-4 p-3 sm:p-5">
      <header className="flex flex-col gap-1">
        <h1 className="text-lg font-semibold sm:text-xl">Presence par QR code</h1>
        <p className="text-xs text-slate-500">
          Le code change toutes les 10 secondes et expire immédiatement apres.
        </p>
      </header>

      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <div className="flex flex-col items-center gap-3 rounded-xl border border-slate-200 p-4">
        {state?.data_url ? (
          <div className="h-48 w-48 sm:h-60 sm:w-60">
            {/* Image (data URL) plutot que du SVG injecte dans le DOM. */}
            <img className="qr-image" src={state.data_url} alt="QR code de presence" />
          </div>
        ) : state ? (
          <div className="flex h-48 w-48 items-center justify-center rounded-lg bg-slate-100 p-2 text-center text-xs text-slate-500 sm:h-60 sm:w-60">
            Rendu QR indisponible sur le serveur (dependance qrcode manquante).
          </div>
        ) : (
          <div className="flex h-48 w-48 items-center justify-center rounded-lg bg-slate-100 text-xs text-slate-500 sm:h-60 sm:w-60">
            QR code inactif
          </div>
        )}
        {state ? (
          <p className="text-sm text-slate-600">
            Nouveau code dans <strong>{remaining}s</strong>
          </p>
        ) : (
          <p className="text-sm text-slate-500">Demarrez la session pour afficher le QR code.</p>
        )}
        <p className="text-2xl font-semibold text-slate-800">
          {state?.registered ?? 0}
          <span className="ml-2 text-sm font-normal text-slate-500">etudiant(s) enregistre(s)</span>
        </p>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <button
          type="button"
          onClick={start}
          disabled={busy}
          className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {state ? "Relancer" : "Demarrer la session QR"}
        </button>
        <button
          type="button"
          onClick={close}
          disabled={busy || !state}
          className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 disabled:opacity-50"
        >
          Fermer la session QR
        </button>
      </div>
    </section>
  );
}
