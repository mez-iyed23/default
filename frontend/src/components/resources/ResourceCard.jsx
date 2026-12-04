import {
  CalendarClock,
  Download,
  Eye,
  History,
  MessageCircle,
  Pin,
  PinOff,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { Link } from "react-router-dom";

import { Button, StatusBadge } from "../../design_system";
import {
  estProgramme,
  extraitNote,
  formatDate,
  formatDateHeure,
  formatTaille,
  libelleCategorie,
  peutGererRessources,
  versionLabel,
} from "./format";

/**
 * Carte d'une ressource pédagogique.
 *
 * Mobile-first : une colonne à partir de 360 px, deux colonnes dès 1024 px.
 * Les actions réservées aux enseignants (épinglage, nouvelle version,
 * suppression) ne sont rendues que pour le rôle actif A2.
 */
export default function ResourceCard({
  ressource,
  activeRole,
  epinglageEnCours = false,
  onPreview,
  onDownload,
  onHistory,
  onQuestions,
  onTogglePin,
  onNewVersion,
  onDelete,
}) {
  const version = ressource.version_actuelle;
  const gestion = peutGererRessources(activeRole);
  const programme = estProgramme(ressource);
  const note = extraitNote(version);
  const libelleVersion = versionLabel(version);

  return (
    <article
      className={[
        "flex h-full flex-col rounded-card border bg-white shadow-card",
        ressource.est_epingle
          ? "border-brand-200 ring-1 ring-brand-100"
          : "border-slate-200",
      ].join(" ")}
    >
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
              {ressource.categorie_code ?? libelleCategorie(ressource.categorie_nom)}
            </span>
            {libelleVersion ? (
              <span className="rounded-md bg-brand-50 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-brand-700">
                {libelleVersion}
              </span>
            ) : null}
            {ressource.est_epingle ? (
              <span className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800">
                <Pin aria-hidden="true" className="size-3" />
                Épinglée
              </span>
            ) : null}
          </div>

          {programme ? (
            <StatusBadge status="Programmé" size="sm" />
          ) : (
            <StatusBadge status="Publié" size="sm" />
          )}
        </div>

        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-slate-900">
            <Link
              to={`/resources/${ressource.id}`}
              className="transition hover:text-brand-700 hover:underline"
            >
              {ressource.titre}
            </Link>
          </h3>
          {ressource.description ? (
            <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-500">
              {ressource.description}
            </p>
          ) : null}
        </div>

        {note ? (
          <p className="rounded-lg bg-slate-50 px-2.5 py-2 text-xs leading-relaxed text-slate-600">
            <span className="font-medium text-slate-700">Note de version : </span>
            {note}
          </p>
        ) : null}

        {programme ? (
          <p className="flex items-start gap-1.5 rounded-lg bg-amber-50 px-2.5 py-2 text-[11px] leading-relaxed text-amber-800">
            <CalendarClock aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
            Publication programmée le {formatDateHeure(ressource.disponible_a_partir_de)} —
            masquée des étudiants jusqu'à cette date.
          </p>
        ) : null}

        <div className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-1 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
          <span>Déposée le {formatDate(ressource.created_at)}</span>
          <span aria-hidden="true">·</span>
          <span>{version ? formatTaille(version.taille) : "Aucun fichier"}</span>
          {ressource.uploaded_by_nom ? (
            <>
              <span aria-hidden="true">·</span>
              <span className="truncate">{ressource.uploaded_by_nom}</span>
            </>
          ) : null}
          {ressource.nombre_versions > 1 ? (
            <>
              <span aria-hidden="true">·</span>
              <span>{ressource.nombre_versions} versions</span>
            </>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => onPreview(ressource)}
            disabled={!version}
            title={version ? "Aperçu dans une fenêtre (endpoint protégé)" : "Aucune version"}
            leftIcon={<Eye aria-hidden="true" className="size-4" />}
          >
            Aperçu
          </Button>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => onDownload(ressource)}
            disabled={!version}
            title="Téléchargement protégé"
            leftIcon={<Download aria-hidden="true" className="size-4" />}
          >
            Télécharger
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => onHistory(ressource)}
            title="Historique des versions"
            leftIcon={<History aria-hidden="true" className="size-4" />}
          >
            Historique{libelleVersion ? ` (${libelleVersion})` : ""}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => onQuestions(ressource)}
            title="Questions et réponses du module"
            leftIcon={<MessageCircle aria-hidden="true" className="size-4" />}
          >
            Questions (Q&R)
          </Button>
        </div>

        {gestion ? (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-dashed border-slate-200 pt-3">
            <Button
              size="sm"
              variant="ghost"
              loading={epinglageEnCours}
              onClick={() => onTogglePin(ressource)}
              leftIcon={
                ressource.est_epingle ? (
                  <PinOff aria-hidden="true" className="size-4" />
                ) : (
                  <Pin aria-hidden="true" className="size-4" />
                )
              }
            >
              {ressource.est_epingle ? "Désépingler" : "Épingler"}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => onNewVersion(ressource)}
              leftIcon={<UploadCloud aria-hidden="true" className="size-4" />}
            >
              Nouvelle version
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => onDelete(ressource)}
              className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
              leftIcon={<Trash2 aria-hidden="true" className="size-4" />}
            >
              Supprimer
            </Button>
          </div>
        ) : null}
      </div>
    </article>
  );
}
