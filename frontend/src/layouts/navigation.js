import {
  BarChart3,
  Building2,
  CalendarCog,
  CalendarDays,
  CalendarOff,
  ClipboardCheck,
  ClipboardList,
  FileCheck2,
  History,
  LayoutDashboard,
  Library,
  LineChart,
  QrCode,
  ScanLine,
  Settings,
  Shapes,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { ALL_ROLES } from "../context/AuthContext";

/**
 * Navigation partagée, filtrée par rôle actif.
 *
 * Les routes sont celles convenues entre M1, M2 et M3 :
 *   M1  → /emploi-du-temps (A1, A2, N1, N2, N3 — A3 n'a pas acces à M1)
 *         /emploi-du-temps/planification (N1, N2, N3)
 *         /emploi-du-temps/salles (A2, N1, N2, N3)
 *   M2  → /attendance/qr/scan, /attendance/justifications (A1)
 *         /attendance, /attendance/qr (A2)
 *         /attendance/justifications/review (N1)
 *   M3  → /resources (A1, A2, N1, N2, N3 — jamais A3)
 */
export const NAV_SECTIONS = [
  {
    id: "general",
    label: "Général",
    items: [
      {
        to: "/",
        label: "Vue d'ensemble",
        icon: LayoutDashboard,
        roles: ALL_ROLES,
        end: true,
      },
    ],
  },
  {
    id: "m0",
    label: "M0 · Charges d'enseignement",
    items: [
      {
        to: "/charges",
        label: "Voeux et charges",
        icon: ClipboardList,
        roles: ["A2", "N1", "N2", "N3"],
        description: "Fiches de voeux, affectations et equilibrage des charges",
        end: true,
      },
    ],
  },
  {
    id: "m1",
    label: "M1 · Emploi du temps",
    items: [
      {
        to: "/emploi-du-temps",
        label: "Emploi du temps",
        icon: CalendarDays,
        roles: ["A1", "A2", "N1", "N2", "N3"],
        description: "Semaine, semestre, export .ics et impression",
        end: true,
      },
      {
        to: "/emploi-du-temps/planification",
        label: "Planification",
        icon: CalendarCog,
        roles: ["N1", "N2", "N3"],
        description: "Séances, séries hebdomadaires et publication",
      },
      {
        to: "/emploi-du-temps/examens",
        label: "Examens (EMD)",
        icon: FileCheck2,
        roles: ["A1", "A2", "N1", "N2", "N3"],
        description: "Planification des EMD, conflits et PDF par spécialité",
      },
      {
        to: "/emploi-du-temps/salles",
        label: "Salles",
        icon: Building2,
        roles: ["A2", "N1", "N2", "N3"],
        description: "Disponibilité, maintenance et parc de salles",
      },
      {
        to: "/emploi-du-temps/absences",
        label: "Absences enseignants",
        icon: CalendarOff,
        roles: ["A2", "N1", "N2", "N3"],
        description: "Absences déclarées ou présumées et séances à rattraper",
      },
      {
        to: "/emploi-du-temps/rapports",
        label: "Rapports",
        icon: LineChart,
        roles: ["N1", "N2", "N3"],
        description: "Occupation des salles, séances et conflits du périmètre",
      },
      {
        to: "/emploi-du-temps/parametres",
        label: "Paramétrage",
        icon: Settings,
        roles: ["N1", "N2", "N3"],
        description: "Règles de planification du département",
      },
      {
        to: "/emploi-du-temps/dettes",
        label: "Mes modules en dette",
        icon: History,
        roles: ["A1"],
        description: "Choix de séance de rattrapage (RG-21)",
      },
    ],
  },
  {
    id: "m2",
    label: "M2 · Présences",
    items: [
      {
        to: "/attendance",
        label: "Faire l'appel",
        icon: ClipboardCheck,
        roles: ["A2", "N1", "N2", "N3"],
        description: "Présences de la séance en cours",
      },
      {
        to: "/attendance/qr",
        label: "Générer un QR",
        icon: QrCode,
        roles: ["A2"],
        description: "QR de pointage temporaire",
      },
      {
        to: "/attendance/qr/scan",
        label: "Scanner un QR",
        icon: ScanLine,
        roles: ["A1"],
        description: "Pointage par QR code",
      },
      {
        to: "/attendance/justifications",
        label: "Mes justifications",
        icon: FileCheck2,
        roles: ["A1"],
        description: "Déposer et suivre un justificatif",
      },
      {
        to: "/attendance/justifications/review",
        label: "Justifications à valider",
        icon: ShieldCheck,
        roles: ["N1", "N2", "N3"],
        description: "File de validation du département",
      },
      {
        to: "/attendance/reports",
        label: "Rapports d'assiduité",
        icon: BarChart3,
        roles: ["A2", "N1", "N2", "N3"],
        description: "Export CSV/PDF et suivi PROGRES",
      },
      {
        to: "/attendance/exclusions",
        label: "Exclusions d'examen",
        icon: ShieldAlert,
        roles: ["A2", "N1", "N2", "N3"],
        description: "Propositions N1 et décisions N2",
      },
    ],
  },
  {
    id: "m3",
    label: "M3 · Ressources pédagogiques",
    items: [
      {
        to: "/resources",
        label: "Ressources",
        icon: Library,
        roles: ["A1", "A2", "N1", "N2", "N3"],
        description: "Cours, TD, TP, annales et bibliographies",
      },
    ],
  },
  {
    id: "commun",
    label: "Commun",
    items: [
      {
        to: "/design-system",
        label: "Design system",
        icon: Shapes,
        roles: ALL_ROLES,
        description: "Composants partagés P2 / P3 / M1 / M2 / M3",
      },
    ],
  },
];

/** Sections ne contenant que les entrées visibles pour `activeRole`. */
export function navigationPourRole(activeRole) {
  return NAV_SECTIONS.map((section) => ({
    ...section,
    items: section.items.filter(
      (item) => !activeRole || item.roles.includes(activeRole),
    ),
  })).filter((section) => section.items.length > 0);
}

/** Un rôle peut-il voir la ressource M3 ? (A3 en est exclu.) */
export const PEUT_VOIR_RESSOURCES = ["A1", "A2", "N1", "N2", "N3"];

/**
 * Fil d'Ariane du chemin courant : section + entrée de navigation la plus
 * spécifique (ex. `/attendance/qr` prime sur `/attendance`).
 */
export function filArianePourChemin(pathname = "/") {
  const chemin = pathname.replace(/\/+$/, "") || "/";
  let meilleur = null;

  NAV_SECTIONS.forEach((section) => {
    section.items.forEach((item) => {
      const cible = item.to.replace(/\/+$/, "") || "/";
      const correspond = item.end
        ? chemin === cible
        : chemin === cible || chemin.startsWith(`${cible}/`);
      if (!correspond) return;
      if (!meilleur || cible.length > (meilleur.to.replace(/\/+$/, "") || "/").length) {
        meilleur = { ...item, section: section.label, sectionId: section.id };
      }
    });
  });

  return {
    section: meilleur?.section ?? "Espace pédagogique",
    sectionId: meilleur?.section ? meilleur.sectionId : null,
    label: meilleur?.label ?? "Page",
    to: meilleur?.to ?? null,
  };
}
