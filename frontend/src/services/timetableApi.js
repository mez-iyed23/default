/**
 * Client du module P2 / M1 — emploi du temps.
 *
 * Routes backend : `/api/v1/edt/...` (et référentiels P1 `/api/v1/modules/`).
 * Repli automatique sur `p2MockService` si `VITE_DEMO_MODE=true` ou si le
 * backend / les routes P2 répondent 404 / 501 / 502 / 503 / 504 / erreur réseau.
 * Les erreurs métier réelles (400, 401, 403, 409 conflit, 423 verrouillé) ne
 * sont jamais masquées.
 */
import { p2MockService } from "../mocks/p2MockData";
import { api } from "./api";

const MODE_DEMO = String(import.meta.env.VITE_DEMO_MODE ?? "auto")
  .trim()
  .toLowerCase();

const MODE_DEMO_AUTORISE = MODE_DEMO !== "false";
const MODE_DEMO_HORS_LIGNE = MODE_DEMO === "true";
const STATUTS_REPLI = new Set([0, 404, 405, 501, 502, 503, 504]);

let sourceActuelle = MODE_DEMO_HORS_LIGNE ? "demo" : "live";

export function sourceDonneesEdt() {
  return sourceActuelle;
}

async function avecRepliP2(appelLive, appelMock) {
  if (MODE_DEMO_HORS_LIGNE) {
    sourceActuelle = "demo";
    return appelMock();
  }
  try {
    const resultat = await appelLive();
    sourceActuelle = "live";
    return resultat;
  } catch (erreur) {
    if (MODE_DEMO_AUTORISE && STATUTS_REPLI.has(erreur?.status ?? 0)) {
      sourceActuelle = "demo";
      return appelMock();
    }
    throw erreur;
  }
}

export function listerSemestres() {
  return avecRepliP2(
    () => api.get("/edt/semestres/"),
    () => p2MockService.listerSemestres(),
  );
}

export function listerCreneaux() {
  return avecRepliP2(
    () => api.get("/edt/creneaux/"),
    () => p2MockService.listerCreneaux(),
  );
}

export function listerSalles({ statut } = {}) {
  return avecRepliP2(
    () => api.get("/edt/salles/", { query: { statut } }),
    () => p2MockService.listerSalles({ statut }),
  );
}

export function listerModulesEdt() {
  return avecRepliP2(
    async () => {
      const donnees = await api.get("/modules/");
      const liste = Array.isArray(donnees) ? donnees : donnees?.results ?? [];
      return liste.map((m) => ({
        id: m.id,
        code: m.code,
        nom: m.name ?? m.nom ?? m.code,
      }));
    },
    () => p2MockService.listerModules(),
  );
}

export function listerGroupesEdt() {
  return avecRepliP2(
    async () => {
      const donnees = await api.get("/groupes/");
      const liste = Array.isArray(donnees) ? donnees : donnees?.results ?? [];
      return liste.map((g) => ({
        id: g.id,
        nom: g.nom ?? g.name,
        module: g.module,
        libelle: g.nom ?? `Groupe #${g.id}`,
      }));
    },
    () => p2MockService.listerGroupes(),
  );
}

export function listerEnseignantsEdt() {
  return avecRepliP2(
    async () => {
      const donnees = await api.get("/auth/users/");
      const liste = Array.isArray(donnees) ? donnees : donnees?.results ?? [];
      const enseignants = liste
        .filter((u) => {
          const matricule = String(u.matricule || "").toUpperCase();
          const roles = Array.isArray(u.roles) ? u.roles : [];
          return matricule.startsWith("ENS-") || roles.includes("A2");
        })
        .map((u) => ({
          id: u.id,
          matricule: u.matricule,
          nom: u.nom_complet || u.full_name || `${u.first_name ?? ""} ${u.last_name ?? ""}`.trim() || u.matricule,
        }));
      return enseignants.length ? enseignants : p2MockService.listerEnseignants();
    },
    () => p2MockService.listerEnseignants(),
  );
}

export function listerSeances({ semestre, semaine, groupe, module, enseignant, type } = {}) {
  return avecRepliP2(
    () =>
      api.get("/edt/seances/", {
        query: { semestre, semaine, groupe, module, enseignant, type },
      }),
    () => p2MockService.listerSeances({ semestre, semaine, groupe, module, enseignant, type }),
  );
}

export function creerSeance(donnees) {
  return avecRepliP2(
    () => api.post("/edt/seances/", donnees),
    () => p2MockService.creerSeance(donnees),
  );
}

export function modifierSeance(id, donnees) {
  return avecRepliP2(
    () => api.patch(`/edt/seances/${id}/`, donnees),
    () => p2MockService.modifierSeance(id, donnees),
  );
}

export function supprimerSeance(id) {
  return avecRepliP2(
    () => api.delete(`/edt/seances/${id}/`),
    () => p2MockService.supprimerSeance(id),
  );
}

export function obtenirEmploiDuTemps({ semestre } = {}) {
  return avecRepliP2(
    () => api.get("/edt/emploi-du-temps/", { query: { semestre } }),
    () => p2MockService.obtenirEmploiDuTemps({ semestre }),
  );
}

export function listerConflits({ semestre } = {}) {
  return avecRepliP2(
    () => api.get("/edt/emploi-du-temps/conflits/", { query: { semestre } }),
    () => p2MockService.listerConflits({ semestre }),
  );
}

export function listerDemandes() {
  return avecRepliP2(
    () => api.get("/edt/demandes/"),
    () => p2MockService.listerDemandes(),
  );
}

export function creerDemande(donnees, acteurNom) {
  return avecRepliP2(
    () => api.post("/edt/demandes/", donnees),
    () => p2MockService.creerDemande(donnees, acteurNom),
  );
}

export function deciderDemande(demandeId, corps) {
  return avecRepliP2(
    () => api.post(`/edt/demandes/${demandeId}/decision/`, corps),
    () => p2MockService.deciderDemande(demandeId, corps),
  );
}

export function validerEmploiDuTemps({ semestre } = {}) {
  return avecRepliP2(
    () => api.post("/edt/emploi-du-temps/valider/", { semestre }),
    () => p2MockService.validerEmploiDuTemps({ semestre }),
  );
}

export function publierEmploiDuTemps({ semestre } = {}) {
  return avecRepliP2(
    () => api.post("/edt/emploi-du-temps/publier/", { semestre }),
    () => p2MockService.publierEmploiDuTemps({ semestre }),
  );
}

export function listerJournalEdt() {
  return avecRepliP2(
    () => api.get("/edt/emploi-du-temps/journal/"),
    () => p2MockService.listerJournal(),
  );
}

export function verifierDisponibiliteR13(code, { creneau } = {}) {
  return avecRepliP2(
    () =>
      api.get(`/edt/mock/r13/salles/${encodeURIComponent(code)}/disponibilite/`, {
        query: { creneau },
      }),
    () => p2MockService.verifierDisponibiliteR13(code),
  );
}
