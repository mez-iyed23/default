import { useEffect, useMemo, useState } from "react";
import { ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { ConflictList, conflictsOf } from "../components/ScheduleUi";

const SESSION_TYPES = [
  ["CM", "Cours magistral"],
  ["TD", "Travaux diriges"],
  ["TP", "Travaux pratiques"],
];

function initialForm(session, defaults) {
  if (session) {
    return {
      program: String(session.program),
      module: String(session.module),
      teacher: String(session.teacher),
      room: String(session.room),
      session_type: session.session_type,
      date: session.date,
      start_time: session.start_time,
      end_time: session.end_time,
      group_label: session.group_label || "",
      notes: session.notes || "",
      repeat_until: "",
      change_reason: "",
    };
  }
  return {
    program: defaults?.program ? String(defaults.program) : "",
    module: "",
    teacher: "",
    room: "",
    session_type: "CM",
    date: defaults?.date || "",
    start_time: "08:00",
    end_time: "09:30",
    group_label: "",
    notes: "",
    repeat_until: "",
    change_reason: "",
  };
}

/**
 * Creation (unitaire ou hebdomadaire) et modification d'une seance.
 *
 * Le parcours, le semestre et le niveau sont deduits du module par le serveur.
 * Le controle des conflits et de la disponibilite des salles est fait par
 * l'API (aucune regle n'est appliquee uniquement cote client).
 */
export default function SessionForm({ session, defaults, onSaved, onCancel }) {
  const editing = Boolean(session);
  const correction = editing && session.status === "PUBLISHED";
  const [form, setForm] = useState(() => initialForm(session, defaults));
  const [programs, setPrograms] = useState([]);
  const [modules, setModules] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [freeRooms, setFreeRooms] = useState(null);
  const [conflicts, setConflicts] = useState([]);
  const [checked, setChecked] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const update = (key) => (event) => {
    const value = event.target.value;
    setChecked(null);
    setForm((current) => {
      const next = { ...current, [key]: value };
      if (key === "program") Object.assign(next, { module: "", teacher: "" });
      if (key === "module") next.teacher = "";
      return next;
    });
  };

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

  useEffect(() => {
    if (!form.module) {
      setTeachers([]);
      return;
    }
    scheduleApi
      .teachersFor(form.module)
      .then((assignments) => {
        const unique = new Map();
        assignments.forEach((item) => unique.set(item.teacher.id, item.teacher));
        setTeachers([...unique.values()]);
      })
      .catch((err) => setError(err.message));
  }, [form.module]);

  // Salles libres sur le creneau choisi (R13), en excluant la seance editee.
  useEffect(() => {
    if (!form.date || !form.start_time || !form.end_time || form.end_time <= form.start_time) {
      setFreeRooms(null);
      return;
    }
    let cancelled = false;
    scheduleApi
      .availability({
        date: form.date,
        start_time: form.start_time,
        end_time: form.end_time,
        exclude_session: session?.id,
      })
      .then((data) => {
        // Etat par salle : libre, occupee ou indisponible (maintenance, desactivee) avec son motif.
        if (!cancelled) setFreeRooms(new Map(data.results.map((item) => [item.room.id, item])));
      })
      .catch(() => !cancelled && setFreeRooms(null));
    return () => {
      cancelled = true;
    };
  }, [form.date, form.start_time, form.end_time, session?.id]);

  const payload = useMemo(() => {
    const body = {
      module: Number(form.module),
      teacher: Number(form.teacher),
      room: Number(form.room),
      session_type: form.session_type,
      date: form.date,
      start_time: form.start_time,
      end_time: form.end_time,
      group_label: form.group_label.trim(),
      notes: form.notes.trim(),
    };
    if (!editing && form.repeat_until) body.repeat_until = form.repeat_until;
    if (correction) body.change_reason = form.change_reason.trim();
    return body;
  }, [form, editing, correction]);

  const ready = form.module && form.teacher && form.room && form.date && form.start_time && form.end_time;

  const check = async () => {
    setError(null);
    setConflicts([]);
    try {
      const { repeat_until: _ignored, change_reason: _reason, ...body } = payload;
      if (session) body.exclude_session = session.id;
      const result = await scheduleApi.checkConflicts(body);
      setConflicts(result.conflicts);
      setChecked(result.has_conflicts ? "conflict" : "ok");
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
      const result = editing
        ? await scheduleApi.updateSession(session.id, payload)
        : await scheduleApi.createSession(payload);
      onSaved?.(result);
    } catch (err) {
      const found = conflictsOf(err);
      if (found.length) setConflicts(found);
      else setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {correction ? (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Seance publiee et verrouillee : la correction (N2/N3) exige un motif et sera notifiee a l'enseignant et aux
          etudiants.
        </p>
      ) : null}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="field">
          Parcours
          <select value={form.program} onChange={update("program")} required disabled={editing}>
            <option value="">Choisir...</option>
            {programs.map((program) => (
              <option key={program.id} value={program.id}>
                {program.code} - {program.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Module
          <select value={form.module} onChange={update("module")} required disabled={!modules.length}>
            <option value="">{form.program ? "Choisir..." : "Choisir d'abord le parcours"}</option>
            {modules.map((module) => (
              <option key={module.id} value={module.id}>
                {module.full_code} - {module.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Enseignant (affecte au module)
          <select value={form.teacher} onChange={update("teacher")} required disabled={!teachers.length}>
            <option value="">{form.module && !teachers.length ? "Aucun enseignant affecte" : "Choisir..."}</option>
            {teachers.map((teacher) => (
              <option key={teacher.id} value={teacher.id}>
                {teacher.nom_complet || teacher.matricule} ({teacher.matricule})
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Type de seance
          <select value={form.session_type} onChange={update("session_type")}>
            {SESSION_TYPES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Date
          <input type="date" value={form.date} onChange={update("date")} required />
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label className="field">
            Debut
            <input type="time" value={form.start_time} onChange={update("start_time")} required />
          </label>
          <label className="field">
            Fin
            <input type="time" value={form.end_time} onChange={update("end_time")} required />
          </label>
        </div>
        <label className="field">
          Salle {freeRooms ? <span className="text-xs text-slate-500">(libres sur ce creneau marquees)</span> : null}
          <select value={form.room} onChange={update("room")} required>
            <option value="">Choisir...</option>
            {rooms.map((room) => {
              const state = freeRooms?.get(room.id);
              const free = !freeRooms || state?.available || String(room.id) === String(session?.room);
              const busyLabel = state?.reason ? ` - ${state.reason.replace(/\.$/, "")}` : " - occupee";
              return (
                <option key={room.id} value={room.id}>
                  {room.code} - {room.name} ({room.capacity} pl.){freeRooms ? (free ? " - libre" : busyLabel) : ""}
                </option>
              );
            })}
          </select>
        </label>
        <label className="field">
          Sous-groupe (vide = promotion entiere)
          <input
            value={form.group_label}
            onChange={update("group_label")}
            maxLength={16}
            pattern="[A-Za-z0-9_\-]{0,16}"
            placeholder="ex. G1, TP2"
          />
        </label>
        {!editing ? (
          <label className="field">
            Repeter chaque semaine jusqu'au (optionnel)
            <input type="date" value={form.repeat_until} onChange={update("repeat_until")} min={form.date} />
          </label>
        ) : null}
        <label className="field">
          Remarques
          <input value={form.notes} onChange={update("notes")} maxLength={255} />
        </label>
        {correction ? (
          <label className="field sm:col-span-2">
            Motif de la correction (obligatoire)
            <input value={form.change_reason} onChange={update("change_reason")} required maxLength={255} />
          </label>
        ) : null}
      </div>

      <ConflictList conflicts={conflicts} title={checked === "conflict" ? "Ce creneau est en conflit :" : undefined} />
      {checked === "ok" ? <p className="text-sm text-emerald-800">Aucun conflit sur ce creneau.</p> : null}

      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-primary" disabled={busy || !ready}>
          {busy ? "Enregistrement..." : editing ? "Enregistrer" : "Creer la seance"}
        </button>
        <button type="button" className="btn-secondary" onClick={check} disabled={!ready}>
          Verifier les conflits
        </button>
        {onCancel ? (
          <button type="button" className="btn-secondary" onClick={onCancel}>
            Annuler
          </button>
        ) : null}
      </div>
    </form>
  );
}
