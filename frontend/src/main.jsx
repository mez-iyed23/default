import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  StudentJustificationsPage,
  DepartmentReviewPage,
  StudentScanPage,
  QrSessionPanel,
  AttendanceReportsPage,
  ExclusionWorkflowPage,
} from "./attendance";
import "./styles.css";

const pages = [
  ["scan", "Scanner QR", <StudentScanPage />],
  ["qr", "QR enseignant", <QrSessionPanel sessionId={null} />],
  ["student", "Justificatifs etudiant", <StudentJustificationsPage />],
  ["department", "Revue departement", <DepartmentReviewPage />],
  ["reports", "Rapports", <AttendanceReportsPage />],
  ["exclusions", "Exclusions", <ExclusionWorkflowPage />],
];

function App() {
  const [active, setActive] = useState("scan");
  const current = pages.find(([key]) => key === active)?.[2];

  return (
    <div className="app-shell">
      <header className="app-header">
        <strong>R2 Pedagogie</strong>
        <span>Gestion des presences</span>
      </header>
      <nav className="app-nav" aria-label="Modules">
        {pages.map(([key, label]) => (
          <button
            type="button"
            key={key}
            className={active === key ? "active" : ""}
            onClick={() => setActive(key)}
          >
            {label}
          </button>
        ))}
      </nav>
      <main className="app-main">{current}</main>
    </div>
  );
}

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
