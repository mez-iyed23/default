import { CalendarDays, MapPin, Plus } from "lucide-react";

import PageHeader from "../components/ui/PageHeader";
import {
  Alert,
  Button,
  Card,
  DataTable,
  StatusBadge,
} from "../design_system";

const SEANCES = [
  {
    id: 1,
    jour: "Lundi",
    horaire: "08:30 – 10:00",
    module: "GL301",
    type: "Cours",
    salle: "Amphi B",
    enseignant: "A. Cherif",
    statut: "Confirmé",
  },
  {
    id: 2,
    jour: "Mardi",
    horaire: "10:15 – 11:45",
    module: "GL301",
    type: "TD",
    salle: "Salle 204",
    enseignant: "A. Cherif",
    statut: "Confirmé",
  },
  {
    id: 3,
    jour: "Jeudi",
    horaire: "13:30 – 15:00",
    module: "GL302",
    type: "TP",
    salle: "Labo 3",
    enseignant: "S. Meziane",
    statut: "En attente",
  },
];

const COLONNES = [
  {
    key: "jour",
    header: "Jour",
    render: (seance) => (
      <span className="font-medium text-slate-800">{seance.jour}</span>
    ),
  },
  { key: "horaire", header: "Horaire" },
  {
    key: "module",
    header: "Module",
    render: (seance) => (
      <span className="inline-flex items-center gap-2">
        <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
          {seance.module}
        </span>
        <span className="hidden text-slate-600 sm:inline">{seance.type}</span>
      </span>
    ),
  },
  {
    key: "salle",
    header: "Salle",
    render: (seance) => (
      <span className="inline-flex items-center gap-1.5 text-slate-600">
        <MapPin aria-hidden="true" className="size-3.5 text-slate-400" />
        {seance.salle}
      </span>
    ),
  },
  { key: "enseignant", header: "Enseignant" },
  {
    key: "statut",
    header: "Statut",
    render: (seance) => <StatusBadge status={seance.statut} size="sm" />,
  },
];

export default function EmploiDuTempsPage() {
  return (
    <>
      <PageHeader
        eyebrow="M1 · Emploi du temps"
        title="Emploi du temps"
        description="Créneaux du module GL301 — données d'exemple tant que l'API M1 n'est pas branchée."
        actions={
          <Button
            size="sm"
            leftIcon={<Plus aria-hidden="true" className="size-4" />}
            disabled
            title="Disponible avec l'API d'emploi du temps (M1)"
          >
            Nouveau créneau
          </Button>
        }
      />

      <Alert tone="info" title="Intégration M1 en attente" className="mb-4">
        Cette page consommera <code>GET /api/v1/emploi-du-temps/</code>. Les
        composants <code>DataTable</code> et <code>StatusBadge</code> sont déjà
        partagés avec M2 et M3.
      </Alert>

      <Card
        title="Semaine en cours"
        subtitle="3 séances affichées"
        actions={
          <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">
            <CalendarDays aria-hidden="true" className="size-3.5" />
            Semaine 49
          </span>
        }
        padded={false}
      >
        <div className="p-3 sm:p-4">
          <DataTable
            columns={COLONNES}
            rows={SEANCES}
            caption="Séances de la semaine"
            emptyMessage="Aucune séance planifiée pour cette semaine."
          />
        </div>
        <div className="border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
          Astuce : le tableau défile horizontalement dès 360 px de largeur.
        </div>
      </Card>
    </>
  );
}
