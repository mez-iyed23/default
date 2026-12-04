import { Bell, GraduationCap, LogOut, Menu, Sparkles } from "lucide-react";

import { roleLabel, useAuth } from "../context/AuthContext";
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

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur">
      <div className="mx-auto flex w-full max-w-7xl items-center gap-2 px-3 py-3 sm:gap-3 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onOpenSidebar}
          aria-label="Ouvrir le menu de navigation"
          className="inline-flex size-10 shrink-0 items-center justify-center rounded-xl border border-slate-200 text-slate-600 transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 lg:hidden"
        >
          <Menu aria-hidden="true" className="size-5" />
        </button>

        <div className="flex min-w-0 flex-1 items-center gap-2 lg:hidden">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-brand-600 text-white">
            <GraduationCap aria-hidden="true" className="size-5" />
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900">
              Espace pédagogique
            </p>
            <p className="truncate text-[11px] text-slate-500">
              {activeRole ? `${activeRole} · ${roleLabel(activeRole)}` : "P4"}
            </p>
          </div>
        </div>

        <div className="hidden flex-1 lg:block">
          <p className="text-sm font-semibold text-slate-900">
            Bonjour {user?.full_name?.split(" ")[0] ?? ""}
          </p>
          <p className="text-xs text-slate-500">
            {user?.departement || "Département Génie logiciel"} — vue {activeRole ?? "—"}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {isDemo ? (
            <span className="hidden items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-800 ring-1 ring-amber-600/20 ring-inset sm:inline-flex">
              <Sparkles aria-hidden="true" className="size-3.5" />
              Aperçu démo
            </span>
          ) : null}

          <button
            type="button"
            aria-label="Notifications"
            className="hidden size-10 place-items-center rounded-xl border border-slate-200 text-slate-500 transition hover:bg-slate-50 hover:text-slate-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 sm:inline-flex"
          >
            <Bell aria-hidden="true" className="size-5" />
          </button>

          <RoleSwitcher className="hidden sm:block" />

          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white py-1.5 pr-1.5 pl-2">
            <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-slate-900 text-xs font-semibold text-white">
              {initiales(user?.full_name) || "?"}
            </span>
            <span className="hidden min-w-0 max-w-36 sm:block">
              <span className="block truncate text-xs font-semibold text-slate-800">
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
              className="grid size-8 place-items-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-rose-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
            >
              <LogOut aria-hidden="true" className="size-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="border-t border-slate-100 px-3 py-2 sm:hidden">
        <RoleSwitcher />
      </div>
    </header>
  );
}
