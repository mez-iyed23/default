/**
 * Jeu de données de démonstration et moteur local P2 (Emploi du temps / M1)
 * ainsi que données de repli partagées (notifications & présences démo)
 * alignées sur `python manage.py seed_demo` (PUI · R2 Pédagogie).
 *
 * Utilisé automatiquement lorsque :
 *   - `VITE_DEMO_MODE=true` (mode aperçu hors ligne) ;
 *   - les endpoints P2 (`/edt/*`) sont absents ou renvoient 404 / 501 / 502 / 503 / 504 / erreur réseau.
 */

import { ApiError } from "../services/api";

const JOURS_LIBELLES = [
  "Dimanche",
  "Lundi",
  "Mardi",
  "Mercredi",
  "Jeudi",
  "Vendredi",
  "Samedi",
];

// Correspondance avec `timetable.models.Jour` (0 = Lundi .. 5 = Samedi)
const JOUR_BACKEND = [
  { id: 0, libelle: "Lundi" },
  { id: 1, libelle: "Mardi" },
  { id: 2, libelle: "Mercredi" },
  { id: 3, libelle: "Jeudi" },
  { id: 4, libelle: "Vendredi" },
  { id: 5, libelle: "Samedi" },
];

export const JOURS_EDT = JOUR_BACKEND;

const TYPES_SEANCE = {
  CM: "Cours magistral",
  TD: "Travaux dirigés",
  TP: "Travaux pratiques",
};

const STATUTS_SEANCE = {
  BROUILLON: "Brouillon",
  PUBLIEE: "Publiée",
  RATTRAPAGE: "Rattrapage",
};

const STATUTS_EDT = {
  BROUILLON: "Brouillon",
  VALIDEE: "Validé (N1)",
  PUBLIEE: "Publié",
};

const TYPES_DEMANDE = {
  ABSENCE: "Absence de l'enseignant",
  REMPLACEMENT: "Remplacement",
  RATTRAPAGE: "Séance de rattrapage",
};

const STATUTS_DEMANDE = {
  EN_ATTENTE: "En attente",
  ACCEPTEE: "Acceptée",
  REFUSEE: "Refusée",
};

function ilYA(heures) {
  return new Date(Date.now() - heures * 3_600_000).toISOString();
}

function jourDans(jours) {
  return new Date(Date.now() + jours * 86_400_000).toISOString().slice(0, 10);
}

