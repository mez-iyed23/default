import { useCallback, useEffect, useMemo, useState } from "react";
import { Wrench, X } from "lucide-react";

import {
  Alert,
  Button,
  Card,
  ConfirmDialog,
  DataTable,
  EmptyState,
  FormField,
  Input,
  Select,
  StatusBadge,
  useToast,
} from "../../design_system";
import scheduleApi from "../services/api";
import { ConflictList, formatDate, todayIso } from "../components/ScheduleUi";
import { roomState } from "./roomState.js";

const KINDS = [
  ["AMPHI", "Amphitheatre"],
  ["SALLE", "Salle de TD"],
  ["LABO", "Laboratoire / TP"],
  ["AUTRE", "Autre"],
];

function toneDeEtat(room) {
  if (!room.is_active) return "danger";
  if (room.under_maintenance_today) return "warning";
  if (room.maintenance_start) return "warning";
  return "success";
}

/**
 * Salles : disponibilite sur un creneau (R13), etat (maintenance) et gestion
 * du parc (N2/N3). Une salle en maintenance ne peut pas etre reservee ; le
 * serveur refuse (409) une maintenance qui chevauche des seances a venir.
 */
export default function RoomsPage({ profile }) {
  const { toast } = useToast();
  const roles = useMemo(() => new Set(profile?.roles || []), [profile]);
  const superuser = !roles.size && Boolean(profile?.user?.is_superuser);
  // Le doyen (N2) est en lecture seule : la gestion du parc est reservee a N3.
  const canManage = superuser || roles.has("N3");
  // Reservation directe : un enseignant reserve sans validation du departement.
  const canBook = superuser || roles.has("A2");
  const [query, setQuery] = useState({ date: todayIso(), start_time: "08:00", end_time: "09:30", room: "", min_capacity: "", kind: "" });
  const [result, setResult] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [faculties, setFaculties] = useState([]);
  const [roomForm, setRoomForm] = useState({ code: "", name: "", building: "", capacity: 30, kind: "SALLE", faculty: "" });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [maintenance, setMaintenance] = useState(null); // { room, start, end, reason }
  const [blocking, setBlocking] = useState([]);
  const [confirmDeactivate, setConfirmDeactivate] = useState(null); // room en attente de confirmation
  const [confirming, setConfirming] = useState(false);
  const [bookings, setBookings] = useState([]);
  const [bookingForm, setBookingForm] = useState({
    room: "",
    date: todayIso(),
    start_time: "08:00",
    end_time: "09:30",
    course_label: "",
  });
  const [booking, setBooking] = useState(false);

  const loadRooms = useCallback(async () => {
    try {
      setRooms(await scheduleApi.rooms());
    } catch (err) {
      setError(err.message);
    } finally {
      setChargement(false);
    }
  }, []);

  const loadBookings = useCallback(async () => {
    try {
      setBookings(await scheduleApi.roomBookings());
    } catch (err) {
      // La lecture des reservations ne doit pas bloquer la disponibilite.
      setBookings([]);
    }
  }, []);

  useEffect(() => {
    loadRooms();
    if (canManage) scheduleApi.faculties().then(setFaculties).catch(() => setFaculties([]));
    if (canBook || canManage) loadBookings();
  }, [loadRooms, loadBookings, canManage, canBook]);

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

  const createBooking = async (event) => {
    event.preventDefault();
    setError(null);
    setBooking(true);
    try {
      const created = await scheduleApi.createRoomBooking({
        room: Number(bookingForm.room),
        date: bookingForm.date,
        start_time: bookingForm.start_time,
        end_time: bookingForm.end_time,
        course_label: bookingForm.course_label,
      });
      toast({
        tone: "success",
        title: `Salle ${created.room_code} reservee le ${formatDate(created.date)} de ${created.start_time} a ${created.end_time}. Departement notifie.`,
      });
      setBookingForm((current) => ({ ...current, course_label: "" }));
      await Promise.all([loadRooms(), loadBookings()]);
    } catch (err) {
      const conflicts = err.payload?.error?.details?.conflicts || [];
      setError(
        conflicts.length
          ? `${err.message} ${conflicts
              .map((item) => `${item.label || item.type} (${item.start_time}-${item.end_time})`)
              .join(", ")}.`
          : err.message,
      );
    } finally {
      setBooking(false);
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
      toast({ tone: "success", title: `Salle ${roomForm.code} créée.` });
      setRoomForm({ code: "", name: "", building: "", capacity: 30, kind: "SALLE", faculty: "" });
      loadRooms();
    } catch (err) {
      setError(err.message);
    }
  };

  const failWith = (err) => {
    setError(err.message);
    setBlocking(err.payload?.error?.details?.sessions || []);
  };

  const reactivateRoom = async (room) => {
    setError(null);
    setBlocking([]);
    try {
      await scheduleApi.updateRoom(room.id, { is_active: true });
      toast({ tone: "success", title: `Salle ${room.code} réactivée.` });
      loadRooms();
    } catch (err) {
      failWith(err);
    }
  };

  const confirmDeactivation = async () => {
    const room = confirmDeactivate;
    if (!room) return;
    setConfirming(true);
    setError(null);
    setBlocking([]);
    try {
      await scheduleApi.updateRoom(room.id, { is_active: false });
      toast({ tone: "success", title: `Salle ${room.code} désactivée.` });
      setConfirmDeactivate(null);
      loadRooms();
    } catch (err) {
      failWith(err);
      setConfirmDeactivate(null);
    } finally {
      setConfirming(false);
    }
  };

  const saveMaintenance = async (event) => {
    event.preventDefault();
    setError(null);
    setBlocking([]);
    setBusy(true);
    try {
      await scheduleApi.updateRoom(maintenance.room.id, {
        maintenance_start: maintenance.start,
        maintenance_end: maintenance.end || null,
        maintenance_reason: maintenance.reason,
      });
      toast({ tone: "success", title: `Maintenance de la salle ${maintenance.room.code} enregistrée.` });
      setMaintenance(null);
      loadRooms();
    } catch (err) {
      failWith(err);
    } finally {
      setBusy(false);
    }
  };

  const endMaintenance = async (room) => {
    setError(null);
    setBlocking([]);
    try {
      await scheduleApi.updateRoom(room.id, { maintenance_start: null, maintenance_end: null, maintenance_reason: "" });
      toast({ tone: "success", title: `Salle ${room.code} remise en service.` });
      loadRooms();
    } catch (err) {
      failWith(err);
    }
  };

  const colonnes = [
    { key: "code", header: "Code", primary: true },
    { key: "name", header: "Nom" },
    { key: "building", header: "Bâtiment", render: (room) => room.building || "—" },
    { key: "capacity", header: "Capacité", align: "right" },
    { key: "kind_label", header: "Type" },
    {
      key: "state",
      header: "État",
      render: (room) => (
        <span className="flex flex-col items-start gap-1">
          <StatusBadge label={roomState(room)} tone={toneDeEtat(room)} />
          {room.maintenance_reason ? (
            <span className="text-[11px] text-muted">{room.maintenance_reason}</span>
          ) : null}
        </span>
      ),
    },
    ...(canManage
      ? [
          {
            key: "actions",
            header: "",
            mobile: false,
            align: "right",
            render: (room) => (
              <div className="flex flex-wrap justify-end gap-1.5">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => (room.is_active ? setConfirmDeactivate(room) : reactivateRoom(room))}
                >
                  {room.is_active ? "Désactiver" : "Réactiver"}
                </Button>
                {room.maintenance_start ? (
                  <Button size="sm" variant="secondary" onClick={() => endMaintenance(room)}>
                    Fin de maintenance
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    variant="secondary"
                    leftIcon={<Wrench aria-hidden="true" className="size-3.5" />}
                    onClick={() => setMaintenance({ room, start: todayIso(), end: "", reason: "" })}
                  >
                    Maintenance
                  </Button>
                )}
              </div>
            ),
          },
        ]
      : []),
  ];

  return (
    <section className="flex w-full flex-col gap-4">
      {error ? (
        <Alert tone="error" onDismiss={() => setError(null)}>
          {error}
        </Alert>
      ) : null}
      {blocking.length ? (
        <Alert tone="warning" title="Séances à déplacer ou annuler d'abord">
          <ul className="mt-1 list-disc ps-5">
            {blocking.map((item) => (
              <li key={item.id}>
                {formatDate(item.date)} {item.start_time}-{item.end_time} (séance #{item.id})
              </li>
            ))}
          </ul>
        </Alert>
      ) : null}

      <Card title="Disponibilité des salles">
        <form onSubmit={search} className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <FormField label="Date" required>
            <Input type="date" value={query.date} onChange={update(setQuery)("date")} required />
          </FormField>
          <FormField label="Début" required>
            <Input type="time" value={query.start_time} onChange={update(setQuery)("start_time")} required />
          </FormField>
          <FormField label="Fin" required>
            <Input type="time" value={query.end_time} onChange={update(setQuery)("end_time")} required />
          </FormField>
          <FormField label="Salle">
            <Select value={query.room} onChange={update(setQuery)("room")}>
              <option value="">Toutes les salles actives</option>
              {rooms.map((room) => (
                <option key={room.id} value={room.id}>
                  {room.code}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label="Capacité minimale">
            <Input type="number" min="1" value={query.min_capacity} onChange={update(setQuery)("min_capacity")} />
          </FormField>
          <FormField label="Type">
            <Select value={query.kind} onChange={update(setQuery)("kind")}>
              <option value="">Tous</option>
              {KINDS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </FormField>
          <div className="col-span-2 flex items-end sm:col-span-4">
            <Button type="submit" loading={busy}>
              Vérifier
            </Button>
          </div>
        </form>

        {result ? (
          <div className="mt-4 flex flex-col gap-3 border-t border-hairline pt-4">
            <p className="text-sm text-muted">
              {formatDate(result.date)} de {result.start_time} à {result.end_time} :{" "}
              <strong className="text-ink">{result.available_count}</strong> salle(s) libre(s) sur {result.results.length}.
            </p>
            {result.results.length === 0 ? (
              <EmptyState title="Aucune salle" description="Aucune salle ne correspond à ces critères." />
            ) : (
              <ul className="divide-y divide-hairline rounded-card border border-hairline">
                {result.results.map((item) => (
                  <li key={item.room.id} className="flex flex-col gap-2 px-3 py-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-medium text-ink">
                        {item.room.code} — {item.room.name} ({item.room.capacity} places)
                      </span>
                      <StatusBadge
                        label={item.available ? "Disponible" : item.reason || "Occupée"}
                        tone={item.available ? "success" : "danger"}
                      />
                    </div>
                    <ConflictList conflicts={item.conflicts} title="Occupée par :" />
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : null}
      </Card>

      {canBook ? (
        <Card
          title="Reserver une salle"
          subtitle="Reservation directe : la salle est confirmee immediatement et le departement est notifie."
        >
          <form onSubmit={createBooking} className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <FormField label="Salle" required>
              <Select
                value={bookingForm.room}
                onChange={update(setBookingForm)("room")}
                required
              >
                <option value="">Choisir...</option>
                {rooms
                  .filter((room) => room.is_active && !room.under_maintenance_today)
                  .map((room) => (
                    <option key={room.id} value={room.id}>
                      {room.code} - {room.name}
                    </option>
                  ))}
              </Select>
            </FormField>
            <FormField label="Date" required>
              <Input
                type="date"
                value={bookingForm.date}
                onChange={update(setBookingForm)("date")}
                required
              />
            </FormField>
            <FormField label="Debut" required>
              <Input
                type="time"
                value={bookingForm.start_time}
                onChange={update(setBookingForm)("start_time")}
                required
              />
            </FormField>
            <FormField label="Fin" required>
              <Input
                type="time"
                value={bookingForm.end_time}
                onChange={update(setBookingForm)("end_time")}
                required
              />
            </FormField>
            <FormField label="Cours / seance" required>
              <Input
                value={bookingForm.course_label}
                onChange={update(setBookingForm)("course_label")}
                maxLength={150}
                placeholder="Ex. TD Algorithmique - G2"
                required
              />
            </FormField>
            <div className="col-span-2 flex items-end sm:col-span-5">
              <Button type="submit" loading={booking}>
                Reserver et confirmer
              </Button>
            </div>
          </form>
        </Card>
      ) : null}

      {canBook || canManage ? (
        <Card title="Reservations confirmees" subtitle={`${bookings.length} reservation(s)`}>
          {bookings.length === 0 ? (
            <EmptyState title="Aucune reservation" description="Les reservations confirmees apparaitront ici." />
          ) : (
            <ul className="divide-y divide-hairline rounded-card border border-hairline">
              {bookings.map((item) => (
                <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5">
                  <span className="text-sm text-ink">
                    <strong>{item.room_code}</strong> - {formatDate(item.date)} {item.start_time}-
                    {item.end_time} - {item.course_label || item.module_name || "Seance"}
                  </span>
                  <span className="text-xs text-muted">
                    {item.teacher_name} ({item.teacher_matricule})
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      ) : null}

      <Card title="Salles">
        <DataTable
          columns={colonnes}
          rows={rooms}
          rowKey="id"
          loading={chargement}
          emptyMessage={canManage ? "Aucune salle enregistrée. Ajoutez-en une ci-dessous." : "Aucune salle enregistrée."}
        />

        {canManage && maintenance ? (
          <form
            onSubmit={saveMaintenance}
            className="mt-4 flex flex-col gap-3 rounded-card border border-warning-100 bg-warning-50 p-4"
          >
            <div className="flex items-start justify-between gap-2">
              <p className="text-sm font-medium text-ink">
                Mettre la salle {maintenance.room.code} en maintenance (aucune réservation possible sur la période)
              </p>
              <button
                type="button"
                onClick={() => setMaintenance(null)}
                aria-label="Fermer"
                className="rounded-sm p-1 text-muted transition hover:bg-white hover:text-ink"
              >
                <X aria-hidden="true" className="size-4" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <FormField label="Du" required>
                <Input
                  type="date"
                  value={maintenance.start}
                  required
                  onChange={(event) => setMaintenance((current) => ({ ...current, start: event.target.value }))}
                />
              </FormField>
              <FormField label="Au" hint="Vide = jusqu'à nouvel ordre">
                <Input
                  type="date"
                  value={maintenance.end}
                  min={maintenance.start}
                  onChange={(event) => setMaintenance((current) => ({ ...current, end: event.target.value }))}
                />
              </FormField>
              <FormField label="Motif" className="sm:col-span-2">
                <Input
                  value={maintenance.reason}
                  maxLength={255}
                  onChange={(event) => setMaintenance((current) => ({ ...current, reason: event.target.value }))}
                />
              </FormField>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" loading={busy}>
                Enregistrer
              </Button>
              <Button type="button" variant="secondary" onClick={() => setMaintenance(null)}>
                Annuler
              </Button>
            </div>
          </form>
        ) : null}

        {canManage ? (
          <form onSubmit={createRoom} className="mt-4 grid grid-cols-2 gap-3 border-t border-hairline pt-4 sm:grid-cols-4">
            <FormField label="Code" required>
              <Input value={roomForm.code} onChange={update(setRoomForm)("code")} required maxLength={20} />
            </FormField>
            <FormField label="Nom" required>
              <Input value={roomForm.name} onChange={update(setRoomForm)("name")} required maxLength={100} />
            </FormField>
            <FormField label="Bâtiment">
              <Input value={roomForm.building} onChange={update(setRoomForm)("building")} maxLength={100} />
            </FormField>
            <FormField label="Capacité" required>
              <Input type="number" min="1" value={roomForm.capacity} onChange={update(setRoomForm)("capacity")} required />
            </FormField>
            <FormField label="Type">
              <Select value={roomForm.kind} onChange={update(setRoomForm)("kind")}>
                {KINDS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField label="Faculté">
              <Select value={roomForm.faculty} onChange={update(setRoomForm)("faculty")}>
                <option value="">Salle commune (N3)</option>
                {faculties.map((faculty) => (
                  <option key={faculty.id} value={faculty.id}>
                    {faculty.code}
                  </option>
                ))}
              </Select>
            </FormField>
            <div className="col-span-2 flex items-end sm:col-span-4">
              <Button type="submit">Ajouter la salle</Button>
            </div>
          </form>
        ) : null}
      </Card>

      <ConfirmDialog
        open={Boolean(confirmDeactivate)}
        onClose={() => setConfirmDeactivate(null)}
        onConfirm={confirmDeactivation}
        loading={confirming}
        title="Désactiver cette salle ?"
        description={
          confirmDeactivate
            ? `La salle ${confirmDeactivate.code} ne pourra plus être réservée tant qu'elle n'est pas réactivée.`
            : undefined
        }
        confirmLabel="Désactiver"
        tone="danger"
      />
    </section>
  );
}
