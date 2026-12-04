import { useCallback, useRef, useState } from "react";
import attendanceApi from "../services/api";
import useQrScanner from "../hooks/useQrScanner";
import { ErrorBanner } from "../components/Feedback";

/** M2 - L'etudiant scanne le QR affiche par l'enseignant avec la camera. */
export default function StudentScanPage() {
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [sending, setSending] = useState(false);
  const stopRef = useRef(() => {});

  const onToken = useCallback(async (token) => {
    setSending(true);
    setError(null);
    try {
      const data = await attendanceApi.scan(token);
      setResult(data);
      // Presence enregistree : on libere la camera.
      stopRef.current();
    } catch (err) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  }, []);

  const scanner = useQrScanner({ onToken });
  stopRef.current = scanner.stop;

  return (
    <section className="flex w-full flex-col gap-4 p-3 sm:p-5">
      <header className="flex flex-col gap-1">
        <h1 className="text-lg font-semibold sm:text-xl">Scanner le QR code</h1>
        <p className="text-xs text-slate-500">
          Le scan se fait avec la camera en direct. Aucune image ne peut etre importee.
        </p>
      </header>

      <ErrorBanner message={error || scanner.error} onDismiss={() => setError(null)} />

      {result ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          <p className="font-semibold">Presence enregistree</p>
          <p className="mt-1">
            Module {result.module_label || result.module_id} - {result.registered} etudiant(s)
            enregistre(s).
          </p>
          <button
            type="button"
            onClick={() => setResult(null)}
            className="mt-3 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white"
          >
            Scanner une autre seance
          </button>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-3">
          <div className="relative w-full max-w-sm overflow-hidden rounded-xl bg-slate-900">
            <video
              ref={scanner.videoRef}
              muted
              playsInline
              className="h-64 w-full object-cover"
            />
            {!scanner.active ? (
              <p className="absolute inset-0 flex items-center justify-center px-4 text-center text-xs text-slate-300">
                Camera inactive
              </p>
            ) : null}
          </div>
          <div className="flex w-full max-w-sm flex-col gap-2 sm:flex-row">
            <button
              type="button"
              onClick={scanner.start}
              disabled={scanner.active || sending}
              className="flex-1 rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              Activer la camera
            </button>
            <button
              type="button"
              onClick={scanner.stop}
              disabled={!scanner.active}
              className="flex-1 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 disabled:opacity-50"
            >
              Arreter
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