function creerEtatInitialP2() {
  const semestres = [
    {
      id: 1,
      code: "S1",
      libelle: "Semestre 1 — 2026-2027",
      annee_universitaire: "2026-2027",
      date_debut: "2026-09-15",
      date_fin: "2027-01-31",
      statut_publication: "VALIDEE",
    },
    {
      id: 2,
      code: "S2",
      libelle: "Semestre 2 — 2026-2027",
      annee_universitaire: "2026-2027",
      date_debut: "2027-02-01",
      date_fin: "2027-06-30",
      statut_publication: "BROUILLON",
    },
  ];

  const creneaux = [
    { id: 1, ordre: 1, heure_debut: "08:30:00", heure_fin: "10:00:00", libelle: "08:30 – 10:00" },
    { id: 2, ordre: 2, heure_debut: "10:15:00", heure_fin: "11:45:00", libelle: "10:15 – 11:45" },
    { id: 3, ordre: 3, heure_debut: "13:30:00", heure_fin: "15:00:00", libelle: "13:30 – 15:00" },
    { id: 4, ordre: 4, heure_debut: "15:15:00", heure_fin: "16:45:00", libelle: "15:15 – 16:45" },
  ];

  const salles = [
    { id: 1, code: "AMPHI-B", batiment: "Bâtiment central", capacite: 180, equipement: "Projecteur, sonorisation", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 2, code: "AMPHI-C", batiment: "Bâtiment central", capacite: 150, equipement: "Projecteur", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 3, code: "S-101", batiment: "Bâtiment A", capacite: 40, equipement: "Tableau blanc", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 4, code: "S-204", batiment: "Bâtiment B", capacite: 35, equipement: "Projecteur", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 5, code: "S-205", batiment: "Bâtiment B", capacite: 35, equipement: "Projecteur", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 6, code: "S-310", batiment: "Bâtiment B", capacite: 30, equipement: "Tableau blanc", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 7, code: "S-311", batiment: "Bâtiment B", capacite: 30, equipement: "Tableau blanc", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 8, code: "LABO-1", batiment: "Bâtiment C", capacite: 24, equipement: "24 postes Linux", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 9, code: "LABO-3", batiment: "Bâtiment C", capacite: 24, equipement: "24 postes Docker/Git", statut: "DISPONIBLE", statut_libelle: "Disponible" },
    { id: 10, code: "SALLE-MNT", batiment: "Bâtiment D", capacite: 25, equipement: "En travaux (climatisation)", statut: "MAINTENANCE", statut_libelle: "En maintenance" },
  ];

  const modules = [
    { id: 1, code: "GL301", nom: "Architecture logicielle", credits: 6, niveau: "L3", departement: "GL" },
    { id: 2, code: "GL302", nom: "Bases de données avancées", credits: 6, niveau: "L3", departement: "GL" },
    { id: 3, code: "GL303", nom: "Génie logiciel", credits: 5, niveau: "L3", departement: "GL" },
    { id: 4, code: "GL304", nom: "Réseaux et protocoles", credits: 4, niveau: "L3", departement: "GL" },
    { id: 5, code: "GL305", nom: "Systèmes d'exploitation", credits: 5, niveau: "L3", departement: "GL" },
    { id: 6, code: "GL306", nom: "Intelligence artificielle", credits: 4, niveau: "L3", departement: "GL" },
  ];

  const groupes = [
    { id: 1, nom: "Groupe 1", module: 1, module_code: "GL301", libelle: "GL301 — Groupe 1" },
    { id: 2, nom: "Groupe 2", module: 2, module_code: "GL302", libelle: "GL302 — Groupe 2" },
  ];

  const enseignants = [
    { id: 42, matricule: "ENS-0042", nom: "Amine Cherif", departement: "Génie logiciel" },
    { id: 88, matricule: "ENS-0088", nom: "Meriem Khelifi", departement: "Génie logiciel" },
    { id: 104, matricule: "ENS-0104", nom: "Sofiane Mansour", departement: "Génie logiciel" },
  ];

  const emplois = {
    1: {
      id: 1,
      semestre: 1,
      semestre_code: "S1",
      semestre_libelle: "Semestre 1 — 2026-2027",
      statut: "VALIDEE",
      statut_libelle: "Validé (N1)",
      verrouille: false,
      valide_par_nom: "Amina Trabelsi",
      valide_le: ilYA(6),
      publie_par_nom: null,
      publie_le: null,
      created_at: ilYA(72),
    },
    2: {
      id: 2,
      semestre: 2,
      semestre_code: "S2",
      semestre_libelle: "Semestre 2 — 2026-2027",
      statut: "BROUILLON",
      statut_libelle: "Brouillon",
      verrouille: false,
      valide_par_nom: null,
      valide_le: null,
      publie_par_nom: null,
      publie_le: null,
      created_at: ilYA(48),
    },
  };

  // Séances initiales (S1 + S2) alignées avec `seed_demo.py` + `DashboardPage` (Dimanche..Jeudi)
  const seances = [
    {
      id: 1,
      semestre: 1,
      module: 1,
      type: "CM",
      groupe: null,
      enseignant: 42,
      salle: 1, // AMPHI-B
      jour: 0, // Lundi
      creneau: 1, // 08:30-10:00
      date_ponctuelle: null,
      statut: "PUBLIEE",
    },
    {
      id: 2,
      semestre: 1,
      module: 1,
      type: "TD",
      groupe: 1,
      enseignant: 42,
      salle: 4, // S-204
      jour: 1, // Mardi
      creneau: 2, // 10:15-11:45
      date_ponctuelle: null,
      statut: "PUBLIEE",
    },
    {
      id: 3,
      semestre: 1,
      module: 1,
      type: "TP",
      groupe: 1,
      enseignant: 42,
      salle: 9, // LABO-3
      jour: 3, // Jeudi
      creneau: 3, // 13:30-15:00
      date_ponctuelle: null,
      statut: "PUBLIEE",
    },
    {
      id: 4,
      semestre: 1,
      module: 2,
      type: "CM",
      groupe: null,
      enseignant: 42,
      salle: 2, // AMPHI-C
      jour: 2, // Mercredi
      creneau: 1, // 08:30-10:00
      date_ponctuelle: null,
      statut: "PUBLIEE",
    },
    {
      id: 5,
      semestre: 1,
      module: 2,
      type: "TD",
      groupe: 2,
      enseignant: 42,
      salle: 5, // S-205
      jour: 4, // Vendredi -> ou Jeudi 10:15
      creneau: 2,
      date_ponctuelle: null,
      statut: "PUBLIEE",
    },
    {
      id: 6,
      semestre: 1,
      module: 3,
      type: "CM",
      groupe: null,
      enseignant: 88,
      salle: 1, // AMPHI-B
      jour: 0, // Lundi
      creneau: 2, // 10:15-11:45
      date_ponctuelle: null,
      statut: "PUBLIEE",
    },
    {
      id: 7,
      semestre: 1,
      module: 4,
      type: "TP",
      groupe: 1,
      enseignant: 104,
      salle: 8, // LABO-1
      jour: 2, // Mercredi
      creneau: 3, // 13:30-15:00
      date_ponctuelle: null,
      statut: "PUBLIEE",
    },
    {
      id: 8,
      semestre: 1,
      module: 1,
      type: "TD",
      groupe: 1,
      enseignant: 42,
      salle: 3, // S-101
      jour: 3, // Jeudi
      creneau: 1, // 08:30-10:00
      date_ponctuelle: jourDans(4),
      statut: "RATTRAPAGE",
    },
    {
      id: 9,
      semestre: 2,
      module: 5,
      type: "CM",
      groupe: null,
      enseignant: 88,
      salle: 1,
      jour: 0,
      creneau: 1,
      date_ponctuelle: null,
      statut: "BROUILLON",
    },
    {
      id: 10,
      semestre: 2,
      module: 6,
      type: "TP",
      groupe: 1,
      enseignant: 104,
      salle: 8,
      jour: 1,
      creneau: 3,
      date_ponctuelle: null,
      statut: "BROUILLON",
    },
  ];

  const demandes = [
    {
      id: 1,
      seance: 2,
      demandeur: 42,
      demandeur_nom: "Amine Cherif",
      type: "RATTRAPAGE",
      motif: "Conférence nationale Génie Logiciel — proposition de rattrapage.",
      date_proposee: jourDans(6),
      creneau_propose: 4,
      salle_proposee: 4,
      statut: "EN_ATTENTE",
      decide_par_nom: null,
      decide_le: null,
      commentaire_decision: "",
      seance_creee: null,
      created_at: ilYA(5),
    },
    {
      id: 2,
      seance: 6,
      demandeur: 88,
      demandeur_nom: "Meriem Khelifi",
      type: "ABSENCE",
      motif: "Jury de soutenance Master 2 — salle de jury FST.",
      date_proposee: null,
      creneau_propose: null,
      salle_proposee: null,
      statut: "EN_ATTENTE",
      decide_par_nom: null,
      decide_le: null,
      commentaire_decision: "",
      seance_creee: null,
      created_at: ilYA(12),
    },
    {
      id: 3,
      seance: 7,
      demandeur: 104,
      demandeur_nom: "Sofiane Mansour",
      type: "REMPLACEMENT",
      motif: "Permutation TP Réseaux vers LABO-1.",
      date_proposee: jourDans(2),
      creneau_propose: 3,
      salle_proposee: 8,
      statut: "ACCEPTEE",
      decide_par_nom: "Amina Trabelsi",
      decide_le: ilYA(20),
      commentaire_decision: "Validé par le chef de département (N1).",
      seance_creee: null,
      created_at: ilYA(26),
    },
  ];

  const journal = [
    {
      id: 1,
      utilisateur_nom: "Amina Trabelsi",
      action: "VALIDATION",
      cible_type: "emploi_du_temps",
      cible_id: 1,
      details: { semestre: "S1", conflits: 0 },
      created_at: ilYA(6),
    },
    {
      id: 2,
      utilisateur_nom: "Amina Trabelsi",
      action: "ACCEPTATION_DEMANDE",
      cible_type: "demande_modification",
      cible_id: 3,
      details: { module: "GL304", type: "REMPLACEMENT" },
      created_at: ilYA(20),
    },
    {
      id: 3,
      utilisateur_nom: "Amina Trabelsi",
      action: "CREATION",
      cible_type: "seance",
      cible_id: 8,
      details: { module: "GL301", statut: "RATTRAPAGE" },
      created_at: ilYA(30),
    },
  ];

  return {
    semestres,
    creneaux,
    salles,
    modules,
    groupes,
    enseignants,
    emplois,
    seances,
    demandes,
    journal,
    nextSeanceId: 11,
    nextDemandeId: 4,
    nextJournalId: 4,
  };
}

let etatP2 = creerEtatInitialP2();

export function reinitialiserMockP2() {
  etatP2 = creerEtatInitialP2();
}

