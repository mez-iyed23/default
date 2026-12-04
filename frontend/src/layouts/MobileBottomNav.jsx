import { NavLink } from "react-router-dom";
import {
  CalendarDays,
  Camera,
  ClipboardCheck,
  FileCheck2,
  Home,
  Library,
  QrCode,
  UserRound,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

function Item({ to, icon: Icon, label, end = false }) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        [
          "flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-xl px-1 py-2 text-[10px] font-medium transition",
          isActive ? "text-brand-700" : "text-slate-500 hover:text-slate-800",
        ].join(" ")
      }
    >
      {({ isActive }) => (
        <>
          <span className={["grid size-8 place-items-center rounded-xl transition", isActive ? "bg-brand-50" : ""].join(" ")}>
            <Icon aria-hidden="true" className="size-5" />
          </span>
          <span className="truncate">{label}</span>
        </>
      )}
    </NavLink>
  );
}

export default function MobileBottomNav({ onProfile }) {
  const { activeRole } = useAuth();

  const items = [];
  items.push({ to: "/", icon: Home, label: "Accueil", end: true });

  if (activeRole === "A1") {
    items.push({ to: "/attendance/qr/scan", icon: Camera, label: "Scanner QR" });
    items.push({ to: "/emploi-du-temps", icon: CalendarDays, label: "Emploi" });
    items.push({ to: "/attendance/justifications", icon: FileCheck2, label: "Absences" });
    items.push({ to: "/resources", icon: Library, label: "Ressources" });
  } else if (activeRole === "A2") {
    items.push({ to: "/attendance/qr", icon: QrCode, label: "QR s?ance" });
    items.push({ to: "/attendance", icon: ClipboardCheck, label: "Appel" });
    items.push({ to: "/emploi-du-temps", icon: CalendarDays, label: "Emploi" });
    items.push({ to: "/resources", icon: Library, label: "Ressources" });
  } else if (activeRole === "A3") {
    items.push({ to: "/emploi-du-temps", icon: CalendarDays, label: "Emploi" });
    items.push({ to: "/resources", icon: Library, label: "Ressources" });
  } else {
    // N1/N2/N3
    items.push({ to: "/emploi-du-temps", icon: CalendarDays, label: "Emploi" });
    items.push({ to: "/attendance/justifications/review", icon: FileCheck2, label: "Absences" });
    items.push({ to: "/attendance/reports", icon: ClipboardCheck, label: "Rapports" });
    items.push({ to: "/resources", icon: Library, label: "Ressources" });
  }

  // Keep max 5 items total including profile.
  const trimmed = items.slice(0, 4);

  return (
    <nav
      aria-label="Navigation mobile"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-hairline bg-white/95 backdrop-blur supports-[backdrop-filter]:bg-white/90 md:hidden print:hidden"
      style={{ paddingBottom: "max(env(safe-area-inset-bottom), 0px)" }}
    >
      <div className="mx-auto flex max-w-lg items-stretch gap-1 px-2 pt-1">
        {trimmed.map((item) => (
          <Item key={item.to + item.label} {...item} />
        ))}
        <button
          type="button"
          onClick={onProfile}
          className="flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-xl px-1 py-2 text-[10px] font-medium text-slate-500 transition hover:text-slate-800"
        >
          <span className="grid size-8 place-items-center rounded-xl">
            <UserRound aria-hidden="true" className="size-5" />
          </span>
          <span className="truncate">Profil</span>
        </button>
      </div>
    </nav>
  );
}
