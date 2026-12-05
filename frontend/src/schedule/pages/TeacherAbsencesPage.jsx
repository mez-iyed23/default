import { useCallback, useEffect, useMemo, useState } from "react";
import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { Notice, ScheduleStatus, formatDate } from "../components/ScheduleUi";

const OPEN = ["DECLARED", "PRESUMED", "REGULARIZED"];

/**
 * CDC M3 / TB-02 : absences des enseignants.
 *
 * * A2 : declare une absence avant sa seance, regularise un oubli ;
 * * N1/N3 : tableau de bord du perimetre, confirme (annule la seance) ou leve.
 * * N2 (doyen) : consultation seule.
 */
export default function TeacherAbsencesPage({ profile }) {
  const roles = useMemo(() => new Set(profile?.roles || []), [profile]);
  // Le doyen (N2) consulte uniquement ; N1 decide, N3 supervise.
  const isAdmin = (!roles.size && profile?.user?.is_superuser) || ["N1", "N3"].some((role) => roles.has(role));
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [loading, setLoading] = useState(true);
  const [reasons, setReasons] = useState({});

  const load = useCallback(async () => {
    setError(null);
    try {
      setData(await scheduleApi.teacherAbsences());
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (action, message) => {
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(message);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const reasonFor = (id) => reasons[id] || "";
  const setReason = (id, value) => setReasons((current) => ({ ...current, [id]: value }));

  return (
    <section className="flex w-full flex-col gap-4">
      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Absences enseignants</h2>
          <button type="button" className="btn-secondary btn-small" onClick={load}>
            Rafraichir
          </button>
        </div>
        {loading ? (
          <p className="text-sm text-slate-500">Chargement...</p>
        ) : !data?.results?.length ? (
          <EmptyState title="Aucune absence" description="Aucune absence déclarée ou présumée dans votre perimetre." />
        ) : (
          <>
            {isAdmin ? (
              <p className="text-sm text-slate-600">
                {data.open_count} absence(s) en attente de decision. Une absence est présumée lorsque la feuille de
                présence n'est pas ouverte 15 minutes après le début de la seance.
              </p>
            ) : null}
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Séance</th>
                    <th>Enseignant</th>
                    <th>Origine</th>
                    <th>Statut</th>
                    <th>Motif</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((row) => {
                    const detail = row.session_detail;
                    const open = OPEN.includes(row.status);
                    return (
                      <tr key={row.id}>
                        <td>
                          {detail.module} ({detail.session_type})
                          <p className="text-xs text-slate-500">
                            {formatDate(detail.date)} {detail.start_time}-{detail.end_time} - salle {detail.room} -{" "}
                            {detail.program} N{detail.level}
                          </p>
                          <ScheduleStatus status={detail.status} />
                        </td>
                        <td>{row.teacher_name}</td>
                        <td className="text-xs">{row.kind_label}</td>
                        <td>
                          <ScheduleStatus status={row.status} label={row.status_label} />
                        </td>
                        <td className="text-xs">
                          {row.reason}
                          {row.decision_reason ? <p>Motif N1 : {row.decision_reason}</p> : null}
                        </td>
                        <td>
                          {open ? (
                            <div className="flex flex-col gap-1">
                              <input
                                aria-label={`Motif pour l'absence ${row.id}`}
                                placeholder="Motif"
                                value={reasonFor(row.id)}
                                onChange={(event) => setReason(row.id, event.target.value)}
                                maxLength={255}
                                className="border rounded-md px-2 py-1 text-sm"
                              />
                              <div className="flex flex-wrap gap-1">
                                {isAdmin ? (
                                  <>
                                    <button
                                      type="button"
                                      className="btn-danger btn-small"
                                      onClick={() =>
                                        run(
                                          () => scheduleApi.decideAbsence(row.id, "CONFIRM", reasonFor(row.id)),
                                          "Absence confirmée : la séance est annulée et les étudiants sont notifies.",
                                        )
                                      }
                                    >
                                      Confirmer
                                    </button>
                                    <button
                                      type="button"
                                      className="btn-secondary btn-small"
                                      onClick={() =>
                                        run(
                                          () => scheduleApi.decideAbsence(row.id, "CLEAR", reasonFor(row.id)),
                                          "Absence levée : la séance est maintenue.",
                                        )
                                      }
                                    >
                                      Lever
                                    </button>
                                  </>
                                ) : null}
                                {row.teacher === profile?.user?.id ? (
                                  <button
                                    type="button"
                                    className="btn-secondary btn-small"
                                    onClick={() =>
                                      run(
                                        () => scheduleApi.regularizeAbsence(row.id, reasonFor(row.id)),
                                        "Absence regularisee : N1 est notifie.",
                                      )
                                    }
                                  >
                                    Regulariser
                                  </button>
                                ) : null}
                              </div>
                            </div>
                          ) : (
                            <span className="text-xs text-slate-500">
                              {row.decided_at ? `Decidee le ${formatDate(row.decided_at)}` : ""}
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </section>
  );
}