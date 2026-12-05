import { useCallback, useEffect, useState } from "react";
import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { Notice, addDays, formatDate, todayIso } from "../components/ScheduleUi";

const STATUS_LABEL = {
  OVERLOAD: ["Surcharge", "bg-rose-100 text-rose-800"],
  UNDERLOAD: ["Sous-charge", "bg-amber-100 text-amber-800"],
  BALANCED: ["Equilibree", "bg-emerald-100 text-emerald-800"],
};

function LoadBadge({ status }) {
  const [text, style] = STATUS_LABEL[status] || [status, "bg-slate-100 text-slate-700"];
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${style}`}>{text}</span>;
}

/**
 * CDC M5 / M6 : editions PDF et tableaux de bord reels (TB-04 occupation des
 * salles, charge enseignante RG-15, TB-05 comparaison des departements).
 * Toutes les donnees viennent de l'API, dans le perimetre du role actif.
 */
export default function ReportsPage({ profile }) {
  const roles = profile?.roles || [];
  const isFaculty = roles.includes("N2") || roles.includes("N3") || profile?.user?.is_superuser;
  const [from, setFrom] = useState(todayIso());
  const [to, setTo] = useState(addDays(todayIso(), 6));
  const [period, setPeriod] = useState({ date_from: todayIso(), date_to: addDays(todayIso(), 6) });
  const [occupancy, setOccupancy] = useState(null);
  const [workload, setWorkload] = useState(null);
  const [departments, setDepartments] = useState(null);
  const [programs, setPrograms] = useState([]);
  const [program, setProgram] = useState("");
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (range) => {
    setBusy(true);
    setError(null);
    try {
      const [rooms, charges, comparison] = await Promise.all([
        scheduleApi.occupancy(range),
        scheduleApi.workload(range),
        scheduleApi.departments(range),
      ]);
      setOccupancy(rooms);
      setWorkload(charges);
      setDepartments(comparison);
      setPeriod(range);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    load({ date_from: from, date_to: to });
    scheduleApi
      .programs()
      .then(setPrograms)
      .catch(() => setPrograms([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [load]);

  const submit = (event) => {
    event.preventDefault();
    load({ date_from: from, date_to: to });
  };

  const download = async (action, message) => {
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(message);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <section className="flex w-full flex-col gap-4">
      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <div className="card flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Période du rapport</h2>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-2">
          <label className="field">
            Du
            <input type="date" value={from} onChange={(event) => setFrom(event.target.value)} required />
          </label>
          <label className="field">
            Au
            <input type="date" value={to} onChange={(event) => setTo(event.target.value)} required />
          </label>
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy ? "Calcul..." : "Actualiser"}
          </button>
        </form>
        <p className="text-xs text-slate-500">
          Du {formatDate(period.date_from)} au {formatDate(period.date_to)}. Les rapports ne couvrent que votre
          périmètre (département pour N1, faculté pour N2).
        </p>
      </div>

      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Emploi du temps PDF (M5)</h2>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <label className="field">
            Specialite (parcours)
            <select value={program} onChange={(event) => setProgram(event.target.value)}>
              <option value="">Toutes mes specialites</option>
              {programs.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.code} - {item.name}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="btn-secondary"
            onClick={() =>
              download(
                () => scheduleApi.timetablePdf({ ...period, program: program || undefined }),
                "Emploi du temps PDF telecharge.",
              )
            }
          >
            Telecharger l'emploi du temps
          </button>
        </div>
      </div>

      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Occupation des salles (TB-04)</h2>
          <button
            type="button"
            className="btn-secondary btn-small"
            onClick={() => download(() => scheduleApi.occupancyPdf(period), "Plan d'occupation PDF telecharge.")}
          >
            PDF
          </button>
        </div>
        {!occupancy?.results?.length ? (
          <EmptyState title="Aucune salle" description="Aucune salle n'est rattachée a votre perimetre." />
        ) : (
          <>
            <p className="text-sm text-slate-600">
              {occupancy.working_days} jour(s) ouvrable(s) - offre de {occupancy.results[0].offer_hours} h par salle
              (6 créneaux x 1,5 h).
            </p>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Salle</th>
                    <th>Type</th>
                    <th>Places</th>
                    <th>Departement</th>
                    <th>Séances</th>
                    <th>Heures</th>
                    <th>Occupation</th>
                  </tr>
                </thead>
                <tbody>
                  {occupancy.results.map((row) => (
                    <tr key={row.room_id}>
                      <td>{row.code}</td>
                      <td className="text-xs">{row.kind}</td>
                      <td>{row.capacity}</td>
                      <td className="text-xs">{row.department || "commun"}</td>
                      <td>{row.session_count}</td>
                      <td>
                        {row.booked_hours} / {row.offer_hours} h
                      </td>
                      <td>
                        <div className="flex items-center gap-2">
                          <div className="h-2 w-24 rounded-full bg-slate-200" aria-hidden="true">
                            <div
                              className="h-2 rounded-full bg-sky-600"
                              style={{ width: `${Math.min(100, row.occupancy_pct)}%` }}
                            />
                          </div>
                          <span className="text-xs">{row.occupancy_pct} %</span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Charge hebdomadaire des enseignants (M5 / RG-15)</h2>
          <button
            type="button"
            className="btn-secondary btn-small"
            onClick={() => download(() => scheduleApi.workloadPdf(period), "Rapport de charge PDF telecharge.")}
          >
            PDF
          </button>
        </div>
        {!workload?.results?.length ? (
          <EmptyState title="Aucune séance" description="Aucune séance sur la période dans votre perimetre." />
        ) : (
          <>
            <p className="text-sm text-slate-600">
              Formule : (CM + TD x {workload.weights.TD} + TP x {workload.weights.TP}) x {workload.hour_factor} h,
              ramenee a la semaine ({workload.weeks} semaine(s)).
            </p>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Enseignant</th>
                    <th>Grade</th>
                    <th>CM</th>
                    <th>TD</th>
                    <th>TP</th>
                    <th>Total</th>
                    <th>Reference</th>
                    <th>Ecart</th>
                    <th>État</th>
                    <th>PDF</th>
                  </tr>
                </thead>
                <tbody>
                  {workload.results.map((row) => (
                    <tr key={row.teacher_id}>
                      <td>{row.teacher}</td>
                      <td className="text-xs">
                        {row.grade_label}
                        {row.is_vacataire ? " (vacataire)" : ""}
                      </td>
                      <td>{row.CM}</td>
                      <td>{row.TD}</td>
                      <td>{row.TP}</td>
                      <td>{row.total_hours} h</td>
                      <td>{row.reference_hours} h</td>
                      <td>
                        {row.difference_hours > 0 ? "+" : ""}
                        {row.difference_hours} h
                      </td>
                      <td>
                        <LoadBadge status={row.status} />
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn-secondary btn-small"
                          onClick={() =>
                            download(
                              () => scheduleApi.timetablePdf({ ...period, teacher: row.teacher_id }),
                              `Emploi du temps de ${row.teacher} telecharge.`,
                            )
                          }
                        >
                          Emploi du temps
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      {isFaculty ? (
        <div className="card flex flex-col gap-3">
          <h2 className="text-lg font-semibold">Comparaison des departements (TB-05)</h2>
          {!departments?.results?.length ? (
            <EmptyState title="Aucun département" description="Aucun département dans votre perimetre." />
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Departement</th>
                    <th>Parcours</th>
                    <th>Etudiants</th>
                    <th>Séances</th>
                    <th>Enseignants</th>
                    <th>Salles</th>
                    <th>Occupation</th>
                    <th>Absences ouvertes</th>
                    <th>Séances annulees</th>
                  </tr>
                </thead>
                <tbody>
                  {departments.results.map((row) => (
                    <tr key={row.department_id}>
                      <td>
                        {row.department}
                        <p className="text-xs text-slate-500">{row.faculty}</p>
                      </td>
                      <td>{row.program_count}</td>
                      <td>{row.student_count}</td>
                      <td>{row.session_count}</td>
                      <td>{row.teacher_count}</td>
                      <td>{row.room_count}</td>
                      <td>{row.occupancy_pct} %</td>
                      <td>{row.open_absences}</td>
                      <td>{row.cancelled_sessions}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}