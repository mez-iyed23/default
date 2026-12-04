/**
 * Client du module M1 — emploi du temps.
 *
 * Toutes les routes sont montées sous `/api/v1/edt/` par le backend unifié.
 */
import { api } from "./api";

export function listerSemestres() {
  return api.get("/edt/semestres/");
}

export function listerCreneaux() {
  return api.get("/edt/creneaux/");
}

export function listerSalles() {
  return api.get("/edt/salles/");
}

export function listerSeances({ semestre, semaine, groupe, module, enseignant } = {}) {
  return api.get("/edt/seances/", {
    query: { semestre, semaine, groupe, module, enseignant },
  });
}

export function obtenirEmploiDuTemps({ semestre } = {}) {
  return api.get("/edt/emploi-du-temps/", { query: { semestre } });
}

export function listerConflits({ semestre } = {}) {
  return api.get("/edt/emploi-du-temps/conflits/", { query: { semestre } });
}

export function listerDemandes() {
  return api.get("/edt/demandes/");
}

export function validerEmploiDuTemps({ semestre } = {}) {
  return api.post("/edt/emploi-du-temps/valider/", { semestre });
}

export function publierEmploiDuTemps({ semestre } = {}) {
  return api.post("/edt/emploi-du-temps/publier/", { semestre });
}
