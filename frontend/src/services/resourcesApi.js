/**
 * Service API du module M3 — ressources pédagogiques.
 *
 * Deux modes, choisis automatiquement :
 *
 *  1. « live »  : le backend Django M3 répond (`/resources/...`) ;
 *  2. « démo »  : le backend est injoignable (ou la route n'existe pas encore) et
 *                 VITE_DEMO_MODE n'est pas `false` : un jeu de données local,
 *                 aligné sur `python manage.py seed_demo`, prend le relais. Toutes
 *                 les actions (dépôt, épinglage, versions, Q&R, statistiques)
 *                 restent utilisables et persistent le temps de la session.
 *
 * Les routes demandées par le contrat frontend sont appelées en premier ; deux
 * d'entre elles ne sont pas encore exposées telles quelles par le backend M3,
 * d'où le repli documenté :
 *   - `GET /resources/<id>/statistiques/` → `GET /resources/<id>/stats/`
 *   - `GET|POST /resources/<id>/questions/` → `GET|POST /modules/<id>/forum/`
 *   - `POST /resources/questions/<qid>/repondre/` → `POST /forum/threads/<qid>/reponses/`
 * `DELETE /resources/<id>/` n'existe pas côté backend : l'appel est tenté puis
 * l'erreur 405 est remontée telle quelle (jamais de faux succès).
 *
 * Les fichiers ne sont jamais servis depuis `/media/` : aperçu et téléchargement
 * passent par l'endpoint protégé, chargé ici en `Blob` pour conserver l'en-tête
 * `Authorization` quand l'authentification par token est utilisée.
 */

import { ApiError, AUTH_MODE, api, getToken } from "./api";

export const MODE_DEMO_AUTORISE =
  String(import.meta.env.VITE_DEMO_MODE ?? "true") !== "false";

/** Catégories de `organization.ResourceCategory`, dans l'ordre des pastilles. */
export const CATEGORIES_M3 = [
  { id: 1, code: "COURS", nom: "Cours" },
  { id: 2, code: "TD", nom: "TD" },
  { id: 3, code: "TP", nom: "TP" },
  { id: 4, code: "ANNALES", nom: "Annales" },
  { id: 5, code: "BIBLIOGRAPHIES", nom: "Bibliographies" },
];

/** Erreurs qui autorisent le repli sur le jeu de démonstration (jamais 401/403). */
const STATUTS_REPLI = new Set([0, 404, 405, 502, 503, 504]);

const EXTENSIONS_VIDEO = ["mp4", "webm", "ogg", "ogv", "mov", "m4v"];

/* -------------------------------------------------------------------------- */
/* État de démonstration                                                      */
/* -------------------------------------------------------------------------- */

