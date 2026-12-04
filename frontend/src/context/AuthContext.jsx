import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { api } from "../services/api";

/**
 * Contexte d'authentification partagé (P1 → P2/P3/M1/M2/M3).
 *
 * Le backend reste l'unique source d'autorisation : `switchActiveRole` ne fait
 * que choisir, parmi les rôles réellement accordés à l'utilisateur, celui dont
 * l'interface affiche les espaces. Un rôle non accordé est refusé côté client
 * et, de toute façon, refusé par l'API (403).
 */

export const ROLES = {
  A1: { code: "A1", label: "Étudiant", description: "Consultation des ressources et présences" },
  A2: { code: "A2", label: "Enseignant", description: "Dépôt de ressources, présences, QR" },
  A3: { code: "A3", label: "Administration", description: "Emploi du temps et scolarité" },
  N1: { code: "N1", label: "Chef de département", description: "Validation des justifications" },
  N2: { code: "N2", label: "Doyen", description: "Pilotage et consultation" },
  N3: { code: "N3", label: "Scolarité", description: "Ressources et emploi du temps" },
};

export const ROLE_CODES = Object.keys(ROLES);
export const ALL_ROLES = [...ROLE_CODES];

export function roleLabel(code) {
  return ROLES[code]?.label ?? code ?? "—";
}

const ACTIVE_ROLE_STORAGE_KEY = "p4.activeRole";

/** Comptes de démonstration : aucun serveur d'auth requis. */
export const DEMO_USERS = {
  direction: {
    matricule: "DEMO-0001",
    full_name: "Yasmine Belkacem",
    email: "yasmine.belkacem@example.com",
    roles: ["A1", "A2", "A3", "N1", "N2", "N3"],
  },
  etudiant: {
    matricule: "ETU-2026-014",
    full_name: "Lina Haddad",
    email: "lina.haddad@example.com",
    roles: ["A1"],
  },
  enseignant: {
    matricule: "ENS-0042",
    full_name: "Amine Cherif",
    email: "amine.cherif@example.com",
    roles: ["A2"],
  },
};

const MODE_DEMO_CONFIGURE = String(import.meta.env.VITE_DEMO_MODE ?? "auto")
  .trim()
  .toLowerCase();
/** `false` désactive tout repli : seul le backend P1 fait foi. */
const DEMO_MODE_ACTIF = MODE_DEMO_CONFIGURE !== "false";
/** `true` : aperçu hors ligne, aucun appel réseau (pas d'erreur console). */
const DEMO_HORS_LIGNE = MODE_DEMO_CONFIGURE === "true";
const AUTH_ME_PATH = import.meta.env.VITE_AUTH_ME_PATH || "/auth/me/";
const AUTH_LOGIN_PATH = import.meta.env.VITE_AUTH_LOGIN_PATH || "/auth/login/";
const AUTH_LOGOUT_PATH = import.meta.env.VITE_AUTH_LOGOUT_PATH || "/auth/logout/";

const AuthContext = createContext(null);

function normaliserCodeRole(valeur) {
  return String(valeur ?? "").trim().toUpperCase();
}

/** Accepte ["A1"], [{ role: "A2" }] ou [{ code: "N1" }]. */
function normaliserRoles(brut) {
  const liste = Array.isArray(brut) ? brut : brut ? [brut] : [];
  const codes = liste
    .map((element) =>
      normaliserCodeRole(
        typeof element === "string"
          ? element
          : (element?.role ?? element?.code ?? element?.name),
      ),
    )
    .filter((code) => ROLE_CODES.includes(code));

  return [...new Set(codes)].sort(
    (a, b) => ROLE_CODES.indexOf(a) - ROLE_CODES.indexOf(b),
  );
}

/**
 * Tolere les differentes formes renvoyees par P1 :
 *   * `/auth/login/`  -> `{ token, user: {...} }` ;
 *   * `/auth/me/`     -> `{ user: {...}, roles: ["A2"], permissions: [...] }` ;
 *   * profil aplati   -> `{ matricule, roles: [...] }`.
 */
export function normaliserUtilisateur(profil = {}) {
  const source = profil.user ?? profil.utilisateur ?? profil;
  const roles = normaliserRoles(
    source.roles ??
      profil.roles ??
      source.role_codes ??
      source.role_assignments ??
      source.role ??
      [],
  );
  const nomComplet =
    source.full_name ||
    source.nom_complet ||
    [source.first_name, source.last_name].filter(Boolean).join(" ").trim() ||
    source.username ||
    "Utilisateur";

  return {
    matricule: String(source.matricule ?? source.username ?? source.id ?? "—"),
    full_name: nomComplet,
    email: source.email ?? "",
    roles,
    departement: source.departement ?? source.department ?? "",
    photo_url: source.photo_url ?? null,
  };
}

function roleInitial(utilisateur) {
  let memorise = null;
  try {
    memorise = window.localStorage.getItem(ACTIVE_ROLE_STORAGE_KEY);
  } catch {
    memorise = null;
  }
  if (memorise && utilisateur.roles.includes(memorise)) return memorise;
  return utilisateur.roles[0] ?? null;
}

