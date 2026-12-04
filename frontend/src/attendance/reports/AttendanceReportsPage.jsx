import { useCallback, useEffect, useMemo, useState } from "react";
import attendanceApi from "../services/api";
import { EmptyState, ErrorBanner } from "../components/Feedback";

/**
 * B1 - Rapports filtrables + export CSV / PDF, et suivi PROGRES (B3).
 *
 * `role` doit etre un code de role P1 (A1/A2/N1/N2/N3) : seul N1/N2 voit le
 * bloc de synchronisation PROGRES.
 */
export default function AttendanceReportsPage({ role = "A2" }) {
  const [filters, setFilters] = useState({
    student_id: "",
    group_id: "",
    module_id: "",
    timetable_session_id: "",
    date_from: "",
    date_to: "",
  });
  const [report, setReport] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [progres, setProgres] = useState(null);

  const params = useMemo(
    () => Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== "")),
    [filters],
  );

  const run = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setReport(await attendanceApi.report(params));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [params]);

  useEffect(() => {
    run();
  }, [run]);

  const loadProgres = useCallback(async () => {
    if (role !== "N1" && role !== "N2") return;
    try {
      setProgres(await attendanceApi.progresStatus());
    } catch (err) {
      setError(err.message);
    }
  }, [role]);

  useEffect(() => {
    loadProgres();
  }, [loadProgres]);

  const update = (key) => (event) =>
    setFilters((current) => ({ ...current, [key]: event.target.value }));

  const exportReport = async (format) => {
    setError(null);
    try {
      await attendanceApi.downloadReport(params, format);
    } catch (err) {
      setError(err.message);
    }
  };

  const syncProgres = async () => {
    try {
      const result = await attendanceApi.syncProgres();
      await loadProgres();
      setError(
        result.failed
          ? `${result.failed} synchronisation(s) en echec, elles seront reessayees.`
          : null,
      );
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <section className="flex w-full flex-col gap-4 p-3 sm:p-5">
      <header className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold sm:text-xl">Rapports de presence</h1>
          <p className="text-xs text-slate-500">
            Filtrez par etudiant, groupe, module, seance ou periode.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => exportReport("csv")}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium"
          >
            Export CSV
          </button>
          <button
            type="button"
            onClick={() => exportReport("pdf")}
            className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-white"
          >
            Export PDF
          </button>
        </div>
      </header>

      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        <input
          value={filters.student_id}
          onChange={update("student_id")}
          inputMode="numeric"
          placeholder="Identifiant etudiant"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          value={filters.group_id}
          onChange={update("group_id")}
          inputMode="numeric"
          placeholder="Groupe"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          value={filters.module_id}
          onChange={update("module_id")}
          inputMode="numeric"
          placeholder="Module"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          value={filters.timetable_session_id}
          onChange={update("timetable_session_id")}
          inputMode="numeric"
          placeholder="Seance"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <label className="flex flex-col gap-1 text-xs text-slate-500">
          Du
          <input
            type="date"
            value={filters.date_from}
            onChange={update("date_from")}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs text-slate-500">
          Au
          <input
            type="date"
            value={filters.date_to}
            onChange={update("date_to")}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800"
          />
        </label>
      </div>

      {report ? (
        <>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {[
              ["Seances", report.totals.sessions],
              ["Presences", report.totals.present],
              ["Absences", report.totals.absent],
              ["Taux", `${report.totals.attendance_rate} %`],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg border border-slate-200 px-3 py-2">
                <p className="text-xs text-slate-500">{label}</p>
                <p className="text-lg font-semibold">{value}</p>
              </div>
            ))}
          </div>

          {report.students.length === 0 ? (
            <EmptyState title="Aucune donnee" description="Aucun enregistrement pour ces filtres." />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="min-w-full text-left text-xs sm:text-sm">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Matricule</th>
                    <th className="px-3 py-2">Etudiant</th>
                    <th className="px-3 py-2">Seances</th>
                    <th className="px-3 py-2">Presents</th>
                    <th className="px-3 py-2">Absents</th>
                    <th className="px-3 py-2">Justifiees</th>
                    <th className="px-3 py-2">Non justifiees</th>
                    <th className="px-3 py-2">En attente</th>
                    <th className="px-3 py-2">Taux</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.students.map((row) => (
                    <tr key={row.student_id}>
                      <td className="px-3 py-2 font-medium">{row.matricule}</td>
                      <td className="px-3 py-2">{row.name}</td>
                      <td className="px-3 py-2">{row.total_sessions}</td>
                      <td className="px-3 py-2">{row.present}</td>
                      <td className="px-3 py-2">{row.absent}</td>
                      <td className="px-3 py-2">{row.justified}</td>
                      <td className="px-3 py-2 text-rose-700">{row.unjustified}</td>
                      <td className="px-3 py-2 text-amber-700">{row.pending}</td>
                      <td className="px-3 py-2">{row.attendance_rate} %</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {report.alerts.length ? (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
              <h2 className="text-sm font-semibold text-amber-900">Alertes</h2>
              <ul className="mt-1 space-y-1 text-xs text-amber-900">
                {report.alerts.map((alert) => (
                  <li key={alert.id}>
                    [{alert.level}] {alert.message}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      ) : loading ? (
        <p className="text-sm text-slate-500">Chargement du rapport...</p>
      ) : null}

      {progres ? (
        <div className="rounded-lg border border-slate-200 p-3">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-sm font-semibold">Synchronisation PROGRES</h2>
              <p className="text-xs text-slate-500">
                {progres.configured ? "API configuree." : "API non configuree (synchronisation ignoree)."}
              </p>
            </div>
            <button
              type="button"
              onClick={syncProgres}
              className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-medium text-white"
            >
              Synchroniser les absences
            </button>
          </div>
          <ul className="mt-2 flex flex-wrap gap-3 text-xs text-slate-600">
            {Object.entries(progres.counts).map(([status, count]) => (
              <li key={status}>
                {status} : <strong>{count}</strong>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
