import { useEffect, useState } from "react";
import { Download, Loader2 } from "lucide-react";

import { Alert, Button, Modal } from "../../design_system";
import { chargerApercu, telechargerVersion } from "../../services/resourcesApi";
import { formatTaille, versionLabel } from "./format";

/**
 * Aperçu en ligne d'une version : PDF en `<iframe>`, vidéo en `<video>`,
 * toujours via l'URL protégée `?inline=true`. Un lien de repli permet de
 * télécharger le fichier si le navigateur ne sait pas l'afficher.
 */
export default function PreviewModal({ open, ressource, version, onClose }) {
  const [etat, setEtat] = useState({ chargement: false, url: null, type: "pdf", demo: false, erreur: null });
  const [telechargement, setTelechargement] = useState(false);

  useEffect(() => {
    if (!open || !ressource || !version) {
      setEtat({ chargement: false, url: null, type: "pdf", demo: false, erreur: null });
      return undefined;
    }

    let annule = false;
    let urlLocales = null;
    setEtat({ chargement: true, url: null, type: "pdf", demo: false, erreur: null });

    chargerApercu({ ressource, version })
      .then((resultat) => {
        if (annule) {
          URL.revokeObjectURL(resultat.url);
          return;
        }
        urlLocales = resultat.url;
        setEtat({
          chargement: false,
          url: resultat.url,
          type: resultat.type,
          demo: resultat.demo,
          erreur: null,
        });
      })
      .catch((erreur) => {
        if (annule) return;
        setEtat({
          chargement: false,
          url: null,
          type: "pdf",
          demo: false,
          erreur: erreur?.message ?? "Aperçu indisponible.",
        });
      });

    return () => {
      annule = true;
      if (urlLocales) URL.revokeObjectURL(urlLocales);
    };
  }, [open, ressource, version]);

  async function surTelechargement() {
    setTelechargement(true);
    try {
      await telechargerVersion({ ressource, version });
    } catch (erreur) {
      setEtat((courant) => ({
        ...courant,
        erreur: erreur?.message ?? "Téléchargement impossible.",
      }));
    } finally {
      setTelechargement(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title={ressource?.titre ?? "Aperçu"}
      description={[
        version ? versionLabel(version) : null,
        version ? formatTaille(version.taille) : null,
        ressource?.categorie_nom ?? null,
      ]
        .filter(Boolean)
        .join(" · ")}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Fermer
          </Button>
          <Button
            onClick={surTelechargement}
            loading={telechargement}
            leftIcon={<Download aria-hidden="true" className="size-4" />}
          >
            Télécharger le fichier
          </Button>
        </>
      }
    >
      {etat.chargement ? (
        <div className="flex min-h-48 flex-col items-center justify-center gap-2 text-slate-500">
          <Loader2 aria-hidden="true" className="size-6 animate-spin" />
          <p className="text-sm">Chargement de l'aperçu…</p>
        </div>
      ) : etat.erreur ? (
        <Alert tone="error" title="Aperçu impossible">
          {etat.erreur}
        </Alert>
      ) : etat.type === "video" ? (
        <video
          controls
          src={etat.url}
          className="max-h-[65dvh] w-full rounded-xl bg-slate-900"
        >
          Votre navigateur ne peut pas lire cette vidéo. Utilisez le bouton de
          téléchargement.
        </video>
      ) : etat.type === "pdf" ? (
        <iframe
          title={`Aperçu de ${ressource?.titre ?? "la ressource"}`}
          src={etat.url}
          className="h-[65dvh] w-full rounded-xl border border-slate-200 bg-slate-100"
        />
      ) : (
        <Alert tone="info" title="Format non affichable dans le navigateur">
          Ce fichier ne peut pas être prévisualisé en ligne. Le bouton
          « Télécharger le fichier » vous permet de l'ouvrir sur votre poste.
        </Alert>
      )}

      {etat.demo && !etat.erreur ? (
        <p className="mt-3 text-[11px] text-slate-500">
          Mode démonstration : un document PDF de substitution est généré
          localement ; l'API M3 renvoie le vrai fichier une fois connectée.
        </p>
      ) : null}
    </Modal>
  );
}
