import { useCallback, useEffect, useState } from "react";
import attendanceApi from "../services/api";
import StatusPill from "../components/StatusPill";
import { EmptyState, ErrorBanner } from "../components/Feedback";

/**
 * B2 - Workflow d'exclusion d'examen.
 * N1 propose un dossier, N2 (faculte) confirme ou rejette.
 * Le franchissement d'un seuil ne declenche jamais d'exclusion automatique.
 */
export default function ExclusionWorkflowPage({ role = "N1" }) {
  const [cases, setCases] = useState([]);
  const [form, setForm] = useState({ student_id: "", module_id: "", reason: "", group_label: "" });
  const [decisions, setDecisions] = useState({});
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setCases(await attendanceApi.exclusions());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const propose = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await attendanceApi.proposeExclusion({
        student_id: Number(form.student_id),
        module_id: Number(form.module_id),
        reason: form.reason,
        group_label: form.group_label,
      });
      setNotice("Proposition transmise à la faculté (N2).");
      setForm({ student_id: "", module_id: "", reason: "", group_label: "" });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const decide = async (id, action) => {
    const reason = decisions[id] || "";
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await attendanceApi.decideExclusion(id, action, reason);
      setNotice(action === "CONFIRM" ? "Exclusion confirmee." : "Proposition rejetee.");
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
        <h1 className="text-lg font-semibold sm:text-xl">Exclusion d'examen</h1>
        <p className="text-xs text-slate-500">
          Proposition par le département (N1), décision par la faculté (N2).
        </p>
      </header>

      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {notice ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
          {notice}
        </div>
      ) : null}

      {role === "N1" ? (
        <form onSubmit={propose} className="flex flex-col gap-2 rounded-xl border border-slate-200 p-3">
          <h2 className="text-sm font-semibold">Proposer une exclusion</h2>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <input
              required
              inputMode="numeric"
              value={form.student_id}
              onChange={(event) => setForm({ ...form, student_id: event.target.value })}
              placeholder="Identifiant étudiant"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              inputMode="numeric"
              value={form.module_id}
              onChange={(event) => setForm({ ...form, module_id: event.target.value })}
              placeholder="Identifiant module"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              value={form.group_label}
              onChange={(event) => setForm({ ...form, group_label: event.target.value })}
              placeholder="Groupe (optionnel)"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <textarea
            required
            rows={2}
            value={form.reason}
            onChange={(event) => setForm({ ...form, reason: event.target.value })}
            placeholder="Motif de la proposition (absences non justifiees, etc.)"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={busy}
            className="self-start rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            Transmettre a la faculté
          </button>
        </form>
      ) : null}

      {cases.length === 0 ? (
        <EmptyState title="Aucun dossier" description="Aucune exclusion enregistrée pour le moment." />
      ) : (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200">
          {cases.map((item) => (
            <li key={item.id} className="flex flex-col gap-2 px-3 py-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-medium">
                    {item.reference} - {item.student_name}
                  </p>
                  <p className="text-xs text-slate-500">
                    Module {item.module_label || item.module_id} - {item.group_label || "-"}
                  </p>
                </div>
                <StatusPill status={item.status} />
              </div>
              <p className="text-sm text-slate-700">{item.reason}</p>
              <p className="text-xs text-slate-500">
                Séances {item.total_sessions} - absences {item.absent_count} - justifiees{" "}
                {item.justified_count} - non justifiees {item.unjustified_count} - taux{" "}
                {item.attendance_rate} %
              </p>

              <div className="flex flex-wrap items-center gap-3 text-xs">
                <button
                  type="button"
                  className="text-sky-700 underline"
                  onClick={async () => {
                    try {
                      await attendanceApi.downloadExclusionDocument(item.id);
                    } catch (err) {
                      setError(err.message);
                    }
                  }}
                >
                  Document officiel (PDF)
                </button>
                {item.decision_reason ? (
                  <span className="text-slate-600">Motif de décision : {item.decision_reason}</span>
                ) : null}
              </div>

              {role === "N2" && item.status === "PROPOSED" ? (
                <div className="flex flex-col gap-2 rounded-lg bg-slate-50 p-2">
                  <textarea
                    rows={2}
                    value={decisions[item.id] || ""}
                    onChange={(event) =>
                      setDecisions({ ...decisions, [item.id]: event.target.value })
                    }
                    placeholder="Motif de la décision (obligatoire pour un rejet)"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => decide(item.id, "CONFIRM")}
                      className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                    >
                      Confirmer l'exclusion
                    </button>
                    <button
                      type="button"
                      disabled={busy || !(decisions[item.id] || "").trim()}
                      onClick={() => decide(item.id, "REJECT")}
                      className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium disabled:opacity-50"
                    >
                      Rejeter
                    </button>
                  </div>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
