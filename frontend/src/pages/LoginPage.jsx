import { useState } from "react";
import { GraduationCap, LogIn, ShieldCheck } from "lucide-react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { Alert, Button } from "../design_system";
import { useAuth } from "../context/AuthContext";

/**
 * Connexion au socle P1 : `POST /api/v1/auth/login/` avec le matricule.
 *
 * En aperçu hors ligne (`VITE_DEMO_MODE=true`), le formulaire ouvre directement
 * le profil de démonstration ; sinon les identifiants sont réellement vérifiés
 * par Django et le jeton DRF est conservé par le client API.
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

  return (
    <div className="grid min-h-dvh place-items-center bg-canvas px-4 py-10 text-ink">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-md bg-brand-600 text-white">
            <GraduationCap aria-hidden="true" className="size-6" />
          </span>
          <div>
            <p className="text-sm font-semibold tracking-tight text-ink">
              Espace pédagogique
            </p>
            <p className="text-xs text-slate-500">R2 Pédagogie — socle P1</p>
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

          <p className="mt-5 flex items-start gap-2 border-t border-hairline pt-4 text-xs text-slate-500">
            <ShieldCheck aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-brand-600" />
            Les rôles (A1, A2, A3, N1, N2, N3) sont attribués par le backend : le
            client ne fait qu'afficher ceux qui sont accordés.
          </p>
        </div>

        <p className="mt-4 text-center text-xs text-slate-400">
          Jeu de démonstration : <code>python manage.py seed_demo</code> — mot de passe{" "}
          <code>demo12345</code>.
        </p>
      </div>
    </div>
  );
}
