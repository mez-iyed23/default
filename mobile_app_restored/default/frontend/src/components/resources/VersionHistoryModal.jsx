import { useCallback, useEffect, useRef, useState } from "react";
import { Download, Eye, Loader2, UploadCloud } from "lucide-react";

import { Alert, Button, Modal, StatusBadge } from "../../design_system";
import {
  deposerVersion,
  listerVersions,
  telechargerVersion,
} from "../../services/resourcesApi";
import {
  formatDateHeure,
  formatTaille,
  peutGererRessources,
  versionLabel,
} from "./format";

const CHAMP =
  "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none";

/**
 * Historique complet des versions d'une ressource (R-04) + dépôt d'une
 * nouvelle version avec note de changelog, réservé à l'enseignant (A2).
 */
export default function VersionHistoryModal({
  open,
  ressource,
  activeRole,
  onClose,
  onPreview,
  onMisAJour,
}) {
  const [versions, setVersions] = useState([]);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [fichier, setFichier] = useState(null);
  const [note, setNote] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const champFichier = useRef(null);

  const gestion = peutGererRessources(activeRole);

  const charger = useCallback(async () => {
    if (!ressource?.id) return;
    setChargement(true);
    setErreur(null);
    try {
      setVersions(await listerVersions(ressource.id));
    } catch (error) {
      setErreur(error?.message ?? "Historique indisponible.");
    } finally {
      setChargement(false);
    }
  }, [ressource?.id]);

  useEffect(() => {
    if (!open) {
      setVersions([]);
      setFichier(null);
      setNote("");
      setMessage(null);
      setErreur(null);
      return;
    }
    if (champFichier.current) champFichier.current.value = "";
    charger();
  }, [open, charger]);

  async function soumettre(event) {
    event.preventDefault();
    setErreur(null);
    setMessage(null);

    if (!fichier) {
      setErreur("Sélectionnez le fichier de la nouvelle version.");
      return;
    }

    setEnvoi(true);
    try {
      const version = await deposerVersion(ressource.id, {
        fichier,
        note_version: note,
      });
      setMessage(`Version ${versionLabel(version)} publiée.`);
      setFichier(null);
      setNote("");
      if (champFichier.current) champFichier.current.value = "";
      await charger();
      onMisAJour?.();
    } catch (error) {
      setErreur(error?.message ?? "Dépôt de la version impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  async function telecharger(version) {
    try {
      await telechargerVersion({ ressource, version });
    } catch (error) {
      setErreur(error?.message ?? "Téléchargement impossible.");
    }
  }

  const derniereVersion = versions.reduce(
    (maximum, version) => Math.max(maximum, version.version_number),
    0,
  );

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title="Historique des versions"
      description={ressource?.titre ?? ""}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Fermer
          </Button>
          {gestion ? (
            <Button
              type="submit"
              form="formulaire-version"
              loading={envoi}
              leftIcon={<UploadCloud aria-hidden="true" className="size-4" />}
            >
              Publier la version
            </Button>
          ) : null}
        </>
      }
    >
      {erreur ? (
        <Alert tone="error" className="mb-3" title="Action impossible">
          {erreur}
        </Alert>
      ) : null}
      {message ? (
        <Alert
          tone="success"
          className="mb-3"
          title="Version enregistrée"
          onDismiss={() => setMessage(null)}
        >
          {message}
        </Alert>
      ) : null}

      {chargement ? (
        <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
          <Loader2 aria-hidden="true" className="size-5 animate-spin" />
          Chargement de l'historique…
        </div>
      ) : versions.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-200 px-3 py-8 text-center text-sm text-slate-500">
          Aucune version déposée pour cette ressource.
        </p>
      ) : (
        <ol className="divide-y divide-slate-100">
          {versions.map((version) => (
            <li
              key={version.id ?? version.version_number}
              className="flex flex-col gap-2 py-3 first:pt-0 sm:flex-row sm:items-start sm:justify-between"
            >
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-slate-800">
                  <span className="rounded bg-brand-50 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-brand-700">
                    {versionLabel(version)}
                  </span>
                  <span className="max-w-full truncate">{version.nom_original}</span>
                  {version.version_number === derniereVersion ? (
                    <StatusBadge
                      status="Publié"
                      label="Version active"
                      tone="success"
                      size="sm"
                    />
                  ) : null}
                </p>
                {version.note_version ? (
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">
                    {version.note_version}
                  </p>
                ) : null}
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {formatDateHeure(version.created_at)} · {formatTaille(version.taille)}
                  {version.uploaded_by_nom ? ` · ${version.uploaded_by_nom}` : ""}
                </p>
              </div>

              <div className="flex shrink-0 items-center gap-1.5">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => onPreview?.(ressource, version)}
                  leftIcon={<Eye aria-hidden="true" className="size-4" />}
                >
                  Aperçu
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => telecharger(version)}
                  leftIcon={<Download aria-hidden="true" className="size-4" />}
                >
                  Télécharger
                </Button>
              </div>
            </li>
          ))}
        </ol>
      )}

      {gestion ? (
        <form
          id="formulaire-version"
          onSubmit={soumettre}
          className="mt-4 rounded-xl border border-slate-200 bg-slate-50/70 p-3"
        >
          <p className="text-sm font-semibold text-slate-800">Nouvelle version</p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            La version actuelle reste consultable : les étudiants voient toujours
            la dernière version publiée.
          </p>

          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Fichier *</span>
              <input
                ref={champFichier}
                type="file"
                accept=".pdf,.mp4,.webm,.mov,.zip,.doc,.docx,.ppt,.pptx,.odt,.txt"
                onChange={(event) => setFichier(event.target.files?.[0] ?? null)}
                required
                className="mt-1 block w-full cursor-pointer rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-600 file:mr-2 file:rounded-md file:border-0 file:bg-slate-100 file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-slate-700 hover:file:bg-slate-200"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-600">
                Note de version
              </span>
              <input
                value={note}
                onChange={(event) => setNote(event.target.value)}
                maxLength={255}
                placeholder="Ex. Correction de l'exercice 4"
                className={CHAMP}
              />
            </label>
          </div>
        </form>
      ) : null}
    </Modal>
  );
}
