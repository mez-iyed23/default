import { useState } from "react";
import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { addDays, formatDate, todayIso } from "../components/ScheduleUi";

const TYPES = { teacher: "enseignant", room: "salle", group: "groupe" };

/** CDC M1 : rapport des conflits constates sur une periode (perimetre du role). */
export default function ConflictReportPanel() {
  const [from, setFrom] = useState(todayIso());
  const [to, setTo] = useState(addDays(todayIso(), 30));
  const [report, setReport] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const run = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setReport(await scheduleApi.conflictReport({ date_from: from, date_to: to }));
    } catch (err) {
      setError(err.message);
      setReport(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card flex flex-col gap-3">
      <h2 className="text-lg font-semibold">Rapport de conflits</h2>
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      <form onSubmit={run} className="flex flex-wrap items-end gap-2">
        <label className="field">
          Du
          <input type="date" value={from} onChange={(event) => setFrom(event.target.value)} required />
        </label>
        <label className="field">
          Au
          <input type="date" value={to} onChange={(event) => setTo(event.target.value)} required />
        </label>
        <button type="submit" className="btn-primary" disabled={busy}>
          {busy ? "Analyse..." : "Generer le rapport"}
        </button>
      </form>
      {report ? (
        report.conflict_count === 0 ? (
          <EmptyState
            title="Aucun conflit"
            description={`${report.session_count} seance(s) analysee(s) du ${formatDate(report.date_from)} au ${formatDate(report.date_to)}.`}
          />
        ) : (
          <>
            <p className="text-sm text-slate-600">
              {report.conflict_count} conflit(s) sur {report.session_count} seance(s) du {formatDate(report.date_from)} au{" "}
              {formatDate(report.date_to)}.
            </p>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Ressource</th>
                    <th>Seances en chevauchement</th>
                  </tr>
                </thead>
                <tbody>
                  {report.conflicts.map((row, index) => (
                    <tr key={`${row.date}-${index}`}>
                      <td>{formatDate(row.date)}</td>
                      <td>{row.types.map((type) => TYPES[type] || type).join(", ")}</td>
                      <td>
                        <ul className="space-y-1 text-xs">
                          {row.sessions.map((item) => (
                            <li key={item.session_id}>
                              #{item.session_id} {item.start_time}-{item.end_time} {item.module} ({item.session_type}) -{" "}
                              {item.room}, {item.teacher}, {item.group}
                            </li>
                          ))}
                        </ul>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )
      ) : null}
    </div>
  );
}