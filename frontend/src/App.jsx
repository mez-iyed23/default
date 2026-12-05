import { BrowserRouter, Route, Routes } from "react-router-dom";

import RoleGuard, { RequireAuth } from "./components/RoleGuard";
import { AuthProvider } from "./context/AuthContext";
import { ToastProvider } from "./design_system/Toast";
import { I18nProvider } from "./i18n/I18nProvider";
import MainLayout from "./layouts/MainLayout";
import DashboardPage from "./pages/DashboardPage";
import DesignSystemPage from "./pages/DesignSystemPage";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";
import ResourcesPage from "./pages/ResourcesPage";
import ResourceDetailPage from "./pages/ResourceDetailPage";
import ChargesPage from "./charges/ChargesPage";
import AttendancePage from "./pages/attendance/AttendancePage";
import AttendanceQrPage from "./pages/attendance/AttendanceQrPage";
import AttendanceReportsPage from "./pages/attendance/AttendanceReportsPage";
import AttendanceScanPage from "./pages/attendance/AttendanceScanPage";
import ExclusionsPage from "./pages/attendance/ExclusionsPage";
import JustificationsPage from "./pages/attendance/JustificationsPage";
import JustificationsReviewPage from "./pages/attendance/JustificationsReviewPage";
import {
  DebtChoicesRoute,
  DepartmentSettingsRoute,
  ExamsRoute,
  PlanningRoute,
  ReportsRoute,
  RoomsRoute,
  SCHEDULE_ROUTES,
  TeacherAbsencesRoute,
  TimetableRoute,
} from "./schedule/ScheduleSpace";

const TOUS_LES_ROLES = ["A1", "A2", "A3", "N1", "N2", "N3"];

export default function App() {
  return (
    <I18nProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="login" element={<LoginPage />} />

          <Route
            element={
              <RequireAuth>
                <MainLayout />
              </RequireAuth>
            }
          >
            <Route index element={<DashboardPage />} />

            {/* M0 — fiches de voeux et affectation des charges */}
            <Route
              path="charges"
              element={
                <RoleGuard roles={["A2", "N1", "N2", "N3"]}>
                  <ChargesPage />
                </RoleGuard>
              }
            />

            {/* M1 — emploi du temps (module unique /api/v1/schedule/) */}
            {[
              TimetableRoute,
              PlanningRoute,
              ExamsRoute,
              RoomsRoute,
              TeacherAbsencesRoute,
              ReportsRoute,
              DepartmentSettingsRoute,
              DebtChoicesRoute,
            ].map((Page, index) => {
              const route = SCHEDULE_ROUTES[index];
              return (
                <Route
                  key={route.to}
                  path={route.to.slice(1)}
                  element={
                    <RoleGuard roles={route.roles}>
                      <Page />
                    </RoleGuard>
                  }
                />
              );
            })}

            {/* M2 — présences (routes convenues) */}
            <Route
              path="attendance"
              element={
                <RoleGuard roles={["A2", "N1", "N2", "N3"]}>
                  <AttendancePage />
                </RoleGuard>
              }
            />
            <Route
              path="attendance/qr"
              element={
                <RoleGuard roles={["A2"]}>
                  <AttendanceQrPage />
                </RoleGuard>
              }
            />
            <Route
              path="attendance/qr/scan"
              element={
                <RoleGuard roles={["A1"]}>
                  <AttendanceScanPage />
                </RoleGuard>
              }
            />
            <Route
              path="attendance/justifications"
              element={
                <RoleGuard roles={["A1"]}>
                  <JustificationsPage />
                </RoleGuard>
              }
            />
            <Route
              path="attendance/justifications/review"
              element={
                <RoleGuard roles={["N1", "N2", "N3"]}>
                  <JustificationsReviewPage />
                </RoleGuard>
              }
            />
            <Route
              path="attendance/reports"
              element={
                <RoleGuard roles={["A2", "N1", "N2", "N3"]}>
                  <AttendanceReportsPage />
                </RoleGuard>
              }
            />
            <Route
              path="attendance/exclusions"
              element={
                <RoleGuard roles={["A2", "N1", "N2", "N3"]}>
                  <ExclusionsPage />
                </RoleGuard>
              }
            />

            {/* M3 — ressources pédagogiques (A3 exclu) */}
            <Route
              path="resources"
              element={
                <RoleGuard roles={["A1", "A2", "N1", "N2", "N3"]}>
                  <ResourcesPage />
                </RoleGuard>
              }
            />
            <Route
              path="resources/:id"
              element={
                <RoleGuard roles={["A1", "A2", "N1", "N2", "N3"]}>
                  <ResourceDetailPage />
                </RoleGuard>
              }
            />

            {/* Vue partagée du design system */}
            <Route
              path="design-system"
              element={
                <RoleGuard roles={TOUS_LES_ROLES}>
                  <DesignSystemPage />
                </RoleGuard>
              }
            />

            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </I18nProvider>
  );
}
