import { Link, useLocation } from "react-router-dom";
import { Bell, ChevronRight, GraduationCap, LogOut, Menu, Sparkles } from "lucide-react";

import { roleLabel, useAuth } from "../context/AuthContext";
import { filArianePourChemin } from "./navigation";
import RoleSwitcher from "./RoleSwitcher";

function initiales(nom = "") {
  return nom
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((mot) => mot[0]?.toUpperCase() ?? "")
    .join("");
}

export default function Navbar({ onOpenSidebar }) {
  const { user, activeRole, isDemo, logout } = useAuth();
  const { pathname } = useLocation();
  const fil = filArianePourChemin(pathname);

  return (
    <header className="sticky top-0 z-30 border-b border-hairline bg-white">
      <div className="mx-auto flex w-full max-w-7xl items-center gap-2 px-3 py-2.5 sm:gap-3 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onOpenSidebar}
          aria-label="Ouvrir le menu de navigation"
          className="inline-flex size-10 shrink-0 items-center justify-center rounded-lg border border-hairline text-slate-600 transition hover:bg-canvas focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 lg:hidden"
        >
          <Menu aria-hidden="true" className="size-5" />
        </button>

        <Link
          to="/"
          aria-label="Espace pédagogique — accueil"
          className="grid size-9 shrink-0 place-items-center rounded-md bg-brand-600 text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 lg:hidden"
        >
          <GraduationCap aria-hidden="true" className="size-5" />
        </Link>

        <nav aria-label="Fil d'Ariane" className="min-w-0 flex-1">
          <ol className="flex min-w-0 items-center gap-1.5">
            <li className="hidden shrink-0 sm:block">
              <Link
                to="/"
                className="text-xs font-medium text-slate-500 transition hover:text-brand-700"
              >
                Espace pédagogique
              </Link>
            </li>
            <li aria-hidden="true" className="hidden shrink-0 text-slate-300 sm:block">
              <ChevronRight className="size-3.5" />
            </li>
            <li className="hidden shrink-0 sm:block">
              <span className="text-xs font-medium text-slate-500">{fil.section}</span>
            </li>
            <li aria-hidden="true" className="hidden shrink-0 text-slate-300 sm:block">
              <ChevronRight className="size-3.5" />
            </li>
            <li className="min-w-0">
              <span
                aria-current="page"
                className="block truncate text-sm font-semibold tracking-tight text-ink"
              >
                {fil.label}
              </span>
              <span className="block truncate text-[11px] text-slate-500">
                {user?.departement || "Département Génie logiciel"}
                {activeRole ? ` — ${activeRole} · ${roleLabel(activeRole)}` : ""}
              </span>
            </li>
          </ol>
        </nav>

        <div className="flex shrink-0 items-center gap-2">
          {isDemo ? (
            <span className="hidden items-center gap-1.5 rounded-md bg-amber-50 px-2 py-1 text-[11px] font-medium text-amber-800 ring-1 ring-amber-600/20 ring-inset sm:inline-flex">
              <Sparkles aria-hidden="true" className="size-3.5" />
              Aperçu démo
            </span>
          ) : null}

          <button
            type="button"
            aria-label="Notifications"
            className="hidden size-10 place-items-center rounded-lg border border-hairline text-slate-500 transition hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 sm:inline-flex"
          >
            <Bell aria-hidden="true" className="size-5" />
          </button>

          <RoleSwitcher className="hidden sm:block" />

          <div className="flex items-center gap-2 rounded-lg border border-hairline bg-white py-1 pr-1 pl-1.5">
            <span className="grid size-8 shrink-0 place-items-center rounded-md bg-brand-600 text-xs font-semibold text-white">
              {initiales(user?.full_name) || "?"}
            </span>
            <span className="hidden min-w-0 max-w-36 sm:block">
              <span className="block truncate text-xs font-semibold text-ink">
                {user?.full_name ?? "Invité"}
              </span>
              <span className="block truncate text-[11px] text-slate-500">
                {user?.matricule ?? "—"}
              </span>
            </span>
            <button
              type="button"
              onClick={logout}
              aria-label="Se déconnecter"
              title="Se déconnecter"
              className="grid size-8 place-items-center rounded-md text-slate-400 transition hover:bg-brand-50 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
            >
              <LogOut aria-hidden="true" className="size-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="border-t border-hairline px-3 py-2 sm:hidden">
        <RoleSwitcher />
      </div>
    </header>
  );
}
