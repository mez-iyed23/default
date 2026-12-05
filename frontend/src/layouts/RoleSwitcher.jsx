import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, UserCog } from "lucide-react";

import { ROLES, roleLabel, useAuth } from "../context/AuthContext";

/**
 * RoleSwitcher — bascule entre les rôles accordés à l'utilisateur.
 *
 * Règle : seuls les rôles présents dans `user.roles` (renvoyés par P1) sont
 * proposés. Le backend reste juge de l'autorisation réelle.
 */
export default function RoleSwitcher({ className = "", tone = "light" }) {
  const { user, activeRole, roles, switchActiveRole, isDemo } = useAuth();
  const [ouvert, setOuvert] = useState(false);
  const conteneur = useRef(null);
  const sombre = tone === "dark";

  useEffect(() => {
    if (!ouvert) return undefined;

    const surClic = (event) => {
      if (!conteneur.current?.contains(event.target)) setOuvert(false);
    };
    const surTouche = (event) => {
      if (event.key === "Escape") setOuvert(false);
    };

    document.addEventListener("mousedown", surClic);
    document.addEventListener("keydown", surTouche);
    return () => {
      document.removeEventListener("mousedown", surClic);
      document.removeEventListener("keydown", surTouche);
    };
  }, [ouvert]);

  if (!user) return null;

  const unique = roles.length <= 1;

  return (
    <div ref={conteneur} className={`relative ${className}`}>
      <button
        type="button"
        onClick={() => !unique && setOuvert((valeur) => !valeur)}
        aria-haspopup="listbox"
        aria-expanded={ouvert}
        aria-label="Changer de rôle actif"
        className={[
          "flex w-full items-center gap-2 rounded-xl border px-3 py-2 text-left text-sm transition focus-visible:outline-2 focus-visible:outline-offset-2 sm:w-auto",
          sombre
            ? "border-white/15 bg-white/8 hover:bg-white/12 focus-visible:outline-white"
            : "border-slate-200 bg-white shadow-xs hover:border-slate-300 hover:bg-slate-50 focus-visible:outline-brand-600",
        ].join(" ")}
      >
        <span
          className={[
            "grid size-7 shrink-0 place-items-center rounded-lg",
            sombre ? "bg-white/15 text-white" : "bg-brand-50 text-brand-700",
          ].join(" ")}
        >
          <UserCog aria-hidden="true" className="size-4" />
        </span>
        <span className="min-w-0 flex-1">
          <span className={`block text-[11px] font-medium uppercase tracking-wide ${sombre ? "text-brand-200/70" : "text-slate-400"}`}>
            Rôle actif
          </span>
          <span className={`block truncate font-semibold ${sombre ? "text-white" : "text-slate-800"}`}>
            {activeRole ? `${activeRole} · ${roleLabel(activeRole)}` : "Aucun rôle"}
          </span>
        </span>
        {!unique ? (
          <ChevronDown
            aria-hidden="true"
            className={`size-4 shrink-0 transition-transform ${sombre ? "text-brand-200/70" : "text-slate-400"} ${ouvert ? "rotate-180" : ""}`}
          />
        ) : null}
      </button>

      {ouvert ? (
        <div
          role="listbox"
          aria-label="Rôles disponibles"
          className="absolute right-0 z-40 mt-2 w-full min-w-64 overflow-hidden rounded-xl border border-slate-200 bg-white p-1 shadow-lg sm:w-72"
        >
          <p className="px-3 py-2 text-[11px] font-medium uppercase tracking-wide text-slate-400">
            {isDemo ? "Aperçu de démonstration" : "Rôles accordés par l'administration"}
          </p>
          {roles.map((role) => {
            const actif = role === activeRole;
            return (
              <button
                key={role}
                type="button"
                role="option"
                aria-selected={actif}
                onClick={() => {
                  switchActiveRole(role);
                  setOuvert(false);
                }}
                className={[
                  "flex w-full items-start gap-3 rounded-lg px-3 py-2 text-left transition",
                  actif ? "bg-brand-50" : "hover:bg-slate-50",
                ].join(" ")}
              >
                <span
                  className={[
                    "mt-0.5 inline-flex h-6 min-w-10 items-center justify-center rounded-md px-1.5 text-[11px] font-bold",
                    actif
                      ? "bg-brand-600 text-white"
                      : "bg-slate-100 text-slate-600",
                  ].join(" ")}
                >
                  {role}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium text-slate-800">
                    {ROLES[role]?.label ?? role}
                  </span>
                  <span className="block text-xs text-slate-500">
                    {ROLES[role]?.description ?? ""}
                  </span>
                </span>
                {actif ? (
                  <Check aria-hidden="true" className="mt-1 size-4 text-brand-600" />
                ) : null}
              </button>
            );
          })}
          <p className="border-t border-slate-100 px-3 py-2 text-[11px] leading-relaxed text-slate-400">
            Les droits restent vérifiés côté serveur : ce sélecteur ne change que
            l'espace affiché.
          </p>
        </div>
      ) : null}
    </div>
  );
}
