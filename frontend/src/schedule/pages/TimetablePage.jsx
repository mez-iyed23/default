import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import TeacherAttendancePage from "../../attendance/manual_attendance/TeacherAttendancePage";
import WeekTimetable from "../calendar/WeekTimetable";
import WeekGrid from "../calendar/WeekGrid";
import scheduleApi from "../services/api";
import SessionForm from "../sessions/SessionForm";
import MakeupForm from "../sessions/MakeupForm";
import ExtraClassForm from "../sessions/ExtraClassForm";
import MoveDialog from "../sessions/MoveDialog";
import { canDrag, conflictPayload, performMove } from "../calendar/dragMove";
import {
  addDays,
  ConflictList,
  formatDate,
  Modal,
  Notice,
  ScheduleStatus,
  SessionCard,
  todayIso,
  WEEKDAYS,
} from "../components/ScheduleUi";

const ADMIN = ["N1", "N3"];

/**
 * Emploi du temps : vue hebdomadaire ou semestrielle.
 *
 * * etudiant : seances publiees de sa promotion (filtrage serveur) ;
 * * enseignant : ses seances, appel (P3) et demande de rattrapage ;
 * * N1/N2/N3 : vue administrative filtrable (enseignant, groupe, salle,
 *   module, statut) avec edition, annulation et decisions de rattrapage.
 */
