import { useEffect, useState } from "react";
import { CalendarDays, MapPin, RefreshCw } from "lucide-react";
import { Link } from "react-router-dom";

import PageHeader from "../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, StatusBadge } from "../design_system";
import { useAuth } from "../context/AuthContext";
import {
  listerSeances,
  listerSemestres,
  listerConflits,
} from "../services/timetableApi";

const COLONNES = [
  {
    key: "jour_libelle",
    header: "Jour",
    render: (seance) => (
      <span className="font-medium text-slate-800">{seance.jour_libelle}</span>
    ),
  },
  {
    key: "horaire",
    header: "Horaire",
    render: (seance) => (
      <span className="whitespace-nowrap text-slate-600">
        {String(seance.heure_debut ?? "").slice(0, 5)} –{" "}
        {String(seance.heure_fin ?? "").slice(0, 5)}
      </span>
    ),
  },
  {
    key: "module_code",
    header: "Module",
    render: (seance) => (
      <span className="inline-flex items-center gap-2">
        <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
          {seance.module_code}
        </span>
        <span className="hidden text-slate-600 sm:inline">{seance.type_libelle}</span>
      </span>
    ),
  },
  {
    key: "salle_code",
    header: "Salle",
    render: (seance) => (
      <span className="inline-flex items-center gap-1.5 text-slate-600">
        <MapPin aria-hidden="true" className="size-3.5 text-slate-400" />
        {seance.salle_code}
      </span>
    ),
  },
  { key: "enseignant_nom", header: "Enseignant" },
  {
    key: "statut_libelle",
    header: "Statut",
    render: (seance) => <StatusBadge status={seance.statut_libelle} size="sm" />,
  },
  {
    key: "actions",
    header: "",
    align: "right",
    render: (seance) => (
      <Link
        to={`/resources?module=${encodeURIComponent(seance.module_code)}`}
        className="text-xs font-medium text-brand-700 hover:text-brand-800"
      >
        Ressources du module
      </Link>
    ),
  },
];

export default function EmploiDuTempsPage() {
  const { isDemo, activeRole } = useAuth();
  const [semestres, setSemestres] = useState([]);
  const [semestre, setSemestre] = useState("");
  const [seances, setSeances] = useState([]);
  const [conflits, setConflits] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);

  async function charger(semestreChoisi) {
    setChargement(true);
    setErreur(null);
    try {
      const liste = await listerSemestres();
      setSemestres(Array.isArray(liste) ? liste : []);
      const actif = semestreChoisi || liste?.[0]?.id;
      if (actif) {
        setSemestre(actif);
        const [planning, conflitsSemestre] = await Promise.all([
          listerSeances({ semestre: actif }),
          listerConflits({ semestre: actif }).catch(() => []),
        ]);
        setSeances(Array.isArray(planning) ? planning : []);
        setConflits(Array.isArray(conflitsSemestre) ? conflitsSemestre : []);
      } else {
        setSeances([]);
        setConflits([]);
      }
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre rôle n'a pas accès à l'emploi du temps."
          : (error?.message ?? "Emploi du temps indisponible."),
      );
      setSeances([]);
    } finally {
      setChargement(false);
    }
  }

  useEffect(() => {
    charger();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const semestreActif = semestres.find((item) => item.id === semestre);

  return (
    <>
      <PageHeader
        eyebrow="M1 · Emploi du temps"
        title="Emploi du temps"
        description={
          semestreActif
            ? `${semestreActif.libelle} — ${semestreActif.annee_universitaire}. Vue filtrée selon votre rôle.`
            : "Séances planifiées, filtées selon votre rôle."
        }
        actions={
          <div className="flex items-center gap-2">
            {semestres.length > 1 ? (
              <select
                value={semestre}
                onChange={(event) => charger(Number(event.target.value))}
                aria-label="Choisir le semestre"
                className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-sm"
              >
                {semestres.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.code} — {item.annee_universitaire}
                  </option>
                ))}
              </select>
            ) : null}
            <Button
              size="sm"
              variant="secondary"
              onClick={() => charger(semestre)}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Actualiser
            </Button>
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Emploi du temps indisponible" className="mb-4">
          {erreur}
          {isDemo ? " Démarrez le backend pour charger les séances réelles." : ""}
        </Alert>
      ) : null}

      {conflits.length ? (
        <Alert tone="warning" title={`${conflits.length} conflit(s) détecté(s)`} className="mb-4">
          La validation de l'emploi du temps est bloquée tant que ces conflits
          subsistent.
        </Alert>
      ) : null}

      {activeRole === "N1" ? (
        <Alert tone="info" title="Gestion département" className="mb-4">
          Vous pouvez valider ou publier l'emploi du temps depuis l'API
          <code className="mx-1">POST /api/v1/edt/emploi-du-temps/valider/</code>.
        </Alert>
      ) : null}

      <Card
        title="Séances"
        subtitle={`${seances.length} séance(s)`}
        actions={
          <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">
            <CalendarDays aria-hidden="true" className="size-3.5" />
            {semestreActif?.code ?? "—"}
          </span>
        }
        padded={false}
      >
        <div className="p-3 sm:p-4">
          <DataTable
            columns={COLONNES}
            rows={seances}
            loading={chargement}
            caption="Séances de la semaine"
            emptyMessage="Aucune séance planifiée pour ce semestre."
          />
        </div>
      </Card>
    </>
  );
}
