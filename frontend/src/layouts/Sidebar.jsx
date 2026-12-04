import { NavLink } from "react-router-dom";
import { GraduationCap, X } from "lucide-react";

import { roleLabel, useAuth } from "../context/AuthContext";
import { navigationPourRole } from "./navigation";

function classesLien({ isActive }) {
  return [
    "group flex items-start gap-3 border-l-[3px] py-2.5 pr-3 pl-[9px] text-sm transition",
    isActive
      ? "border-brand-600 bg-brand-50 font-semibold text-brand-800"
      : "border-transparent text-slate-600 hover:bg-canvas hover:text-ink",
  ].join(" ");
}

function ContenuSidebar({ onNavigate }) {
  const { activeRole, user, isDemo } = useAuth();
  const sections = navigationPourRole(activeRole);

  return (
    <div className="flex h-full flex-col bg-white">
      <div className="flex items-center gap-3 border-b border-hairline px-4 py-4">
        <span className="grid size-10 shrink-0 place-items-center rounded-md bg-brand-600 text-white">
          <GraduationCap aria-hidden="true" className="size-5" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold tracking-tight text-ink">
            Espace pédagogique
          </p>
          <p className="truncate text-xs text-slate-500">
            {activeRole ? `${activeRole} · ${roleLabel(activeRole)}` : "P4 · M1/M2/M3"}
          </p>
        </div>
      </div>

      <nav
        aria-label="Navigation principale"
        className="scrollbar-thin flex-1 space-y-5 overflow-y-auto py-4"
      >
        {sections.map((section) => (
          <div key={section.id}>
            <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {section.label}
            </p>
            <ul>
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
                      {({ isActive }) => (
                        <>
                          <Icone
                            aria-hidden="true"
                            className={[
                              "mt-0.5 size-4 shrink-0",
                              isActive
                                ? "text-brand-600"
                                : "text-slate-400 group-hover:text-brand-600",
                            ].join(" ")}
                          />
                          <span className="min-w-0">
                            <span className="block truncate">{item.label}</span>
                            {item.description ? (
                              <span className="mt-0.5 block text-xs font-normal text-slate-400">
                                {item.description}
                              </span>
                            ) : null}
                          </span>
                        </>
                      )}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}

        {sections.length === 0 ? (
          <p className="mx-3 bg-canvas px-3 py-4 text-sm text-slate-500 ring-1 ring-hairline ring-inset">
            Aucun espace n'est disponible pour le rôle
            <span className="font-semibold"> {activeRole ?? "—"}</span>.
          </p>
        ) : null}
      </nav>

      <div className="border-t border-hairline px-4 py-3">
        <p className="truncate text-xs font-medium text-ink">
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
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-72 border-r border-hairline bg-white lg:flex lg:flex-col">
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
          <div className="fixed inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col border-r border-hairline bg-white shadow-xl">
            <button
              type="button"
              onClick={onClose}
              aria-label="Fermer le menu"
              className="absolute top-3 right-3 grid size-9 place-items-center rounded-md text-slate-400 transition hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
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
