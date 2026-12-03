import { useMemo, useState } from "react";
import { Download, Eye, Upload } from "lucide-react";

import PageHeader from "../components/ui/PageHeader";
import {
  Alert,
  Button,
  Card,
  DataTable,
  StatusBadge,
} from "../design_system";
import { useAuth } from "../context/AuthContext";

/**
 * Données d'exemple alignées sur le backend M3 :
 *  - `est_publie === false` → publication programmée (« Programmé »)
 *  - les catégories correspondent à `ResourceCategory` (COURS, TD, TP, ANNALES, BIBLIOGRAPHIES)
 */
const RESSOURCES = [
  {
    id: 1,
    titre: "Support de cours (épinglé)",
    categorie: "COURS",
    version: "v2",
    note: "Ajout des schémas d'architecture",
    epingle: true,
    est_publie: true,
    taille: "2,4 Mo",
  },
  {
    id: 2,
    titre: "TD 1 — exercices",
    categorie: "TD",
    version: "v1",
    note: "Version initiale",
    epingle: false,
    est_publie: true,
    taille: "860 Ko",
  },
  {
    id: 3,
    titre: "Corrigé TD 1 (programmé)",
    categorie: "TD",
    version: "v1",
    note: "Version initiale programmée",
    epingle: false,
    est_publie: false,
    taille: "1,1 Mo",
  },
  {
    id: 4,
    titre: "Annales 2025",
    categorie: "ANNALES",
    version: "v1",
    note: "Sujet + corrigé",
    epingle: false,
    est_publie: true,
    taille: "3,2 Mo",
  },
];

const FILTRES = [
  { id: "tous", label: "Toutes" },
  { id: "publiees", label: "Publiées" },
  { id: "programmees", label: "Programmées" },
];

const COLONNES = [
  {
    key: "titre",
    header: "Ressource",
    render: (ressource) => (
      <div className="min-w-0">
        <p className="flex items-center gap-2 font-medium text-slate-800">
          <span className="max-w-56 truncate">{ressource.titre}</span>
          {ressource.epingle ? (
            <span className="rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700">
              ÉPINGLÉE
            </span>
          ) : null}
        </p>
        <p className="text-xs text-slate-500">{ressource.note}</p>
      </div>
    ),
  },
  {
    key: "categorie",
    header: "Catégorie",
    render: (ressource) => (
      <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
        {ressource.categorie}
      </span>
    ),
  },
  { key: "version", header: "Version" },
  { key: "taille", header: "Taille" },
  {
    key: "statut",
    header: "Statut",
    render: (ressource) => (
      <StatusBadge
        status={ressource.est_publie ? "Publié" : "Programmé"}
        size="sm"
      />
    ),
  },
  {
    key: "actions",
    header: "",
    align: "right",
    render: () => (
      <div className="flex items-center justify-end gap-1">
        <Button variant="ghost" size="sm" aria-label="Aperçu" title="Aperçu protégé (?inline=true)">
          <Eye aria-hidden="true" className="size-4" />
        </Button>
        <Button variant="ghost" size="sm" aria-label="Télécharger" title="Téléchargement protégé">
          <Download aria-hidden="true" className="size-4" />
        </Button>
      </div>
    ),
  },
];

export default function ResourcesPage() {
  const { activeRole } = useAuth();
  const [filtre, setFiltre] = useState("tous");
  const [recherche, setRecherche] = useState("");

  const lignes = useMemo(() => {
    const texte = recherche.trim().toLowerCase();
    return RESSOURCES.filter((ressource) => {
      if (filtre === "publiees" && !ressource.est_publie) return false;
      if (filtre === "programmees" && ressource.est_publie) return false;
      if (!texte) return true;
      return `${ressource.titre} ${ressource.categorie}`
        .toLowerCase()
        .includes(texte);
    });
  }, [filtre, recherche]);

  return (
    <>
      <PageHeader
        eyebrow="M3 · Ressources pédagogiques"
        title="Ressources"
        description="Cours, TD, TP, annales et bibliographies — les ressources programmées restent invisibles pour les étudiants avant leur date de publication."
        actions={
          <Button
            size="sm"
            leftIcon={<Upload aria-hidden="true" className="size-4" />}
            disabled={activeRole === "A1"}
            title={
              activeRole === "A1"
                ? "Réservé aux enseignants (A2)"
                : "Disponible avec l'API M3"
            }
          >
            Déposer une ressource
          </Button>
        }
      />

      <Alert tone="info" title="Données d'exemple" className="mb-4">
        Les appels réels utiliseront <code>GET /api/v1/resources/?module=&lt;id&gt;</code>,
        avec aperçu via <code>?inline=true</code> sur l'endpoint de téléchargement
        protégé. Aucun fichier n'est servi depuis <code>/media/</code>.
      </Alert>

      <Card
        title="Ressources du module GL301"
        subtitle={`${lignes.length} ressource(s) affichée(s)`}
        padded={false}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="recherche-ressource" className="sr-only">
              Rechercher une ressource
            </label>
            <input
              id="recherche-ressource"
              value={recherche}
              onChange={(event) => setRecherche(event.target.value)}
              placeholder="Rechercher…"
              className="h-9 w-40 rounded-lg border border-slate-300 px-3 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none sm:w-56"
            />
            <div className="inline-flex overflow-hidden rounded-lg border border-slate-200">
              {FILTRES.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => setFiltre(option.id)}
                  aria-pressed={filtre === option.id}
                  className={[
                    "px-2.5 py-1.5 text-xs font-medium transition",
                    filtre === option.id
                      ? "bg-slate-900 text-white"
                      : "bg-white text-slate-600 hover:bg-slate-50",
                  ].join(" ")}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>
        }
      >
        <div className="p-3 sm:p-4">
          <DataTable
            columns={COLONNES}
            rows={lignes}
            caption="Ressources du module"
            emptyMessage="Aucune ressource ne correspond à ce filtre."
          />
        </div>
      </Card>
    </>
  );
}
