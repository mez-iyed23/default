import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Download, Eye, Lock } from "lucide-react";

import PreviewModal from "../components/resources/PreviewModal";
import {
  estProgramme,
  formatDate,
  formatTaille,
  libelleCategorie,
  versionLabel,
} from "../components/resources/format";
import PageHeader from "../components/ui/PageHeader";
import { Alert, Button, Card, StatusBadge } from "../design_system";
import { obtenirRessource, telechargerVersion } from "../services/resourcesApi";

export default function ResourceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [ressource, setRessource] = useState(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [accesRefuse, setAccesRefuse] = useState(false);
  const [apercuOuvert, setApercuOuvert] = useState(false);

  useEffect(() => {
    let annule = false;
    setChargement(true);
    setErreur(null);
    setAccesRefuse(false);

    obtenirRessource(Number(id))
      .then((donnees) => {
        if (annule) return;
        setRessource(donnees);
      })
      .catch((error) => {
        if (annule) return;
        if (error?.status === 403) {
          setAccesRefuse(true);
          return;
        }
        setErreur(error?.message ?? "Impossible de charger la ressource.");
      })
      .finally(() => {
        if (!annule) setChargement(false);
      });

    return () => {
      annule = true;
    };
  }, [id]);

  async function telecharger() {
    if (!ressource?.version_actuelle) return;
    setErreur(null);
    try {
      const nom = await telechargerVersion({
        ressource,
        version: ressource.version_actuelle,
      });
      setMessage(`Téléchargement de « ${nom} » lancé.`);
    } catch (error) {
      setErreur(error?.message ?? "Téléchargement impossible.");
    }
  }

  if (chargement) {
    return (
      <>
        <PageHeader
          eyebrow="M3 · Ressources pédagogiques"
          title="Ressource"
          description="Chargement de la ressource…"
        />
        <Card padded={false}>
          <div className="h-40 animate-pulse bg-slate-100" />
        </Card>
      </>
    );
  }

  if (accesRefuse) {
    return (
      <>
        <PageHeader
          eyebrow="M3 · Ressources pédagogiques"
          title="Accès refusé"
          description="Vous n'êtes pas autorisé à consulter cette ressource."
        />
        <Card padded={false}>
          <div className="flex flex-col items-center gap-3 px-6 py-12 text-center">
            <span className="grid size-12 place-items-center rounded-full bg-red-100 text-red-600">
              <Lock aria-hidden="true" className="size-6" />
            </span>
            <h2 className="text-lg font-semibold text-slate-900">
              403 Accès refusé
            </h2>
            <p className="max-w-md text-sm text-slate-600">
              Cette ressource appartient à un module auquel vous n'êtes pas
              inscrit. L'accès direct par lien est bloqué.
            </p>
            <Button variant="secondary" size="sm" onClick={() => navigate("/resources")}>
              <ArrowLeft aria-hidden="true" className="size-4" />
              Retour aux ressources
            </Button>
          </div>
        </Card>
      </>
    );
  }

  if (erreur && !ressource) {
    return (
      <>
        <PageHeader
          eyebrow="M3 · Ressources pédagogiques"
          title="Ressource"
          description="Chargement impossible."
        />
        <Alert tone="error" title="Chargement impossible" onDismiss={() => setErreur(null)}>
          {erreur}
        </Alert>
        <div className="mt-4">
          <Button variant="secondary" size="sm" onClick={() => navigate("/resources")}>
            <ArrowLeft aria-hidden="true" className="size-4" />
            Retour aux ressources
          </Button>
        </div>
      </>
    );
  }

  const version = ressource?.version_actuelle;
  const programme = ressource ? estProgramme(ressource) : false;

  return (
    <>
      <PageHeader
        eyebrow="M3 · Ressources pédagogiques"
        title={ressource?.titre ?? "Ressource"}
        description={
          ressource?.module_code
            ? `${ressource.module_code} — ${ressource.module_nom ?? ""}`
            : "Détail de la ressource."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => navigate("/resources")}
              leftIcon={<ArrowLeft aria-hidden="true" className="size-4" />}
            >
              Retour
            </Button>
            {version ? (
              <>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setApercuOuvert(true)}
                  leftIcon={<Eye aria-hidden="true" className="size-4" />}
                >
                  Aperçu
                </Button>
                <Button
                  size="sm"
                  onClick={telecharger}
                  leftIcon={<Download aria-hidden="true" className="size-4" />}
                >
                  Télécharger
                </Button>
              </>
            ) : null}
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
        </Alert>
      ) : null}

      {message ? (
        <Alert tone="success" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      <Card padded>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700">
            {ressource?.categorie_code ?? libelleCategorie(ressource?.categorie_nom)}
          </span>
          {version ? (
            <span className="rounded-md bg-brand-50 px-2 py-0.5 font-mono text-xs font-semibold text-brand-700">
              {versionLabel(version)}
            </span>
          ) : null}
          <StatusBadge status={programme ? "Programmé" : "Publié"} size="sm" />
        </div>

        <p className="text-sm leading-relaxed text-slate-700">
          {ressource?.description || "Aucune description."}
        </p>

        <dl className="mt-4 grid grid-cols-1 gap-3 border-t border-hairline pt-4 text-xs sm:grid-cols-3">
          <div>
            <dt className="text-slate-500">Déposée le</dt>
            <dd className="mt-0.5 font-medium text-ink">
              {formatDate(ressource?.created_at)}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Auteur</dt>
            <dd className="mt-0.5 font-medium text-ink">
              {ressource?.uploaded_by_nom || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Fichier actif</dt>
            <dd className="mt-0.5 font-medium text-ink">
              {version
                ? `${version.nom_original || "Document"} (${formatTaille(version.taille)})`
                : "Aucun fichier"}
            </dd>
          </div>
        </dl>
      </Card>

      <PreviewModal
        open={apercuOuvert}
        ressource={ressource}
        version={version}
        onClose={() => setApercuOuvert(false)}
      />
    </>
  );
}
