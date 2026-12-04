import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import attendanceApi from "../services/api";
import StatusPill from "../components/StatusPill";
import { EmptyState, ErrorBanner } from "../components/Feedback";

/**
 * M1 - Presence en presentiel.
 *
 * `timetableSession` vient de l'emploi du temps (P2) ou du shell P1 et doit
 * fournir les cles du socle : `module_id`, `program_id` (ou `group_id`),
 * `level`, `academic_year_id` (optionnel), `slot` (optionnel), `session_date`.
 * La liste des etudiants n'est PAS fournie par le client : elle est deduite
 * par le serveur des inscriptions (`StudentEnrollment`) du groupe.
 */
function sessionPayload(source) {
  const payload = {
    module: source.module_id ?? source.module,
    program: source.program_id ?? source.group_id ?? source.program,
    level: Number(source.level ?? 1),
    slot: source.slot || "",
    session_date: source.session_date,
  };
  const year = source.academic_year_id ?? source.academic_year;
  if (year) payload.academic_year = year;
  if (source.id) payload.timetable_session_id = source.id;
  if (Array.isArray(source.student_ids) && source.student_ids.length) {
    payload.student_ids = source.student_ids;
  }
  return payload;
}

export default function TeacherAttendancePage({ timetableSession, sessionId, onChange }) {
  const [session, setSession] = useState(null);
  const [students, setStudents] = useState([]);
  const [draft, setDraft] = useState({});
  const [query, setQuery] = useState("");
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [closed, setClosed] = useState(false);
  const openedRef = useRef(false);

  const loadRoster = useCallback(async (id) => {
    const data = await attendanceApi.roster(id);
    setSession(data.session);
    setStudents(data.students);
    setClosed(data.session.status === "CLOSED");
    const initial = {};
    data.students.forEach((student) => {
      initial[student.student_id] = student.status || "PRESENT";
    });
    setDraft(initial);
  }, []);

  const openSheet = useCallback(async () => {
    if (!timetableSession) return;
    setBusy(true);
    setError(null);
    try {
      const created = await attendanceApi.openSession(sessionPayload(timetableSession));
      await loadRoster(created.id);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, [loadRoster, timetableSession]);

  useEffect(() => {
    if (timetableSession && !openedRef.current) {
      openedRef.current = true;
      openSheet();
    }
  }, [openSheet, timetableSession]);

  // Feuille deja ouverte (choisie dans la liste de l'enseignant).
  useEffect(() => {
    if (!sessionId || timetableSession) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    loadRoster(sessionId)
      .catch((err) => setError(err.message))
      .finally(() => setBusy(false));
  }, [loadRoster, sessionId, timetableSession]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return students;
    return students.filter(
      (student) =>
        String(student.matricule).toLowerCase().includes(needle) ||
        String(student.name).toLowerCase().includes(needle),
    );
  }, [query, students]);

  const toggle = (studentId, status) => {
    setDraft((current) => ({ ...current, [studentId]: status }));
  };

  const confirmAll = async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const records = students
        .filter((student) => !student.registered)
        .map((student) => ({
          student_id: student.student_id,
          status: draft[student.student_id] || "PRESENT",
        }));
      if (!records.length) {
        setNotice("Toutes les presences sont deja enregistrees.");
        return;
      }
      const result = await attendanceApi.bulkMark(session.id, records);
      setNotice(
        `${result.created} presence(s) enregistree(s)` +
          (result.duplicates.length ? `, ${result.duplicates.length} doublon(s) ignore(s).` : "."),
      );
      await loadRoster(session.id);
      onChange?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const closeSheet = async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const result = await attendanceApi.closeSession(session.id);
      setClosed(true);
      setNotice(
        `Feuille fermee. ${result.created_absent} absence(s) deduite(s) automatiquement.`,
      );
      await loadRoster(session.id);
      onChange?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (!timetableSession && !sessionId) {
    return (
      <EmptyState
        title="Seance indisponible"
        description="Cette page doit etre ouverte depuis l'emploi du temps (P2) : la seance (module, parcours, niveau, creneau) est fournie par le module planning."
      />
    );
  }

  const registered = students.filter((student) => student.registered).length;
  const moduleLabel = session?.module_label || timetableSession?.module_label || "";
  const groupLabel = session?.group_label || timetableSession?.group_label || "";
  const sessionDate = session?.session_date || timetableSession?.session_date || "";

  return (
    <section className="flex w-full flex-col gap-4 p-3 text-slate-800 sm:p-5" dir="ltr">
      <header className="flex flex-col gap-1">
        <h1 className="text-lg font-semibold sm:text-xl">Presence en presentiel</h1>
        <p className="text-xs text-slate-500 sm:text-sm">
          {moduleLabel} - {groupLabel} - {sessionDate}
        </p>
      </header>

      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {notice ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
          {notice}
        </div>
      ) : null}

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Rechercher un matricule ou un nom"
          aria-label="Rechercher un etudiant"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
        />
        <span className="whitespace-nowrap text-xs text-slate-500">
          {registered}/{students.length} enregistre(s)
        </span>
      </div>

      {filtered.length === 0 ? (
        <EmptyState title="Aucun etudiant" description="Aucun resultat pour cette recherche." />
      ) : (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200">
          {filtered.map((student) => {
            const value = student.status || draft[student.student_id] || "PRESENT";
            return (
              <li
                key={student.student_id}
                className="flex flex-col gap-2 px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">{student.name || "Etudiant"}</p>
                  <p className="text-xs text-slate-500">{student.matricule}</p>
                </div>
                <div className="flex items-center gap-2">
                  {student.registered ? <StatusPill status={student.status} /> : null}
                  <div className="inline-flex overflow-hidden rounded-lg border border-slate-300">
                    <button
                      type="button"
                      disabled={closed || busy}
                      onClick={() => toggle(student.student_id, "PRESENT")}
                      className={`px-3 py-1 text-xs font-medium ${
                        value === "PRESENT"
                          ? "bg-emerald-600 text-white"
                          : "bg-white text-slate-600"
                      } disabled:opacity-50`}
                    >
                      Present
                    </button>
                    <button
                      type="button"
                      disabled={closed || busy}
                      onClick={() => toggle(student.student_id, "ABSENT")}
                      className={`px-3 py-1 text-xs font-medium ${
                        value === "ABSENT" ? "bg-rose-600 text-white" : "bg-white text-slate-600"
                      } disabled:opacity-50`}
                    >
                      Absent
                    </button>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <div className="flex flex-col gap-2 sm:flex-row">
        <button
          type="button"
          onClick={confirmAll}
          disabled={closed || busy || !session}
          className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          Confirmer les presences
        </button>
        <button
          type="button"
          onClick={closeSheet}
          disabled={closed || busy || !session}
          className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 disabled:opacity-50"
        >
          Fermer la feuille
        </button>
      </div>
      {closed ? <p className="text-xs text-slate-500">Cette feuille de presence est fermee.</p> : null}
    </section>
  );
}
