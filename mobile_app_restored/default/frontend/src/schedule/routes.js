/**
 * Routes de l'espace M1 et roles qui y accedent (affichage seulement : le
 * serveur revérifie chaque appel). A3 (support logistique) a un acces lecture
 * seule a l'emploi du temps et aux EMD, sans perimetre restreint (CDC §3 :
 * « A3 Personnel ATS : Consulte l'emploi du temps (support logistique) » ;
 * matrice RBAC : Emploi du temps et EMD = ◎ pour A3).
 */
export const SCHEDULE_ROUTES = [
  { to: "/emploi-du-temps", label: "Emploi du temps", roles: ["A1", "A2", "A3", "N1", "N2", "N3"], end: true },
  { to: "/emploi-du-temps/planification", label: "Planification", roles: ["N1", "N2", "N3"] },
  { to: "/emploi-du-temps/examens", label: "Examens (EMD)", roles: ["A1", "A2", "A3", "N1", "N2", "N3"] },
  { to: "/emploi-du-temps/salles", label: "Salles", roles: ["A2", "N1", "N2", "N3"] },
  { to: "/emploi-du-temps/absences", label: "Absences enseignants", roles: ["A2", "N1", "N2", "N3"] },
  { to: "/emploi-du-temps/rapports", label: "Rapports", roles: ["N1", "N2", "N3"] },
  { to: "/emploi-du-temps/parametres", label: "Parametrage", roles: ["N1", "N2", "N3"] },
  { to: "/emploi-du-temps/dettes", label: "Mes modules en dette", roles: ["A1"] },
];

/** Routes M1 visibles pour le role actif (onglets de l'espace). */
export function scheduleRoutesFor(role) {
  return SCHEDULE_ROUTES.filter((route) => route.roles.includes(role));
}
