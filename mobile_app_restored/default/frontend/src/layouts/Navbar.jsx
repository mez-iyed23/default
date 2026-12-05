import { Link, NavLink } from "react-router-dom";
import { GraduationCap, LogOut, UserRound } from "lucide-react";

import { useAuth } from "../context/AuthContext";
import { navigationPourRole } from "./navigation";
import NotificationBell from "./NotificationBell";
import RoleSwitcher from "./RoleSwitcher";

function initiales(nom = "") {
  return nom
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((mot) => mot[0]?.toUpperCase() ?? "")
    .join("");
}

function liensPourRole(role) {
  return navigationPourRole(role)
    .flatMap((section) => section.items)
    .filter((item) => item.to !== "/design-system")
    .map((item) => ({
      ...item,
      label:
        item.to === "/"
          ? "Accueil"
          : item.to === "/emploi-du-temps"
            ? "Emploi du temps"
            : item.to === "/attendance"
              ? "Présences"
              : item.to === "/attendance/qr" || item.to === "/attendance/qr/scan"
                ? "Scan QR"
                : item.to === "/attendance/justifications"
                  ? "Justificatifs"
                  : item.to === "/attendance/justifications/review"
                    ? role === "N1"
                      ? "Validation N1"
                      : role === "N2"
                        ? "Supervision N2"
                        : "Rectorat N3"
                    : item.to === "/attendance/reports"
                      ? "Rapports"
                      : item.to === "/attendance/exclusions"
                        ? "Exclusions"
                        : item.label,
    }));
}

function LiensNavigation({ role, onNavigate, className = "" }) {
  const liens = liensPourRole(role);

  return (
    <nav aria-label="Navigation principale" className={className}>
      {liens.map((item) => {
        const Icone = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            className={({ isActive }) =>
              [
                "inline-flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-2 text-xs font-medium transition",
                isActive
                  ? "bg-brand-50 text-brand-700"
                  : "text-slate-600 hover:bg-canvas hover:text-ink",
              ].join(" ")
            }
          >
            <Icone aria-hidden="true" className="size-4 shrink-0" />
            <span className="whitespace-nowrap">{item.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );
}

export default function Navbar({ onToggleProfile, profileOpen = false }) {
  const { user, activeRole, logout } = useAuth();

  return (
    <header className="sticky top-0 z-30 border-b border-hairline bg-white print:hidden">
      <div className="mx-auto flex w-full max-w-[1600px] items-center gap-2 px-3 py-2 sm:gap-3 sm:px-6 lg:gap-4 lg:px-8">
        <Link
          to="/"
          aria-label="PUI · R2 Pédagogie — accueil"
          className="flex min-w-0 shrink-0 items-center gap-2"
        >
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-brand-600 text-white">
            <GraduationCap aria-hidden="true" className="size-5" />
          </span>
          <span className="max-w-[9.5rem] truncate text-sm font-semibold tracking-tight text-ink sm:max-w-none">
            <span className="text-brand-600">PUI</span> · R2 Pédagogie
          </span>
        </Link>

        <LiensNavigation
          role={activeRole}
          className="hidden min-w-0 flex-1 items-center justify-center gap-0.5 overflow-x-auto scrollbar-thin lg:flex"
        />

        <div className="ml-auto flex shrink-0 items-center gap-1.5 sm:gap-2">
          <button
            id="profile-btn"
            type="button"
            onClick={onToggleProfile}
            aria-label={profileOpen ? "Fermer le profil" : "Ouvrir le profil"}
            aria-expanded={profileOpen}
            aria-controls="profile-panel"
            className="grid size-9 place-items-center rounded-lg border border-hairline bg-white text-slate-600 transition hover:bg-canvas hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 lg:hidden"
          >
            {user?.photo_url ? (
              <img src={user.photo_url} alt="" className="size-8 rounded-md object-cover" />
            ) : (
              <span className="text-xs font-semibold">{initiales(user?.full_name) || <UserRound className="size-4" />}</span>
            )}
          </button>

          <NotificationBell />

          <div className="hidden xl:block">
            <RoleSwitcher />
          </div>

          <button
            type="button"
            onClick={logout}
            aria-label="Déconnexion"
            title="Déconnexion"
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-hairline px-2 text-slate-600 transition hover:border-brand-200 hover:bg-brand-50 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 sm:px-3"
          >
            <LogOut aria-hidden="true" className="size-4" />
            <span className="hidden text-xs font-medium sm:inline">Déconnexion</span>
          </button>
        </div>
      </div>

      <div className="flex items-center gap-2 border-t border-hairline px-3 py-1.5 sm:px-6 lg:hidden">
        <LiensNavigation
          role={activeRole}
          className="scrollbar-thin flex min-w-0 flex-1 items-center gap-1 overflow-x-auto"
        />
        <div className="w-36 shrink-0">
          <RoleSwitcher />
        </div>
      </div>
    </header>
  );
}
