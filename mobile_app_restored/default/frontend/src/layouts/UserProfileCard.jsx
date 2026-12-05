import { X } from "lucide-react";

import { roleLabel, useAuth } from "../context/AuthContext";

function initiales(nom = "") {
  return nom
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((mot) => mot[0]?.toUpperCase() ?? "")
    .join("");
}

function valeur(liste) {
  return liste.map(texteProfil).filter(Boolean).join(" · ") || "—";
}

function texteProfil(valeur) {
  if (typeof valeur === "string" || typeof valeur === "number") return String(valeur);
  return valeur?.name || valeur?.label || valeur?.code || "";
}

export default function UserProfileCard({ onClose, className = "" }) {
  const { user, activeRole } = useAuth();
  const nom = user?.full_name || "Utilisateur";
  const details = [
    ["Rôle", activeRole ? `${activeRole} · ${roleLabel(activeRole)}` : "—"],
    ["Département", user?.departement || "—"],
    [
      "Spécialité / Niveau",
      valeur([user?.specialite || user?.specialty, user?.niveau || user?.level]),
    ],
    ["Groupe", user?.groupe || user?.group_label || "—"],
    ["Email", user?.email || "—"],
  ];

  return (
    <section
      aria-label="Profil utilisateur"
      className={`rounded-card border border-hairline bg-white p-4 shadow-card ${className}`}
    >
      <div className="flex items-start gap-3">
        {user?.photo_url ? (
          <img
            src={user.photo_url}
            alt=""
            className="size-12 shrink-0 rounded-full object-cover ring-1 ring-hairline"
          />
        ) : (
          <span className="grid size-12 shrink-0 place-items-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700 ring-1 ring-brand-100">
            {initiales(nom) || "?"}
          </span>
        )}
        <div className="min-w-0 flex-1">
          <p className="text-xs font-medium text-slate-500">Bonjour,</p>
          <h2 className="mt-0.5 break-words text-base font-semibold leading-snug text-ink">
            {nom}
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Matricule <span className="font-medium text-slate-700">{user?.matricule || "—"}</span>
          </p>
        </div>
        {onClose ? (
          <button
            type="button"
            onClick={onClose}
            aria-label="Fermer le profil"
            className="grid size-8 shrink-0 place-items-center rounded-lg text-slate-400 transition hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
          >
            <X aria-hidden="true" className="size-4" />
          </button>
        ) : null}
      </div>

      <dl className="mt-4 divide-y divide-hairline">
        {details.map(([label, content]) => (
          <div key={label} className="grid grid-cols-[7rem_minmax(0,1fr)] gap-2 py-2.5 text-xs">
            <dt className="text-slate-500">{label}</dt>
            <dd className="min-w-0 break-words font-medium text-slate-700">{content}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