function hydrateSeance(brute) {
  const semestre = etatP2.semestres.find((item) => item.id === Number(brute.semestre));
  const module = etatP2.modules.find((item) => item.id === Number(brute.module));
  const groupe = brute.groupe
    ? etatP2.groupes.find((item) => item.id === Number(brute.groupe))
    : null;
  const enseignant = etatP2.enseignants.find((item) => item.id === Number(brute.enseignant));
  const salle = etatP2.salles.find((item) => item.id === Number(brute.salle));
  const creneau = etatP2.creneaux.find((item) => item.id === Number(brute.creneau));
  const emploi = etatP2.emplois[Number(brute.semestre)];
  const jourInfo = JOUR_BACKEND.find((j) => j.id === Number(brute.jour)) ?? {
    id: Number(brute.jour) || 0,
    libelle: JOURS_LIBELLES[(Number(brute.jour) + 1) % 7] || "Lundi",
  };

  return {
    ...brute,
    semestre_code: semestre?.code ?? "S1",
    module_code: module?.code ?? "GL301",
    module_nom: module?.nom ?? "Module",
    type_libelle: TYPES_SEANCE[brute.type] ?? brute.type,
    groupe_nom: groupe ? groupe.libelle : null,
    enseignant_nom: enseignant?.nom ?? "Amine Cherif",
    salle_code: salle?.code ?? "AMPHI-B",
    salle_batiment: salle?.batiment ?? "",
    creneau_ordre: creneau?.ordre ?? 1,
    heure_debut: creneau?.heure_debut ?? "08:30:00",
    heure_fin: creneau?.heure_fin ?? "10:00:00",
    jour_libelle: jourInfo.libelle,
    statut_libelle: STATUTS_SEANCE[brute.statut] ?? brute.statut,
    verrouillee: Boolean(emploi?.verrouille),
  };
}

function hydrateDemande(brute) {
  const seance = etatP2.seances.find((s) => s.id === Number(brute.seance));
  const seanceHydratee = seance ? hydrateSeance(seance) : null;
  const creneau = brute.creneau_propose
    ? etatP2.creneaux.find((c) => c.id === Number(brute.creneau_propose))
    : null;
  const salle = brute.salle_proposee
    ? etatP2.salles.find((s) => s.id === Number(brute.salle_proposee))
    : null;

  return {
    ...brute,
    seance_libelle: seanceHydratee
      ? `${seanceHydratee.module_code} ${seanceHydratee.type_libelle} — ${seanceHydratee.jour_libelle} ${String(seanceHydratee.heure_debut).slice(0, 5)}`
      : `Séance #${brute.seance}`,
    statut_libelle: STATUTS_DEMANDE[brute.statut] ?? brute.statut,
    type_libelle: TYPES_DEMANDE[brute.type] ?? brute.type,
    creneau_libelle: creneau?.libelle ?? null,
    salle_code: salle?.code ?? null,
  };
}

function detecterConflitsCandidat(candidat, exclureId = null) {
  const conflits = [];
  for (const autre of etatP2.seances) {
    if (Number(autre.semestre) !== Number(candidat.semestre)) continue;
    if (exclureId && Number(autre.id) === Number(exclureId)) continue;
    if (Number(autre.creneau) !== Number(candidat.creneau)) continue;

    const memeMoment =
      candidat.date_ponctuelle && autre.date_ponctuelle
        ? candidat.date_ponctuelle === autre.date_ponctuelle
        : Number(autre.jour) === Number(candidat.jour);

    if (!memeMoment) continue;

    const hydratee = hydrateSeance(autre);
    if (Number(autre.enseignant) === Number(candidat.enseignant)) {
      conflits.push({
        ressource: "enseignant",
        message: `Conflit d'enseignant : ${hydratee.enseignant_nom} déjà occupé sur ce créneau (${hydratee.module_code}).`,
        seance_id: autre.id,
        salle: hydratee.salle_code,
      });
    }
    if (Number(autre.salle) === Number(candidat.salle)) {
      conflits.push({
        ressource: "salle",
        message: `Conflit de salle : ${hydratee.salle_code} déjà occupée sur ce créneau (${hydratee.module_code}).`,
        seance_id: autre.id,
        salle: hydratee.salle_code,
      });
    }
    if (
      candidat.groupe &&
      autre.groupe &&
      Number(autre.groupe) === Number(candidat.groupe)
    ) {
      conflits.push({
        ressource: "groupe",
        message: `Conflit de groupe : ${hydratee.groupe_nom} déjà occupé sur ce créneau (${hydratee.module_code}).`,
        seance_id: autre.id,
        salle: hydratee.salle_code,
      });
    }
  }
  return conflits;
}

function conflitsSemestreLocal(semestreId) {
  const liste = etatP2.seances.filter((s) => Number(s.semestre) === Number(semestreId));
  const conflits = [];
  const vus = new Set();

  for (let i = 0; i < liste.length; i += 1) {
    for (let j = i + 1; j < liste.length; j += 1) {
      const a = liste[i];
      const b = liste[j];
      if (Number(a.creneau) !== Number(b.creneau)) continue;
      if (Number(a.jour) !== Number(b.jour)) continue;

      const ressources = [];
      if (Number(a.enseignant) === Number(b.enseignant)) ressources.push("enseignant");
      if (Number(a.salle) === Number(b.salle)) ressources.push("salle");
      if (a.groupe && b.groupe && Number(a.groupe) === Number(b.groupe)) ressources.push("groupe");

      for (const res of ressources) {
        const cle = `${res}-${Math.min(a.id, b.id)}-${Math.max(a.id, b.id)}`;
        if (vus.has(cle)) continue;
        vus.add(cle);
        const ha = hydrateSeance(a);
        const hb = hydrateSeance(b);
        conflits.push({
          ressource: res,
          message: `Conflit de ${res} entre « ${ha.module_code} » et « ${hb.module_code} ».`,
          seance_ids: [a.id, b.id],
          jour: ha.jour_libelle,
        });
      }
    }
  }
  return conflits;
}

function journaliserLocal(action, cibleType, cibleId, details = {}, utilisateur = "Amina Trabelsi") {
  etatP2.journal.unshift({
    id: etatP2.nextJournalId++,
    utilisateur_nom: utilisateur,
    action,
    cible_type: cibleType,
    cible_id: cibleId,
    details,
    created_at: new Date().toISOString(),
  });
}

function verifierR13Local(salleId) {
  const salle = etatP2.salles.find((s) => s.id === Number(salleId));
  if (!salle) {
    return { disponible: false, motif: "Salle inconnue du référentiel R13." };
  }
  if (salle.statut === "MAINTENANCE") {
    return {
      disponible: false,
      salle: salle.code,
      motif: `Salle ${salle.code} en maintenance (R13) : réservation refusée.`,
    };
  }
  return { disponible: true, salle: salle.code, motif: "" };
}