function creerEtatDemo() {
  const maintenant = Date.now();
  const ilYA = (jours) => new Date(maintenant - jours * 86_400_000).toISOString();
  const dans = (jours) => new Date(maintenant + jours * 86_400_000).toISOString();

  return {
    modules: [
      {
        id: 1,
        code: "GL301",
        nom: "Architecture logicielle et ressources numériques",
        niveau_code: "L3",
        specialite_code: "GL",
      },
      {
        id: 2,
        code: "GL302",
        nom: "Bases de données avancées",
        niveau_code: "L3",
        specialite_code: "GL",
      },
    ],
    categories: CATEGORIES_M3.map((categorie) => ({ ...categorie })),
    ressources: [
      {
        id: 1,
        titre: "Support de cours (épinglé)",
        description:
          "Ressource mise en avant par l'enseignant : plan du cours, architecture en couches et fiches de synthèse.",
        module: 1,
        module_code: "GL301",
        module_nom: "Architecture logicielle et ressources numériques",
        categorie: 1,
        categorie_code: "COURS",
        categorie_nom: "Cours",
        uploaded_by_nom: "enseignant.demo",
        est_epingle: true,
        disponible_a_partir_de: null,
        created_at: ilYA(20),
        updated_at: ilYA(4),
      },
      {
        id: 2,
        titre: "TD 1 - exercices",
        description:
          "Ressource plus récente mais non épinglée : exercices de modélisation et de découpage en couches.",
        module: 1,
        module_code: "GL301",
        module_nom: "Architecture logicielle et ressources numériques",
        categorie: 2,
        categorie_code: "TD",
        categorie_nom: "TD",
        uploaded_by_nom: "enseignant.demo",
        est_epingle: false,
        disponible_a_partir_de: null,
        created_at: ilYA(9),
        updated_at: ilYA(9),
      },
      {
        id: 3,
        titre: "Corrigé TD 1 (programmé)",
        description: "Corrigé publié automatiquement dans 7 jours.",
        module: 1,
        module_code: "GL301",
        module_nom: "Architecture logicielle et ressources numériques",
        categorie: 2,
        categorie_code: "TD",
        categorie_nom: "TD",
        uploaded_by_nom: "enseignant.demo",
        est_epingle: false,
        disponible_a_partir_de: dans(7),
        created_at: ilYA(1),
        updated_at: ilYA(1),
      },
    ],
    versions: {
      1: [
        {
          id: 11,
          resource: 1,
          version_number: 1,
          nom_original: "support-cours-gl301-v1.pdf",
          taille: 1_982_464,
          extension: "pdf",
          note_version: "Version initiale",
          uploaded_by_nom: "enseignant.demo",
          created_at: ilYA(21),
        },
        {
          id: 12,
          resource: 1,
          version_number: 2,
          nom_original: "support-cours-gl301-v2.pdf",
          taille: 2_411_724,
          extension: "pdf",
          note_version: "Ajout des schémas d'architecture et du plan de cours",
          uploaded_by_nom: "enseignant.demo",
          created_at: ilYA(4),
        },
      ],
      2: [
        {
          id: 21,
          resource: 2,
          version_number: 1,
          nom_original: "td1-exercices.pdf",
          taille: 880_640,
          extension: "pdf",
          note_version: "Version initiale",
          uploaded_by_nom: "enseignant.demo",
          created_at: ilYA(9),
        },
      ],
      3: [
        {
          id: 31,
          resource: 3,
          version_number: 1,
          nom_original: "corrige-td1.pdf",
          taille: 1_153_024,
          extension: "pdf",
          note_version: "Version initiale programmée",
          uploaded_by_nom: "enseignant.demo",
          created_at: ilYA(1),
        },
      ],
    },
    fils: [
      {
        id: 1,
        module: 1,
        module_code: "GL301",
        auteur_nom: "lina.haddad",
        auteur_role: "A1",
        titre: "Comment fonctionne le contrôle d'accès aux ressources ?",
        contenu:
          "Bonjour, où puis-je trouver les modalités d'accès aux supports du module ? Merci d'avance.",
        est_resolu: true,
        created_at: ilYA(6),
        reponses: [
          {
            id: 11,
            auteur_nom: "enseignant.demo",
            auteur_role: "A2",
            contenu:
              "Bonjour, les supports se consultent depuis l'espace du module ; il faut être inscrit à l'un de ses groupes pour y accéder.",
            est_reponse_enseignant: true,
            created_at: ilYA(5),
          },
        ],
      },
      {
        id: 2,
        module: 1,
        module_code: "GL301",
        auteur_nom: "lina.haddad",
        auteur_role: "A1",
        titre: "Le corrigé du TD 1 sera-t-il publié avant l'examen ?",
        contenu:
          "Bonjour, le corrigé apparaît comme programmé : sera-t-il disponible avant la semaine d'examens ?",
        est_resolu: false,
        created_at: ilYA(2),
        reponses: [],
      },
    ],
    consultations: { 1: 214, 2: 87, 3: 6 },
    consultationsVersion: { "1-1": 141, "1-2": 73, "2-1": 87, "3-1": 6 },
    etudiants: { 1: 96, 2: 54, 3: 3 },
    totalEtudiantsInscrits: 128,
  };
}

let etatDemo = null;
let sourceActuelle = "live";

function etat() {
  if (!etatDemo) etatDemo = creerEtatDemo();
  return etatDemo;
}

function cloner(valeur) {
  return JSON.parse(JSON.stringify(valeur));
}

/** Dernière source effectivement utilisée : « live » ou « demo ». */
export function sourceDonnees() {
  return sourceActuelle;
}

function marquerSource(valeur) {
  sourceActuelle = valeur;
}

function estPublieDemo(ressource) {
  return (
    !ressource.disponible_a_partir_de ||
    new Date(ressource.disponible_a_partir_de).getTime() <= Date.now()
  );
}

