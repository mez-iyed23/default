/**
 * Referentiels P1 partages (structure academique) : `/api/v1/modules/`.
 *
 * Repli sur les modules de demonstration uniquement en mode apercu
 * (`VITE_DEMO_MODE=true`, ou `auto` quand le backend est injoignable) ; une
 * erreur metier reelle (401, 403...) n'est jamais masquee.
 */
import { MODULES_DEMO } from "../mocks/p2MockData";
import { api } from "./api";

const MODE_DEMO = String(import.meta.env.VITE_DEMO_MODE ?? "auto").trim().toLowerCase();

export async function listerModules() {
  if (MODE_DEMO === "true") return MODULES_DEMO.map(({ id, code, nom }) => ({ id, code, nom }));
  try {
    const donnees = await api.get("/modules/", { query: { page_size: 200 } });
    const liste = Array.isArray(donnees) ? donnees : donnees?.results ?? [];
    return liste.map((module) => ({ id: module.id, code: module.code, nom: module.name ?? module.code }));
  } catch (erreur) {
    if (MODE_DEMO !== "false" && !erreur?.status) {
      return MODULES_DEMO.map(({ id, code, nom }) => ({ id, code, nom }));
    }
    throw erreur;
  }
}
