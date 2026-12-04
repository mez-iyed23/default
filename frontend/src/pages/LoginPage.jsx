import { useState } from "react";
import { GraduationCap, LogIn, ShieldCheck } from "lucide-react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { Alert, Button } from "../design_system";
import { useAuth } from "../context/AuthContext";

const COMPTES_DEMO = [
  { role: "A1", matricule: "ETU-2026-014", label: "Étudiant (014)" },
  { role: "A1", matricule: "ETU-2026-015", label: "Étudiant seuil (015)" },
  { role: "A2", matricule: "ENS-0042", label: "Enseignant" },
  { role: "A3", matricule: "A3-LOGISTIQUE", label: "Support A3" },
  { role: "N1", matricule: "N1-DEPARTEMENT", label: "Département N1" },
  { role: "N2", matricule: "N2-FACULTE", label: "Faculté N2" },
  { role: "N3", matricule: "N3-RECTORAT", label: "Rectorat N3" },
];

/**
 * Connexion au socle P1 : `POST /api/v1/auth/login/` avec le matricule.
 */
export default function LoginPage() {
  const { login, isAuthenticated, isLoading, isDemo, mode } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [matricule, setMatricule] = useState("");
  const [password, setPassword] = useState("");
  const [erreur, setErreur] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  const destination = location.state?.from ?? "/";

  if (!isLoading && isAuthenticated) {
    return <Navigate to={destination} replace />;
  }

  async function soumettre(event) {
    event.preventDefault();
    setErreur(null);
    setEnvoi(true);
    try {
      await login({ matricule: matricule.trim(), password });
      navigate(destination, { replace: true });
    } catch (error) {
      setErreur(
        error?.status === 401
          ? "Matricule ou mot de passe incorrect."
          : (error?.message ?? "Connexion impossible."),
      );
    } finally {
      setEnvoi(false);
    }
  }

  function preRemplir(compteMatricule) {
    setMatricule(compteMatricule);
    if (!password) setPassword("demo12345");
  }

  return (
    <div className="grid min-h-dvh place-items-center bg-canvas px-4 py-10 text-ink">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-md bg-brand-600 text-white">
            <GraduationCap aria-hidden="true" className="size-6" />
          </span>
          <div>
            <p className="text-sm font-semibold tracking-tight text-ink">
              PUI · R2 Pédagogie
            </p>
            <p className="text-xs text-slate-500">Espace pédagogique unifié — socle P1</p>
          </div>
        </div>

        <div className="relative overflow-hidden rounded-card border border-hairline bg-white p-6 shadow-card sm:p-8">
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-brand-600" />

          <h1 className="text-xl font-semibold tracking-tight text-ink">Connexion</h1>
          <p className="mt-1 text-sm text-slate-500">
            Utilisez votre matricule et votre mot de passe.
          </p>

          {isDemo ? (
            <Alert tone="warning" title="Aperçu local" className="mt-4">
              L'API Django n'est pas joignable : la connexion ouvre le profil de
              démonstration ({mode}). Démarrez le backend pour une authentification
              réelle.
            </Alert>
          ) : null}

          {erreur ? (
            <Alert tone="error" title="Connexion refusée" className="mt-4">
              {erreur}
            </Alert>
          ) : null}

          <form className="mt-5 space-y-4" onSubmit={soumettre}>
            <div>
              <label htmlFor="matricule" className="mb-1 block text-xs font-medium text-slate-600">
                Matricule
              </label>
              <input
                id="matricule"
                name="matricule"
                autoComplete="username"
                required
                value={matricule}
                onChange={(event) => setMatricule(event.target.value)}
                placeholder="ENS-0042"
                className="h-10 w-full rounded-md border border-hairline bg-white px-3 text-sm text-ink shadow-none transition placeholder:text-slate-400 focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="password" className="mb-1 block text-xs font-medium text-slate-600">
                Mot de passe
              </label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="••••••••"
                className="h-10 w-full rounded-md border border-hairline bg-white px-3 text-sm text-ink shadow-none transition placeholder:text-slate-400 focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none"
              />
            </div>

            <Button
              type="submit"
              fullWidth
              loading={envoi}
              leftIcon={<LogIn aria-hidden="true" className="size-4" />}
            >
              Se connecter
            </Button>
          </form>

          <div className="mt-5 border-t border-hairline pt-4">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
              Comptes de démonstration (mot de passe : demo12345)
            </p>
            <div className="flex flex-wrap gap-1.5">
              {COMPTES_DEMO.map((compte) => (
                <button
                  key={compte.matricule}
                  type="button"
                  onClick={() => preRemplir(compte.matricule)}
                  className="inline-flex items-center gap-1 rounded-md border border-hairline bg-canvas px-2 py-1 text-[11px] font-medium text-slate-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
                >
                  <span className="font-bold text-brand-700">{compte.role}</span>
                  <span>{compte.label}</span>
                </button>
              ))}
            </div>
          </div>

          <p className="mt-4 flex items-start gap-2 border-t border-hairline pt-4 text-xs text-slate-500">
            <ShieldCheck aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-brand-600" />
            Les rôles (A1, A2, A3, N1, N2, N3) sont attribués par le backend : le
            client ne fait qu'afficher ceux qui sont accordés.
          </p>
        </div>
      </div>
    </div>
  );
}