function construireEmploi(semestreId) {
  const id = Number(semestreId) || 1;
  const base = etatP2.emplois[id] ?? etatP2.emplois[1];
  const conflits = conflitsSemestreLocal(id);
  const nombreSeances = etatP2.seances.filter((s) => Number(s.semestre) === id).length;

  return {
    ...base,
    statut_libelle: STATUTS_EDT[base.statut] ?? base.statut,
    nombre_seances: nombreSeances,
    conflits,
    historique: [
      {
        etape: "BROUILLON",
        libelle: "Brouillon",
        horodatage: base.created_at,
        acteur: "Amina Trabelsi",
        fait: true,
      },
      {
        etape: "VALIDEE",
        libelle: "Validé & Publié",
        horodatage: base.publie_le || base.valide_le,
        acteur: base.publie_par_nom || base.valide_par_nom,
        fait: ["VALIDEE", "PUBLIEE"].includes(base.statut),
      },
      {
        etape: "VERROUILLE",
        libelle: "Verrouillé",
        horodatage: base.verrouille ? base.publie_le : null,
        acteur: base.verrouille ? base.publie_par_nom : null,
        fait: Boolean(base.verrouille),
      },
    ],
  };
}

export const p2MockService = {
  listerSemestres() {
    return etatP2.semestres.map((s) => ({
      ...s,
      statut_publication: etatP2.emplois[s.id]?.statut ?? s.statut_publication,
    }));
  },

  listerCreneaux() {
    return etatP2.creneaux.map((c) => ({ ...c }));
  },

  listerSalles({ statut } = {}) {
    return etatP2.salles
      .filter((s) => !statut || s.statut === String(statut).toUpperCase())
      .map((s) => ({ ...s }));
  },

  listerModules() {
    return etatP2.modules.map((m) => ({ ...m }));
  },

  listerGroupes() {
    return etatP2.groupes.map((g) => ({ ...g }));
  },

  listerEnseignants() {
    return etatP2.enseignants.map((e) => ({ ...e }));
  },

  listerSeances({ semestre, module, groupe, enseignant, type } = {}) {
    const semId = semestre ? Number(semestre) : 1;
    return etatP2.seances
      .filter((s) => Number(s.semestre) === semId)
      .filter((s) => !module || Number(s.module) === Number(module))
      .filter((s) => !groupe || Number(s.groupe) === Number(groupe))
      .filter((s) => !enseignant || Number(s.enseignant) === Number(enseignant))
      .filter((s) => !type || s.type === String(type).toUpperCase())
      .map(hydrateSeance)
      .sort((a, b) => a.jour - b.jour || a.creneau_ordre - b.creneau_ordre);
  },

  creerSeance(donnees) {
    const semId = Number(donnees.semestre) || 1;
    const emploi = etatP2.emplois[semId];
    if (emploi?.verrouille) {
      throw new ApiError("Emploi du temps publié et verrouillé : passez par une demande de modification.", {
        status: 423,
      });
    }

    const r13 = verifierR13Local(donnees.salle);
    if (!r13.disponible) {
      throw new ApiError(r13.motif, {
        status: 409,
        data: { detail: r13.motif, conflits: [{ ressource: "salle", message: r13.motif, salle: r13.salle }] },
      });
    }

    const candidat = {
      id: etatP2.nextSeanceId,
      semestre: semId,
      module: Number(donnees.module),
      type: donnees.type || "CM",
      groupe: donnees.groupe ? Number(donnees.groupe) : null,
      enseignant: Number(donnees.enseignant) || 42,
      salle: Number(donnees.salle),
      jour: Number(donnees.jour) || 0,
      creneau: Number(donnees.creneau) || 1,
      date_ponctuelle: donnees.date_ponctuelle || null,
      statut: "BROUILLON",
    };

    const conflits = detecterConflitsCandidat(candidat);
    if (conflits.length) {
      throw new ApiError(conflits[0].message, {
        status: 409,
        data: { detail: "Conflit détecté sur l'emploi du temps.", conflits },
      });
    }

    etatP2.nextSeanceId += 1;
    etatP2.seances.push(candidat);
    const hydratee = hydrateSeance(candidat);
    journaliserLocal("CREATION", "seance", candidat.id, {
      module: hydratee.module_code,
      salle: hydratee.salle_code,
    });
    return hydratee;
  },

  modifierSeance(id, donnees) {
    const existante = etatP2.seances.find((s) => s.id === Number(id));
    if (!existante) {
      throw new ApiError("Séance introuvable.", { status: 404 });
    }
    const emploi = etatP2.emplois[existante.semestre];
    if (emploi?.verrouille) {
      throw new ApiError("Emploi du temps verrouillé : modification directe impossible.", {
        status: 423,
      });
    }

    const candidat = { ...existante, ...donnees, id: existante.id };
    const r13 = verifierR13Local(candidat.salle);
    if (!r13.disponible) {
      throw new ApiError(r13.motif, {
        status: 409,
        data: { detail: r13.motif, conflits: [{ ressource: "salle", message: r13.motif }] },
      });
    }

    const conflits = detecterConflitsCandidat(candidat, existante.id);
    if (conflits.length) {
      throw new ApiError(conflits[0].message, {
        status: 409,
        data: { detail: "Conflit détecté sur l'emploi du temps.", conflits },
      });
    }

    Object.assign(existante, candidat);
    const hydratee = hydrateSeance(existante);
    journaliserLocal("MODIFICATION", "seance", existante.id, {
      module: hydratee.module_code,
      salle: hydratee.salle_code,
    });
    return hydratee;
  },

  supprimerSeance(id) {
    const index = etatP2.seances.findIndex((s) => s.id === Number(id));
    if (index === -1) {
      throw new ApiError("Séance introuvable.", { status: 404 });
    }
    const existante = etatP2.seances[index];
    const emploi = etatP2.emplois[existante.semestre];
    if (emploi?.verrouille) {
      throw new ApiError("Emploi du temps verrouillé : suppression impossible.", {
        status: 423,
      });
    }
    etatP2.seances.splice(index, 1);
    journaliserLocal("SUPPRESSION", "seance", existante.id);
    return null;
  },

  obtenirEmploiDuTemps({ semestre } = {}) {
    return construireEmploi(semestre || 1);
  },

  listerConflits({ semestre } = {}) {
    return conflitsSemestreLocal(semestre || 1);
  },

  validerEmploiDuTemps({ semestre } = {}) {
    const id = Number(semestre) || 1;
    const emploi = etatP2.emplois[id];
    if (!emploi) throw new ApiError("Semestre inconnu.", { status: 404 });
    if (emploi.verrouille) {
      throw new ApiError("Emploi du temps déjà verrouillé.", { status: 423 });
    }
    const conflits = conflitsSemestreLocal(id);
    if (conflits.length) {
      throw new ApiError("Validation impossible : des conflits subsistent.", {
        status: 409,
        data: { detail: "Validation impossible.", conflits },
      });
    }
    emploi.statut = "VALIDEE";
    emploi.valide_par_nom = "Amina Trabelsi";
    emploi.valide_le = new Date().toISOString();
    journaliserLocal("VALIDATION", "emploi_du_temps", id, { semestre: emploi.semestre_code });
    return construireEmploi(id);
  },

  publierEmploiDuTemps({ semestre } = {}) {
    const id = Number(semestre) || 1;
    const emploi = etatP2.emplois[id];
    if (!emploi) throw new ApiError("Semestre inconnu.", { status: 404 });
    if (emploi.statut !== "VALIDEE") {
      throw new ApiError("L'emploi du temps doit être validé (N1) avant publication.", {
        status: 400,
      });
    }
    emploi.statut = "PUBLIEE";
    emploi.verrouille = true;
    emploi.publie_par_nom = "Amina Trabelsi";
    emploi.publie_le = new Date().toISOString();
    etatP2.seances.forEach((s) => {
      if (Number(s.semestre) === id && s.statut === "BROUILLON") {
        s.statut = "PUBLIEE";
      }
    });
    journaliserLocal("PUBLICATION", "emploi_du_temps", id, {
      semestre: emploi.semestre_code,
      verrouille: true,
    });
    return construireEmploi(id);
  },

  listerDemandes() {
    return etatP2.demandes.map(hydrateDemande);
  },

  creerDemande(donnees, acteurNom = "Amine Cherif") {
    const nouvelle = {
      id: etatP2.nextDemandeId++,
      seance: Number(donnees.seance),
      demandeur: 42,
      demandeur_nom: acteurNom,
      type: donnees.type || "RATTRAPAGE",
      motif: String(donnees.motif || "").trim(),
      date_proposee: donnees.date_proposee || null,
      creneau_propose: donnees.creneau_propose ? Number(donnees.creneau_propose) : null,
      salle_proposee: donnees.salle_proposee ? Number(donnees.salle_proposee) : null,
      statut: "EN_ATTENTE",
      decide_par_nom: null,
      decide_le: null,
      commentaire_decision: "",
      seance_creee: null,
      created_at: new Date().toISOString(),
    };
    etatP2.demandes.unshift(nouvelle);
    journaliserLocal("DEMANDE", "demande_modification", nouvelle.id, { type: nouvelle.type }, acteurNom);
    return hydrateDemande(nouvelle);
  },

  deciderDemande(demandeId, { decision, commentaire = "", date_proposee, creneau_propose, salle_proposee } = {}) {
    const demande = etatP2.demandes.find((d) => d.id === Number(demandeId));
    if (!demande) throw new ApiError("Demande introuvable.", { status: 404 });
    if (demande.statut !== "EN_ATTENTE") {
      throw new ApiError("Cette demande a déjà été traitée.", { status: 400 });
    }

    if (date_proposee) demande.date_proposee = date_proposee;
    if (creneau_propose) demande.creneau_propose = Number(creneau_propose);
    if (salle_proposee) demande.salle_proposee = Number(salle_proposee);

    const choix = String(decision || "").toUpperCase();
    if (choix === "REFUSER") {
      demande.statut = "REFUSEE";
      demande.decide_par_nom = "Amina Trabelsi";
      demande.decide_le = new Date().toISOString();
      demande.commentaire_decision = commentaire;
      journaliserLocal("REFUS_DEMANDE", "demande_modification", demande.id);
      return hydrateDemande(demande);
    }

    if (demande.date_proposee && demande.creneau_propose) {
      const origine = etatP2.seances.find((s) => s.id === Number(demande.seance));
      if (origine) {
        const salleId = demande.salle_proposee || origine.salle;
        const r13 = verifierR13Local(salleId);
        if (!r13.disponible) {
          throw new ApiError(r13.motif, { status: 409 });
        }
        const dt = new Date(`${demande.date_proposee}T12:00:00`);
        const jour = Number.isNaN(dt.getTime()) ? origine.jour : (dt.getDay() + 6) % 7;
        const candidat = {
          id: etatP2.nextSeanceId,
          semestre: origine.semestre,
          module: origine.module,
          type: origine.type,
          groupe: origine.groupe,
          enseignant: origine.enseignant,
          salle: salleId,
          jour: Math.min(5, Math.max(0, jour)),
          creneau: demande.creneau_propose,
          date_ponctuelle: demande.date_ponctuelle || demande.date_proposee,
          statut: "RATTRAPAGE",
        };
        const conflits = detecterConflitsCandidat(candidat);
        if (conflits.length) {
          throw new ApiError(conflits[0].message, {
            status: 409,
            data: { detail: "La séance proposée est en conflit.", conflits },
          });
        }
        etatP2.nextSeanceId += 1;
        etatP2.seances.push(candidat);
        demande.seance_creee = candidat.id;
      }
    }

    demande.statut = "ACCEPTEE";
    demande.decide_par_nom = "Amina Trabelsi";
    demande.decide_le = new Date().toISOString();
    demande.commentaire_decision = commentaire;
    journaliserLocal("ACCEPTATION_DEMANDE", "demande_modification", demande.id);
    return hydrateDemande(demande);
  },

  listerJournal() {
    return etatP2.journal.map((j) => ({ ...j }));
  },

  verifierDisponibiliteR13(code) {
    const salle = etatP2.salles.find(
      (s) => s.code.toLowerCase() === String(code || "").trim().toLowerCase(),
    );
    if (!salle) {
      return {
        salle: code,
        disponible: false,
        motif: "Salle inconnue du référentiel R13.",
        source: "mock-r13",
        horodatage: new Date().toISOString(),
      };
    }
    const res = verifierR13Local(salle.id);
    return {
      salle: salle.code,
      disponible: res.disponible,
      motif: res.motif || "Salle disponible selon le référentiel R13.",
      source: "mock-r13",
      horodatage: new Date().toISOString(),
    };
  },
};

