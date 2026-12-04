import { useCallback, useEffect, useMemo, useState } from "react";
import { Pin, RefreshCw, SearchX, Upload } from "lucide-react";

import PageHeader from "../components/ui/PageHeader";
import { Alert, Button, Card, Modal } from "../design_system";
import PreviewModal from "../components/resources/PreviewModal";
import QuestionsModal from "../components/resources/QuestionsModal";
import ResourceCard from "../components/resources/ResourceCard";
import ResourceFilters from "../components/resources/ResourceFilters";
import StatisticsSection from "../components/resources/StatisticsSection";
import UploadResourceModal from "../components/resources/UploadResourceModal";
import VersionHistoryModal from "../components/resources/VersionHistoryModal";
import {
  peutVoirRessource,
  peutVoirStatistiques,
} from "../components/resources/format";
import { useAuth } from "../context/AuthContext";
import {
  CATEGORIES_M3,
  basculerEpingle,
  listerCategories,
  listerModules,
  listerRessources,
  sourceDonnees,
  supprimerRessource,
  telechargerVersion,
} from "../services/resourcesApi";

const SQUELETTES = 3;

function GrilleSquelette() {
  return (
    <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
      {Array.from({ length: SQUELETTES }).map((_, index) => (
        <div
          key={index}
          className="h-56 animate-pulse rounded-card border border-slate-200 bg-white"
        />
      ))}
    </div>
  );
}

function TitreSection({ children, icon: Icone, tone = "text-slate-500" }) {
  return (
    <h2 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
      {Icone ? <Icone aria-hidden="true" className={`size-3.5 ${tone}`} /> : null}
      {children}
    </h2>
  );
}

/**
 * M3 — Ressources pédagogiques.
 *
 * Liste par module, filtres catégorie / recherche / épinglés, aperçu protégé,
 * historique des versions, forum Q&R et statistiques de consultation. Les
 * actions de dépôt, d'épinglage, de nouvelle version et de suppression sont
 * réservées au rôle actif A2 ; le backend applique de toute façon ses 403.
 */
