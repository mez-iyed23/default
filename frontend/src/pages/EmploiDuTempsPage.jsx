import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Building2,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  History,
  LayoutGrid,
  List,
  Lock,
  MapPin,
  Pencil,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { Link } from "react-router-dom";

import PageHeader from "../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, Modal, StatusBadge } from "../design_system";
import { formatDateHeure } from "../components/resources/format";
import { useAuth } from "../context/AuthContext";
import { JOURS_EDT } from "../mocks/p2MockData";
import DemandesEdtSection from "../schedule/components/DemandesEdtSection";
import JournalEdtModal from "../schedule/components/JournalEdtModal";
import SallesR13Modal from "../schedule/components/SallesR13Modal";
import SeanceModal from "../schedule/components/SeanceModal";
import {
  listerConflits,
  listerCreneaux,
  listerDemandes,
  listerEnseignantsEdt,
  listerGroupesEdt,
  listerModulesEdt,
  listerSalles,
  listerSeances,
  listerSemestres,
  obtenirEmploiDuTemps,
  publierEmploiDuTemps,
  sourceDonneesEdt,
  supprimerSeance,
  validerEmploiDuTemps,
} from "../services/timetableApi";

const FORMAT_SEMAINE = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
});

function lundiDe(reference) {
  const date = new Date(reference);
  const jour = (date.getDay() + 6) % 7;
  date.setDate(date.getDate() - jour);
  date.setHours(12, 0, 0, 0);
  return date;
}

function isoDate(date) {
  const locale = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return locale.toISOString().slice(0, 10);
}

