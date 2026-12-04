import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

import { Alert, Card, DataTable } from "../../design_system";
import { statistiquesModule } from "../../services/resourcesApi";

const COLONNES = [
  {
    key: "titre",
    header: "Ressource",
    render: (ligne) => (
      <span className="block max-w-[16rem] truncate font-medium text-slate-800">
        {ligne.titre}
      </span>
    ),
  },
  {
    key: "total_telechargements",
    header: "Consultations",
    align: "right",
    render: (ligne) => (
      <span className="tabular-nums">
        {ligne.total_telechargements ?? 0}
      </span>
    ),
  },
  {
    key: "etudiants_uniques",
    header: "Étudiants atteints",
    align: "right",
    render: (ligne) => (
      <span className="tabular-nums">
        {ligne.etudiants_uniques ?? 0}
        <span className="text-slate-400">
          {" / "}
          {ligne.total_etudiants_inscrits ?? 0}
        </span>
      </span>
    ),
  },
  {
    key: "taux_visualisation",
    header: "Taux",
    align: "right",
    render: (ligne) => {
      const taux = Number(ligne.taux_visualisation ?? 0);
      return (
        <span className="inline-flex items-center justify-end gap-2">
          <span className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-slate-100 sm:block">
            <span
              className="block h-full rounded-full bg-brand-500"
              style={{ width: `${Math.min(100, Math.max(0, taux))}%` }}
            />
          </span>
          <span className="tabular-nums">{taux} %</span>
        </span>
      );
    },
  },
  {
    key: "par_version",
    header: "Par version",
    render: (ligne) =>
      (ligne.par_version ?? []).length ? (
        <span className="text-xs text-slate-500">
          {(ligne.par_version ?? [])
            .map((version) => `${version.version} : ${version.telechargements}`)
            .join(" · ")}
        </span>
      ) : (
        "—"
      ),
  },
];

/**
 * R-05 — synthèse des consultations par ressource du module.
 * Réservée à l'encadrement (A2 / N1 / N2 / N3).
 */
export default function StatisticsSection({ moduleId, ressources = [], moduleCode }) {
  const [lignes, setLignes] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);

  useEffect(() => {
    let annule = false;
    if (!moduleId) {
      setLignes([]);
      setChargement(false);
      return undefined;
    }

    setChargement(true);
    setErreur(null);

    statistiquesModule({ moduleId, ressources })
      .then((resultat) => {
        if (!annule) setLignes(resultat);
      })
      .catch((error) => {
        if (annule) return;
        setLignes([]);
        setErreur(error?.message ?? "Statistiques indisponibles.");
      })
      .finally(() => {
        if (!annule) setChargement(false);
      });

    return () => {
      annule = true;
    };
  }, [moduleId, ressources]);

  const totalConsultations = lignes.reduce(
    (somme, ligne) => somme + (ligne.total_telechargements ?? 0),
    0,
  );

  return (
    <Card
      title="Statistiques de consultation"
      subtitle={
        moduleCode
          ? `${moduleCode} — ${totalConsultations} consultation(s) enregistrée(s)`
          : "Consultations et téléchargements par ressource"
      }
      padded={false}
      actions={
        chargement ? (
          <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
            <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
            Calcul…
          </span>
        ) : null
      }
    >
      <div className="p-3 sm:p-4">
        {erreur ? (
          <Alert tone="warning" title="Statistiques non disponibles">
            {erreur}
          </Alert>
        ) : (
          <DataTable
            columns={COLONNES}
            rows={lignes}
            rowKey="resource_id"
            loading={chargement}
            caption="Statistiques de consultation des ressources du module"
            emptyMessage="Aucune consultation enregistrée pour ce module."
            dense
          />
        )}
      </div>
      <p className="border-t border-slate-100 px-4 py-2.5 text-[11px] text-slate-500 sm:px-6">
        Une consultation est comptée à chaque aperçu ou téléchargement protégé.
        Les étudiants uniques sont rapportés aux étudiants inscrits au module.
      </p>
    </Card>
  );
}
