import { NavLink } from "react-router-dom";
import { GraduationCap, X } from "lucide-react";

import { roleLabel, useAuth } from "../context/AuthContext";
import { navigationPourRole } from "./navigation";

function classesLien({ isActive }) {
  return [
    "group flex items-start gap-3 rounded-xl px-3 py-2.5 text-sm transition",
    isActive
      ? "bg-brand-50 font-semibold text-brand-800 ring-1 ring-brand-600/15 ring-inset"
      : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900",
  ].join(" ");
}

function ContenuSidebar({ onNavigate }) {
  const { activeRole, user, isDemo } = useAuth();
  const sections = navigationPourRole(activeRole);

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-4">
        <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-600 text-white shadow-sm">
          <GraduationCap aria-hidden="true" className="size-5" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-slate-900">
            Espace pédagogique
          </p>
          <p className="truncate text-xs text-slate-500">
            {activeRole ? `${activeRole} · ${roleLabel(activeRole)}` : "P4 · M1/M2/M3"}
          </p>
        </div>
      </div>

      <nav
        aria-label="Navigation principale"
        className="scrollbar-thin flex-1 space-y-5 overflow-y-auto px-3 py-4"
      >
        {sections.map((section) => (
          <div key={section.id}>
            <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
              {section.label}
            </p>
            <ul className="space-y-1">
              {section.items.map((item) => {
                const Icone = item.icon;
                return (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      onClick={onNavigate}
                      className={classesLien}
                    >
                      <Icone
                        aria-hidden="true"
                        className="mt-0.5 size-4 shrink-0 text-slate-400 group-hover:text-brand-600"
                      />
                      <span className="min-w-0">
                        <span className="block truncate">{item.label}</span>
                        {item.description ? (
                          <span className="mt-0.5 block text-xs font-normal text-slate-400">
                            {item.description}
                          </span>
                        ) : null}
                      </span>
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}

        {sections.length === 0 ? (
          <p className="rounded-xl bg-slate-100 px-3 py-4 text-sm text-slate-500">
            Aucun espace n'est disponible pour le rôle
            <span className="font-semibold"> {activeRole ?? "—"}</span>.
          </p>
        ) : null}
      </nav>

      <div className="border-t border-slate-200 px-4 py-3">
        <p className="truncate text-xs font-medium text-slate-700">
          {user?.full_name ?? "Invité"}
        </p>
        <p className="truncate text-[11px] text-slate-500">
          {user?.matricule ?? "—"}
          {isDemo ? " · aperçu démo" : ""}
        </p>
      </div>
    </div>
  );
}

/**
 * Sidebar — tiroir coulissant sur mobile (< 1024 px) et barre fixe sur desktop.
 */
export default function Sidebar({ mobileOpen, onClose }) {
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-72 border-r border-slate-200 bg-white lg:flex lg:flex-col">
        <ContenuSidebar />
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Fermer le menu"
            onClick={onClose}
            className="absolute inset-0 h-full w-full bg-slate-900/50 backdrop-blur-sm"
          />
          <div className="fixed inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-white shadow-2xl">
            <button
              type="button"
              onClick={onClose}
              aria-label="Fermer le menu"
              className="absolute top-3 right-3 grid size-9 place-items-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
            >
              <X aria-hidden="true" className="size-5" />
            </button>
            <ContenuSidebar onNavigate={onClose} />
          </div>
        </div>
      ) : null}
    </>
  );
}
