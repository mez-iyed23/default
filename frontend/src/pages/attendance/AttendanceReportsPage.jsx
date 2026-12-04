import { useCallback, useEffect, useMemo, useState } from "react";
import { Download, RefreshCw, Send } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import {
  rapportPresences,
  statutProgres,
  synchroniserProgres,
  telechargerRapportPresences,
} from "../../services/attendanceApi";

export default function AttendanceReportsPage() {
  const { activeRole } = useAuth();
  const peutSyncProgres = ["N1", "N2", "N3"].includes(activeRole);

  const [filtres, setFiltres] = useState({
    module_id: "",
    date_from: "",
    date_to: "",
  });
  const [rapport, setRapport] = useState(null);
  const [progres, setProgres] = useState(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [syncEnCours, setSyncEnCours] = useState(false);

  const params = useMemo(
    () => Object.fromEntries(Object.entries(filtres).filter(([, v]) => v !== "")),
    [filtres],
  );

  const charger = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      const [donnees, etatProgres] = await Promise.all([
        rapportPresences(params),
        peutSyncProgres ? statutProgres().catch(() => null) : Promise.resolve(null),
      ]);
      setRapport(donnees);
      setProgres(etatProgres);
    } catch (error) {
      setErreur(error?.message ?? "Rapports indisponibles.");
    } finally {
      setChargement(false);
    }
  }, [params, peutSyncProgres]);

  useEffect(() => {
    charger();
  }, [charger]);

  async function exporter(format) {
    setErreur(null);
    try {
      await telechargerRapportPresences(params, format);
    } catch (error) {
      setErreur(error?.message ?? "Export impossible.");
    }
  }

  async function lancerSync() {
    setSyncEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      const res = await synchroniserProgres();
      setMessage(
        `Synchronisation PROGRES terminée (${res?.synced ?? 0} envoyé(s), ${res?.failed ?? 0} échec(s)).`,
      );
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Synchronisation PROGRES impossible.");
    } finally {
      setSyncEnCours(false);
    }
  }

  const colonnes = [
    {
      key: "matricule",
      header: "Matricule",
      render: (r) => <span className="font-mono text-xs font-semibold text-ink">{r.matricule}</span>,
    },
    { key: "name", header: "Étudiant" },
    { key: "total_sessions", header: "Séances", align: "right" },
    { key: "present", header: "Présents", align: "right" },
    { key: "absent", header: "Absents", align: "right" },
    { key: "justified", header: "Justifiées", align: "right" },
    {
      key: "unjustified",
      header: "Non justifiées",
      align: "right",
      render: (r) => <span className="font-semibold text-rose-700">{r.unjustified}</span>,
    },
    {
      key: "attendance_rate",
      header: "Taux",
      align: "right",
      render: (r) => <span className="font-semibold tabular-nums">{r.attendance_rate} %</span>,
    },
  ];

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Rapports de présence"
        description="Synthèse par étudiant et module, export CSV/PDF et suivi PROGRES."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => exporter("csv")}
              leftIcon={<Download aria-hidden="true" className="size-4" />}
            >
              Export CSV
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => exporter("pdf")}
              leftIcon={<Download aria-hidden="true" className="size-4" />}
            >
              Export PDF
            </Button>
            <Button
              size="sm"
              onClick={charger}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Actualiser
            </Button>
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Erreur" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
        </Alert>
      ) : null}

      {message ? (
        <Alert tone="success" title="PROGRES" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      <Card className="mb-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <label className="block">
            <span className="text-xs font-medium text-slate-600">ID Module (optionnel)</span>
            <input
              inputMode="numeric"
              value={filtres.module_id}
              onChange={(e) => setFiltres((f) => ({ ...f, module_id: e.target.value }))}
              placeholder="Ex. 1"
              className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
            />
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Du</span>
            <input
              type="date"
              value={filtres.date_from}
              onChange={(e) => setFiltres((f) => ({ ...f, date_from: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
            />
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Au</span>
            <input
              type="date"
              value={filtres.date_to}
              onChange={(e) => setFiltres((f) => ({ ...f, date_to: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
            />
          </label>
        </div>
      </Card>

      {rapport?.totals ? (
        <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ["Séances", rapport.totals.sessions],
            ["Présences", rapport.totals.present],
            ["Absences", rapport.totals.absent],
            ["Taux moyen", `${rapport.totals.attendance_rate} %`],
          ].map(([label, valeur]) => (
            <Card key={label} padded={false} className="p-4">
              <p className="text-xs text-slate-500">{label}</p>
              <p className="mt-1 text-2xl font-semibold text-ink tabular-nums">{valeur}</p>
            </Card>
          ))}
        </div>
      ) : null}

      <Card title="Détail par étudiant" padded={false}>
        <div className="p-3 sm:p-4">
          <DataTable
            columns={colonnes}
            rows={rapport?.students ?? []}
            rowKey="student_id"
            loading={chargement}
            caption="Rapport d'assiduité"
            emptyMessage="Aucun enregistrement pour ces filtres."
          />
        </div>
      </Card>

      {progres ? (
        <Card
          title="Synchronisation PROGRES"
          subtitle={progres.configured ? "Passerelle PROGRES active" : "Mode simulation local"}
          className="mt-4"
          actions={
            <Button
              size="sm"
              loading={syncEnCours}
              onClick={lancerSync}
              leftIcon={<Send aria-hidden="true" className="size-4" />}
            >
              Synchroniser
            </Button>
          }
        >
          <div className="flex flex-wrap gap-4 text-xs text-slate-600">
            {Object.entries(progres.counts ?? {}).map(([statut, total]) => (
              <span key={statut} className="rounded-lg bg-canvas px-3 py-1.5 font-medium">
                {statut} : <strong className="text-ink">{total}</strong>
              </span>
            ))}
          </div>
        </Card>
      ) : null}
    </>
  );
}
