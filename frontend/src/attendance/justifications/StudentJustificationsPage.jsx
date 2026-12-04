import { useCallback, useEffect, useState } from "react";
import attendanceApi from "../services/api";
import StatusPill from "../components/StatusPill";
import { EmptyState, ErrorBanner } from "../components/Feedback";

/** M3 - L'etudiant consulte ses absences, depose un PDF et suit le statut. */
export default function StudentJustificationsPage() {
  const [absences, setAbsences] = useState([]);
  const [selected, setSelected] = useState(null);
  const [reason, setReason] = useState("");
  const [file, setFile] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await attendanceApi.myAbsences();
      setAbsences(data.absences);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const submit = async (event) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await attendanceApi.submitJustification(selected.record_id, { reason, file });
      setNotice("Justificatif envoye. Il est en attente de validation par le departement.");
      setSelected(null);
      setReason("");
      setFile(null);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="flex w-full flex-col gap-4 p-3 sm:p-5">
      <header>
        <h1 className="text-lg font-semibold sm:text-xl">Mes absences</h1>
        <p className="text-xs text-slate-500">
          Un justificatif PDF peut etre depose dans les 3 jours suivant l'absence.
        </p>
      </header>

      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {notice ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
          {notice}
        </div>
      ) : null}

      {absences.length === 0 ? (
        <EmptyState title="Aucune absence" description="Vous n'avez aucune absence enregistree." />
      ) : (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200">
          {absences.map((absence) => (
            <li key={absence.record_id} className="flex flex-col gap-2 px-3 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium">
                    {absence.module_label || `Module ${absence.module_id}`}
                  </p>
                  <p className="text-xs text-slate-500">
                    {absence.session_date} - {absence.group_label}
                  </p>
                </div>
                <StatusPill status={absence.justification?.status || absence.absence_state} />
              </div>

              {absence.justification?.status === "REJECTED" && absence.justification.rejection_reason ? (
                <p className="rounded-md bg-rose-50 px-2 py-1 text-xs text-rose-800">
                  Motif du rejet : {absence.justification.rejection_reason}
                </p>
              ) : null}

              {absence.justification ? (
                <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <span>Depose le {absence.justification.submitted_at?.slice(0, 10)}</span>
                  <button
                    type="button"
                    className="text-sky-700 underline"
                    onClick={async () => {
                      try {
                        await attendanceApi.downloadJustificationDocument(
                          absence.justification.id,
                        );
                      } catch (err) {
                        setError(err.message);
                      }
                    }}
                  >
                    Voir le PDF
                  </button>
                </div>
              ) : absence.can_submit ? (
                <button
                  type="button"
                  onClick={() => {
                    setSelected(absence);
                    setError(null);
                    setNotice(null);
                  }}
                  className="self-start rounded-lg border border-sky-600 px-3 py-1.5 text-xs font-medium text-sky-700"
                >
                  Deposer un justificatif
                </button>
              ) : (
                <p className="text-xs text-rose-700">Delai de justification depasse.</p>
              )}
            </li>
          ))}
        </ul>
      )}

      {selected ? (
        <form
          onSubmit={submit}
          className="flex flex-col gap-3 rounded-xl border border-slate-200 p-3"
        >
          <h2 className="text-sm font-semibold">
            Justifier l'absence du {selected.session_date} ({selected.module_label})
          </h2>
          <label className="flex flex-col gap-1 text-xs text-slate-600">
            Motif
            <textarea
              required
              minLength={5}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              rows={3}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Ex : hospitalisation, certificat medical joint."
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-600">
            Justificatif (PDF uniquement)
            <input
              type="file"
              required
              accept="application/pdf,.pdf"
              onChange={(event) => setFile(event.target.files?.[0] || null)}
              className="text-sm"
            />
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <button
              type="submit"
              disabled={busy || !file}
              className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              Envoyer le justificatif
            </button>
            <button
              type="button"
              onClick={() => setSelected(null)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
            >
              Annuler
            </button>
          </div>
        </form>
      ) : null}
    </section>
  );
}