/* -------------------------------------------------------------------------- */
/* Données de repli partagées : Notifications & Présences M2 (démo)           */
/* -------------------------------------------------------------------------- */

export const MOCK_NOTIFICATIONS = [
  {
    id: 901,
    category: "workflow",
    level: "info",
    title: "Emploi du temps S1 validé (N1)",
    message: "L'emploi du temps du département Génie Logiciel est prêt pour publication.",
    created_at: ilYA(4),
    read_at: null,
  },
  {
    id: 902,
    category: "academique",
    level: "warning",
    title: "Seuil d'absences approché — GL301",
    message: "ETU-2026-015 (Karim Bensalem) est à une absence du seuil d'alerte.",
    created_at: ilYA(9),
    read_at: null,
  },
  {
    id: 903,
    category: "academique",
    level: "success",
    title: "Nouvelle ressource publiée — GL301",
    message: "Amine Cherif a déposé « Chapitre 1 — Architecture en couches ».",
    created_at: ilYA(24),
    read_at: ilYA(18),
  },
];

let etatM2 = {
  sessions: [
    {
      id: 1,
      module: 1,
      module_label: "Architecture logicielle (GL301)",
      program: 1,
      group_id: 1,
      group_label: "GL L3 — Groupe 1",
      level: 3,
      slot: "TD mardi 10:15",
      teacher_name: "Amine Cherif",
      method: "QR",
      status: "OPEN",
      session_date: new Date().toISOString().slice(0, 10),
      is_open: true,
      qr_active: false,
      students: [
        { student_id: 14, matricule: "ETU-2026-014", name: "Lina Haddad", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 15, matricule: "ETU-2026-015", name: "Karim Bensalem", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 21, matricule: "ETU-2026-021", name: "Sami Bouzid", status: "PRESENT", absence_state: "NONE" },
        { student_id: 33, matricule: "ETU-2026-033", name: "Nora Kaci", status: "PRESENT", absence_state: "NONE" },
        { student_id: 47, matricule: "ETU-2026-047", name: "Yanis Amrani", status: "PRESENT", absence_state: "NONE" },
      ],
    },
    {
      id: 2,
      module: 1,
      module_label: "Architecture logicielle (GL301)",
      program: 1,
      group_id: 1,
      group_label: "GL L3 — Groupe 1",
      level: 3,
      slot: "TP jeudi 13:30",
      teacher_name: "Amine Cherif",
      method: "MANUAL",
      status: "CLOSED",
      session_date: jourDans(-7),
      is_open: false,
      qr_active: false,
      students: [
        { student_id: 14, matricule: "ETU-2026-014", name: "Lina Haddad", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 15, matricule: "ETU-2026-015", name: "Karim Bensalem", status: "ABSENT", absence_state: "UNJUSTIFIED" },
        { student_id: 21, matricule: "ETU-2026-021", name: "Sami Bouzid", status: "ABSENT", absence_state: "PENDING" },
        { student_id: 33, matricule: "ETU-2026-033", name: "Nora Kaci", status: "PRESENT", absence_state: "NONE" },
        { student_id: 47, matricule: "ETU-2026-047", name: "Yanis Amrani", status: "PRESENT", absence_state: "NONE" },
      ],
    },
  ],
  absences: [
    {
      record_id: 101,
      session_id: 2,
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-7),
      absence_state: "NONE",
      can_submit: true,
      justification: null,
      timeline: [
        { etape: "ABSENCE_ENREGISTREE", libelle: "Absence enregistrée", horodatage: ilYA(168), acteur: "Amine Cherif", fait: true },
        { etape: "JUSTIFICATIF_DEPOSE", libelle: "Justificatif déposé", horodatage: null, acteur: "Lina Haddad", fait: false },
        { etape: "DECISION_N1", libelle: "Décision N1", horodatage: null, acteur: "", fait: false },
      ],
    },
    {
      record_id: 102,
      session_id: 1,
      module_id: 2,
      module_label: "GL302 — Bases de données avancées",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-14),
      absence_state: "JUSTIFIED",
      can_submit: false,
      justification: { id: 50, reason: "Convocation administrative scolarité", status: "ACCEPTED" },
      timeline: [
        { etape: "ABSENCE_ENREGISTREE", libelle: "Absence enregistrée", horodatage: ilYA(336), acteur: "Amine Cherif", fait: true },
        { etape: "JUSTIFICATIF_DEPOSE", libelle: "Justificatif déposé", horodatage: ilYA(320), acteur: "Lina Haddad", fait: true },
        { etape: "DECISION_N1", libelle: "Décision N1", horodatage: ilYA(300), acteur: "Amina Trabelsi", fait: true },
      ],
    },
  ],
  justificatifs: [
    {
      id: 1,
      student_id: 21,
      student_name: "Sami Bouzid",
      matricule: "ETU-2026-021",
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-7),
      reason: "Certificat médical — grippe saisonnière (CHU Mustapha Pacha)",
      status: "PENDING",
      original_filename: "certificat-medical-etu021.pdf",
      rejection_reason: "",
      decided_by_name: "",
      decided_at: null,
    },
    {
      id: 2,
      student_id: 15,
      student_name: "Karim Bensalem",
      matricule: "ETU-2026-015",
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      session_date: jourDans(-3),
      reason: "Retard transport universitaire (attestation de ligne)",
      status: "PENDING",
      original_filename: "attestation-transport-etu015.pdf",
      rejection_reason: "",
      decided_by_name: "",
      decided_at: null,
    },
  ],
  compteurs: [
    {
      id: 1,
      module: 1,
      module_label: "GL301 — Architecture logicielle",
      total_sessions: 10,
      present_count: 8,
      absent_count: 2,
      justified_count: 0,
      unjustified_count: 1,
      pending_count: 1,
      attendance_rate: "80.00",
      absence_rate: "20.00",
      threshold_value: 2,
      threshold_reached: false,
    },
    {
      id: 2,
      module: 2,
      module_label: "GL302 — Bases de données avancées",
      total_sessions: 8,
      present_count: 7,
      absent_count: 1,
      justified_count: 1,
      unjustified_count: 0,
      pending_count: 0,
      attendance_rate: "87.50",
      absence_rate: "12.50",
      threshold_value: 2,
      threshold_reached: false,
    },
  ],
  alertes: [
    {
      id: 1,
      student_id: 15,
      student_name: "Karim Bensalem",
      matricule: "ETU-2026-015",
      module: 1,
      module_id: 1,
      module_code: "GL301",
      module_label: "GL301 — Architecture logicielle",
      audience: "DEPARTMENT",
      level: "UNJUSTIFIED_ALERT",
      message: "3 absence(s) non justifiée(s) sur 10 séance(s) pour GL301 (seuil 3/3).",
      review_status: "PENDING",
      reviewed_by_name: "",
      reviewed_at: null,
      review_reason: "",
      created_at: ilYA(8),
    },
    {
      id: 2,
      student_id: 14,
      student_name: "Lina Haddad",
      matricule: "ETU-2026-014",
      module: 1,
      module_id: 1,
      module_code: "GL301",
      module_label: "GL301 — Architecture logicielle",
      audience: "STUDENT",
      level: "UNJUSTIFIED_WARNING",
      message: "2 absence(s) non justifiée(s) sur 10 séance(s) pour GL301 (seuil 2/3).",
      review_status: "PENDING",
      reviewed_by_name: "",
      reviewed_at: null,
      review_reason: "",
      created_at: ilYA(14),
    },
  ],
  exclusions: [
    {
      id: 1,
      reference: "EXC-2026-001",
      student_id: 15,
      student_name: "Karim Bensalem",
      matricule: "ETU-2026-015",
      module_id: 1,
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      status: "PROPOSED",
      reason: "Seuil de 3 absences non justifiées dépassé en TD GL301.",
      total_sessions: 10,
      absent_count: 3,
      justified_count: 0,
      unjustified_count: 3,
      attendance_rate: "70.00",
      decision_reason: "",
    },
  ],
};

