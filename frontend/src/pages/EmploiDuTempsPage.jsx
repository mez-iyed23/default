import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Lock,
  MapPin,
  RefreshCw,
  Send,
  ShieldCheck,
} from "lucide-react";
import { Link } from "react-router-dom";

import PageHeader from "../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, StatusBadge } from "../design_system";
import { formatDateHeure } from "../components/resources/format";
import { useAuth } from "../context/AuthContext";
import {
  listerSeances,
  listerSemestres,
  listerConflits,
  obtenirEmploiDuTemps,
  publierEmploiDuTemps,
  validerEmploiDuTemps,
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

const FORMAT_SEMAINE = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
});

function lundiDe(reference) {
  const date = new Date(reference);
  const jour = (date.getDay() + 6) % 7; // lundi = 0
  date.setDate(date.getDate() - jour);
  date.setHours(12, 0, 0, 0);
  return date;
}

function isoDate(date) {
  const locale = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return locale.toISOString().slice(0, 10);
}

export default function EmploiDuTempsPage() {
  const { isDemo, activeRole } = useAuth();
  const estN1 = activeRole === "N1";

  const [semestres, setSemestres] = useState([]);
  const [semestre, setSemestre] = useState("");
  const [vue, setVue] = useState("semaine"); // E-05 : Semaine / Semestre
  const [lundi, setLundi] = useState(() => lundiDe(new Date()));

  const [seances, setSeances] = useState([]);
  const [conflits, setConflits] = useState([]);
  const [emploi, setEmploi] = useState(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [actionEnCours, setActionEnCours] = useState(null);

  /* --- Référentiel des semestres ------------------------------------------ */
  useEffect(() => {
    let annule = false;
    listerSemestres()
      .then((liste) => {
        if (annule) return;
        const normalisees = Array.isArray(liste) ? liste : [];
        setSemestres(normalisees);
        setSemestre(normalisees[0]?.id ?? "");
        if (!normalisees.length) setChargement(false);
      })
      .catch((error) => {
        if (annule) return;
        setErreur(
          error?.status === 403
            ? "Votre rôle n'a pas accès à l'emploi du temps."
            : (error?.message ?? "Emploi du temps indisponible."),
        );
        setChargement(false);
      });
    return () => {
      annule = true;
    };
  }, []);

  /* --- Planning : rechargé au changement de vue ou de semaine -------------- */
  const charger = useCallback(async () => {
    if (!semestre) return;
    setChargement(true);
    setErreur(null);
    try {
      const [planning, conflitsSemestre, etat] = await Promise.all([
        listerSeances({
          semestre,
          semaine: vue === "semaine" ? isoDate(lundi) : undefined,
        }),
        listerConflits({ semestre }).catch(() => []),
        obtenirEmploiDuTemps({ semestre }).catch(() => null),
      ]);
      setSeances(Array.isArray(planning) ? planning : []);
      setConflits(Array.isArray(conflitsSemestre) ? conflitsSemestre : []);
      setEmploi(etat);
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
  }, [semestre, vue, lundi]);

  useEffect(() => {
    charger();
  }, [charger]);

  /* --- Actions N1 : validation puis publication verrouillante (W1) -------- */
  async function lancer(action) {
    setActionEnCours(action);
    setErreur(null);
    setMessage(null);
    try {
      const maj =
        action === "valider"
          ? await validerEmploiDuTemps({ semestre })
          : await publierEmploiDuTemps({ semestre });
      setEmploi(maj);
      setMessage(
        action === "valider"
          ? "Emploi du temps validé par le département (N1)."
          : "Emploi du temps publié et verrouillé : les étudiants et enseignants sont notifiés.",
      );
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Action impossible.");
    } finally {
      setActionEnCours(null);
    }
  }

  const semestreActif = semestres.find((item) => item.id === semestre);

  const libellePeriode = useMemo(() => {
    if (vue === "semestre") {
      return semestreActif
        ? `${semestreActif.libelle} — ${semestreActif.annee_universitaire}`
        : "Semestre";
    }
    return `Semaine du ${FORMAT_SEMAINE.format(lundi)}`;
  }, [vue, semestreActif, lundi]);

  return (
    <>
      <PageHeader
        eyebrow="M1 · Emploi du temps"
        title="Emploi du temps"
        description={`${libellePeriode}. Vue filtrée selon votre rôle.`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {/* E-05 : bascule sans rechargement de page */}
            <div
              role="group"
              aria-label="Période affichée"
              className="inline-flex overflow-hidden rounded-lg border border-hairline"
            >
              {[
                { code: "semaine", label: "Semaine" },
                { code: "semestre", label: "Semestre" },
              ].map((option) => (
                <button
                  key={option.code}
                  type="button"
                  onClick={() => setVue(option.code)}
                  aria-pressed={vue === option.code}
                  className={[
                    "px-3 py-1.5 text-xs font-medium transition",
                    vue === option.code
                      ? "bg-brand-600 text-white"
                      : "bg-white text-slate-600 hover:bg-canvas",
                  ].join(" ")}
                >
                  {option.label}
                </button>
              ))}
            </div>

            {semestres.length > 1 ? (
              <select
                value={semestre}
                onChange={(event) => setSemestre(Number(event.target.value))}
                aria-label="Choisir le semestre"
                className="h-9 rounded-lg border border-hairline bg-white px-2 text-sm"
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
              onClick={charger}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Actualiser
            </Button>
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
          {isDemo ? " Démarrez le backend pour charger les séances réelles." : ""}
        </Alert>
      ) : null}

      {message ? (
        <Alert tone="success" title="Emploi du temps" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      {conflits.length ? (
        <Alert tone="warning" title={`${conflits.length} conflit(s) détecté(s)`} className="mb-4">
          La validation de l'emploi du temps est bloquée tant que ces conflits
          subsistent.
        </Alert>
      ) : null}

      <div className="mb-4 grid grid-cols-1 gap-3 lg:grid-cols-3">
        <Card className="lg:col-span-2" padded={false}>
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <div className="flex items-center gap-2">
              <StatusBadge
                status={emploi?.statut_libelle ?? "Brouillon"}
                size="sm"
              />
              {emploi?.verrouille ? (
                <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
                  <Lock aria-hidden="true" className="size-3.5" />
                  Modifications verrouillées
                </span>
              ) : null}
            </div>

            {estN1 ? (
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => lancer("valider")}
                  loading={actionEnCours === "valider"}
                  disabled={Boolean(emploi?.verrouille) || emploi?.statut === "VALIDEE"}
                  leftIcon={<ShieldCheck aria-hidden="true" className="size-4" />}
                >
                  Valider (N1)
                </Button>
                <Button
                  size="sm"
                  onClick={() => lancer("publier")}
                  loading={actionEnCours === "publier"}
                  disabled={Boolean(emploi?.verrouille) || emploi?.statut !== "VALIDEE"}
                  leftIcon={<Send aria-hidden="true" className="size-4" />}
                >
                  Publier
                </Button>
              </div>
            ) : (
              <span className="text-[11px] text-slate-500">
                Validation et publication réservées au département (N1).
              </span>
            )}
          </div>

          {emploi?.historique?.length ? (
            <ol className="grid grid-cols-1 gap-2 border-t border-hairline px-4 py-3 sm:grid-cols-3">
              {emploi.historique.map((etape) => (
                <li key={etape.etape} className="flex items-start gap-2">
                  <span
                    aria-hidden="true"
                    className={`mt-1 size-2 shrink-0 rounded-full ${
                      etape.fait ? "bg-brand-600" : "bg-slate-200"
                    }`}
                  />
                  <span className="min-w-0">
                    <span className="block text-[11px] font-semibold text-ink">
                      {etape.libelle}
                    </span>
                    <span className="block text-[11px] text-slate-500">
                      {etape.fait ? formatDateHeure(etape.horodatage) : "En attente"}
                    </span>
                    {etape.acteur ? (
                      <span className="block truncate text-[11px] text-slate-400">
                        {etape.acteur}
                      </span>
                    ) : null}
                  </span>
                </li>
              ))}
            </ol>
          ) : null}
        </Card>

        {vue === "semaine" ? (
          <Card padded={false}>
            <div className="flex items-center justify-between gap-2 px-4 py-3">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setLundi((date) => new Date(date.getTime() - 7 * 86_400_000))}
                aria-label="Semaine précédente"
                leftIcon={<ChevronLeft aria-hidden="true" className="size-4" />}
              >
                Préc.
              </Button>
              <span className="text-xs font-medium text-slate-600">
                {FORMAT_SEMAINE.format(lundi)}
              </span>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setLundi((date) => new Date(date.getTime() + 7 * 86_400_000))}
                aria-label="Semaine suivante"
                rightIcon={<ChevronRight aria-hidden="true" className="size-4" />}
              >
                Suiv.
              </Button>
            </div>
          </Card>
        ) : null}
      </div>

      <Card
        title="Séances"
        subtitle={`${seances.length} séance(s) — ${vue === "semaine" ? "vue semaine" : "vue semestre"}`}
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
            caption={vue === "semaine" ? "Séances de la semaine" : "Séances du semestre"}
            emptyMessage="Aucune séance planifiée pour cette période."
          />
        </div>
      </Card>
    </>
  );
}
