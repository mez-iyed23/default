import { useCallback, useEffect, useMemo, useState } from "react";
import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { ConflictList, formatDate, Notice, todayIso } from "../components/ScheduleUi";

const KINDS = [
  ["AMPHI", "Amphitheatre"],
  ["SALLE", "Salle de TD"],
  ["LABO", "Laboratoire / TP"],
  ["AUTRE", "Autre"],
];

/**
 * Salles : disponibilite sur un creneau (R13) et gestion du parc (N2/N3).
 */
export default function RoomsPage({ profile }) {
  const roles = useMemo(() => new Set(profile?.roles || []), [profile]);
  const canManage = (!roles.size && profile?.user?.is_superuser) || roles.has("N2") || roles.has("N3");
  const [query, setQuery] = useState({ date: todayIso(), start_time: "08:00", end_time: "09:30", room: "", min_capacity: "", kind: "" });
  const [result, setResult] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [faculties, setFaculties] = useState([]);
  const [roomForm, setRoomForm] = useState({ code: "", name: "", building: "", capacity: 30, kind: "SALLE", faculty: "" });
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadRooms = useCallback(async () => {
    try {
      setRooms(await scheduleApi.rooms());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    loadRooms();
    if (canManage) scheduleApi.faculties().then(setFaculties).catch(() => setFaculties([]));
  }, [loadRooms, canManage]);

  const update = (setter) => (key) => (event) => setter((current) => ({ ...current, [key]: event.target.value }));

  const search = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setResult(await scheduleApi.availability(query));
    } catch (err) {
      setResult(null);
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const createRoom = async (event) => {
    event.preventDefault();
    setError(null);
    try {
      await scheduleApi.createRoom({
        ...roomForm,
        capacity: Number(roomForm.capacity),
        faculty: roomForm.faculty ? Number(roomForm.faculty) : null,
      });
      setNotice(`Salle ${roomForm.code} creee.`);
      setRoomForm({ code: "", name: "", building: "", capacity: 30, kind: "SALLE", faculty: "" });
      loadRooms();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleRoom = async (room) => {
    setError(null);
    try {
      await scheduleApi.updateRoom(room.id, { is_active: !room.is_active });
      setNotice(`Salle ${room.code} ${room.is_active ? "desactivee" : "reactivee"}.`);
      loadRooms();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <section className="flex w-full flex-col gap-4">
      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <form onSubmit={search} className="card grid grid-cols-2 gap-3 sm:grid-cols-4">
        <h2 className="text-lg font-semibold" style={{ gridColumn: "1 / -1" }}>
          Disponibilite des salles
        </h2>
        <label className="field">
          Date
          <input type="date" value={query.date} onChange={update(setQuery)("date")} required />
        </label>
        <label className="field">
          Debut
          <input type="time" value={query.start_time} onChange={update(setQuery)("start_time")} required />
        </label>
        <label className="field">
          Fin
          <input type="time" value={query.end_time} onChange={update(setQuery)("end_time")} required />
        </label>
        <label className="field">
          Salle
          <select value={query.room} onChange={update(setQuery)("room")}>
            <option value="">Toutes les salles actives</option>
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.code}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Capacite minimale
          <input type="number" min="1" value={query.min_capacity} onChange={update(setQuery)("min_capacity")} />
        </label>
        <label className="field">
          Type
          <select value={query.kind} onChange={update(setQuery)("kind")}>
            <option value="">Tous</option>
            {KINDS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="btn-primary self-start" disabled={busy}>
          {busy ? "Recherche..." : "Verifier"}
        </button>
      </form>

      {result ? (
        <div className="card flex flex-col gap-2">
          <p className="text-sm">
            {formatDate(result.date)} de {result.start_time} a {result.end_time} :{" "}
            <strong>{result.available_count}</strong> salle(s) libre(s) sur {result.results.length}.
          </p>
          {result.results.length === 0 ? (
            <EmptyState title="Aucune salle" description="Aucune salle ne correspond a ces criteres." />
          ) : (
            <ul className="divide-y rounded-lg border border-slate-200">
              {result.results.map((item) => (
                <li key={item.room.id} className="flex flex-col gap-2 px-3 py-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-medium">
                      {item.room.code} - {item.room.name} ({item.room.capacity} places)
                    </span>
                    <span
                      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                        item.available ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"
                      }`}
                    >
                      {item.available ? "Disponible" : item.reason || "Occupee"}
                    </span>
                  </div>
                  <ConflictList conflicts={item.conflicts} title="Occupee par :" />
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}

      <div className="card flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Salles</h2>
        {rooms.length === 0 ? (
          <EmptyState title="Aucune salle" description={canManage ? "Ajoutez une premiere salle ci-dessous." : "Aucune salle enregistree."} />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Nom</th>
                  <th>Batiment</th>
                  <th>Capacite</th>
                  <th>Type</th>
                  <th>Etat</th>
                  {canManage ? <th /> : null}
                </tr>
              </thead>
              <tbody>
                {rooms.map((room) => (
                  <tr key={room.id}>
                    <td>{room.code}</td>
                    <td>{room.name}</td>
                    <td>{room.building}</td>
                    <td>{room.capacity}</td>
                    <td>{room.kind_label}</td>
                    <td>{room.is_active ? "Active" : "Desactivee"}</td>
                    {canManage ? (
                      <td>
                        <button type="button" className="btn-secondary btn-small" onClick={() => toggleRoom(room)}>
                          {room.is_active ? "Desactiver" : "Reactiver"}
                        </button>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {canManage ? (
          <form onSubmit={createRoom} className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <label className="field">
              Code
              <input value={roomForm.code} onChange={update(setRoomForm)("code")} required maxLength={20} />
            </label>
            <label className="field">
              Nom
              <input value={roomForm.name} onChange={update(setRoomForm)("name")} required maxLength={100} />
            </label>
            <label className="field">
              Batiment
              <input value={roomForm.building} onChange={update(setRoomForm)("building")} maxLength={100} />
            </label>
            <label className="field">
              Capacite
              <input type="number" min="1" value={roomForm.capacity} onChange={update(setRoomForm)("capacity")} required />
            </label>
            <label className="field">
              Type
              <select value={roomForm.kind} onChange={update(setRoomForm)("kind")}>
                {KINDS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Faculte
              <select value={roomForm.faculty} onChange={update(setRoomForm)("faculty")}>
                <option value="">Salle commune (N3)</option>
                {faculties.map((faculty) => (
                  <option key={faculty.id} value={faculty.id}>
                    {faculty.code}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" className="btn-primary self-start">
              Ajouter la salle
            </button>
          </form>
        ) : null}
      </div>
    </section>
  );
}
