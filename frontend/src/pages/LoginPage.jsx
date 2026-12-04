import { useState } from "react";
import { GraduationCap, LogIn, Server, ShieldCheck } from "lucide-react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { Alert, Button } from "../design_system";
import { useAuth } from "../context/AuthContext";
import { getApiBaseUrl, getConfiguredServerUrl, setConfiguredServerUrl } from "../services/api";

const COMPTES_DEMO = [
  { role: "A1", matricule: "ETU-2026-014", label: "?tudiant (014)" },
  { role: "A1", matricule: "ETU-2026-015", label: "?tudiant seuil (015)" },
  { role: "A2", matricule: "ENS-0042", label: "Enseignant" },
  { role: "A3", matricule: "A3-LOGISTIQUE", label: "Support A3" },
  { role: "N1", matricule: "N1-DEPARTEMENT", label: "D?partement N1" },
  { role: "N2", matricule: "N2-FACULTE", label: "Facult? N2" },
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
  const [showServer, setShowServer] = useState(false);
  const [serverUrl, setServerUrl] = useState(() => getConfiguredServerUrl() || "");
  const [serverSaved, setServerSaved] = useState(false);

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

  function enregistrerServeur(event) {
    event.preventDefault();
    setConfiguredServerUrl(serverUrl);
    setServerSaved(true);
    window.setTimeout(() => setServerSaved(false), 2000);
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
              PUI ? R2 P?dagogie
            </p>
            <p className="text-xs text-slate-500">Espace p?dagogique unifi? ? socle P1</p>
          </div>
        </div>

        <div className="relative overflow-hidden rounded-card border border-hairline bg-white p-6 shadow-card sm:p-8">
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-brand-600" />

          <h1 className="text-xl font-semibold tracking-tight text-ink">Connexion</h1>
          <p className="mt-1 text-sm text-slate-500">
            Utilisez votre matricule et votre mot de passe.
          </p>

          {isDemo ? (
            <Alert tone="warning" title="Aper?u local" className="mt-4">
              L'API Django n'est pas joignable : la connexion ouvre le profil de
              d?monstration ({mode}). D?marrez le backend pour une authentification
              r?elle.
            </Alert>
          ) : null}

          {erreur ? (
            <Alert tone="error" title="Connexion refus?e" className="mt-4">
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
                placeholder="????????"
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

          <div className="mt-4 border-t border-hairline pt-4">
            <button
              type="button"
              onClick={() => setShowServer((v) => !v)}
              className="inline-flex items-center gap-2 text-xs font-medium text-slate-600 hover:text-brand-700"
            >
              <Server aria-hidden="true" className="size-3.5" />
              {showServer ? "Masquer" : "Configurer"} le serveur API (IP:Port)
            </button>
            {showServer ? (
              <form onSubmit={enregistrerServeur} className="mt-3 space-y-2">
                <label htmlFor="server-url" className="block text-[11px] font-medium text-slate-600">
                  Adresse du serveur Django (m?me base de donn?es que le site web)
                </label>
                <input
                  id="server-url"
                  type="url"
                  inputMode="url"
                  value={serverUrl}
                  onChange={(e) => { setServerUrl(e.target.value); setServerSaved(false); }}
                  placeholder="http://192.168.1.15:8000"
                  className="h-10 w-full rounded-md border border-hairline bg-white px-3 text-sm text-ink placeholder:text-slate-400 focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none"
                />
                <div className="flex items-center gap-2">
                  <Button type="submit" size="sm" variant="secondary">Enregistrer</Button>
                  {serverSaved ? <span className="text-[11px] text-emerald-700">Enregistr?. Reconnectez-vous.</span> : null}
                </div>
                <p className="text-[11px] leading-relaxed text-slate-500">
                  Laissez vide pour le mode par d?faut. Sur un vrai t?l?phone, indiquez l'IP Wi-Fi du PC
                  (ex. <span className="font-mono">http://192.168.1.15:8000</span>). ?mulateur Android :
                  <span className="font-mono"> http://10.0.2.2:8000</span>.
                  <br />API active : <span className="font-mono break-all">{getApiBaseUrl()}</span>
                </p>
              </form>
            ) : null}
          </div>

          <div className="mt-5 border-t border-hairline pt-4">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
              Comptes de d?monstration (mot de passe : demo12345)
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
            Les r?les (A1, A2, A3, N1, N2, N3) sont attribu?s par le backend : le
            client ne fait qu'afficher ceux qui sont accord?s.
          </p>
        </div>
      </div>
    </div>
  );
}