export default function EmploiDuTempsPage() {
  const { activeRole, user } = useAuth();
  const estN1 = activeRole === "N1";
  const peutVoirJournal = ["N1", "N2", "N3"].includes(activeRole);
  const peutVoirDemandes = ["A2", "A3", "N1", "N2", "N3"].includes(activeRole);

  const [semestres, setSemestres] = useState([]);
  const [semestre, setSemestre] = useState("");
  const [creneaux, setCreneaux] = useState([]);
  const [salles, setSalles] = useState([]);
  const [modules, setModules] = useState([]);
  const [groupes, setGroupes] = useState([]);
  const [enseignants, setEnseignants] = useState([]);

  const [vue, setVue] = useState("semaine");
  const [affichage, setAffichage] = useState("grille"); // grille | liste
  const [lundi, setLundi] = useState(() => lundiDe(new Date()));
  const [filtreModule, setFiltreModule] = useState("TOUS");
  const [filtreType, setFiltreType] = useState("TOUS");

  const [seances, setSeances] = useState([]);
  const [conflits, setConflits] = useState([]);
  const [demandes, setDemandes] = useState([]);
  const [emploi, setEmploi] = useState(null);
  const [source, setSource] = useState("live");

  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [actionEnCours, setActionEnCours] = useState(null);

  const [modalSeance, setModalSeance] = useState(null); // null | { mode: "create"|"edit", seance }
  const [suppression, setSuppression] = useState(null);
  const [sallesOuvertes, setSallesOuvertes] = useState(false);
  const [journalOuvert, setJournalOuvert] = useState(false);

  /* --- Référentiels initiaux --------------------------------------------- */
  useEffect(() => {
    let annule = false;
    Promise.all([
      listerSemestres(),
      listerCreneaux().catch(() => []),
      listerSalles().catch(() => []),
      listerModulesEdt().catch(() => []),
      listerGroupesEdt().catch(() => []),
      listerEnseignantsEdt().catch(() => []),
    ])
      .then(([listeSem, listeCr, listeSa, listeMod, listeGrp, listeEns]) => {
        if (annule) return;
        const normalisees = Array.isArray(listeSem) ? listeSem : [];
        setSemestres(normalisees);
        setSemestre(normalisees[0]?.id ?? "");
        setCreneaux(Array.isArray(listeCr) ? listeCr : []);
        setSalles(Array.isArray(listeSa) ? listeSa : []);
        setModules(Array.isArray(listeMod) ? listeMod : []);
        setGroupes(Array.isArray(listeGrp) ? listeGrp : []);
        setEnseignants(Array.isArray(listeEns) ? listeEns : []);
        setSource(sourceDonneesEdt());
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

  /* --- Planning : rechargé au changement de vue, semaine ou semestre ------ */
  const charger = useCallback(async () => {
    if (!semestre) return;
    setChargement(true);
    setErreur(null);
    try {
      const [planning, conflitsSemestre, etat, listeDemandes] = await Promise.all([
        listerSeances({
          semestre,
          semaine: vue === "semaine" ? isoDate(lundi) : undefined,
        }),
        listerConflits({ semestre }).catch(() => []),
        obtenirEmploiDuTemps({ semestre }).catch(() => null),
        peutVoirDemandes ? listerDemandes().catch(() => []) : Promise.resolve([]),
      ]);
      setSeances(Array.isArray(planning) ? planning : []);
      setConflits(Array.isArray(conflitsSemestre) ? conflitsSemestre : []);
      setEmploi(etat);
      setDemandes(Array.isArray(listeDemandes) ? listeDemandes : []);
      setSource(sourceDonneesEdt());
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
  }, [semestre, vue, lundi, peutVoirDemandes]);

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

  async function confirmerSuppression() {
    if (!suppression) return;
    setErreur(null);
    try {
      await supprimerSeance(suppression.id);
      setMessage(`Séance ${suppression.module_code} supprimée.`);
      setSuppression(null);
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Suppression impossible.");
      setSuppression(null);
    }
  }

  const seancesFiltrees = useMemo(
    () =>
      seances.filter((s) => {
        if (filtreModule !== "TOUS" && s.module_code !== filtreModule) return false;
        if (filtreType !== "TOUS" && s.type !== filtreType) return false;
        return true;
      }),
    [seances, filtreModule, filtreType],
  );

  const modulesDansPlanning = useMemo(() => {
    const codes = new Set(seances.map((s) => s.module_code).filter(Boolean));
    return [...codes].sort();
  }, [seances]);

  const semestreActif = semestres.find((item) => item.id === semestre);

  const libellePeriode = useMemo(() => {
    if (vue === "semestre") {
      return semestreActif
        ? `${semestreActif.libelle} — ${semestreActif.annee_universitaire}`
        : "Semestre";
    }
    return `Semaine du ${FORMAT_SEMAINE.format(lundi)}`;
  }, [vue, semestreActif, lundi]);

  const colonnes = useMemo(
    () => [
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
          <div className="min-w-0">
            <span className="inline-flex items-center gap-2">
              <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                {seance.module_code}
              </span>
              <span className="text-xs font-medium text-ink">{seance.type}</span>
              {seance.groupe_nom ? (
                <span className="text-[11px] text-slate-500">· {seance.groupe_nom}</span>
              ) : null}
            </span>
          </div>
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
          <div className="inline-flex items-center justify-end gap-2">
            {activeRole !== "A3" ? (
              <Link
                to={`/resources?module=${encodeURIComponent(seance.module_code)}`}
                className="text-xs font-medium text-brand-700 hover:text-brand-800"
              >
                Ressources
              </Link>
            ) : null}
            {estN1 && !emploi?.verrouille ? (
              <>
                <button
                  type="button"
                  onClick={() => setModalSeance({ mode: "edit", seance })}
                  aria-label={`Modifier ${seance.module_code}`}
                  className="grid size-7 place-items-center rounded-md text-slate-500 transition hover:bg-slate-100 hover:text-ink"
                >
                  <Pencil aria-hidden="true" className="size-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setSuppression(seance)}
                  aria-label={`Supprimer ${seance.module_code}`}
                  className="grid size-7 place-items-center rounded-md text-rose-600 transition hover:bg-rose-50"
                >
                  <Trash2 aria-hidden="true" className="size-3.5" />
                </button>
              </>
            ) : null}
          </div>
        ),
      },
    ],
    [activeRole, estN1, emploi?.verrouille],
  );

  return (
    <>
      <PageHeader
        eyebrow="M1 · Emploi du temps"
        title="Emploi du temps"
        description={`${libellePeriode}. Vue filtrée selon votre rôle (${activeRole ?? "—"}).`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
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
              onClick={() => setSallesOuvertes(true)}
              leftIcon={<Building2 aria-hidden="true" className="size-4" />}
            >
              Salles (R13)
            </Button>

            {peutVoirJournal ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setJournalOuvert(true)}
                leftIcon={<History aria-hidden="true" className="size-4" />}
              >
                Journal
              </Button>
            ) : null}

            {estN1 && !emploi?.verrouille ? (
              <Button
                size="sm"
                onClick={() => setModalSeance({ mode: "create", seance: null })}
                leftIcon={<Plus aria-hidden="true" className="size-4" />}
              >
                Nouvelle séance
              </Button>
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

      {source === "demo" ? (
        <Alert tone="info" title="Module P2 en mode aperçu local" className="mb-4">
          Les données d'emploi du temps sont servies par le jeu de démonstration
          local (<code className="rounded bg-white/70 px-1 py-0.5 text-[11px]">p2MockData</code>).
          La création de séances, la détection de conflits, le contrôle R13 (<code>SALLE-MNT</code>),
          la validation et les demandes restent pleinement interactifs.
        </Alert>
      ) : null}

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
        </Alert>
      ) : null}

      {message ? (
        <Alert tone="success" title="Emploi du temps" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      {conflits.length ? (
        <Alert tone="warning" title={`${conflits.length} conflit(s) détecté(s)`} className="mb-4">
          La validation de l'emploi du temps est bloquée tant que ces conflits subsistent.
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

        <Card padded={false}>
          <div className="flex h-full flex-col justify-between gap-3 px-4 py-3">
            {vue === "semaine" ? (
              <div className="flex items-center justify-between gap-2">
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
            ) : (
              <p className="text-xs font-medium text-slate-600">
                Vue complète du semestre ({semestreActif?.code ?? "—"})
              </p>
            )}

            <div className="flex flex-wrap items-center gap-2 border-t border-hairline pt-2.5">
              <select
                value={filtreModule}
                onChange={(e) => setFiltreModule(e.target.value)}
                aria-label="Filtrer par module"
                className="h-8 flex-1 rounded-lg border border-hairline bg-white px-2 text-xs"
              >
                <option value="TOUS">Tous les modules</option>
                {modulesDansPlanning.map((code) => (
                  <option key={code} value={code}>
                    {code}
                  </option>
                ))}
              </select>

              <select
                value={filtreType}
                onChange={(e) => setFiltreType(e.target.value)}
                aria-label="Filtrer par type"
                className="h-8 rounded-lg border border-hairline bg-white px-2 text-xs"
              >
                <option value="TOUS">CM / TD / TP</option>
                <option value="CM">CM</option>
                <option value="TD">TD</option>
                <option value="TP">TP</option>
              </select>
            </div>
          </div>
        </Card>
      </div>

      <Card
        title="Séances"
        subtitle={`${seancesFiltrees.length} séance(s) — ${vue === "semaine" ? "vue semaine" : "vue semestre"}`}
        actions={
          <div className="flex items-center gap-2">
            <div
              role="group"
              aria-label="Mode d'affichage"
              className="inline-flex overflow-hidden rounded-lg border border-hairline"
            >
              <button
                type="button"
                onClick={() => setAffichage("grille")}
                aria-pressed={affichage === "grille"}
                className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium transition ${
                  affichage === "grille"
                    ? "bg-slate-900 text-white"
                    : "bg-white text-slate-600 hover:bg-canvas"
                }`}
              >
                <LayoutGrid aria-hidden="true" className="size-3.5" />
                Grille
              </button>
              <button
                type="button"
                onClick={() => setAffichage("liste")}
                aria-pressed={affichage === "liste"}
                className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium transition ${
                  affichage === "liste"
                    ? "bg-slate-900 text-white"
                    : "bg-white text-slate-600 hover:bg-canvas"
                }`}
              >
                <List aria-hidden="true" className="size-3.5" />
                Tableau
              </button>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">
              <CalendarDays aria-hidden="true" className="size-3.5" />
              {semestreActif?.code ?? "—"}
            </span>
          </div>
        }
        padded={false}
      >
        {affichage === "grille" && creneaux.length > 0 ? (
          <div className="scrollbar-thin overflow-x-auto p-3 sm:p-4">
            {chargement ? (
              <p className="py-10 text-center text-sm text-slate-500">Chargement du planning…</p>
            ) : (
              <table className="min-w-[820px] w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="bg-canvas text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    <th className="w-28 border border-hairline px-2.5 py-2">Créneau</th>
                    {JOURS_EDT.slice(0, 5).map((jour) => (
                      <th key={jour.id} className="border border-hairline px-2.5 py-2">
                        {jour.libelle}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {creneaux.map((creneau) => (
                    <tr key={creneau.id}>
                      <td className="border border-hairline bg-canvas px-2.5 py-3 align-top font-semibold text-slate-700 whitespace-nowrap">
                        {creneau.libelle}
                      </td>
                      {JOURS_EDT.slice(0, 5).map((jour) => {
                        const cellules = seancesFiltrees.filter(
                          (s) =>
                            Number(s.jour) === jour.id &&
                            (Number(s.creneau) === creneau.id ||
                              Number(s.creneau_ordre) === creneau.ordre),
                        );
                        return (
                          <td
                            key={jour.id}
                            className="border border-hairline p-1.5 align-top"
                          >
                            <div className="space-y-1.5">
                              {cellules.map((seance) => (
                                <div
                                  key={seance.id}
                                  className={`rounded-lg border p-2 transition ${
                                    seance.statut === "RATTRAPAGE"
                                      ? "border-amber-200 bg-amber-50/70"
                                      : "border-hairline bg-white hover:border-brand-200"
                                  }`}
                                >
                                  <div className="flex items-center justify-between gap-1">
                                    <span className="rounded bg-brand-50 px-1.5 py-0.5 font-mono text-[10px] font-bold text-brand-700">
                                      {seance.module_code} · {seance.type}
                                    </span>
                                    <StatusBadge status={seance.statut_libelle} size="sm" withDot={false} />
                                  </div>
                                  <p className="mt-1 truncate font-medium text-ink" title={seance.module_nom}>
                                    {seance.module_nom}
                                  </p>
                                  <p className="mt-0.5 flex items-center gap-1 text-[11px] text-slate-500">
                                    <MapPin aria-hidden="true" className="size-3 shrink-0" />
                                    {seance.salle_code}
                                    {seance.groupe_nom ? ` · ${seance.groupe_nom}` : ""}
                                  </p>
                                  <p className="truncate text-[11px] text-slate-400">
                                    {seance.enseignant_nom}
                                  </p>
                                  <div className="mt-1.5 flex items-center justify-between gap-2 border-t border-hairline pt-1">
                                    {activeRole !== "A3" ? (
                                      <Link
                                        to={`/resources?module=${encodeURIComponent(seance.module_code)}`}
                                        className="text-[11px] font-medium text-brand-700 hover:underline"
                                      >
                                        Ressources
                                      </Link>
                                    ) : (
                                      <span />
                                    )}
                                    {estN1 && !emploi?.verrouille ? (
                                      <div className="flex items-center gap-1">
                                        <button
                                          type="button"
                                          onClick={() => setModalSeance({ mode: "edit", seance })}
                                          aria-label={`Modifier ${seance.module_code}`}
                                          className="rounded p-0.5 text-slate-500 hover:bg-slate-100 hover:text-ink"
                                        >
                                          <Pencil aria-hidden="true" className="size-3" />
                                        </button>
                                        <button
                                          type="button"
                                          onClick={() => setSuppression(seance)}
                                          aria-label={`Supprimer ${seance.module_code}`}
                                          className="rounded p-0.5 text-rose-600 hover:bg-rose-50"
                                        >
                                          <Trash2 aria-hidden="true" className="size-3" />
                                        </button>
                                      </div>
                                    ) : null}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        ) : (
          <div className="p-3 sm:p-4">
            <DataTable
              columns={colonnes}
              rows={seancesFiltrees}
              loading={chargement}
              caption={vue === "semaine" ? "Séances de la semaine" : "Séances du semestre"}
              emptyMessage="Aucune séance planifiée pour cette période."
            />
          </div>
        )}
      </Card>

      {peutVoirDemandes ? (
        <DemandesEdtSection
          demandes={demandes}
          seances={seances}
          creneaux={creneaux}
          salles={salles}
          activeRole={activeRole}
          user={user}
          onChanged={charger}
        />
      ) : null}

      <SeanceModal
        open={Boolean(modalSeance)}
        seance={modalSeance?.seance ?? null}
        semestreId={semestre}
        modules={modules}
        groupes={groupes}
        enseignants={enseignants}
        salles={salles}
        creneaux={creneaux}
        onClose={() => setModalSeance(null)}
        onSaved={(_res, estEdition) => {
          setMessage(estEdition ? "Séance mise à jour." : "Nouvelle séance ajoutée.");
          charger();
        }}
      />

      <SallesR13Modal
        open={sallesOuvertes}
        salles={salles}
        onClose={() => setSallesOuvertes(false)}
      />

      <JournalEdtModal
        open={journalOuvert}
        onClose={() => setJournalOuvert(false)}
      />

      <Modal
        open={Boolean(suppression)}
        onClose={() => setSuppression(null)}
        size="sm"
        title="Supprimer la séance"
        description={
          suppression
            ? `${suppression.module_code} — ${suppression.jour_libelle} ${String(suppression.heure_debut ?? "").slice(0, 5)}`
            : ""
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setSuppression(null)}>
              Annuler
            </Button>
            <Button variant="danger" onClick={confirmerSuppression}>
              Supprimer
            </Button>
          </>
        }
      >
        <p className="text-sm text-slate-600">
          La séance sera retirée du planning et l'action sera journalisée.
        </p>
      </Modal>
    </>
  );
}
