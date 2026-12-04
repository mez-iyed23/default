/**
 * StatusBadge — pastille de statut partagée entre M1, M2 et M3.
 *
 * Correspondance de couleurs validée avec les trois modules :
 *   - Émeraude : Présent, Justifié, Accepté, Publié, Résolu
 *   - Ambre    : Pending, En attente, Programmé
 *   - Rose     : Absent, Non justifié, Rejeté
 *   - Ardoise  : tout statut inconnu (neutre)
 */

const TONES = {
  success: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  warning: "bg-amber-50 text-amber-800 ring-amber-600/25",
  danger: "bg-rose-50 text-rose-700 ring-rose-600/20",
  neutral: "bg-slate-100 text-slate-700 ring-slate-500/20",
};

const DOTS = {
  success: "bg-emerald-500",
  warning: "bg-amber-500",
  danger: "bg-rose-500",
  neutral: "bg-slate-400",
};

/** Retire les accents et la casse pour rendre la correspondance robuste. */
function normaliser(valeur) {
  return String(valeur ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim()
    .toLowerCase();
}

export const STATUS_TONES = {
  present: "success",
  justifie: "success",
  accepte: "success",
  acceptee: "success",
  approuve: "success",
  approuvee: "success",
  publie: "success",
  resolu: "success",
  pending: "warning",
  "en attente": "warning",
  programme: "warning",
  absent: "danger",
  "non justifie": "danger",
  rejete: "danger",
  rejetee: "danger",
};

/** Renvoie la tonalité (`success` | `warning` | `danger` | `neutral`) d'un statut. */
export function statusTone(status) {
  return STATUS_TONES[normaliser(status)] ?? "neutral";
}

export default function StatusBadge({
  status,
  label,
  tone,
  size = "md",
  withDot = true,
  className = "",
}) {
  const texte = label ?? status ?? "—";
  const ton = tone ?? statusTone(status ?? label);
  const taille =
    size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs";

  return (
    <span
      className={[
        "inline-flex items-center gap-1.5 rounded-full font-medium ring-1 ring-inset whitespace-nowrap",
        TONES[ton] ?? TONES.neutral,
        taille,
        className,
      ].join(" ")}
    >
      {withDot ? (
        <span
          aria-hidden="true"
          className={`size-1.5 rounded-full ${DOTS[ton] ?? DOTS.neutral}`}
        />
      ) : null}
      {texte}
    </span>
  );
}
