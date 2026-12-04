/**
 * Routes de l'espace M1 et roles qui y accedent (affichage seulement : le
 * serveur revérifie chaque appel). A3 (support logistique) n'a pas acces a M1 :
 * `/api/v1/schedule/` lui repond 403.
 */
export const SCHEDULE_ROUTES = [
  { to: "/emploi-du-temps", label: "Emploi du temps", roles: ["A1", "A2", "N1", "N2", "N3"], end: true },
  { to: "/emploi-du-temps/planification", label: "Planification", roles: ["N1", "N2", "N3"] },
  { to: "/emploi-du-temps/salles", label: "Salles", roles: ["A2", "N1", "N2", "N3"] },
];

/** Routes M1 visibles pour le role actif (onglets de l'espace). */
export function scheduleRoutesFor(role) {
  return SCHEDULE_ROUTES.filter((route) => route.roles.includes(role));
}
