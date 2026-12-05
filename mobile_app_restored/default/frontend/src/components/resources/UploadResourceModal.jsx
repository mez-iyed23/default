import { useEffect, useRef, useState } from "react";
import { UploadCloud } from "lucide-react";

import { Alert, Button, Modal } from "../../design_system";
import { deposerRessource } from "../../services/resourcesApi";

const CHAMP =
  "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none";

const ETIQUETTE = "text-xs font-medium text-slate-600";

const FORMULAIRE_VIDE = {
  titre: "",
  description: "",
  categorieCode: "COURS",
  note_version: "",
  est_epingle: false,
  disponible_a_partir_de: "",
};

/**
 * Dépôt d'une nouvelle ressource (A2) : fiche, fichier, note de version,
 * épinglage immédiat et publication programmée facultative.
 */
export default function UploadResourceModal({
  open,
  module,
  categories = [],
  onClose,
  onCreated,
}) {
  const [formulaire, setFormulaire] = useState(FORMULAIRE_VIDE);
  const [fichier, setFichier] = useState(null);
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState(null);
  const champFichier = useRef(null);

  useEffect(() => {
    if (!open) return;
    setFormulaire(FORMULAIRE_VIDE);
    setFichier(null);
    setErreur(null);
    if (champFichier.current) champFichier.current.value = "";
  }, [open]);

  function modifier(champ, valeur) {
    setFormulaire((courant) => ({ ...courant, [champ]: valeur }));
  }

  async function soumettre(event) {
    event.preventDefault();
    setErreur(null);

    if (!module) {
      setErreur("Aucun module sélectionné.");
      return;
    }
    if (!formulaire.titre.trim()) {
      setErreur("Le titre est obligatoire.");
      return;
    }
    if (!fichier) {
      setErreur("Sélectionnez un fichier à déposer.");
      return;
    }

    const categorie =
      categories.find((item) => item.code === formulaire.categorieCode) ?? categories[0];

    if (!categorie) {
      setErreur("Aucune catégorie disponible.");
      return;
    }

    setEnvoi(true);
    try {
      const ressource = await deposerRessource({
        moduleId: module.id,
        moduleCode: module.code,
        categorieId: categorie.id,
        titre: formulaire.titre,
        description: formulaire.description,
        fichier,
        note_version: formulaire.note_version,
        est_epingle: formulaire.est_epingle,
        disponible_a_partir_de: formulaire.disponible_a_partir_de
          ? new Date(formulaire.disponible_a_partir_de).toISOString()
          : null,
      });
      onCreated?.(ressource);
      onClose?.();
    } catch (error) {
      setErreur(error?.message ?? "Dépôt impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title="Déposer une ressource"
      description={module ? `${module.code} — ${module.nom}` : "Sélectionnez un module"}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={envoi}>
            Annuler
          </Button>
          <Button
            type="submit"
            form="formulaire-depot"
            loading={envoi}
            leftIcon={<UploadCloud aria-hidden="true" className="size-4" />}
          >
            Déposer
          </Button>
        </>
      }
    >
      {erreur ? (
        <Alert tone="error" className="mb-4" title="Dépôt refusé">
          {erreur}
        </Alert>
      ) : null}

      <form id="formulaire-depot" onSubmit={soumettre} className="space-y-3">
        <label className="block">
          <span className={ETIQUETTE}>Titre *</span>
          <input
            value={formulaire.titre}
            onChange={(event) => modifier("titre", event.target.value)}
            maxLength={255}
            required
            placeholder="Ex. Support de cours — chapitre 3"
            className={CHAMP}
          />
        </label>

        <label className="block">
          <span className={ETIQUETTE}>Description</span>
          <textarea
            value={formulaire.description}
            onChange={(event) => modifier("description", event.target.value)}
            rows={3}
            placeholder="Contenu, objectifs, consignes…"
            className={CHAMP}
          />
        </label>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block">
            <span className={ETIQUETTE}>Catégorie *</span>
            <select
              value={formulaire.categorieCode}
              onChange={(event) => modifier("categorieCode", event.target.value)}
              className={CHAMP}
            >
              {categories.map((categorie) => (
                <option key={categorie.code} value={categorie.code}>
                  {categorie.nom}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className={ETIQUETTE}>Note de version</span>
            <input
              value={formulaire.note_version}
              onChange={(event) => modifier("note_version", event.target.value)}
              maxLength={255}
              placeholder="Ex. Version initiale"
              className={CHAMP}
            />
          </label>
        </div>

        <label className="block">
          <span className={ETIQUETTE}>Fichier *</span>
          <input
            ref={champFichier}
            type="file"
            accept=".pdf,.mp4,.webm,.mov,.zip,.doc,.docx,.ppt,.pptx,.odt,.txt"
            onChange={(event) => setFichier(event.target.files?.[0] ?? null)}
            required
            className="mt-1 block w-full cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-slate-700 hover:file:bg-slate-200"
          />
          <span className="mt-1 block text-[11px] text-slate-500">
            PDF, vidéo ou archive — le fichier reste protégé et n'est jamais exposé
            directement.
          </span>
        </label>

        <label className="block">
          <span className={ETIQUETTE}>Publication programmée (facultatif)</span>
          <input
            type="datetime-local"
            value={formulaire.disponible_a_partir_de}
            onChange={(event) =>
              modifier("disponible_a_partir_de", event.target.value)
            }
            className={CHAMP}
          />
          <span className="mt-1 block text-[11px] text-slate-500">
            Laisser vide pour publier immédiatement. Avant cette date, la
            ressource reste invisible pour les étudiants (A1).
          </span>
        </label>

        <label className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
          <input
            type="checkbox"
            checked={formulaire.est_epingle}
            onChange={(event) => modifier("est_epingle", event.target.checked)}
            className="mt-0.5 size-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
          />
          <span className="text-xs text-slate-600">
            <span className="font-medium text-slate-800">Épingler cette ressource</span>
            <span className="mt-0.5 block text-[11px] text-slate-500">
              Les ressources épinglées apparaissent en tête de liste.
            </span>
          </span>
        </label>
      </form>
    </Modal>
  );
}