function memoriserRole(role) {
  try {
    if (role) window.localStorage.setItem(ACTIVE_ROLE_STORAGE_KEY, role);
    else window.localStorage.removeItem(ACTIVE_ROLE_STORAGE_KEY);
  } catch {
    /* stockage indisponible : le rôle reste en mémoire. */
  }
}

export function AuthProvider({ children, demoUser = "direction" }) {
  const [user, setUser] = useState(null);
  const [activeRole, setActiveRole] = useState(null);
  const [status, setStatus] = useState("loading"); // loading | authenticated | anonymous
  const [mode, setMode] = useState(DEMO_MODE_ACTIF ? "demo" : "session");
  const [error, setError] = useState(null);

  const appliquerUtilisateur = useCallback((profil, source) => {
    const normalise = normaliserUtilisateur(profil);
    setUser(normalise);
    setActiveRole(roleInitial(normalise));
    setMode(source);
    setStatus(normalise.roles.length > 0 ? "authenticated" : "anonymous");
    setError(null);
    return normalise;
  }, []);

  const appliquerDemo = useCallback(() => {
    appliquerUtilisateur(DEMO_USERS[demoUser] ?? DEMO_USERS.direction, "demo");
  }, [appliquerUtilisateur, demoUser]);

  /* Chargement initial : vrai profil P1, sinon repli sur l'aperçu de démo. */
  useEffect(() => {
    let annule = false;

    (async () => {
      if (DEMO_HORS_LIGNE) {
        if (!annule) appliquerDemo();
        return;
      }

      try {
        const profil = await api.get(AUTH_ME_PATH);
        if (!annule) appliquerUtilisateur(profil, "session");
      } catch (erreur) {
        if (annule) return;
        // `status` absent = erreur réseau : le backend n'est pas joignable, on
        // bascule sur l'aperçu local. Un 401 signifie au contraire que l'API
        // répond : l'utilisateur n'est simplement pas connecté.
        if (DEMO_MODE_ACTIF && !erreur?.status) {
          appliquerDemo();
          setError("Aperçu local : API d'authentification injoignable.");
        } else {
          setUser(null);
          setActiveRole(null);
          setStatus("anonymous");
          setMode("session");
        }
      }
    })();

    return () => {
      annule = true;
    };
  }, [appliquerDemo, appliquerUtilisateur]);

  /** Ne bascule que vers un rôle réellement accordé par le backend. */
  const switchActiveRole = useCallback(
    (role) => {
      const code = normaliserCodeRole(role);
      if (!user || !user.roles.includes(code)) return false;
      setActiveRole(code);
      memoriserRole(code);
      return true;
    },
    [user],
  );

  const hasRole = useCallback(
    (role) => Boolean(user?.roles?.includes(normaliserCodeRole(role))),
    [user],
  );

  const login = useCallback(
    async ({ matricule, password } = {}) => {
      if (DEMO_HORS_LIGNE) {
        // Aperçu local : aucun mot de passe n'est vérifié ici (le backend le fait).
        appliquerDemo();
        return { demo: true };
      }

      try {
        const reponse = await api.post(AUTH_LOGIN_PATH, {
          matricule,
          password,
        });

        if (reponse?.token) api.setToken(reponse.token);

        const profil = reponse?.user ?? reponse?.utilisateur ?? null;
        if (profil) return appliquerUtilisateur(profil, "session");

        const complet = await api.get(AUTH_ME_PATH);
        return appliquerUtilisateur(complet, "session");
      } catch (erreur) {
        // Backend injoignable : repli sur l'aperçu local (mode `auto` seul).
        if (DEMO_MODE_ACTIF && !erreur?.status) {
          appliquerDemo();
          return { demo: true };
        }
        throw erreur;
      }
    },
    [appliquerDemo, appliquerUtilisateur],
  );

  const logout = useCallback(async () => {
    try {
      await api.post(AUTH_LOGOUT_PATH);
    } catch {
      /* la session a peut-être déjà expiré : on nettoie quand même. */
    } finally {
      api.clearToken();
      memoriserRole(null);
      setUser(null);
      setActiveRole(null);
      setStatus("anonymous");
      setMode("session");
    }
  }, [appliquerDemo]);

  const refreshUser = useCallback(async () => {
    const profil = await api.get(AUTH_ME_PATH);
    return appliquerUtilisateur(profil, mode === "demo" ? "demo" : "session");
  }, [appliquerUtilisateur, mode]);

  const value = useMemo(
    () => ({
      user,
      status,
      mode,
      error,
      activeRole,
      roles: user?.roles ?? [],
      isDemo: mode === "demo",
      isAuthenticated: Boolean(user),
      isLoading: status === "loading",
      switchActiveRole,
      hasRole,
      login,
      logout,
      refreshUser,
    }),
    [
      activeRole,
      error,
      hasRole,
      login,
      logout,
      mode,
      refreshUser,
      status,
      switchActiveRole,
      user,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const contexte = useContext(AuthContext);
  if (!contexte) {
    throw new Error("useAuth doit être utilisé à l'intérieur de <AuthProvider>.");
  }
  return contexte;
}

export default AuthContext;