function trierRessources(a, b) {
  if (Boolean(b.est_epingle) !== Boolean(a.est_epingle)) {
    return Number(Boolean(b.est_epingle)) - Number(Boolean(a.est_epingle));
  }
  return new Date(b.created_at ?? 0) - new Date(a.created_at ?? 0);
}

function libelleVersion(numero) {
  return `v${numero ?? 1}`;
}

function serialiserRessourceDemo(ressource) {
  const versions = (etat().versions[ressource.id] ?? [])
    .slice()
    .sort((a, b) => b.version_number - a.version_number);

  return {
    ...ressource,
    est_publie: estPublieDemo(ressource),
    version_actuelle: versions[0] ? { ...versions[0] } : null,
    nombre_versions: versions.length,
    statistiques: statistiquesDemo(ressource.id),
  };
}

function statistiquesDemo(ressourceId) {
  const base = etat();
  const ressource = base.ressources.find((item) => item.id === ressourceId);
  const inscrits = base.totalEtudiantsInscrits;
  const etudiants = base.etudiants[ressourceId] ?? 0;
  const versions = (base.versions[ressourceId] ?? [])
    .slice()
    .sort((a, b) => a.version_number - b.version_number);

  return {
    resource_id: ressourceId,
    titre: ressource?.titre ?? "Ressource",
    total_telechargements: base.consultations[ressourceId] ?? 0,
    etudiants_uniques: etudiants,
    total_etudiants_inscrits: inscrits,
    taux_visualisation: inscrits
      ? Math.round((etudiants / inscrits) * 1000) / 10
      : 0,
    par_version: versions.map((version) => ({
      version: libelleVersion(version.version_number),
      telechargements:
        base.consultationsVersion[`${ressourceId}-${version.version_number}`] ?? 0,
    })),
  };
}

/** Une consultation locale est comptée dès qu'un aperçu/téléchargement démo s'ouvre. */
function enregistrerConsultationDemo(ressourceId, numeroVersion) {
  const base = etat();
  base.consultations[ressourceId] = (base.consultations[ressourceId] ?? 0) + 1;
  const cle = `${ressourceId}-${numeroVersion ?? 1}`;
  base.consultationsVersion[cle] = (base.consultationsVersion[cle] ?? 0) + 1;
  base.etudiants[ressourceId] = Math.min(
    base.totalEtudiantsInscrits,
    (base.etudiants[ressourceId] ?? 0) + 1,
  );
}

function construireVersionDemo(base, ressourceId, fichier, noteVersion) {
  const existantes = base.versions[ressourceId] ?? [];
  const numero =
    existantes.reduce((maximum, version) => Math.max(maximum, version.version_number), 0) + 1;
  const identifiants = Object.values(base.versions)
    .flat()
    .map((version) => version.id);
  const nom = fichier?.name ?? `version-${numero}.pdf`;
  const extension = nom.includes(".") ? nom.split(".").pop().toLowerCase() : "";

  return {
    id: Math.max(0, ...identifiants) + 1,
    resource: ressourceId,
    version_number: numero,
    nom_original: nom,
    taille: fichier?.size ?? 0,
    extension,
    note_version: noteVersion ?? "",
    uploaded_by_nom: "enseignant.demo",
    created_at: new Date().toISOString(),
  };
}

/* -------------------------------------------------------------------------- */
/* Aiguillage live / démo                                                     */
/* -------------------------------------------------------------------------- */

async function avecRepli(appelLive, appelDemo) {
  try {
    const resultat = await appelLive();
    marquerSource("live");
    return resultat;
  } catch (erreur) {
    if (!MODE_DEMO_AUTORISE) throw erreur;
    if (!(erreur instanceof ApiError) || !STATUTS_REPLI.has(erreur.status)) throw erreur;
    marquerSource("demo");
    return appelDemo(erreur);
  }
}

function listeDe(donnees) {
  if (Array.isArray(donnees)) return donnees;
  return Array.isArray(donnees?.results) ? donnees.results : [];
}

/* -------------------------------------------------------------------------- */
/* Taxonomie                                                                  */
/* -------------------------------------------------------------------------- */

export async function listerModules() {
  return avecRepli(
    async () => listeDe(await api.get("/modules/")),
    () => cloner(etat().modules),
  );
}

