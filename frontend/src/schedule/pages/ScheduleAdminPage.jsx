import { useCallback, useEffect, useMemo, useState } from "react";
import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import SessionForm from "../sessions/SessionForm";
import CalendarPanel from "../calendar/CalendarPanel";
import ConflictReportPanel from "../reports/ConflictReportPanel";
import { formatDate, Notice, ScheduleStatus } from "../components/ScheduleUi";

/**
 * Administration de l'emploi du temps (N1/N2/N3).
 *
 * * creation de seances (unitaire ou hebdomadaire) avec controle des conflits ;
 * * etat de chaque semestre (brouillons, publiees, annulees, rattrapages) ;
 * * publication : N1 publie directement son departement (CDC §3) ; le
 *   circuit P1 a deux etapes (demande puis validation N2/N3) reste
 *   disponible ; les seances publiees sont verrouillees.
 */
export default function ScheduleAdminPage({ profile }) {
  const roles = useMemo(() => new Set(profile?.roles || []), [profile]);
  const superuser = !roles.size && Boolean(profile?.user?.is_superuser);
  // Doyen (N2) : interface strictement en lecture seule.
  const canWrite = superuser || roles.has("N1") || roles.has("N3");
  const canDecide = superuser || roles.has("N3");
  const [overview, setOverview] = useState([]);
  const [publications, setPublications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [comment, setComment] = useState({});
  const [rejecting, setRejecting] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [summary, publicationList] = await Promise.all([scheduleApi.overview(), scheduleApi.publications()]);
      setOverview(summary.results);
      setPublications(publicationList);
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
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  };

  const pending = publications.filter((item) => item.status === "PENDING");

  return (
    <section className="flex w-full flex-col gap-4">
      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Nouvelle séance</h2>
          {canWrite ? (
            <button type="button" className={showForm ? "btn-secondary" : "btn-primary"} onClick={() => setShowForm(!showForm)}>
              {showForm ? "Masquer" : "Planifier une séance"}
            </button>
          ) : null}
        </div>
        {!canWrite ? (
          <p className="text-sm text-slate-500">
            Consultation seule : la création et la modification des cours sont réservées au département (N1).
          </p>
        ) : showForm ? (
          <SessionForm
            onSaved={(result) => {
              setNotice(`${result.count} seance(s) creee(s) en brouillon. Demandez la publication pour les rendre visibles.`);
              load();
            }}
            onCancel={() => setShowForm(false)}
          />
        ) : (
          <p className="text-sm text-slate-500">
            Les séances sont créées en brouillon ; elles deviennent visibles des enseignants et des étudiants une fois
            l'emploi du temps du semestre publie.
          </p>
        )}
      </div>

      <CalendarPanel canWrite={canWrite} />

      <ConflictReportPanel />

      <div className="card flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Semestres de votre périmètre</h2>
        {loading ? (
          <p className="text-sm text-slate-500">Chargement...</p>
        ) : overview.length === 0 ? (
          <EmptyState title="Aucun semestre" description="Aucun semestre n'est défini dans votre périmètre (structure P1)." />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Semestre</th>
                  <th>Brouillons</th>
                  <th>Publiees</th>
                  <th>Annulees</th>
                  <th>Rattrapages demandes</th>
                  <th>Publication</th>
                </tr>
              </thead>
              <tbody>
                {overview.map((row) => (
                  <tr key={row.id}>
                    <td>
                      {row.program_code} - {row.label}
                    </td>
                    <td>{row.drafts}</td>
                    <td>{row.published}</td>
                    <td>{row.cancelled}</td>
                    <td>{row.makeup_requests}</td>
                    <td>
                      {row.pending_publication ? (
                        <ScheduleStatus status="PENDING" />
                      ) : row.drafts && canWrite ? (
                        <div className="flex flex-wrap items-center gap-1">
                          <input
                            aria-label="Commentaire"
                            placeholder="Commentaire"
                            value={comment[row.id] || ""}
                            onChange={(event) => setComment({ ...comment, [row.id]: event.target.value })}
                            maxLength={255}
                            className="border rounded-md px-2 py-1 text-sm"
                          />
                          <button
                            type="button"
                            className="btn-primary btn-small"
                            onClick={() =>
                              run(
                                () => scheduleApi.publishNow(row.id, comment[row.id] || ""),
                                "Emploi du temps publié : les personnes concernées sont notifiees.",
                              )
                            }
                          >
                            Publier
                          </button>
                          <button
                            type="button"
                            className="btn-secondary btn-small"
                            onClick={() =>
                              run(
                                () => scheduleApi.requestPublication(row.id, comment[row.id] || ""),
                                "Demande de publication envoyee (validation N2/N3).",
                              )
                            }
                          >
                            Demander une validation
                          </button>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-500">Rien a publier</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Demandes de publication</h2>
        {publications.length === 0 ? (
          <EmptyState title="Aucune demande" description="Les demandes de publication apparaitront ici." />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Semestre</th>
                  <th>Séances</th>
                  <th>Demandee par</th>
                  <th>Statut</th>
                  <th>Decision</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {publications.map((item) => (
                  <tr key={item.id}>
                    <td>
                      {item.program_code} - {item.semester_label}
                      {item.comment ? <p className="text-xs text-slate-500">{item.comment}</p> : null}
                    </td>
                    <td>{item.status === "PUBLISHED" ? item.published_count : item.session_count}</td>
                    <td>
                      {item.requested_by_name}
                      <p className="text-xs text-slate-500">{formatDate(item.created_at)}</p>
                    </td>
                    <td>
                      <ScheduleStatus status={item.status} />
                    </td>
                    <td className="text-xs">
                      {item.decided_by_name ? `${item.decided_by_name} (${formatDate(item.decided_at)})` : ""}
                      {item.decision_reason ? <p>Motif : {item.decision_reason}</p> : null}
                    </td>
                    <td>
                      {item.status === "PENDING" ? (
                        <div className="flex flex-wrap gap-1">
                          {canDecide ? (
                            <>
                              <button
                                type="button"
                                className="btn-primary btn-small"
                                onClick={() =>
                                  run(() => scheduleApi.approvePublication(item.id), "Emploi du temps publié et verrouillé ; notifications envoyees.")
                                }
                              >
                                Valider
                              </button>
                              <button type="button" className="btn-danger btn-small" onClick={() => setRejecting({ id: item.id, reason: "" })}>
                                Rejeter
                              </button>
                            </>
                          ) : null}
                          {canWrite && (item.requested_by === profile?.user?.id || roles.has("N3")) ? (
                            <button
                              type="button"
                              className="btn-secondary btn-small"
                              onClick={() => run(() => scheduleApi.cancelPublication(item.id), "Demande annulee.")}
                            >
                              Retirer
                            </button>
                          ) : null}
                        </div>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {rejecting ? (
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              run(() => scheduleApi.rejectPublication(rejecting.id, rejecting.reason), "Publication rejetee.").then(
                (ok) => ok && setRejecting(null),
              );
            }}
          >
            <label className="field flex-1">
              Motif du rejet (obligatoire)
              <input value={rejecting.reason} onChange={(event) => setRejecting({ ...rejecting, reason: event.target.value })} required maxLength={255} />
            </label>
            <button type="submit" className="btn-danger">
              Confirmer le rejet
            </button>
            <button type="button" className="btn-secondary" onClick={() => setRejecting(null)}>
              Annuler
            </button>
          </form>
        ) : null}
        {pending.length && !canDecide ? (
          <p className="text-xs text-slate-500">La validation des publications est réservée a N3 (supervision).</p>
        ) : null}
      </div>
    </section>
  );
}