export default function ResourcesPage() {
  const { activeRole, user } = useAuth();

  const [modules, setModules] = useState([]);
  const [categories, setCategories] = useState(CATEGORIES_M3);
  const [specialite, setSpecialite] = useState("TOUS");
  const [niveau, setNiveau] = useState("TOUS");
  const [moduleCode, setModuleCode] = useState("GL301");

  const [ressources, setRessources] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [source, setSource] = useState("live");

  const [categorie, setCategorie] = useState("TOUS");
  const [recherche, setRecherche] = useState("");
  const [epingleSeule, setEpingleSeule] = useState(false);

  const [apercu, setApercu] = useState(null);
  const [historique, setHistorique] = useState(null);
  const [questions, setQuestions] = useState(null);
  const [depotOuvert, setDepotOuvert] = useState(false);
  const [suppression, setSuppression] = useState(null);
  const [epinglageEnCours, setEpinglelageEnCours] = useState(null);

  const moduleActif = useMemo(
    () => modules.find((module) => module.code === moduleCode) ?? null,
    [modules, moduleCode],
  );

  /* --- R-02 : cascade Spécialité → Niveau → Module ------------------------ */
  const specialites = useMemo(() => {
    const vues = new Map();
    modules.forEach((module) => {
      const identifiant = module.program_id ?? module.program_code;
      if (identifiant === undefined || identifiant === null) return;
      vues.set(
        String(identifiant),
        module.program_name ?? module.program_code ?? "Programme",
      );
    });
    return [...vues.entries()].map(([id, label]) => ({ id, label }));
  }, [modules]);

  const modulesParSpecialite = useMemo(
    () =>
      modules.filter((module) => {
        if (specialite === "TOUS") return true;
        const identifiant = module.program_id ?? module.program_code;
        return String(identifiant) === String(specialite);
      }),
    [modules, specialite],
  );

  const niveaux = useMemo(() => {
    const vus = new Set();
    modulesParSpecialite.forEach((module) => {
      (module.levels ?? []).forEach((valeur) => vus.add(String(valeur)));
    });
    return [...vus].sort((a, b) => Number(a) - Number(b));
  }, [modulesParSpecialite]);

  const modulesFiltres = useMemo(
    () =>
      modulesParSpecialite.filter(
        (module) =>
          niveau === "TOUS" ||
          (module.levels ?? []).map(String).includes(String(niveau)),
      ),
    [modulesParSpecialite, niveau],
  );

  // Le module sélectionné reste toujours cohérent avec la cascade.
  useEffect(() => {
    if (!modules.length) return;
    if (modulesFiltres.some((module) => module.code === moduleCode)) return;
    const premier = modulesFiltres[0];
    if (!premier) return;
    setModuleCode(premier.code);
    setCategorie("TOUS");
    setRecherche("");
    setEpingleSeule(false);
  }, [modules, modulesFiltres, moduleCode]);

  /* --- Taxonomie : modules et catégories ---------------------------------- */
  useEffect(() => {
    let annule = false;

    (async () => {
      try {
        const [listeModules, listeCategories] = await Promise.all([
          listerModules(),
          listerCategories(),
        ]);
        if (annule) return;

        setModules(listeModules);
        if (listeCategories.length) setCategories(listeCategories);
        setSource(sourceDonnees());

        // `?module=GL301` (ou son identifiant) vient du lien M1 « Ressources du module ».
        const demande = new URLSearchParams(window.location.search).get("module");
        const parDefaut =
          (demande &&
            (listeModules.find((module) => module.code === demande) ||
              listeModules.find((module) => String(module.id) === demande))) ||
          listeModules.find((module) => module.code === "GL301") ||
          listeModules[0];
        if (parDefaut) setModuleCode(parDefaut.code);
        else setChargement(false);
      } catch (error) {
        if (annule) return;
        setErreur(error?.message ?? "Impossible de charger les modules.");
        setChargement(false);
      }
    })();

    return () => {
      annule = true;
    };
  }, []);

  /* --- Ressources du module / filtres serveur ----------------------------- */
  useEffect(() => {
    let annule = false;

    if (!moduleActif) {
      setRessources([]);
      return undefined;
    }

    setChargement(true);
    setErreur(null);

    listerRessources({
      moduleId: moduleActif.id,
      moduleCode: moduleActif.code,
      categorie,
      epingle: epingleSeule,
    })
      .then((liste) => {
        if (annule) return;
        setRessources(liste);
        setSource(sourceDonnees());
      })
      .catch((error) => {
        if (annule) return;
        setRessources([]);
        setErreur(error?.message ?? "Impossible de charger les ressources.");
      })
      .finally(() => {
        if (!annule) setChargement(false);
      });

    return () => {
      annule = true;
    };
  }, [moduleActif, categorie, epingleSeule]);

  const rafraichir = useCallback(async () => {
    if (!moduleActif) return;
    setChargement(true);
    setErreur(null);
    try {
      setRessources(
        await listerRessources({
          moduleId: moduleActif.id,
          moduleCode: moduleActif.code,
          categorie,
          epingle: epingleSeule,
        }),
      );
      setSource(sourceDonnees());
    } catch (error) {
      setErreur(error?.message ?? "Impossible de charger les ressources.");
    } finally {
      setChargement(false);
    }
  }, [moduleActif, categorie, epingleSeule]);

  /* --- Filtrage local : visibilité étudiant, catégorie, recherche --------- */
  const visibles = useMemo(() => {
    const texte = recherche.trim().toLowerCase();

    return ressources
      .filter((ressource) => peutVoirRessource(ressource, activeRole))
      .filter((ressource) =>
        categorie === "TOUS" ? true : ressource.categorie_code === categorie,
      )
      .filter((ressource) => (epingleSeule ? Boolean(ressource.est_epingle) : true))
      .filter((ressource) => {
        if (!texte) return true;
        return [ressource.titre, ressource.description, ressource.version_actuelle?.note_version]
          .filter(Boolean)
          .join(" ")
          .toLowerCase()
          .includes(texte);
      })
      .slice()
      .sort((a, b) => {
        if (Boolean(b.est_epingle) !== Boolean(a.est_epingle)) {
          return Number(Boolean(b.est_epingle)) - Number(Boolean(a.est_epingle));
        }
        return new Date(b.created_at ?? 0) - new Date(a.created_at ?? 0);
      });
  }, [ressources, activeRole, categorie, epingleSeule, recherche]);

  const epinglees = visibles.filter((ressource) => ressource.est_epingle);
  const autres = visibles.filter((ressource) => !ressource.est_epingle);

  /* --- Actions ------------------------------------------------------------ */
  function changerModule(code) {
    setModuleCode(code);
    setCategorie("TOUS");
    setRecherche("");
    setEpingleSeule(false);
  }

  function changerSpecialite(valeur) {
    setSpecialite(valeur);
    setNiveau("TOUS");
  }

  function changerNiveau(valeur) {
    setNiveau(valeur);
  }

  function reinitialiserFiltres() {
    setCategorie("TOUS");
    setRecherche("");
    setEpingleSeule(false);
  }

  function ouvrirApercu(ressource, version) {
    const cible = version ?? ressource?.version_actuelle;
    if (!cible) {
      setMessage({
        tone: "warning",
        texte: "Aucune version à prévisualiser pour cette ressource.",
      });
      return;
    }
    setApercu({ ressource, version: cible });
  }

  async function telecharger(ressource, version) {
    const cible = version ?? ressource?.version_actuelle;
    if (!cible) {
      setMessage({
        tone: "warning",
        texte: "Aucun fichier à télécharger pour cette ressource.",
      });
      return;
    }

    try {
      const nom = await telechargerVersion({ ressource, version: cible });
      setSource(sourceDonnees());
      setMessage({
        tone: "success",
        texte: `Téléchargement de « ${nom} » lancé.`,
      });
    } catch (error) {
      setMessage({
        tone: "error",
        texte: error?.message ?? "Téléchargement impossible.",
      });
    }
  }

  async function basculer(ressource) {
    setEpinglelageEnCours(ressource.id);
    try {
      const miseAJour = await basculerEpingle(ressource.id, !ressource.est_epingle);
      setRessources((liste) =>
        liste.map((item) => (item.id === miseAJour.id ? { ...item, ...miseAJour } : item)),
      );
      setMessage({
        tone: "success",
        texte: miseAJour.est_epingle
          ? `« ${miseAJour.titre} » est épinglée.`
          : `« ${miseAJour.titre} » est désépinglée.`,
      });
    } catch (error) {
      setMessage({
        tone: "error",
        texte: error?.message ?? "Modification de l'épinglage impossible.",
      });
    } finally {
      setEpinglelageEnCours(null);
    }
  }

  async function confirmerSuppression() {
    const cible = suppression;
    if (!cible) return;
    try {
      await supprimerRessource(cible.id);
      setRessources((liste) => liste.filter((item) => item.id !== cible.id));
      setMessage({ tone: "success", texte: `« ${cible.titre} » a été supprimée.` });
    } catch (error) {
      setMessage({
        tone: "error",
        texte: error?.message ?? "Suppression impossible.",
      });
    } finally {
      setSuppression(null);
    }
  }

  /* --- Rendu -------------------------------------------------------------- */
  if (activeRole === "A3") {
    return (
      <>
        <PageHeader
          eyebrow="M3 · Ressources pédagogiques"
          title="Ressources"
          description="Espace réservé aux étudiants, enseignants et à l'encadrement."
        />
        <Alert tone="warning" title="Espace non disponible">
          Le module des ressources pédagogiques n'est pas ouvert au rôle
          Administration (A3).
        </Alert>
      </>
    );
  }

  return (
    <>
      <PageHeader
        eyebrow="M3 · Ressources pédagogiques"
        title="Ressources"
        description={
          moduleActif
            ? `Cours, TD, TP, annales et bibliographies — ${moduleActif.code}, ${moduleActif.nom}.`
            : "Cours, TD, TP, annales et bibliographies du module suivi."
        }
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={rafraichir}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Actualiser
            </Button>
            {activeRole === "A2" ? (
              <Button
                size="sm"
                onClick={() => setDepotOuvert(true)}
                disabled={!moduleActif}
                leftIcon={<Upload aria-hidden="true" className="size-4" />}
              >
                Déposer une ressource
              </Button>
            ) : null}
          </>
        }
      />

      {source === "demo" ? (
        <Alert tone="info" title="Données de démonstration" className="mb-4">
          Aperçu local (backend M3 non branché) : un jeu de données aligné sur{" "}
          <code className="rounded bg-white/60 px-1 py-0.5 text-[11px]">
            python manage.py seed_demo
          </code>{" "}
          prend le relais. Dépôt, épinglage, versions, Q&amp;R et statistiques
          restent utilisables — les modifications sont locales à cette session.
        </Alert>
      ) : null}

      {erreur ? (
        <Alert
          tone="error"
          title="Chargement impossible"
          className="mb-4"
          onDismiss={() => setErreur(null)}
        >
          {erreur}
        </Alert>
      ) : null}

      {message ? (
        <Alert
          tone={message.tone}
          className="mb-4"
          onDismiss={() => setMessage(null)}
        >
          {message.texte}
        </Alert>
      ) : null}

      <ResourceFilters
        modules={modulesFiltres}
        specialites={specialites}
        specialite={specialite}
        onSpecialiteChange={changerSpecialite}
        niveaux={niveaux}
        niveau={niveau}
        onNiveauChange={changerNiveau}
        moduleCode={moduleCode}
        onModuleChange={changerModule}
        categorie={categorie}
        onCategorieChange={setCategorie}
        recherche={recherche}
        onRechercheChange={setRecherche}
        epingleSeule={epingleSeule}
        onEpingleChange={() => setEpingleSeule((valeur) => !valeur)}
        total={visibles.length}
        chargement={chargement}
      />

      <div className="mt-4 space-y-5">
        {chargement ? (
          <GrilleSquelette />
        ) : visibles.length === 0 ? (
          <Card padded={false}>
            <div className="flex flex-col items-center gap-2 px-4 py-12 text-center">
              <span className="grid size-11 place-items-center rounded-full bg-slate-100">
                <SearchX aria-hidden="true" className="size-5 text-slate-400" />
              </span>
              <p className="text-sm font-medium text-slate-700">
                {ressources.length === 0
                  ? "Aucune ressource pour ce module."
                  : "Aucune ressource ne correspond à ces filtres."}
              </p>
              <p className="max-w-sm text-xs text-slate-500">
                {ressources.length === 0
                  ? "Les enseignants (A2) peuvent déposer un premier support, ou choisir un autre module."
                  : "Essayez une autre catégorie, videz la recherche ou désactivez le filtre « Épinglés uniquement »."}
              </p>
              {categorie !== "TOUS" || recherche || epingleSeule ? (
                <Button size="sm" variant="secondary" onClick={reinitialiserFiltres}>
                  Réinitialiser les filtres
                </Button>
              ) : null}
            </div>
          </Card>
        ) : (
          <>
            {epinglees.length ? (
              <section aria-labelledby="ressources-epinglees">
                <TitreSection icon={Pin} tone="text-amber-600">
                  Épinglées — mises en avant par l'enseignant
                </TitreSection>
                <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                  {epinglees.map((ressource) => (
                    <ResourceCard
                      key={ressource.id}
                      ressource={ressource}
                      activeRole={activeRole}
                      epinglageEnCours={epinglageEnCours === ressource.id}
                      onPreview={ouvrirApercu}
                      onDownload={telecharger}
                      onHistory={setHistorique}
                      onQuestions={setQuestions}
                      onTogglePin={basculer}
                      onNewVersion={setHistorique}
                      onDelete={setSuppression}
                    />
                  ))}
                </div>
              </section>
            ) : null}

            {autres.length ? (
              <section aria-labelledby="ressources-liste">
                <TitreSection>
                  {epinglees.length ? "Autres ressources" : "Ressources du module"}
                </TitreSection>
                <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                  {autres.map((ressource) => (
                    <ResourceCard
                      key={ressource.id}
                      ressource={ressource}
                      activeRole={activeRole}
                      epinglageEnCours={epinglageEnCours === ressource.id}
                      onPreview={ouvrirApercu}
                      onDownload={telecharger}
                      onHistory={setHistorique}
                      onQuestions={setQuestions}
                      onTogglePin={basculer}
                      onNewVersion={setHistorique}
                      onDelete={setSuppression}
                    />
                  ))}
                </div>
              </section>
            ) : null}
          </>
        )}
      </div>

      {peutVoirStatistiques(activeRole) && moduleActif ? (
        <div className="mt-6">
          <StatisticsSection
            key={moduleActif.id}
            moduleId={moduleActif.id}
            moduleCode={moduleActif.code}
            ressources={ressources}
          />
        </div>
      ) : null}

      <VersionHistoryModal
        open={Boolean(historique)}
        ressource={historique}
        activeRole={activeRole}
        onClose={() => setHistorique(null)}
        onPreview={ouvrirApercu}
        onMisAJour={rafraichir}
      />

      <QuestionsModal
        open={Boolean(questions)}
        ressource={questions}
        moduleId={moduleActif?.id}
        activeRole={activeRole}
        user={user}
        onClose={() => setQuestions(null)}
      />

      <UploadResourceModal
        open={depotOuvert}
        module={moduleActif}
        categories={categories}
        onClose={() => setDepotOuvert(false)}
        onCreated={(ressource) => {
          setMessage({
            tone: "success",
            texte: `« ${ressource.titre} » a été déposée.`,
          });
          rafraichir();
        }}
      />

      <Modal
        open={Boolean(suppression)}
        onClose={() => setSuppression(null)}
        size="sm"
        title="Supprimer la ressource"
        description={suppression?.titre}
        footer={
          <>
            <Button variant="secondary" onClick={() => setSuppression(null)}>
              Annuler
            </Button>
            <Button variant="danger" onClick={confirmerSuppression}>
              Supprimer définitivement
            </Button>
          </>
        }
      >
        <p className="text-sm leading-relaxed text-slate-600">
          Cette action retire la ressource et toutes ses versions de l'espace du
          module. Les étudiants n'y auront plus accès.
        </p>
      </Modal>

      <PreviewModal
        open={Boolean(apercu)}
        ressource={apercu?.ressource}
        version={apercu?.version}
        onClose={() => setApercu(null)}
      />
    </>
  );
}