export async function listerCategories() {
  return avecRepli(
    async () => {
      const liste = listeDe(await api.get("/categories/"));
      return liste.length ? liste : cloner(CATEGORIES_M3);
    },
    () => cloner(etat().categories),
  );
}

/* -------------------------------------------------------------------------- */
/* Ressources                                                                 */
/* -------------------------------------------------------------------------- */

export async function listerRessources({
  moduleId,
  moduleCode,
  categorie = "TOUS",
  epingle = false,
} = {}) {
  const requete = { module: moduleId };
  if (categorie && categorie !== "TOUS") requete.categorie = categorie;
  if (epingle) requete.epingle = "true";

  return avecRepli(
    async () => listeDe(await api.get("/resources/", { query: requete })),
    () => {
      let liste = etat().ressources.filter(
        (ressource) =>
          ressource.module === moduleId || ressource.module_code === moduleCode,
      );
      if (categorie && categorie !== "TOUS") {
        liste = liste.filter((ressource) => ressource.categorie_code === categorie);
      }
      if (epingle) liste = liste.filter((ressource) => ressource.est_epingle);
      return liste.map(serialiserRessourceDemo).sort(trierRessources);
    },
  );
}

export async function obtenirRessource(ressourceId) {
  return avecRepli(
    () => api.get(`/resources/${ressourceId}/`),
    () => {
      const ressource = etat().ressources.find((item) => item.id === ressourceId);
      if (!ressource) throw new ApiError("Ressource introuvable.", { status: 404 });
      return serialiserRessourceDemo(ressource);
    },
  );
}

export async function deposerRessource({
  moduleId,
  moduleCode,
  categorieId,
  titre,
  description = "",
  fichier,
  note_version = "",
  est_epingle = false,
  disponible_a_partir_de = null,
}) {
  return avecRepli(
    async () => {
      const corps = new FormData();
      corps.append("titre", titre);
      corps.append("description", description);
      corps.append("module", String(moduleId));
      corps.append("categorie", String(categorieId));
      corps.append("fichier", fichier);
      corps.append("est_epingle", est_epingle ? "true" : "false");
      corps.append("note_version", note_version);
      if (disponible_a_partir_de) {
        corps.append("disponible_a_partir_de", disponible_a_partir_de);
      }
      return api.post("/resources/upload/", corps);
    },
    () => {
      const base = etat();
      const moduleDemo = base.modules.find(
        (module) => module.id === moduleId || module.code === moduleCode,
      );
      const categorieDemo =
        base.categories.find((categorie) => categorie.id === categorieId) ??
        base.categories[0];
      const id = Math.max(0, ...base.ressources.map((item) => item.id)) + 1;
      const maintenant = new Date().toISOString();

      const ressource = {
        id,
        titre: titre.trim(),
        description,
        module: moduleDemo?.id ?? 1,
        module_code: moduleDemo?.code ?? "GL301",
        module_nom: moduleDemo?.nom ?? "",
        categorie: categorieDemo.id,
        categorie_code: categorieDemo.code,
        categorie_nom: categorieDemo.nom,
        uploaded_by_nom: "enseignant.demo",
        est_epingle: Boolean(est_epingle),
        disponible_a_partir_de: disponible_a_partir_de || null,
        created_at: maintenant,
        updated_at: maintenant,
      };

      base.ressources.push(ressource);
      base.versions[id] = [construireVersionDemo(base, id, fichier, note_version)];
      base.consultations[id] = 0;
      base.etudiants[id] = 0;

      return serialiserRessourceDemo(ressource);
    },
  );
}

export async function basculerEpingle(ressourceId, est_epingle) {
  return avecRepli(
    () =>
      api.patch(`/resources/${ressourceId}/epingle/`, {
        est_epingle: Boolean(est_epingle),
      }),
    () => {
      const ressource = etat().ressources.find((item) => item.id === ressourceId);
      if (!ressource) throw new ApiError("Ressource introuvable.", { status: 404 });
      ressource.est_epingle = Boolean(est_epingle);
      ressource.updated_at = new Date().toISOString();
      return serialiserRessourceDemo(ressource);
    },
  );
}

