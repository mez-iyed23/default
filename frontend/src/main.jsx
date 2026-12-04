import React, { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  authApi,
  hasToken,
  UNAUTHORIZED_EVENT,
  StudentJustificationsPage,
  DepartmentReviewPage,
  StudentScanPage,
  TeacherSessionsPage,
  AttendanceReportsPage,
  ExclusionWorkflowPage,
} from "./attendance";
import { RoomsPage, ScheduleAdminPage, TimetablePage } from "./schedule";
import "./styles.css";

/**
 * Pages M1 (emploi du temps) et P3 (presences), avec les roles P1 autorises
 * (A1 etudiant, A2 enseignant, N1 departement, N2 faculte, N3 rectorat). Le
 * serveur reste la seule autorite : ce filtrage evite seulement d'afficher des
 * pages qui repondraient 403. ``render`` recoit le profil (``/auth/me/``).
 */
const PAGES = [
  {
    key: "timetable",
    label: "Emploi du temps",
    roles: ["A1", "A2", "N1", "N2", "N3"],
    render: (profile) => <TimetablePage profile={profile} />,
  },
  {
    key: "planning",
    label: "Planification",
    roles: ["N1", "N2", "N3"],
    render: (profile) => <ScheduleAdminPage profile={profile} />,
  },
  {
    key: "rooms",
    label: "Salles",
    roles: ["A2", "N1", "N2", "N3"],
    render: (profile) => <RoomsPage profile={profile} />,
  },
  { key: "scan", label: "Scanner QR", roles: ["A1"], render: () => <StudentScanPage /> },
  {
    key: "student",
    label: "Mes absences",
    roles: ["A1"],
    render: () => <StudentJustificationsPage />,
  },
  {
    key: "teacher",
    label: "Feuilles de presence",
    roles: ["A2", "N3"],
    render: () => <TeacherSessionsPage />,
  },
  {
    key: "department",
    label: "Revue des justificatifs",
    roles: ["N1", "N3"],
    render: () => <DepartmentReviewPage />,
  },
  {
    key: "reports",
    label: "Rapports",
    roles: ["A1", "A2", "N1", "N2", "N3"],
    render: () => <AttendanceReportsPage />,
  },
  {
    key: "exclusions",
    label: "Exclusions",
    roles: ["A2", "N1", "N2", "N3"],
    render: () => <ExclusionWorkflowPage />,
  },
];

function pagesFor(profile) {
  const roles = new Set(profile?.roles || []);
  // Superutilisateur Django (aucune attribution) : toutes les pages.
  if (!roles.size && profile?.user?.is_superuser) return PAGES;
  return PAGES.filter((page) => page.roles.some((role) => roles.has(role)));
}

function LoginForm({ onLoggedIn }) {
  const [matricule, setMatricule] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await authApi.login(matricule.trim(), password);
      setPassword("");
      onLoggedIn();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="login-card flex flex-col gap-3" onSubmit={submit}>
      <h1 className="text-lg font-semibold">Connexion</h1>
      {error ? (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
          {error}
        </p>
      ) : null}
      <label className="field">
        Matricule
        <input
          value={matricule}
          onChange={(event) => setMatricule(event.target.value)}
          autoComplete="username"
          required
        />
      </label>
      <label className="field">
        Mot de passe
        <input
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="current-password"
          required
        />
      </label>
      <button type="submit" className="btn-primary" disabled={busy}>
        {busy ? "Connexion..." : "Se connecter"}
      </button>
    </form>
  );
}

function App() {
  const [profile, setProfile] = useState(null);
  const [checking, setChecking] = useState(hasToken());
  const [active, setActive] = useState(null);

  const loadProfile = useCallback(async () => {
    setChecking(true);
    try {
      const me = await authApi.me();
      setProfile(me);
      setActive((current) => current || pagesFor(me)[0]?.key || null);
    } catch {
      setProfile(null);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    if (hasToken()) loadProfile();
  }, [loadProfile]);

  // Jeton expire ou revoque : retour a l'ecran de connexion.
  useEffect(() => {
    const onUnauthorized = () => {
      setProfile(null);
      setActive(null);
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, []);

  const logout = async () => {
    try {
      await authApi.logout();
    } catch {
      /* jeton deja invalide : la deconnexion locale suffit */
    }
    setProfile(null);
    setActive(null);
  };

  const pages = pagesFor(profile);
  const current = pages.find((page) => page.key === active) || pages[0];

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="flex flex-col">
          <strong>R2 Pedagogie</strong>
          <span>Emploi du temps et presences</span>
        </div>
        {profile ? (
          <div className="flex items-center gap-2">
            <span>{profile.user?.nom_complet || profile.user?.matricule}</span>
            <button type="button" onClick={logout}>
              Deconnexion
            </button>
          </div>
        ) : null}
      </header>

      {checking ? (
        <p className="p-4 text-center text-sm text-slate-500">Chargement...</p>
      ) : !profile ? (
        <LoginForm onLoggedIn={loadProfile} />
      ) : (
        <>
          <nav className="app-nav" aria-label="Modules">
            {pages.map((page) => (
              <button
                type="button"
                key={page.key}
                className={current?.key === page.key ? "active" : ""}
                onClick={() => setActive(page.key)}
              >
                {page.label}
              </button>
            ))}
          </nav>
          <main className="app-main">
            {current ? (
              <React.Fragment key={current.key}>{current.render(profile)}</React.Fragment>
            ) : (
              <p className="text-sm text-slate-500">
                Aucun role pedagogique n'est attribue a ce compte.
              </p>
            )}
          </main>
        </>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