export default function TimetablePage({ profile }) {
  const roles = useMemo(() => new Set(profile?.roles || []), [profile]);
  const superuser = !roles.size && profile?.user?.is_superuser;
  const isAdmin = superuser || ADMIN.some((role) => roles.has(role));
  // Le doyen (N2) consulte l'emploi du temps mais ne le modifie jamais :
  // seul le departement (N1) et la supervision (N3) ecrivent.
  const canWrite = superuser || roles.has("N1") || roles.has("N3");
  const canCorrect = canWrite;
  const isTeacher = roles.has("A2");
  const userId = profile?.user?.id;

  const [view, setView] = useState("week");
  const [layout, setLayout] = useState("grid");
  const [date, setDate] = useState(todayIso());
  const [filters, setFilters] = useState({ program: "", semester: "", level: "", group_label: "", module: "", room: "", teacher: "", status: "" });
  const [mine, setMine] = useState(isTeacher && !isAdmin);
  const [week, setWeek] = useState(null);
  const [semesterData, setSemesterData] = useState(null);
  const [programs, setPrograms] = useState([]);
  const [semesters, setSemesters] = useState([]);
  const [modules, setModules] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [dialog, setDialog] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [pendingMove, setPendingMove] = useState(null);
  const [moving, setMoving] = useState(false);
  const [moveConflicts, setMoveConflicts] = useState([]);

  // Listes de choix des filtres (structure P1 + salles M1).
  useEffect(() => {
    scheduleApi
      .programs()
      .then(setPrograms)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!isAdmin) return;
    Promise.all([scheduleApi.rooms(), scheduleApi.teachersFor()])
      .then(([roomList, assignments]) => {
        setRooms(roomList);
        const unique = new Map();
        assignments.forEach((item) => unique.set(item.teacher.id, item.teacher));
        setTeachers([...unique.values()].sort((a, b) => (a.nom_complet || "").localeCompare(b.nom_complet || "")));
      })
      .catch((err) => setError(err.message));
  }, [isAdmin]);

  useEffect(() => {
    if (!filters.program) {
      setSemesters([]);
      setModules([]);
      return;
    }
    Promise.all([scheduleApi.semesters(filters.program), scheduleApi.modules(filters.program)])
      .then(([semesterList, moduleList]) => {
        setSemesters(semesterList);
        setModules(moduleList);
      })
      .catch((err) => setError(err.message));
  }, [filters.program]);

  const params = useMemo(() => {
    const query = { ...filters };
    if (mine) query.mine = 1;
    if (view === "week") delete query.semester;
    return query;
  }, [filters, mine, view]);

  // Grille horaire officielle : le departement du parcours de la seance
  // selectionne la grille RG-02 (variante Ramadan et pause comprises).
  // Cache par (jour, departement, annee) : le glisser-deposer charge la semaine
  // une seule fois.
  const departmentByProgram = useMemo(
    () => new Map(programs.map((program) => [program.id, program.department])),
    [programs],
  );
  const gridCache = useRef(new Map());
  const loadGrid = useCallback(
    async (day, session) => {
      const department = departmentByProgram.get(session.program) ?? "";
      const academicYear = session.academic_year ?? "";
      const key = `${day}|${department}|${academicYear}`;
      if (gridCache.current.has(key)) return gridCache.current.get(key);
      const payload = await scheduleApi.slots({ date: day, department, academic_year: academicYear });
      const slots = payload?.slots || [];
      gridCache.current.set(key, slots);
      return slots;
    },
    [departmentByProgram],
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (view === "week") {
        setWeek(await scheduleApi.week({ ...params, date }));
      } else if (filters.semester) {
        setSemesterData(await scheduleApi.semester(params));
      } else {
        setSemesterData(null);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [view, params, date, filters.semester]);

  useEffect(() => {
    load();
  }, [load]);

  const setFilter = (key) => (event) =>
    setFilters((current) => {
      const next = { ...current, [key]: event.target.value };
      if (key === "program") Object.assign(next, { semester: "", module: "" });
      return next;
    });

  const exportCalendar = async () => {
    setExporting(true);
    setError(null);
    try {
      // Vue semaine : a partir du lundi affiche ; vue semestre : tout le semestre filtre.
      const query = { ...params };
      if (view === "week") query.date_from = addDays(date, -((new Date(`${date}T12:00:00`).getDay() + 6) % 7));
      await scheduleApi.exportIcs(query);
      setNotice("Fichier .ics telecharge : importez-le dans votre agenda.");
    } catch (err) {
      setError(err.message);
    } finally {
      setExporting(false);
    }
  };

  const moved = (session) => {
    setDialog(null);
    setMoveConflicts([]);
    setNotice(
      `Séance déplacée au ${formatDate(session.date)} ${session.start_time}-${session.end_time}${
        session.status === "PUBLISHED" ? " ; enseignant et étudiants notifies." : "."
      }`,
    );
    load();
  };

  const moveFailed = (result) => {
    setMoveConflicts(result.conflicts || []);
    setError(
      result.conflicts?.length
        ? "Déplacement refusé : la séance est restee a sa place d'origine."
        : `Déplacement refusé : ${result.message}. La séance est restee a sa place d'origine.`,
    );
  };

  // Depot sur la grille : brouillon -> verification puis enregistrement direct ;
  // seance publiee -> verification puis confirmation avec motif (MoveDialog).
  const handleDrop = async (session, target) => {
    setError(null);
    setNotice(null);
    setMoveConflicts([]);
    setMoving(true);
    try {
      const result = await performMove({
        api: scheduleApi,
        session,
        target,
        reason: "Déplacement par glisser-déposer",
        onPending: setPendingMove,
      });
      if (result.ok) moved(result.session);
      else moveFailed(result);
    } finally {
      setMoving(false);
    }
  };

  const done = (message) => {
    setDialog(null);
    setNotice(message);
    load();
  };

  const run = async (action, message) => {
    setError(null);
    try {
      await action();
      done(message);
    } catch (err) {
      setError(err.message);
    }
  };

  const renderActions = (session) => {
    const buttons = [];
    if (canWrite && canDrag(session)) {
      buttons.push(
        <button
          key="move"
          type="button"
          className="btn-secondary btn-small no-print"
          onClick={() => setDialog({ type: "move", session })}
          title="Choisir un nouveau jour et une nouvelle heure (alternative au glisser-deposer)"
        >
          Déplacer
        </button>,
      );
    }
    const own = session.teacher === userId;
    if (isTeacher && own && session.status === "PUBLISHED" && session.date <= todayIso()) {
      buttons.push(
        <button key="attendance" type="button" className="btn-primary btn-small" onClick={() => setDialog({ type: "attendance", session })}>
          Faire l'appel
        </button>,
      );
    }
    if (isTeacher && own && session.status === "PUBLISHED" && session.date >= todayIso()) {
      buttons.push(
        <button
          key="absence"
          type="button"
          className="btn-secondary btn-small"
          onClick={() => setDialog({ type: "absence", session, reason: "" })}
        >
          Declarer une absence
        </button>,
      );
    }
    if (
      session.status === "CANCELLED" &&
      !session.is_makeup &&
      !session.active_makeup_id &&
      (canWrite || (isTeacher && own))
    ) {
      buttons.push(
        <button key="makeup" type="button" className="btn-secondary btn-small" onClick={() => setDialog({ type: "makeup", session })}>
          {canWrite ? "Programmer un rattrapage" : "Demander un rattrapage"}
        </button>,
      );
    }
    if (canWrite && session.status === "DRAFT") {
      buttons.push(
        <button key="edit" type="button" className="btn-secondary btn-small" onClick={() => setDialog({ type: "edit", session })}>
          Modifier
        </button>,
        <button
          key="delete"
          type="button"
          className="btn-danger btn-small"
          onClick={() => {
            if (window.confirm("Supprimer ce brouillon ?")) {
              run(() => scheduleApi.deleteSession(session.id), "Brouillon supprime.");
            }
          }}
        >
          Supprimer
        </button>,
      );
    }
    if (canWrite && session.status === "PUBLISHED") {
      if (canCorrect) {
        buttons.push(
          <button key="correct" type="button" className="btn-secondary btn-small" onClick={() => setDialog({ type: "edit", session })}>
            Corriger
          </button>,
        );
      }
      buttons.push(
        <button key="cancel" type="button" className="btn-danger btn-small" onClick={() => setDialog({ type: "cancel", session, reason: "" })}>
          Annuler
        </button>,
      );
    }
    if (canWrite && session.status === "REQUESTED") {
      const extra = Boolean(session.is_extra);
      buttons.push(
        <button
          key="approve"
          type="button"
          className="btn-primary btn-small"
          onClick={() =>
            run(
              () =>
                extra
                  ? scheduleApi.decideExtraClass(session.id, "APPROVE")
                  : scheduleApi.decideMakeup(session.id, "APPROVE"),
              extra ? "Cours supplementaire valide et publie." : "Rattrapage valide et publie.",
            )
          }
        >
          Valider
        </button>,
        <button key="reject" type="button" className="btn-danger btn-small" onClick={() => setDialog({ type: "reject", session, reason: "" })}>
          Refuser
        </button>,
      );
    }
    return buttons.length ? buttons : null;
  };

  return (
    <section className="flex w-full flex-col gap-4">
      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="tabs" role="tablist">
            <button type="button" className={view === "week" ? "btn-primary" : "btn-secondary"} onClick={() => setView("week")}>
              Semaine
            </button>
            <button type="button" className={view === "semester" ? "btn-primary" : "btn-secondary"} onClick={() => setView("semester")}>
              Semestre
            </button>
          </div>
          <div className="no-print flex flex-wrap items-center gap-2">
            {view === "week" ? (
              <div className="flex items-center gap-1" role="group" aria-label="Affichage de la semaine">
                <button
                  type="button"
                  className={layout === "grid" ? "btn-primary btn-small" : "btn-secondary btn-small"}
                  aria-pressed={layout === "grid"}
                  onClick={() => setLayout("grid")}
                >
                  Grille horaire
                </button>
                <button
                  type="button"
                  className={layout === "cards" ? "btn-primary btn-small" : "btn-secondary btn-small"}
                  aria-pressed={layout === "cards"}
                  onClick={() => setLayout("cards")}
                >
                  Cartes
                </button>
              </div>
            ) : null}
            {isTeacher ? (
              <button type="button" className="btn-secondary btn-small" onClick={() => setDialog({ type: "extra" })}>
                Demander un cours supplementaire
              </button>
            ) : null}
            <button
              type="button"
              className="btn-secondary btn-small"
              disabled={exporting || (view === "semester" && !filters.semester)}
              onClick={exportCalendar}
              title="Séances publiees (et annulations) au format agenda .ics"
            >
              {exporting ? "Export..." : "Exporter (.ics)"}
            </button>
            <button type="button" className="btn-secondary btn-small" onClick={() => window.print()}>
              Imprimer
            </button>
          </div>
          {view === "week" ? (
            <div className="flex flex-wrap items-center gap-2">
              <button type="button" className="btn-secondary btn-small" onClick={() => setDate(addDays(date, -7))} aria-label="Semaine precedente">
                &lt;
              </button>
              <input type="date" value={date} onChange={(event) => setDate(event.target.value || todayIso())} aria-label="Semaine du" />
              <button type="button" className="btn-secondary btn-small" onClick={() => setDate(addDays(date, 7))} aria-label="Semaine suivante">
                &gt;
              </button>
              <button type="button" className="btn-secondary btn-small" onClick={() => setDate(todayIso())}>
                Aujourd'hui
              </button>
            </div>
          ) : null}
        </div>

        {isTeacher ? (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={mine} onChange={(event) => setMine(event.target.checked)} />
            Uniquement mes séances
          </label>
        ) : null}

        {!isAdmin && view === "semester" ? (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <label className="field">
              Parcours
              <select value={filters.program} onChange={setFilter("program")}>
                <option value="">Choisir...</option>
                {programs.map((program) => (
                  <option key={program.id} value={program.id}>
                    {program.code}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Semestre
              <select value={filters.semester} onChange={setFilter("semester")} disabled={!semesters.length}>
                <option value="">Choisir...</option>
                {semesters.map((semester) => (
                  <option key={semester.id} value={semester.id}>
                    {semester.label || `S${semester.number}`} ({semester.academic_year_label})
                  </option>
                ))}
              </select>
            </label>
          </div>
        ) : null}

        {isAdmin ? (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <label className="field">
              Parcours
              <select value={filters.program} onChange={setFilter("program")}>
                <option value="">Tous</option>
                {programs.map((program) => (
                  <option key={program.id} value={program.id}>
                    {program.code}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Semestre
              <select value={filters.semester} onChange={setFilter("semester")} disabled={!semesters.length}>
                <option value="">{view === "semester" ? "Choisir..." : "Tous"}</option>
                {semesters.map((semester) => (
                  <option key={semester.id} value={semester.id}>
                    {semester.label || `S${semester.number}`} ({semester.academic_year_label})
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Niveau
              <input type="number" min="1" max="8" value={filters.level} onChange={setFilter("level")} />
            </label>
            <label className="field">
              Sous-groupe
              <input value={filters.group_label} onChange={setFilter("group_label")} maxLength={16} placeholder="G1" />
            </label>
            <label className="field">
              Module
              <select value={filters.module} onChange={setFilter("module")} disabled={!modules.length}>
                <option value="">Tous</option>
                {modules.map((module) => (
                  <option key={module.id} value={module.id}>
                    {module.code} - {module.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Enseignant
              <select value={filters.teacher} onChange={setFilter("teacher")}>
                <option value="">Tous</option>
                {teachers.map((teacher) => (
                  <option key={teacher.id} value={teacher.id}>
                    {teacher.nom_complet || teacher.matricule}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Salle
              <select value={filters.room} onChange={setFilter("room")}>
                <option value="">Toutes</option>
                {rooms.map((room) => (
                  <option key={room.id} value={room.id}>
                    {room.code}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Statut
              <select value={filters.status} onChange={setFilter("status")}>
                <option value="">Tous</option>
                <option value="DRAFT">Brouillon</option>
                <option value="PUBLISHED">Publiée</option>
                <option value="CANCELLED">Annulée</option>
                <option value="REQUESTED">Rattrapage demande</option>
                <option value="REJECTED">Rattrapage refusé</option>
              </select>
            </label>
          </div>
        ) : null}
      </div>

      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => (setError(null), setMoveConflicts([]))} />
      <ConflictList conflicts={moveConflicts} title="Conflit(s) avec le créneau vise - rien n'a été modifié :" />

      {loading ? (
        <p className="p-4 text-center text-sm text-slate-500">Chargement de l'emploi du temps...</p>
      ) : view === "week" && layout === "grid" ? (
        <WeekGrid week={week} renderActions={renderActions} onDropMove={canWrite ? handleDrop : undefined} />
      ) : view === "week" ? (
        <WeekTimetable
          week={week}
          renderActions={renderActions}
          onDropMove={canWrite ? handleDrop : undefined}
          loadGrid={canWrite ? loadGrid : undefined}
          pending={pendingMove}
          busy={moving}
        />
      ) : !filters.semester ? (
        <EmptyState
          title="Choisissez un parcours et un semestre"
          description="La vue semestrielle regroupe les séances du semestre, semaine par semaine."
        />
      ) : (
        <SemesterView data={semesterData} renderActions={renderActions} />
      )}

      {dialog?.type === "attendance" ? (
        <Modal title={`Appel - ${dialog.session.module_name} (${dialog.session.start_time})`} onClose={() => setDialog(null)}>
          {/* Integration P3 : la feuille est ouverte à partir de la séance (timetable_session_id). */}
          <TeacherAttendancePage timetableSession={dialog.session} />
        </Modal>
      ) : null}
      {dialog?.type === "edit" ? (
        <Modal title={dialog.session.status === "PUBLISHED" ? "Corriger une séance publiée" : "Modifier la séance"} onClose={() => setDialog(null)}>
          <SessionForm session={dialog.session} onSaved={() => done("Séance enregistree.")} onCancel={() => setDialog(null)} />
        </Modal>
      ) : null}
      {dialog?.type === "move" ? (
        <Modal
          title={dialog.session.can_move?.requires_reason ? "Corriger le créneau d'une séance publiée" : "Déplacer la séance"}
          onClose={() => setDialog(null)}
        >
          <MoveDialog
            session={dialog.session}
            initialTarget={dialog.target}
            loadGrid={loadGrid}
            onPending={setPendingMove}
            onMoved={moved}
            onCancel={() => setDialog(null)}
          />
        </Modal>
      ) : null}
      {dialog?.type === "extra" ? (
        <Modal title="Demander un cours supplementaire" onClose={() => setDialog(null)}>
          <ExtraClassForm
            onSaved={(extra) =>
              done(
                `Demande envoyee au departement pour le ${formatDate(extra.date)} ${extra.start_time}-${extra.end_time}.`,
              )
            }
            onCancel={() => setDialog(null)}
          />
        </Modal>
      ) : null}
      {dialog?.type === "makeup" ? (
        <Modal title="Rattrapage" onClose={() => setDialog(null)}>
          <MakeupForm
            original={dialog.session}
            isAdmin={canWrite}
            onSaved={(makeup) =>
              done(makeup.status === "PUBLISHED" ? "Rattrapage programme et notifie." : "Demande de rattrapage envoyee.")
            }
            onCancel={() => setDialog(null)}
          />
        </Modal>
      ) : null}
      {dialog?.type === "cancel" || dialog?.type === "reject" ? (
        <Modal
          title={
            dialog.type === "cancel"
              ? "Annuler la séance"
              : dialog.session.is_extra
                ? "Refuser le cours supplementaire"
                : "Refuser le rattrapage"
          }
          onClose={() => setDialog(null)}
        >
          <form
            className="flex flex-col gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              run(
                () =>
                  dialog.type === "cancel"
                    ? scheduleApi.cancelSession(dialog.session.id, dialog.reason)
                    : dialog.session.is_extra
                      ? scheduleApi.decideExtraClass(dialog.session.id, "REJECT", dialog.reason)
                      : scheduleApi.decideMakeup(dialog.session.id, "REJECT", dialog.reason),
                dialog.type === "cancel"
                  ? "Séance annulée ; enseignant et étudiants notifies."
                  : dialog.session.is_extra
                    ? "Cours supplementaire refuse."
                    : "Rattrapage refuse.",
              );
            }}
          >
            <SessionCard session={dialog.session} />
            <label className="field">
              Motif (obligatoire)
              <input
                value={dialog.reason}
                onChange={(event) => setDialog({ ...dialog, reason: event.target.value })}
                required
                maxLength={255}
              />
            </label>
            <button type="submit" className="btn-danger self-start">
              Confirmer
            </button>
          </form>
        </Modal>
      ) : null}
      {dialog?.type === "absence" ? (
        <Modal title="Declarer une absence" onClose={() => setDialog(null)}>
          <form
            className="flex flex-col gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              run(
                () => scheduleApi.declareAbsence(dialog.session.id, dialog.reason),
                "Absence déclarée : N1 est notifie et statuera sur la seance.",
              );
            }}
          >
            <SessionCard session={dialog.session} />
            <label className="field">
              Motif (obligatoire)
              <input
                value={dialog.reason}
                onChange={(event) => setDialog({ ...dialog, reason: event.target.value })}
                required
                maxLength={255}
              />
            </label>
            <button type="submit" className="btn-primary self-start">
              Declarer
            </button>
          </form>
        </Modal>
      ) : null}
    </section>
  );
}

function SemesterView({ data, renderActions }) {
  if (!data) return null;
  return (
    <div className="flex flex-col gap-3">
      <div className="card flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">{data.semester.label}</h2>
          <p className="text-xs text-slate-500">
            {formatDate(data.semester.start_date)} - {formatDate(data.semester.end_date)} - {data.count} seance(s)
          </p>
        </div>
        <ScheduleStatus status={data.semester.published ? "PUBLISHED" : "DRAFT"} />
      </div>
      {data.weeks.length === 0 ? (
        <EmptyState title="Aucune séance" description="Aucune séance ne correspond a ces filtres pour ce semestre." />
      ) : (
        data.weeks.map((week) => (
          <div key={week.week_start} className="card">
            <h3 className="text-sm font-semibold">Semaine du {formatDate(week.week_start)}</h3>
            <div className="table-scroll mt-2">
              <table className="data-table timetable-table">
                <thead>
                  <tr>
                    <th>Jour</th>
                    <th>Horaire</th>
                    <th>Module</th>
                    <th>Groupe</th>
                    <th>Enseignant</th>
                    <th>Salle</th>
                    <th>Statut</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {week.sessions.map((session) => (
                    <tr key={session.id}>
                      <td>
                        {WEEKDAYS[session.weekday - 1]} {formatDate(session.date)}
                      </td>
                      <td className="whitespace-nowrap">
                        {session.start_time}-{session.end_time} ({session.session_type})
                      </td>
                      <td>
                        {session.is_makeup ? "Rattrapage - " : ""}
                        {session.module_name}
                      </td>
                      <td>{session.group}</td>
                      <td>{session.teacher_name}</td>
                      <td>{session.room_code}</td>
                      <td>
                        <ScheduleStatus status={session.status} />
                      </td>
                      <td>
                        <div className="flex flex-wrap gap-1">{renderActions(session)}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ))
      )}
    </div>
  );
}