export async function supprimerRessource(ressourceId) {
  try {
    await api.delete(`/resources/${ressourceId}/`);
    marquerSource("live");
    return true;
  } catch (erreur) {
    if (erreur instanceof ApiError && erreur.status === 405) {
      throw new ApiError(
        "Suppression non exposée par l'API M3 (405) : la route DELETE /resources/<id>/ n'est pas branchée côté serveur.",
        { status: 405 },
      );
    }
    if (!MODE_DEMO_AUTORISE || !(erreur instanceof ApiError) || !STATUTS_REPLI.has(erreur.status)) {
      throw erreur;
    }
    const base = etat();
    if (!base.ressources.some((ressource) => ressource.id === ressourceId)) throw erreur;
    base.ressources = base.ressources.filter((ressource) => ressource.id !== ressourceId);
    delete base.versions[ressourceId];
    delete base.consultations[ressourceId];
    delete base.etudiants[ressourceId];
    marquerSource("demo");
    return true;
  }
}

/* -------------------------------------------------------------------------- */
/* Versions et fichiers                                                       */
/* -------------------------------------------------------------------------- */

export async function listerVersions(ressourceId) {
  return avecRepli(
    async () => {
      const liste = listeDe(await api.get(`/resources/${ressourceId}/versions/`));
      return liste.slice().sort((a, b) => b.version_number - a.version_number);
    },
    () =>
      cloner(etat().versions[ressourceId] ?? []).sort(
        (a, b) => b.version_number - a.version_number,
      ),
  );
}

export async function deposerVersion(ressourceId, { fichier, note_version = "" } = {}) {
  return avecRepli(
    async () => {
      const corps = new FormData();
      corps.append("fichier", fichier);
      corps.append("note_version", note_version);
      return api.post(`/resources/${ressourceId}/versions/`, corps);
    },
    () => {
      const base = etat();
      const version = construireVersionDemo(base, ressourceId, fichier, note_version);
      base.versions[ressourceId] = [...(base.versions[ressourceId] ?? []), version];
      return version;
    },
  );
}

function typeFichier(version) {
  const extension = String(
    version?.extension ?? version?.nom_original?.split(".").pop() ?? "",
  ).toLowerCase();
  if (extension === "pdf") return "pdf";
  return EXTENSIONS_VIDEO.includes(extension) ? "video" : "autre";
}

async function requeteFichier(url) {
  const entetes = { Accept: "*/*" };
  if (AUTH_MODE !== "session") {
    const token = getToken();
    if (token) entetes.Authorization = `Token ${token}`;
  }

  let reponse;
  try {
    reponse = await fetch(url, { headers: entetes, credentials: "include" });
  } catch {
    throw new ApiError("Impossible de joindre le serveur de fichiers.", { url });
  }

  if (!reponse.ok) {
    let detail = `Fichier indisponible (${reponse.status}).`;
    try {
      const donnees = await reponse.json();
      detail = donnees?.detail ?? detail;
    } catch {
      /* réponse non JSON (HTML d'erreur) : message générique conservé. */
    }
    throw new ApiError(detail, { status: reponse.status, url });
  }

  return reponse.blob();
}

/* --- PDF minimal pour que l'aperçu et le téléchargement démo soient réels --- */

function textePdf(valeur) {
  return String(valeur ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^\x20-\x7E]/g, " ")
    .replace(/([\\()])/g, "\\$1");
}

function decouper(texte, largeur = 82) {
  const mots = String(texte ?? "").split(/\s+/).filter(Boolean);
  const lignes = [];
  let courante = "";
  for (const mot of mots) {
    if (!courante.length) courante = mot;
    else if (`${courante} ${mot}`.length <= largeur) courante += ` ${mot}`;
    else {
      lignes.push(courante);
      courante = mot;
    }
  }
  if (courante) lignes.push(courante);
  return lignes.length ? lignes : [""];
}

