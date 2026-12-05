import { useEffect, useState } from "react";
import scheduleApi from "../services/api";
import { ConflictList, conflictsOf, formatDate, todayIso } from "../components/ScheduleUi";

/**
 * Demande de cours supplementaire (M1) : l'enseignant choisit un module
 * affecte, une date et un creneau, puis le departement (N1/N2/N3) accepte ou
 * refuse. Les conflits et les regles de salle sont revalides par le serveur ;
 * la demande part au statut « en attente » (aucune seance n'est publiee avant
 * la decision du departement).
 */
export default function ExtraClassForm({ onSaved, onCancel }) {
  const [modules, setModules] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [form, setForm] = useState({
    module: "",
    room: "",
    date: todayIso(),
    start_time: "08:00",
    end_time: "09:30",
    session_type: "CM",
    group_label: "",
    reason: "",
  });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [conflicts, setConflicts] = useState([]);

  useEffect(() => {
    let alive = true;
    Promise.all([scheduleApi.myModules(), scheduleApi.rooms()])
      .then(([moduleList, roomList]) => {
        if (!alive) return;
        setModules(moduleList);
        setRooms(roomList);
        setForm((current) => ({
          ...current,
          module: current.module || String(moduleList[0]?.id ?? ""),
          room: current.room || String(roomList[0]?.id ?? ""),
        }));
      })
      .catch((err) => {
        if (alive) setError(err.message);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setConflicts([]);
    try {
      const created = await scheduleApi.requestExtraClass({
        module: Number(form.module),
        room: Number(form.room),
        date: form.date,
        start_time: form.start_time,
        end_time: form.end_time,
        session_type: form.session_type,
        group_label: form.group_label.trim(),
        reason: form.reason.trim(),
      });
      onSaved?.(created);
    } catch (err) {
      setConflicts(conflictsOf(err));
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="flex flex-col gap-3" onSubmit={submit}>
      {error ? (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
          {error}
        </p>
      ) : null}
      <ConflictList conflicts={conflicts} title="Creneau indisponible - rien n'a été envoyé :" />

      <label className="field">
        Module
        <select value={form.module} onChange={update("module")} required disabled={loading}>
          {modules.length === 0 ? <option value="">Aucun module affecte</option> : null}
          {modules.map((module) => (
            <option key={module.id} value={module.id}>
              {module.full_code || module.code} - {module.name}
            </option>
          ))}
        </select>
      </label>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <label className="field">
          Date
          <input type="date" value={form.date} onChange={update("date")} min={todayIso()} required />
        </label>
        <label className="field">
          Debut
          <input type="time" value={form.start_time} onChange={update("start_time")} required />
        </label>
        <label className="field">
          Fin
          <input type="time" value={form.end_time} onChange={update("end_time")} required />
        </label>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="field">
          Salle
          <select value={form.room} onChange={update("room")} required disabled={loading}>
            {rooms.length === 0 ? <option value="">Aucune salle disponible</option> : null}
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.code} - {room.name || room.kind_label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Type de seance
          <select value={form.session_type} onChange={update("session_type")}>
            <option value="CM">CM</option>
            <option value="TD">TD</option>
            <option value="TP">TP</option>
          </select>
        </label>
      </div>

      <label className="field">
        Sous-groupe (optionnel)
        <input value={form.group_label} onChange={update("group_label")} maxLength={16} placeholder="G1" />
      </label>

      <label className="field">
        Motif de la demande (obligatoire)
        <textarea
          value={form.reason}
          onChange={update("reason")}
          required
          maxLength={255}
          rows={3}
          placeholder="Ex. heures manquantes du programme, seance de preparation..."
        />
      </label>

      <p className="text-xs text-slate-500">
        La demande part au departement ; la seance ne sera visible des etudiants qu'apres validation
        ({formatDate(form.date)} {form.start_time}-{form.end_time}).
      </p>

      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-primary" disabled={busy || loading || !form.module || !form.room}>
          {busy ? "Envoi..." : "Envoyer la demande"}
        </button>
        <button type="button" className="btn-secondary" onClick={onCancel} disabled={busy}>
          Annuler
        </button>
      </div>
    </form>
  );
}
