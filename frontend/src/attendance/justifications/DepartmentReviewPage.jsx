import { useCallback, useEffect, useState } from "react";
import attendanceApi from "../services/api";
import StatusPill from "../components/StatusPill";
import { EmptyState, ErrorBanner } from "../components/Feedback";

/** M3 - Interface du departement (N1) : accepter ou rejeter un justificatif. */
export default function DepartmentReviewPage() {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState("PENDING");
  const [reason, setReason] = useState("");
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await attendanceApi.justifications(status ? { status } : {});
      setItems(data);
    } catch (err) {
      setError(err.message);
    }
  }, [status]);

  useEffect(() => {
    load();
  }, [load]);

  const decide = async (id, action) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await attendanceApi.decideJustification(id, action, reason);
      setNotice(action === "ACCEPT" ? "Justificatif accepte." : "Justificatif rejete.");
      setSelected(null);
      setReason("");
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="flex w-full flex-col gap-4 p-3 sm:p-5">
      <header className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold sm:text-xl">Justificatifs d'absence</h1>
          <p className="text-xs text-slate-500">Instruction des demandes par le département (N1).</p>
        </div>
        <select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          aria-label="Filtrer par statut"
        >
          <option value="PENDING">En attente</option>
          <option value="ACCEPTED">Acceptes</option>
          <option value="REJECTED">Rejetes</option>
          <option value="">Tous</option>
        </select>
      </header>

      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {notice ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
          {notice}
        </div>
      ) : null}

      {items.length === 0 ? (
        <EmptyState title="Aucune demande" description="Aucun justificatif pour ce filtre." />
      ) : (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200">
          {items.map((item) => (
            <li key={item.id} className="flex flex-col gap-2 px-3 py-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-medium">
                    {item.student_name} <span className="text-slate-500">({item.matricule})</span>
                  </p>
                  <p className="text-xs text-slate-500">
                    {item.module_label || `Module`} - séance du {item.session_date}
                  </p>
                </div>
                <StatusPill status={item.status} />
              </div>
              <p className="text-sm text-slate-700">{item.reason}</p>
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await attendanceApi.downloadJustificationDocument(item.id);
                    } catch (err) {
                      setError(err.message);
                    }
                  }}
                  className="text-sky-700 underline"
                >
                  Ouvrir le PDF
                </button>
                <span className="text-slate-500">
                  Depose le {String(item.submitted_at).slice(0, 10)}
                </span>
                <span className="text-slate-500">Limite : {String(item.deadline_at).slice(0, 10)}</span>
              </div>

              {item.status === "PENDING" ? (
                selected === item.id ? (
                  <div className="flex flex-col gap-2 rounded-lg bg-slate-50 p-2">
                    <textarea
                      value={reason}
                      onChange={(event) => setReason(event.target.value)}
                      rows={2}
                      placeholder="Motif (obligatoire pour un rejet)"
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => decide(item.id, "ACCEPT")}
                        className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                      >
                        Accepter
                      </button>
                      <button
                        type="button"
                        disabled={busy || !reason.trim()}
                        onClick={() => decide(item.id, "REJECT")}
                        className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                      >
                        Rejeter
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setSelected(null);
                          setReason("");
                        }}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                      >
                        Annuler
                      </button>
                    </div>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setSelected(item.id);
                      setReason("");
                    }}
                    className="self-start rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium"
                  >
                    Traiter la demande
                  </button>
                )
              ) : item.rejection_reason ? (
                <p className="text-xs text-rose-700">Motif du rejet : {item.rejection_reason}</p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