function construirePdfDemo(ressource, version) {
  const lignes = [
    `${libelleVersion(version?.version_number)} - ${ressource?.categorie_nom ?? "Ressource"}`,
    `Deposee le ${new Date(version?.created_at ?? Date.now()).toLocaleString("fr-FR")}`,
    "",
    ...decouper(ressource?.description ?? "Ressource de demonstration P4 - module M3."),
    "",
    "Document genere hors ligne par le mode demonstration du frontend P4.",
  ];

  const contenu = [
    `BT /F1 18 Tf 56 780 Td (${textePdf(ressource?.titre ?? "Ressource")}) Tj ET`,
    ...lignes.map(
      (ligne, index) =>
        `BT /F1 11 Tf 56 ${752 - index * 18} Td (${textePdf(ligne)}) Tj ET`,
    ),
  ].join("\n");

  const objets = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
    `<< /Length ${contenu.length} >>\nstream\n${contenu}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];

  let pdf = "%PDF-1.4\n";
  const decalages = [];
  objets.forEach((objet, index) => {
    decalages.push(pdf.length);
    pdf += `${index + 1} 0 obj\n${objet}\nendobj\n`;
  });

  const positionXref = pdf.length;
  pdf += `xref\n0 ${objets.length + 1}\n0000000000 65535 f \n`;
  decalages.forEach((decalage) => {
    pdf += `${String(decalage).padStart(10, "0")} 00000 n \n`;
  });
  pdf += `trailer\n<< /Size ${objets.length + 1} /Root 1 0 R >>\nstartxref\n${positionXref}\n%%EOF\n`;

  return new Blob([pdf], { type: "application/pdf" });
}

/**
 * Charge l'aperçu d'une version via l'endpoint protégé (`?inline=true`).
 * @returns {Promise<{url: string, blob: Blob, type: "pdf"|"video"|"autre", nom: string, demo: boolean}>}
 */
export async function chargerApercu({ ressource, version }) {
  if (version?.apercu_url) {
    try {
      const blob = await requeteFichier(version.apercu_url);
      marquerSource("live");
      return {
        url: URL.createObjectURL(blob),
        blob,
        type: typeFichier(version),
        nom: version.nom_original ?? "apercu",
        demo: false,
      };
    } catch (erreur) {
      if ([401, 403].includes(erreur?.status) || !MODE_DEMO_AUTORISE) throw erreur;
    }
  }

  if (!MODE_DEMO_AUTORISE) {
    throw new ApiError(
      "Aperçu indisponible : aucun fichier n'a été renvoyé par l'API.",
      { status: 0 },
    );
  }

  enregistrerConsultationDemo(ressource?.id, version?.version_number);
  marquerSource("demo");
  const blob = construirePdfDemo(ressource, version);
  return {
    url: URL.createObjectURL(blob),
    blob,
    type: "pdf",
    nom: version?.nom_original ?? "apercu-demo.pdf",
    demo: true,
  };
}

/** Déclenche le téléchargement protégé (ou le fichier PDF de démonstration). */
export async function telechargerVersion({ ressource, version }) {
  let blob = null;
  let nom = version?.nom_original ?? "ressource";

  if (version?.fichier_url) {
    try {
      blob = await requeteFichier(version.fichier_url);
      marquerSource("live");
    } catch (erreur) {
      if ([401, 403].includes(erreur?.status) || !MODE_DEMO_AUTORISE) throw erreur;
    }
  }

  if (!blob) {
    if (!MODE_DEMO_AUTORISE) {
      throw new ApiError(
        "Téléchargement indisponible : aucun fichier n'a été renvoyé par l'API.",
        { status: 0 },
      );
    }
    enregistrerConsultationDemo(ressource?.id, version?.version_number);
    marquerSource("demo");
    blob = construirePdfDemo(ressource, version);
    nom = `${nom.replace(/\.[^.]+$/, "")}-demo.pdf`;
  }

  const url = URL.createObjectURL(blob);
  const lien = document.createElement("a");
  lien.href = url;
  lien.download = nom;
  document.body.appendChild(lien);
  lien.click();
  lien.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2_000);
  return nom;
}

/* -------------------------------------------------------------------------- */
/* Statistiques (R-05)                                                        */
/* -------------------------------------------------------------------------- */

async function statistiquesLive(ressourceId) {
  try {
    return await api.get(`/resources/${ressourceId}/statistiques/`);
  } catch (erreur) {
    if (erreur instanceof ApiError && [404, 405].includes(erreur.status)) {
      return api.get(`/resources/${ressourceId}/stats/`);
    }
    throw erreur;
  }
}

/**
 * Statistiques de toutes les ressources d'un module.
 * La liste A2 embarque déjà `statistiques` : aucun appel supplémentaire.
 */
export async function statistiquesModule({ moduleId, ressources = [] } = {}) {
  const precalculees =
    ressources.length > 0 && ressources.every((ressource) => ressource.statistiques);

  if (precalculees) {
    // La liste sérialisée embarque déjà les statistiques (A2 et repli démo) :
    // aucun appel réseau, et la source courante n'est pas modifiée.
    return ressources
      .map((ressource) => ({
        ...ressource.statistiques,
        titre: ressource.statistiques.titre ?? ressource.titre,
      }))
      .sort((a, b) => (b.total_telechargements ?? 0) - (a.total_telechargements ?? 0));
  }

  return avecRepli(
    async () => {
      const lignes = [];
      let premiereErreur = null;

      for (const ressource of ressources) {
        try {
          const statistiques =
            ressource.statistiques ?? (await statistiquesLive(ressource.id));
          lignes.push({ ...statistiques, titre: statistiques.titre ?? ressource.titre });
        } catch (erreur) {
          premiereErreur = premiereErreur ?? erreur;
        }
      }

      if (!lignes.length && premiereErreur) throw premiereErreur;
      return lignes.sort(
        (a, b) => (b.total_telechargements ?? 0) - (a.total_telechargements ?? 0),
      );
    },
    () =>
      etat()
        .ressources.filter((ressource) => ressource.module === moduleId)
        .map((ressource) => statistiquesDemo(ressource.id))
        .sort(
          (a, b) => (b.total_telechargements ?? 0) - (a.total_telechargements ?? 0),
        ),
  );
}

/* -------------------------------------------------------------------------- */
/* Questions / réponses (R-06)                                                */
/* -------------------------------------------------------------------------- */

export async function listerQuestions({ ressourceId, moduleId } = {}) {
  return avecRepli(
    async () => {
      try {
        return listeDe(await api.get(`/resources/${ressourceId}/questions/`));
      } catch (erreur) {
        if (
          erreur instanceof ApiError &&
          [404, 405].includes(erreur.status) &&
          moduleId
        ) {
          return listeDe(await api.get(`/modules/${moduleId}/forum/`));
        }
        throw erreur;
      }
    },
    () =>
      cloner(
        etat().fils.filter((fil) => !moduleId || fil.module === moduleId),
      ).sort((a, b) => new Date(b.created_at) - new Date(a.created_at)),
  );
}

export async function poserQuestion({
  ressourceId,
  moduleId,
  titre,
  contenu,
  auteur,
} = {}) {
  return avecRepli(
    async () => {
      try {
        return await api.post(`/resources/${ressourceId}/questions/`, {
          titre,
          contenu,
        });
      } catch (erreur) {
        if (
          erreur instanceof ApiError &&
          [404, 405].includes(erreur.status) &&
          moduleId
        ) {
          return api.post(`/modules/${moduleId}/forum/`, { titre, contenu });
        }
        throw erreur;
      }
    },
    () => {
      const base = etat();
      const id = Math.max(0, ...base.fils.map((fil) => fil.id)) + 1;
      const fil = {
        id,
        module: moduleId ?? 1,
        module_code: "GL301",
        auteur_nom: auteur?.nom ?? "vous",
        auteur_role: auteur?.role ?? "A1",
        titre: titre.trim(),
        contenu,
        est_resolu: false,
        created_at: new Date().toISOString(),
        reponses: [],
      };
      base.fils.push(fil);
      return cloner(fil);
    },
  );
}

export async function repondreQuestion({ questionId, contenu, auteur } = {}) {
  return avecRepli(
    async () => {
      try {
        return await api.post(`/resources/questions/${questionId}/repondre/`, {
          contenu,
        });
      } catch (erreur) {
        if (erreur instanceof ApiError && [404, 405].includes(erreur.status)) {
          return api.post(`/forum/threads/${questionId}/reponses/`, { contenu });
        }
        throw erreur;
      }
    },
    () => {
      const base = etat();
      const fil = base.fils.find((item) => item.id === questionId);
      if (!fil) throw new ApiError("Question introuvable.", { status: 404 });
      const id = Math.max(0, ...base.fils.flatMap((item) => item.reponses.map((r) => r.id))) + 1;
      const reponse = {
        id,
        auteur_nom: auteur?.nom ?? "enseignant.demo",
        auteur_role: auteur?.role ?? "A2",
        contenu,
        est_reponse_enseignant: true,
        created_at: new Date().toISOString(),
      };
      fil.reponses = [...fil.reponses, reponse];
      fil.est_resolu = true;
      return cloner(reponse);
    },
  );
}
