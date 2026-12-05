import { useMemo } from "react";
import { NavLink } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import TimetablePage from "./pages/TimetablePage";
import ScheduleAdminPage from "./pages/ScheduleAdminPage";
import ExamsPage from "./exams/ExamsPage";
import RoomsPage from "./rooms/RoomsPage";
import TeacherAbsencesPage from "./pages/TeacherAbsencesPage";
import ReportsPage from "./reports/ReportsPage";
import DepartmentSettingsPage from "./pages/DepartmentSettingsPage";
import DebtChoicesPage from "./pages/DebtChoicesPage";
import { SCHEDULE_ROUTES, scheduleRoutesFor } from "./routes.js";
import "./schedule.css";

export { SCHEDULE_ROUTES };

/**
 * Espace M1 (emploi du temps) branche sur la coquille commune.
 *
 * Les pages M1 recoivent un « profil » `{ user, roles }` : on y place le role
 * actif choisi dans la barre (meme logique que la navigation). Ce filtrage
 * n'est qu'un confort d'affichage : chaque action est revérifiee par le
 * serveur avec toutes les attributions P1 du compte (portee comprise).
 */

function useScheduleProfile() {
  const { user, activeRole } = useAuth();
  return useMemo(
    () => ({
      user: { id: user?.id ?? null, is_superuser: Boolean(user?.is_superuser), matricule: user?.matricule },
      roles: activeRole ? [activeRole] : [],
    }),
    [user, activeRole],
  );
}

function ScheduleTabs() {
  const { activeRole } = useAuth();
  const tabs = scheduleRoutesFor(activeRole);
  if (tabs.length < 2) return null;
  return (
    <nav aria-label="Emploi du temps" className="tabs no-print relative flex flex-wrap gap-1.5">
      {tabs.map((tab) => (
        <NavLink
          key={tab.to}
          to={tab.to}
          end={tab.end}
          className={({ isActive }) =>
            [
              "press-scale inline-flex items-center rounded-control px-3 py-1.5 text-xs font-medium transition-colors",
              isActive ? "bg-white text-brand-800" : "bg-white/10 text-brand-100/85 hover:bg-white/18 hover:text-white",
            ].join(" ")
          }
        >
          {tab.label}
        </NavLink>
      ))}
    </nav>
  );
}

function Space({ title, children }) {
  return (
    <div className="flex w-full flex-col gap-4">
      <header className="hero-banner flex flex-col gap-3 rounded-card px-4 py-5 sm:px-6">
        <h1 className="relative text-xl font-bold tracking-tight text-white">{title}</h1>
        <ScheduleTabs />
      </header>
      {children}
    </div>
  );
}

export function TimetableRoute() {
  const profile = useScheduleProfile();
  return (
    <Space title="Emploi du temps">
      <TimetablePage profile={profile} />
    </Space>
  );
}

export function PlanningRoute() {
  const profile = useScheduleProfile();
  return (
    <Space title="Planification de l'emploi du temps">
      <ScheduleAdminPage profile={profile} />
    </Space>
  );
}

export function ExamsRoute() {
  const profile = useScheduleProfile();
  return (
    <Space title="Examens (EMD)">
      <ExamsPage profile={profile} />
    </Space>
  );
}

export function RoomsRoute() {
  const profile = useScheduleProfile();
  return (
    <Space title="Salles">
      <RoomsPage profile={profile} />
    </Space>
  );
}

export function TeacherAbsencesRoute() {
  const profile = useScheduleProfile();
  return (
    <Space title="Absences enseignants">
      <TeacherAbsencesPage profile={profile} />
    </Space>
  );
}

export function ReportsRoute() {
  const profile = useScheduleProfile();
  return (
    <Space title="Rapports et éditions">
      <ReportsPage profile={profile} />
    </Space>
  );
}

export function DepartmentSettingsRoute() {
  const profile = useScheduleProfile();
  return (
    <Space title="Paramétrage du département">
      <DepartmentSettingsPage profile={profile} />
    </Space>
  );
}

export function DebtChoicesRoute() {
  return (
    <Space title="Mes modules en dette">
      <DebtChoicesPage />
    </Space>
  );
}
