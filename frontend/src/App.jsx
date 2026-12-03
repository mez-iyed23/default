import { BrowserRouter, Route, Routes } from "react-router-dom";

import { AuthProvider } from "./context/AuthContext";
import MainLayout from "./layouts/MainLayout";
import DesignSystemPage from "./pages/DesignSystemPage";
import EmploiDuTempsPage from "./pages/EmploiDuTempsPage";
import NotFoundPage from "./pages/NotFoundPage";
import OverviewPage from "./pages/OverviewPage";
import ResourcesPage from "./pages/ResourcesPage";
import AttendancePage from "./pages/attendance/AttendancePage";
import AttendanceQrPage from "./pages/attendance/AttendanceQrPage";
import AttendanceScanPage from "./pages/attendance/AttendanceScanPage";
import JustificationsPage from "./pages/attendance/JustificationsPage";
import JustificationsReviewPage from "./pages/attendance/JustificationsReviewPage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<MainLayout />}>
            <Route index element={<OverviewPage />} />

            {/* M1 — emploi du temps */}
            <Route path="emploi-du-temps" element={<EmploiDuTempsPage />} />

            {/* M2 — présences (routes convenues) */}
            <Route path="attendance" element={<AttendancePage />} />
            <Route path="attendance/qr" element={<AttendanceQrPage />} />
            <Route path="attendance/qr/scan" element={<AttendanceScanPage />} />
            <Route
              path="attendance/justifications"
              element={<JustificationsPage />}
            />
            <Route
              path="attendance/justifications/review"
              element={<JustificationsReviewPage />}
            />

            {/* M3 — ressources pédagogiques */}
            <Route path="resources" element={<ResourcesPage />} />

            {/* Vue partagée du design system */}
            <Route path="design-system" element={<DesignSystemPage />} />

            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
