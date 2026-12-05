import { useEffect, useState } from "react";
import { ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { ConflictList, conflictsOf, formatDate, todayIso } from "../components/ScheduleUi";

/**
 * Bonus - rattrapage d'une seance annulee.
 * Enseignant : la demande part en validation. N1/N2/N3 : publication directe.
 */
export default function MakeupForm({ original, isAdmin, onSaved, onCancel }) {
  const [form, setForm] = useState({
    date: "",
    start_time: original.start_time,
    end_time: original.end_time,
    room: String(original.room),
    reason: "",
    notes: "",
  });
  const [rooms, setRooms] = useState([]);
  const [conflicts, setConflicts] = useState([]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    scheduleApi
      .rooms({ active: 1 })
      .then(setRooms)
      .catch((err) => setError(err.message));
  }, []);

  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setConflicts([]);
    try {
      const makeup = await scheduleApi.requestMakeup(original.id, { ...form, room: Number(form.room) });
      onSaved?.(makeup);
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
      <p className="text-sm text-slate-600">
        Séance annulée : {original.module_name} du {formatDate(original.date)} ({original.start_time} -{" "}
        {original.end_time}), {original.group}.{" "}
        {isAdmin ? "Le rattrapage sera publié immediatement." : "Votre demande sera soumise au responsable (N1)."}
      </p>
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="field">
          Date du rattrapage
          <input type="date" value={form.date} min={todayIso()} onChange={update("date")} required />
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label className="field">
            Début
            <input type="time" value={form.start_time} onChange={update("start_time")} required />
          </label>
          <label className="field">
            Fin
            <input type="time" value={form.end_time} onChange={update("end_time")} required />
          </label>
        </div>
        <label className="field">
          Salle
          <select value={form.room} onChange={update("room")} required>
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.code} - {room.name} ({room.capacity} pl.)
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Motif (obligatoire)
          <input value={form.reason} onChange={update("reason")} required maxLength={255} />
        </label>
      </div>
      <ConflictList conflicts={conflicts} />
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-primary" disabled={busy}>
          {busy ? "Envoi..." : isAdmin ? "Programmer le rattrapage" : "Demander le rattrapage"}
        </button>
        <button type="button" className="btn-secondary" onClick={onCancel}>
          Annuler
        </button>
      </div>
    </form>
  );
}
