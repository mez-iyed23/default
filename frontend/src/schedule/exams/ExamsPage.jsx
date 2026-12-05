import { useCallback, useEffect, useMemo, useState } from "react";

import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import { Notice } from "../components/ScheduleUi";
import scheduleApi from "../services/api";

const EMPTY_FORM = {
  program: "",
  module: "",
  room: "",
  date: "",
  start_time: "08:00",
  end_time: "09:30",
  notes: "",
};

const conflictsOf = (error) => error?.payload?.error?.details?.conflicts || [];

/** CDC M1 : planning des examens (EMD), lecture pour tous, saisie pour N1/N2/N3. */
export default function ExamsPage({ profile }) {
  const roles = useMemo(() => new Set(profile?.roles || []), [profile]);
  const isAdmin =
    (!roles.size && profile?.user?.is_superuser) ||
    ["N1", "N2", "N3"].some((role) => roles.has(role));

  const [programs, setPrograms] = useState([]);
  const [modules, setModules] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [exams, setExams] = useState([]);
  const [filterProgram, setFilterProgram] = useState("");
  const [form, setForm] = useState(EMPTY_FORM);
  const [conflicts, setConflicts] = useState([]);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setExams(await scheduleApi.exams(filterProgram ? { program: filterProgram } : {}));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [filterProgram]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    Promise.all([scheduleApi.programs(), scheduleApi.rooms({ active: 1 })])
      .then(([programList, roomList]) => {
        setPrograms(programList);
        setRooms(roomList);
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!form.program) {
      setModules([]);
      return;
    }
    scheduleApi
      .modules(form.program)
      .then((list) => setModules(list.filter((module) => module.is_active)))
      .catch((err) => setError(err.message));
  }, [form.program]);

  const update = (key) => (event) => {
    const value = event.target.value;
    setConflicts([]);
    setForm((current) => {
      const next = { ...current, [key]: value };
      if (key === "program") next.module = "";
      return next;
    });
  };

  const payload = useMemo(
    () => ({
      module: Number(form.module),
      room: Number(form.room),
      date: form.date,
      start_time: form.start_time,
      end_time: form.end_time,
      notes: form.notes.trim(),
    }),
    [form],
  );

  const ready = form.program && form.module && form.room && form.date && form.start_time && form.end_time;

  const check = async () => {
    setError(null);
    setConflicts([]);
    try {
      const result = await scheduleApi.checkExamConflicts(payload);
      if (result.has_conflicts) setConflicts(result.conflicts);
      else setNotice("Aucun conflit : le creneau est libre.");
    } catch (err) {
      setError(err.message);
    }
  };

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setConflicts([]);
    try {
      await scheduleApi.createExam(payload);
      setNotice("Examen enregistre (brouillon). Publiez-le pour le rendre visible aux etudiants.");
      setForm((current) => ({ ...EMPTY_FORM, program: current.program }));
      await load();
    } catch (err) {
      const found = conflictsOf(err);
      if (found.length) setConflicts(found);
      else setError(err.message);
    } finally {
      setBusy(false);
    }
  };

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

  const downloadPdf = async () => {
    setError(null);
    try {
      await scheduleApi.examPdf(filterProgram ? { program: filterProgram } : {});
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <section className="flex w-full flex-col gap-4">
      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      {isAdmin && (
        <form className="card flex flex-col gap-3" onSubmit={submit}>
          <h2 className="text-lg font-semibold">Planifier un examen (EMD)</h2>
          <p className="text-sm text-slate-600">
            Une EMD occupe toute la section (parcours + niveau) : aucun cours ni autre examen ne peut se
            chevaucher. La capacite de la salle est verifiee (RG-07).
          </p>
          <div className="grid gap-3 md:grid-cols-3">
            <label className="field">
              <span>Parcours</span>
              <select value={form.program} onChange={update("program")} required>
                <option value="">Choisir…</option>
                {programs.map((program) => (
                  <option key={program.id} value={program.id}>
                    {program.code} {program.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Module</span>
              <select value={form.module} onChange={update("module")} required disabled={!form.program}>
                <option value="">Choisir…</option>
                {modules.map((module) => (
                  <option key={module.id} value={module.id}>
                    {module.full_code || module.code} — {module.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Salle</span>
              <select value={form.room} onChange={update("room")} required>
                <option value="">Choisir…</option>
                {rooms.map((room) => (
                  <option key={room.id} value={room.id}>
                    {room.code} ({room.capacity} pl.)
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Date</span>
              <input type="date" value={form.date} onChange={update("date")} required />
            </label>
            <label className="field">
              <span>Debut</span>
              <input type="time" value={form.start_time} onChange={update("start_time")} required />
            </label>
            <label className="field">
              <span>Fin</span>
              <input type="time" value={form.end_time} onChange={update("end_time")} required />
            </label>
          </div>
          <label className="field">
            <span>Note (optionnel)</span>
            <input value={form.notes} onChange={update("notes")} maxLength={255} />
          </label>
          {conflicts.length > 0 && (
            <div className="card border border-amber-300 bg-amber-50 text-sm">
              <p className="font-semibold">Conflit bloquant :</p>
              <ul className="list-disc pl-5">
                {conflicts.map((item, index) => (
                  <li key={`${item.session_id}-${index}`}>
                    {item.module} — {item.start_time}-{item.end_time}, salle {item.room} ({item.group})
                    {item.source === "exam" ? " · autre examen" : ""}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-secondary" onClick={check} disabled={!ready || busy}>
              Verifier les conflits
            </button>
            <button type="submit" className="btn-primary" disabled={!ready || busy}>
              {busy ? "Enregistrement…" : "Enregistrer le brouillon"}
            </button>
          </div>
        </form>
      )}

      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div className="flex flex-wrap items-end gap-2">
            <label className="field">
              <span>Parcours</span>
              <select value={filterProgram} onChange={(event) => setFilterProgram(event.target.value)}>
                <option value="">Tous (perimetre)</option>
                {programs.map((program) => (
                  <option key={program.id} value={program.id}>
                    {program.code}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button type="button" className="btn-secondary btn-small" onClick={downloadPdf}>
            Planning PDF (EMD)
          </button>
        </div>

        {loading ? (
          <p className="text-sm text-slate-500">Chargement…</p>
        ) : exams.length === 0 ? (
          <EmptyState title="Aucun examen" description="Aucun EMD ne correspond au perimetre et aux filtres." />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Horaire</th>
                  <th>Module</th>
                  <th>Parcours</th>
                  <th>Salle</th>
                  <th>Statut</th>
                  {isAdmin && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {exams.map((exam) => (
                  <tr key={exam.id}>
                    <td>{exam.date}</td>
                    <td>
                      {exam.start_time}-{exam.end_time}
                    </td>
                    <td>
                      {exam.module_name}
                      <span className="block text-xs text-slate-500">{exam.module_code}</span>
                    </td>
                    <td>{exam.group}</td>
                    <td>{exam.room_code}</td>
                    <td>{exam.status_label}</td>
                    {isAdmin && (
                      <td className="flex flex-wrap gap-1">
                        {exam.status === "DRAFT" && (
                          <>
                            <button
                              type="button"
                              className="btn-primary btn-small"
                              onClick={() => run(() => scheduleApi.publishExam(exam.id), "Examen publie.")}
                            >
                              Publier
                            </button>
                            <button
                              type="button"
                              className="btn-secondary btn-small"
                              onClick={() =>
                                run(() => scheduleApi.deleteExam(exam.id), "Brouillon supprime.")
                              }
                            >
                              Supprimer
                            </button>
                          </>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="text-xs text-slate-500">
          Les brouillons ne sont visibles que des responsables et enseignants du module ; les etudiants ne
          voient que les examens publies de leur section.
        </p>
      </div>
    </section>
  );
}