function genererSvgQrDemo(texte) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="208" height="208">
    <rect width="120" height="120" fill="#ffffff"/>
    <rect x="8" y="8" width="28" height="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <rect x="16" y="16" width="12" height="12" fill="#e2001a"/>
    <rect x="84" y="8" width="28" height="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <rect x="92" y="16" width="12" height="12" fill="#1e293b"/>
    <rect x="8" y="84" width="28" height="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <rect x="16" y="92" width="12" height="12" fill="#1e293b"/>
    <path d="M46 12h10v10H46zm18 0h10v10H64zm-18 18h10v10H46zm18 8h10v10H64zM12 46h10v10H12zm18 0h10v10H30zm16 4h12v12H46zm18 0h10v10H64zm18 0h10v10H82zm18 0h8v10h-8zM46 68h10v10H46zm20 0h10v10H66zm18 4h10v10H84zm-38 14h10v10H46zm18 0h10v10H64zm18 14h20v8H82z" fill="#1e293b"/>
    <text x="60" y="116" text-anchor="middle" font-size="6" fill="#64748b">${texte.slice(0, 20)}</text>
  </svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function roleActifLocal() {
  try {
    const role = window.localStorage.getItem("p4.activeRole");
    if (role) return String(role).trim().toUpperCase();
  } catch {
    /* ignore */
  }
  return "N1";
}

