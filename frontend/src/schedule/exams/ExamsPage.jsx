import { useCallback, useEffect, useMemo, useState } from "react";
import { FileDown } from "lucide-react";

import {
  Alert,
  Button,
  Card,
  ConfirmDialog,
  DataTable,
  FormField,
  Input,
  Select,
  StatusBadge,
  useToast,
} from "../../design_system";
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

/** CDC M1 : planning des examens (EMD), lecture pour tous, saisie pour N1/N3. */
export default function ExamsPage({ profile }) {
  const { toast } = useToast();
  const roles = useMemo(() => new Set(profile?.roles || []), [profile]);
  // Le doyen (N2) est en lecture seule : seule la supervision peut ecrire.
  const isAdmin =
    (!roles.size && profile?.user?.is_superuser) ||
    ["N1", "N3"].some((role) => roles.has(role));

  const [programs, setPrograms] = useState([]);
  const [modules, setModules] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [exams, setExams] = useState([]);
  const [filterProgram, setFilterProgram] = useState("");
  const [form, setForm] = useState(EMPTY_FORM);
  const [conflicts, setConflicts] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [rowBusy, setRowBusy] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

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
      else toast({ tone: "success", title: "Aucun conflit : le créneau est libre." });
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
      toast({
        tone: "success",
        title: "Examen enregistré (brouillon)",
        description: "Publiez-le pour le rendre visible aux étudiants.",
      });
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

  const publish = async (exam) => {
    setError(null);
    setRowBusy(exam.id);
    try {
      await scheduleApi.publishExam(exam.id);
      toast({ tone: "success", title: "Examen publié." });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setRowBusy(null);
    }
  };

  const confirmDeletion = async () => {
    const exam = confirmDelete;
    if (!exam) return;
    setDeleting(true);
    setError(null);
    try {
      await scheduleApi.deleteExam(exam.id);
      toast({ tone: "success", title: "Brouillon supprimé." });
      setConfirmDelete(null);
      await load();
    } catch (err) {
      setError(err.message);
      setConfirmDelete(null);
    } finally {
      setDeleting(false);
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

  const colonnes = [
    { key: "date", header: "Date", primary: true },
    { key: "horaire", header: "Horaire", render: (exam) => `${exam.start_time}-${exam.end_time}` },
    {
      key: "module",
      header: "Module",
      render: (exam) => (
        <span className="flex flex-col">
          <span>{exam.module_name}</span>
          <span className="text-xs text-muted">{exam.module_code}</span>
        </span>
      ),
    },
    { key: "group", header: "Parcours" },
    { key: "room_code", header: "Salle" },
    {
      key: "status_label",
      header: "Statut",
      render: (exam) => (
        <StatusBadge label={exam.status_label} tone={exam.status === "DRAFT" ? "warning" : "success"} />
      ),
    },
    ...(isAdmin
      ? [
          {
            key: "actions",
            header: "Actions",
            mobile: false,
            align: "right",
            render: (exam) =>
              exam.status === "DRAFT" ? (
                <div className="flex flex-wrap justify-end gap-1.5">
                  <Button size="sm" loading={rowBusy === exam.id} onClick={() => publish(exam)}>
                    Publier
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => setConfirmDelete(exam)}>
                    Supprimer
                  </Button>
                </div>
              ) : (
                <span className="text-xs text-muted">—</span>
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

      {isAdmin && (
        <Card title="Planifier un examen (EMD)">
          <form onSubmit={submit} className="flex flex-col gap-3">
            <p className="text-sm text-muted">
              Une EMD occupe toute la section (parcours + niveau) : aucun cours ni autre examen ne peut se
              chevaucher. La capacité de la salle est vérifiée (RG-07).
            </p>
            <div className="grid gap-3 md:grid-cols-3">
              <FormField label="Parcours" required>
                <Select value={form.program} onChange={update("program")} required>
                  <option value="">Choisir…</option>
                  {programs.map((program) => (
                    <option key={program.id} value={program.id}>
                      {program.code} {program.name}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField label="Module" required>
                <Select value={form.module} onChange={update("module")} required disabled={!form.program}>
                  <option value="">Choisir…</option>
                  {modules.map((module) => (
                    <option key={module.id} value={module.id}>
                      {module.full_code || module.code} — {module.name}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField label="Salle" required>
                <Select value={form.room} onChange={update("room")} required>
                  <option value="">Choisir…</option>
                  {rooms.map((room) => (
                    <option key={room.id} value={room.id}>
                      {room.code} ({room.capacity} pl.)
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField label="Date" required>
                <Input type="date" value={form.date} onChange={update("date")} required />
              </FormField>
              <FormField label="Début" required>
                <Input type="time" value={form.start_time} onChange={update("start_time")} required />
              </FormField>
              <FormField label="Fin" required>
                <Input type="time" value={form.end_time} onChange={update("end_time")} required />
              </FormField>
            </div>
            <FormField label="Note (optionnel)">
              <Input value={form.notes} onChange={update("notes")} maxLength={255} />
            </FormField>
            {conflicts.length > 0 && (
              <Alert tone="warning" title="Conflit bloquant">
                <ul className="list-disc ps-5">
                  {conflicts.map((item, index) => (
                    <li key={`${item.session_id}-${index}`}>
                      {item.module} — {item.start_time}-{item.end_time}, salle {item.room} ({item.group})
                      {item.source === "exam" ? " · autre examen" : ""}
                    </li>
                  ))}
                </ul>
              </Alert>
            )}
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" onClick={check} disabled={!ready || busy}>
                Vérifier les conflits
              </Button>
              <Button type="submit" loading={busy} disabled={!ready}>
                Enregistrer le brouillon
              </Button>
            </div>
          </form>
        </Card>
      )}

      <Card
        title="Examens planifiés"
        actions={
          <Button size="sm" variant="secondary" leftIcon={<FileDown aria-hidden="true" className="size-4" />} onClick={downloadPdf}>
            Planning PDF (EMD)
          </Button>
        }
      >
        <div className="mb-3 max-w-xs">
          <FormField label="Parcours">
            <Select value={filterProgram} onChange={(event) => setFilterProgram(event.target.value)}>
              <option value="">Tous (périmètre)</option>
              {programs.map((program) => (
                <option key={program.id} value={program.id}>
                  {program.code}
                </option>
              ))}
            </Select>
          </FormField>
        </div>

        <DataTable
          columns={colonnes}
          rows={exams}
          rowKey="id"
          loading={loading}
          emptyMessage="Aucun EMD ne correspond au périmètre et aux filtres."
        />

        <p className="mt-3 text-xs text-muted">
          Les brouillons ne sont visibles que des responsables et enseignants du module ; les étudiants ne
          voient que les examens publiés de leur section.
        </p>
      </Card>

      <ConfirmDialog
        open={Boolean(confirmDelete)}
        onClose={() => setConfirmDelete(null)}
        onConfirm={confirmDeletion}
        loading={deleting}
        title="Supprimer ce brouillon ?"
        description={
          confirmDelete
            ? `L'examen ${confirmDelete.module_name} du ${confirmDelete.date} sera supprimé définitivement.`
            : undefined
        }
        confirmLabel="Supprimer"
        tone="danger"
      />
    </section>
  );
}
