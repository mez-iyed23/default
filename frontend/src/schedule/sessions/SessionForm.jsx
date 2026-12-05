import { useEffect, useMemo, useState } from "react";
import { ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { ConflictList, SuggestionList, WarningList, conflictsOf } from "../components/ScheduleUi";

const SESSION_TYPES = [
  ["CM", "Cours magistral"],
  ["TD", "Travaux diriges"],
  ["TP", "Travaux pratiques"],
];

//: Grille horaire officielle du CDC M1 (rechargee depuis /schedule/slots/).
const CDC_SLOTS = [
  { label: "08:00-09:30", start: "08:00", end: "09:30" },
  { label: "09:40-11:10", start: "09:40", end: "11:10" },
  { label: "11:20-12:50", start: "11:20", end: "12:50" },
  { label: "13:00-14:30", start: "13:00", end: "14:30" },
  { label: "14:40-16:10", start: "14:40", end: "16:10" },
  { label: "16:20-17:50", start: "16:20", end: "17:50" },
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
  const [warnings, setWarnings] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [checked, setChecked] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [slots, setSlots] = useState(CDC_SLOTS);

  useEffect(() => {
    scheduleApi
      .slots()
      .then((data) => {
        if (Array.isArray(data?.slots) && data.slots.length) setSlots(data.slots);
      })
      .catch(() => {});
  }, []);

  const update = (key) => (event) => {
    const value = event.target.value;
    setChecked(null);
    setWarnings([]);
    setSuggestions([]);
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
    setWarnings([]);
    setSuggestions([]);
    try {
      const { repeat_until: _ignored, change_reason: _reason, ...body } = payload;
      if (session) body.exclude_session = session.id;
      const result = await scheduleApi.checkConflicts(body);
      setConflicts(result.conflicts);
      setWarnings(result.warnings || []);
      setSuggestions(result.suggestions || []);
      setChecked(result.has_conflicts ? "conflict" : "ok");
    } catch (err) {
      setError(err.message);
    }
  };

  const applySuggestion = (item) => {
    setChecked(null);
    setConflicts([]);
    setSuggestions([]);
    setForm((current) => ({
      ...current,
      date: item.date,
      start_time: item.start_time,
      end_time: item.end_time,
      room: item.room_id ? String(item.room_id) : current.room,
    }));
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
          Séance publiée et verrouillée : la correction (N2/N3) exige un motif et sera notifiee a l'enseignant et aux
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
          Type de séance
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
        <label className="field">
          Créneau (grille officielle)
          <select
            value={`${form.start_time}-${form.end_time}`}
            onChange={(event) => {
              const slot = slots.find((item) => item.label === event.target.value);
              if (!slot) return;
              setChecked(null);
              setForm((current) => ({ ...current, start_time: slot.start, end_time: slot.end }));
            }}
            required
          >
            {slots.map((slot) => (
              <option key={slot.label} value={slot.label}>
                {slot.label}
              </option>
            ))}
            {slots.some((slot) => slot.label === `${form.start_time}-${form.end_time}`) ? null : (
              <option value={`${form.start_time}-${form.end_time}`}>
                {form.start_time}-{form.end_time} (hors grille)
              </option>
            )}
          </select>
        </label>
        <label className="field">
          Salle {freeRooms ? <span className="text-xs text-slate-500">(libres sur ce créneau marquées)</span> : null}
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

      <ConflictList conflicts={conflicts} title={checked === "conflict" ? "Ce créneau est en conflit :" : undefined} />
      <SuggestionList suggestions={suggestions} onApply={applySuggestion} />
      <WarningList warnings={warnings} />
      {checked === "ok" ? <p className="text-sm text-emerald-800">Aucun conflit sur ce creneau.</p> : null}

      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-primary" disabled={busy || !ready}>
          {busy ? "Enregistrement..." : editing ? "Enregistrer" : "Créer la séance"}
        </button>
        <button type="button" className="btn-secondary" onClick={check} disabled={!ready}>
          Vérifier les conflits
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