export const m2MockService = {
  listerSessions() {
    return etatM2.sessions.map(({ students, ...meta }) => meta);
  },
  ouvrirSession(corps) {
    const id = etatM2.sessions.length + 1;
    const mod = etatP2.modules.find((m) => m.id === Number(corps.module)) ?? etatP2.modules[0];
    const nouvelle = {
      id,
      module: mod.id,
      module_label: `${mod.nom} (${mod.code})`,
      program: 1,
      group_id: 1,
      group_label: `GL L${corps.level || 3} — Groupe 1`,
      level: Number(corps.level) || 3,
      slot: corps.slot || "Séance manuelle",
      teacher_name: "Amine Cherif",
      method: corps.method || "MANUAL",
      status: "OPEN",
      session_date: corps.session_date || new Date().toISOString().slice(0, 10),
      is_open: true,
      qr_active: false,
      students: etatM2.sessions[0].students.map((s) => ({ ...s, status: null, absence_state: null })),
    };
    etatM2.sessions.unshift(nouvelle);
    const { students, ...meta } = nouvelle;
    return meta;
  },
  lireRoster(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId)) ?? etatM2.sessions[0];
    const { students, ...meta } = session;
    return {
      session: meta,
      students: students.map((s) => ({ ...s })),
      registered: students.filter((s) => s.status).length,
    };
  },
  marquerEtudiant(sessionId, { student_id, status }) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId));
    if (!session) throw new ApiError("Feuille introuvable.", { status: 404 });
    const etu = session.students.find((s) => s.student_id === Number(student_id));
    if (etu) {
      etu.status = status;
      etu.absence_state = status === "ABSENT" ? "UNJUSTIFIED" : "NONE";
    }
    return { ok: true };
  },
  marquerGroupe(sessionId, records = []) {
    records.forEach((r) => this.marquerEtudiant(sessionId, r));
    return { created: records.length };
  },
  fermerSession(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId));
    if (!session) throw new ApiError("Feuille introuvable.", { status: 404 });
    let createdAbsent = 0;
    session.students.forEach((s) => {
      if (!s.status) {
        s.status = "ABSENT";
        s.absence_state = "UNJUSTIFIED";
        createdAbsent += 1;
      }
    });
    session.status = "CLOSED";
    session.is_open = false;
    session.qr_active = false;
    return { already_closed: false, created_absent: createdAbsent, registered: session.students.length };
  },
  demarrerQr(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId)) ?? etatM2.sessions[0];
    session.qr_active = true;
    const token = `${session.id}.DEMO.${Math.floor(Date.now() / 15000)}`;
    return {
      session_id: session.id,
      module_label: session.module_label,
      group_label: session.group_label,
      token,
      registered: session.students.filter((s) => s.status === "PRESENT").length,
      rotation_seconds: 15,
      data_url: genererSvgQrDemo(token),
    };
  },
  etatQr(sessionId) {
    return this.demarrerQr(sessionId);
  },
  fermerQr(sessionId) {
    const session = etatM2.sessions.find((s) => s.id === Number(sessionId));
    if (session) session.qr_active = false;
    return { ok: true };
  },
  scannerQr(token) {
    if (!String(token || "").trim()) {
      throw new ApiError("Jeton QR invalide.", { status: 400 });
    }
    return {
      module_label: "GL301 — Architecture logicielle",
      group_label: "GL L3 — Groupe 1",
      status: "PRESENT",
      detail: "Présence enregistrée en mode démonstration.",
    };
  },
  mesAbsences() {
    return { absences: etatM2.absences.map((a) => ({ ...a })), total: etatM2.absences.length };
  },
  deposerJustificatif(recordId, { reason, document } = {}) {
    const cible = etatM2.absences.find((a) => a.record_id === Number(recordId));
    if (cible) {
      cible.absence_state = "PENDING";
      cible.can_submit = false;
      cible.justification = {
        id: Date.now(),
        reason: reason || "Justificatif déposé",
        status: "PENDING",
        original_filename: document?.name || "justificatif.pdf",
      };
      cible.timeline[1] = {
        ...cible.timeline[1],
        horodatage: new Date().toISOString(),
        fait: true,
      };
      etatM2.justificatifs.unshift({
        id: Date.now(),
        student_name: "Lina Haddad",
        matricule: "ETU-2026-014",
        module_label: cible.module_label,
        session_date: cible.session_date,
        reason: reason || "Justificatif déposé",
        status: "PENDING",
        original_filename: document?.name || "justificatif.pdf",
        rejection_reason: "",
      });
    }
    return { ok: true };
  },
  listerJustificatifs({ status } = {}) {
    return etatM2.justificatifs
      .filter((j) => !status || j.status === String(status).toUpperCase())
      .map((j) => ({ ...j }));
  },
  deciderJustificatif(id, action, reason = "") {
    const role = roleActifLocal();
    if (role !== "N1") {
      throw new ApiError("Seul le chef de département (N1) peut instruire ce justificatif.", {
        status: 403,
      });
    }
    const normalise = String(action || "").trim().toUpperCase();
    const estRejet = normalise === "REJECT" || normalise === "REJECTED" || normalise === "REJETER";
    if (estRejet && !String(reason || "").trim()) {
      throw new ApiError("Le motif de rejet est obligatoire.", { status: 400 });
    }
    const item = etatM2.justificatifs.find((j) => j.id === Number(id));
    if (!item) throw new ApiError("Justificatif introuvable.", { status: 404 });
    item.status = estRejet ? "REJECTED" : "ACCEPTED";
    item.rejection_reason = estRejet ? String(reason).trim() : "";
    item.decided_by_name = "Amina Trabelsi";
    item.decided_at = new Date().toISOString();
    return { ...item };
  },
  deciderAlerte(id, action, reason = "") {
    const role = roleActifLocal();
    if (role !== "N1") {
      throw new ApiError("Seul le chef de département (N1) peut statuer sur cette alerte.", {
        status: 403,
      });
    }
    const normalise = String(action || "").trim().toUpperCase();
    const estRejet = normalise === "REJECT" || normalise === "REJECTED" || normalise === "REJETER";
    if (estRejet && !String(reason || "").trim()) {
      throw new ApiError("Le motif de rejet est obligatoire.", { status: 400 });
    }
    const alerte = etatM2.alertes.find((a) => a.id === Number(id));
    if (!alerte) throw new ApiError("Alerte introuvable.", { status: 404 });
    alerte.review_status = estRejet ? "REJECTED" : "APPROVED";
    alerte.review_reason = String(reason || "").trim();
    alerte.reviewed_by_name = "Amina Trabelsi";
    alerte.reviewed_at = new Date().toISOString();
    return { ...alerte };
  },
  deciderRapport({ item_type, item_id, action, reason = "" }) {
    if (item_type === "justification") {
      return this.deciderJustificatif(item_id, action, reason);
    }
    return this.deciderAlerte(item_id, action, reason);
  },
  mesCompteurs() {
    return etatM2.compteurs.map((c) => ({ ...c }));
  },
  mesAlertes() {
    return etatM2.alertes.map((a) => ({ ...a }));
  },
  rapport(params = {}) {
    const role = roleActifLocal();
    if (!["A2", "N1", "N2", "N3"].includes(role)) {
      throw new ApiError("Accès refusé : vous n'avez pas accès aux rapports de présence.", {
        status: 403,
      });
    }

    const modulesAutorises =
      role === "A2"
        ? [
            { id: 1, code: "GL301", name: "Architecture logicielle", program_id: 1 },
            { id: 2, code: "GL302", name: "Bases de données avancées", program_id: 1 },
          ]
        : etatP2.modules.map((m) => ({
            id: m.id,
            code: m.code,
            name: m.nom,
            program_id: 1,
          }));

    const groupesAutorises = [
      { id: 1, code: "GL", name: "Licence Génie logiciel", department: "Génie logiciel" },
    ];

    if (
      params.module_id &&
      !modulesAutorises.some((m) => m.id === Number(params.module_id))
    ) {
      throw new ApiError(
        "Accès refusé : vous ne pouvez consulter que les rapports de vos propres modules.",
        { status: 403 },
      );
    }
    if (
      params.group_id &&
      !groupesAutorises.some((g) => g.id === Number(params.group_id))
    ) {
      throw new ApiError(
        "Accès refusé : vous ne pouvez consulter que les rapports de vos propres groupes.",
        { status: 403 },
      );
    }

    const etudiantsBase = [
      { student_id: 14, matricule: "ETU-2026-014", name: "Lina Haddad", module_id: 1, group_id: 1, total_sessions: 10, present: 8, absent: 2, justified: 1, unjustified: 1, pending: 0, attendance_rate: "80.00" },
      { student_id: 15, matricule: "ETU-2026-015", name: "Karim Bensalem", module_id: 1, group_id: 1, total_sessions: 10, present: 7, absent: 3, justified: 0, unjustified: 2, pending: 1, attendance_rate: "70.00" },
      { student_id: 21, matricule: "ETU-2026-021", name: "Sami Bouzid", module_id: 1, group_id: 1, total_sessions: 10, present: 9, absent: 1, justified: 0, unjustified: 0, pending: 1, attendance_rate: "90.00" },
      { student_id: 33, matricule: "ETU-2026-033", name: "Nora Kaci", module_id: 2, group_id: 1, total_sessions: 10, present: 9, absent: 1, justified: 1, unjustified: 0, pending: 0, attendance_rate: "90.00" },
      { student_id: 47, matricule: "ETU-2026-047", name: "Yanis Amrani", module_id: 2, group_id: 1, total_sessions: 10, present: 8, absent: 2, justified: 1, unjustified: 1, pending: 0, attendance_rate: "80.00" },
    ];

    const students = etudiantsBase.filter((row) => {
      if (params.module_id && row.module_id !== Number(params.module_id)) return false;
      if (params.group_id && row.group_id !== Number(params.group_id)) return false;
      return true;
    });

    const totalSessions = students.reduce((s, r) => s + r.total_sessions, 0);
    const totalPresent = students.reduce((s, r) => s + r.present, 0);
    const totalAbsent = students.reduce((s, r) => s + r.absent, 0);
    const rate = totalSessions ? ((totalPresent * 100) / totalSessions).toFixed(2) : "0.00";

    const allowedIds = new Set(modulesAutorises.map((m) => m.id));
    const alerts = etatM2.alertes
      .filter((a) => allowedIds.has(a.module_id ?? a.module))
      .filter((a) => !params.module_id || (a.module_id ?? a.module) === Number(params.module_id))
      .map((a) => ({ ...a }));

    const justifications = etatM2.justificatifs
      .filter((j) => allowedIds.has(j.module_id ?? 1))
      .filter((j) => !params.module_id || (j.module_id ?? 1) === Number(params.module_id))
      .map((j) => ({ ...j }));

    return {
      permissions: {
        can_decide: role === "N1",
        read_only: role !== "N1",
      },
      available_modules: modulesAutorises,
      available_groups: groupesAutorises,
      totals: {
        students: students.length,
        sessions: totalSessions,
        present: totalPresent,
        absent: totalAbsent,
        attendance_rate: rate,
      },
      students,
      alerts,
      justifications,
      decisions: etatM2.exclusions.map((e) => ({ ...e })),
    };
  },
  listerExclusions() {
    return etatM2.exclusions.map((e) => ({ ...e }));
  },
  proposerExclusion(payload) {
    const mod = etatP2.modules.find((m) => m.id === Number(payload.module_id)) ?? etatP2.modules[0];
    const nouveau = {
      id: Date.now(),
      reference: `EXC-2026-00${etatM2.exclusions.length + 1}`,
      student_id: Number(payload.student_id) || 15,
      student_name: `Étudiant #${payload.student_id || 15}`,
      matricule: `ETU-2026-0${payload.student_id || 15}`,
      module_id: mod.id,
      module_label: `${mod.code} — ${mod.nom}`,
      group_label: payload.group_label || "GL L3 — Groupe 1",
      status: "PROPOSED",
      reason: payload.reason,
      total_sessions: 10,
      absent_count: 3,
      justified_count: 0,
      unjustified_count: 3,
      attendance_rate: "70.00",
      decision_reason: "",
    };
    etatM2.exclusions.unshift(nouveau);
    return nouveau;
  },
  deciderExclusion(id, action, reason = "") {
    const item = etatM2.exclusions.find((e) => e.id === Number(id));
    if (!item) throw new ApiError("Dossier introuvable.", { status: 404 });
    item.status = action === "CONFIRM" ? "CONFIRMED" : "REJECTED";
    item.decision_reason = reason;
    return { ...item };
  },
  progresStatus() {
    return {
      configured: false,
      counts: { PENDING: 2, SENT: 7, FAILED: 0 },
    };
  },
};
