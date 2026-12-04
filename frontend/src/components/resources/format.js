/**
 * Helpers d'affichage du module M3 (dates, tailles, statuts, droits).
 * Aucun appel réseau ici : uniquement de la mise en forme réutilisable.
 */

export const FILTRES_CATEGORIES = [
  { code: "TOUS", label: "Tous" },
  { code: "COURS", label: "Cours" },
  { code: "TD", label: "TD" },
  { code: "TP", label: "TP" },
  { code: "ANNALES", label: "Annales" },
  { code: "BIBLIOGRAPHIES", label: "Bibliographies" },
];

const FORMAT_DATE = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
});

const FORMAT_DATE_HEURE = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const EXTENSIONS_VIDEO = ["mp4", "webm", "ogg", "ogv", "mov", "m4v"];

function versDate(valeur) {
  if (!valeur) return null;
  const date = valeur instanceof Date ? valeur : new Date(valeur);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDate(valeur) {
  const date = versDate(valeur);
  return date ? FORMAT_DATE.format(date) : "—";
}

export function formatDateHeure(valeur) {
  const date = versDate(valeur);
  return date ? FORMAT_DATE_HEURE.format(date) : "—";
}

export function formatTaille(octets) {
  const nombre = Number(octets);
  if (!Number.isFinite(nombre) || nombre <= 0) return "—";
  if (nombre < 1024) return `${nombre} o`;
  if (nombre < 1024 * 1024) return `${Math.round(nombre / 1024)} Ko`;
  return `${(nombre / (1024 * 1024)).toFixed(1).replace(".", ",")} Mo`;
}

export function libelleCategorie(code) {
  return (
    FILTRES_CATEGORIES.find((categorie) => categorie.code === code)?.label ?? code ?? "—"
  );
}

/** `v2` à partir d'une version sérialisée (ou d'un numéro). */
export function versionLabel(version) {
  if (version === null || version === undefined) return null;
  if (typeof version === "number") return `v${version}`;
  return `v${version.version_number ?? 1}`;
}

/** Publication différée : visible des enseignants, pas encore des étudiants. */
export function estProgramme(ressource) {
  return Boolean(
    ressource &&
      ressource.est_publie === false &&
      ressource.disponible_a_partir_de,
  );
}

/** Un étudiant (A1) ne voit jamais une ressource programmée. */
export function peutVoirRessource(ressource, activeRole) {
  if (!ressource) return false;
  return activeRole !== "A1" || ressource.est_publie !== false;
}

/** Dépôt, épinglage, suppression et nouvelle version : A2 uniquement. */
export function peutGererRessources(activeRole) {
  return activeRole === "A2";
}

/** Statistiques R-05 : enseignants et encadrement. */
export function peutVoirStatistiques(activeRole) {
  return ["A2", "N1", "N2", "N3"].includes(activeRole);
}

export function typeApercu(version) {
  const extension = String(
    version?.extension ?? version?.nom_original?.split(".").pop() ?? "",
  ).toLowerCase();
  if (extension === "pdf") return "pdf";
  return EXTENSIONS_VIDEO.includes(extension) ? "video" : "autre";
}

/** Aperçu tronqué d'une note de version dans les cartes. */
export function extraitNote(version, longueur = 140) {
  const note = String(version?.note_version ?? "").trim();
  if (note.length <= longueur) return note;
  return `${note.slice(0, longueur).trimEnd()}…`;
}
