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
  N1: { code: "N1", label: "Chef de département", description: "Gestion EDT, validation des justificatifs" },
  N2: { code: "N2", label: "Doyen", description: "Pilotage, exclusions et consultation" },
  N3: { code: "N3", label: "Scolarité / Rectorat", description: "Supervision globale" },
};

export const ROLE_CODES = Object.keys(ROLES);
export const ALL_ROLES = [...ROLE_CODES];

export function roleLabel(code) {
  return ROLES[code]?.label ?? code ?? "—";
}

const ACTIVE_ROLE_STORAGE_KEY = "p4.activeRole";
const DEMO_USER_STORAGE_KEY = "p4.demoUser";

/** Comptes de démonstration alignés sur `seed_demo.py`. */
export const DEMO_USERS = {
  direction: {
    matricule: "DEMO-0001",
    full_name: "Yasmine Belkacem",
    email: "yasmine.belkacem@example.com",
    departement: "Génie logiciel",
    specialite: "GL",
    niveau: "L3",
    groupe: "Tous les groupes",
    roles: ["A1", "A2", "A3", "N1", "N2", "N3"],
  },
  "ETU-2026-014": {
    matricule: "ETU-2026-014",
    full_name: "Lina Haddad",
    email: "lina.haddad@example.com",
    departement: "Génie logiciel",
    specialite: "Licence GL",
    niveau: "L3",
    groupe: "Groupe 1 (GL301)",
    roles: ["A1"],
  },
  "ETU-2026-015": {
    matricule: "ETU-2026-015",
    full_name: "Karim Bensalem",
    email: "karim.bensalem@example.com",
    departement: "Génie logiciel",
    specialite: "Licence GL",
    niveau: "L3",
    groupe: "Groupe 1 (GL301)",
    roles: ["A1"],
  },
  "ETU-2026-021": {
    matricule: "ETU-2026-021",
    full_name: "Sami Bouzid",
    email: "sami.bouzid@example.com",
    departement: "Génie logiciel",
    specialite: "Licence GL",
    niveau: "L3",
    groupe: "Groupe 1 (GL301)",
    roles: ["A1"],
  },
  "ETU-2026-099": {
    matricule: "ETU-2026-099",
    full_name: "Ines Ferhat",
    email: "ines.ferhat@example.com",
    departement: "Génie logiciel",
    specialite: "Licence GL",
    niveau: "L3",
    groupe: "Groupe 2 (GL302)",
    roles: ["A1"],
  },
  "ENS-0042": {
    matricule: "ENS-0042",
    full_name: "Amine Cherif",
    email: "amine.cherif@example.com",
    departement: "Génie logiciel",
    specialite: "GL301 / GL302",
    niveau: "L3",
    groupe: "Enseignant responsable",
    roles: ["A2"],
  },
  "A3-LOGISTIQUE": {
    matricule: "A3-LOGISTIQUE",
    full_name: "Houda Mansouri",
    email: "a3@example.com",
    departement: "Scolarité & Logistique",
    specialite: "FST",
    niveau: "—",
    groupe: "Support",
    roles: ["A3"],
  },
  "N1-DEPARTEMENT": {
    matricule: "N1-DEPARTEMENT",
    full_name: "Amina Trabelsi",
    email: "n1@example.com",
    departement: "Génie logiciel",
    specialite: "Département GL",
    niveau: "L1–M2",
    groupe: "Chef de département",
    roles: ["N1"],
  },
  "N2-FACULTE": {
    matricule: "N2-FACULTE",
    full_name: "Rachid Amrani",
    email: "n2@example.com",
    departement: "Faculté des Sciences et Technologies",
    specialite: "FST",
    niveau: "—",
    groupe: "Décanat",
    roles: ["N2"],
  },
  "N3-RECTORAT": {
    matricule: "N3-RECTORAT",
    full_name: "Farid Benali",
    email: "n3@example.com",
    departement: "Rectorat",
    specialite: "Université",
    niveau: "—",
    groupe: "Direction générale",
    roles: ["N3"],
  },
};

function trouverDemoParMatricule(matricule) {
  const cle = String(matricule ?? "").trim().toUpperCase();
  if (!cle) return DEMO_USERS.direction;
  if (DEMO_USERS[cle]) return DEMO_USERS[cle];
  if (cle === "ETUDIANT") return DEMO_USERS["ETU-2026-014"];
  if (cle === "ENSEIGNANT") return DEMO_USERS["ENS-0042"];
  return DEMO_USERS.direction;
}

/**
 * Par défaut (`false`), seul le backend P1 fait foi : une erreur d'API n'est
 * jamais remplacée par un profil de démonstration. La démonstration officielle
 * (kit CDC §7) se fait donc toujours sur les données réelles.
 * `true` = aperçu hors ligne, `auto` = repli seulement si l'API est injoignable.
 */
const MODE_DEMO_CONFIGURE = String(import.meta.env.VITE_DEMO_MODE ?? "false")
  .trim()
  .toLowerCase();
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
    // Identifiant P1 : les pages M1 s'en servent pour reconnaitre « mes »
    // seances et demandes (le serveur reste seul juge des droits).
    id: source.id ?? null,
    is_superuser: Boolean(source.is_superuser),
    matricule: String(source.matricule ?? source.username ?? source.id ?? "—"),
    full_name: nomComplet,
    email: source.email ?? "",
    roles,
    departement: source.departement ?? source.department ?? "",
    specialite: source.specialite ?? source.specialty ?? "",
    niveau: source.niveau ?? source.level ?? "",
    groupe: source.groupe ?? source.group_label ?? "",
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

function lireDemoMemorise(defaut) {
  try {
    const cle = window.localStorage.getItem(DEMO_USER_STORAGE_KEY);
    if (cle && DEMO_USERS[cle]) return DEMO_USERS[cle];
  } catch {
    /* ignore */
  }
  return DEMO_USERS[defaut] ?? DEMO_USERS.direction;
}

function memoriserDemo(matricule) {
  try {
    if (matricule) window.localStorage.setItem(DEMO_USER_STORAGE_KEY, matricule);
    else window.localStorage.removeItem(DEMO_USER_STORAGE_KEY);
  } catch {
    /* ignore */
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
    const roleChoisi = roleInitial(normalise);
    memoriserRole(roleChoisi);
    setUser(normalise);
    setActiveRole(roleChoisi);
    setMode(source);
    setStatus(normalise.roles.length > 0 ? "authenticated" : "anonymous");
    setError(null);
    return normalise;
  }, []);

  const appliquerDemo = useCallback(
    (matricule) => {
      const compte = matricule
        ? trouverDemoParMatricule(matricule)
        : lireDemoMemorise(demoUser);
      memoriserDemo(compte.matricule);
      appliquerUtilisateur(compte, "demo");
    },
    [appliquerUtilisateur, demoUser],
  );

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
        appliquerDemo(matricule);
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
        if (DEMO_MODE_ACTIF && !erreur?.status) {
          appliquerDemo(matricule);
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
      memoriserDemo(null);
      setUser(null);
      setActiveRole(null);
      setStatus("anonymous");
      setMode("session");
    }
  }, []);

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
