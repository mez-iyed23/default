import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Lock } from "lucide-react";

import PageHeader from "../components/ui/PageHeader";
import { Alert, Button, Card } from "../design_system";
import { obtenirRessource } from "../services/resourcesApi";

export default function ResourceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [ressource, setRessource] = useState(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [accesRefuse, setAccesRefuse] = useState(false);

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

  if (erreur) {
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
      />
      <Card padded>
        <p className="text-sm text-slate-600">
          {ressource?.description || "Aucune description."}
        </p>
        <div className="mt-4">
          <Button variant="secondary" size="sm" onClick={() => navigate("/resources")}>
            <ArrowLeft aria-hidden="true" className="size-4" />
            Retour aux ressources
          </Button>
        </div>
      </Card>
    </>
  );
}
