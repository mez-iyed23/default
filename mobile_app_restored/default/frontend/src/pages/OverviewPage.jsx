import { ArrowRight, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

import { Alert, Button, Card, StatusBadge } from "../design_system";
import PageHeader from "../components/ui/PageHeader";
import { roleLabel, useAuth } from "../context/AuthContext";
import { navigationPourRole } from "../layouts/navigation";

const INDICATEURS = [
  { label: "Ressources M3", valeur: "24", note: "3 programmées" },
  { label: "Séances cette semaine", valeur: "6", note: "Emploi du temps M1" },
  { label: "Justifications en attente", valeur: "2", note: "File N1" },
  { label: "Taux de présence", valeur: "92 %", note: "Module GL301" },
];

export default function OverviewPage() {
  const { user, activeRole, isDemo } = useAuth();
  const sections = navigationPourRole(activeRole).filter(
    (section) => section.id !== "general" && section.id !== "commun",
  );

  return (
    <>
      <PageHeader
        eyebrow={`Vue ${activeRole ?? "—"} · ${roleLabel(activeRole)}`}
        title={`Bonjour ${user?.full_name?.split(" ")[0] ?? ""}`}
        description="Espace partagé P4 : l'emploi du temps (M1), les présences (M2) et les ressources pédagogiques (M3) s'affichent selon le rôle actif."
        actions={
          <Button
            variant="secondary"
            size="sm"
            rightIcon={<ArrowRight aria-hidden="true" className="size-4" />}
            onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
          >
            Raccourcis ci-dessous
          </Button>
        }
      />

      {isDemo ? (
        <Alert tone="warning" title="Mode aperçu de démonstration" className="mb-5">
          Aucun serveur d'authentification P1 n'a répondu : un profil local avec
          tous les rôles est utilisé. Le menu « Rôle actif » permet de vérifier
          chaque espace. Les véritables autorisations restent contrôlées par l'API.
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {INDICATEURS.map((indicateur) => (
          <Card key={indicateur.label} padded={false} className="p-4">
            <p className="text-xs font-medium text-slate-500">{indicateur.label}</p>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">
              {indicateur.valeur}
            </p>
            <p className="mt-1 text-xs text-slate-400">{indicateur.note}</p>
          </Card>
        ))}
      </div>

      <div className="mt-5 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card
          title="Espaces disponibles"
          subtitle="Filtrés automatiquement selon le rôle actif"
          className="xl:col-span-2"
        >
          {sections.length === 0 ? (
            <p className="text-sm text-slate-500">
              Aucun espace n'est associé au rôle {activeRole ?? "—"}.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {sections.flatMap((section) =>
                section.items.map((item) => {
                  const Icone = item.icon;
                  return (
                    <Link
                      key={item.to}
                      to={item.to}
                      className="group flex items-start gap-3 rounded-xl border border-slate-200 p-3 transition hover:border-brand-300 hover:bg-brand-50/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
                    >
                      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-slate-100 text-slate-600 transition group-hover:bg-brand-100 group-hover:text-brand-700">
                        <Icone aria-hidden="true" className="size-4" />
                      </span>
                      <span className="min-w-0">
                        <span className="block text-sm font-medium text-slate-800">
                          {item.label}
                        </span>
                        <span className="mt-0.5 block text-xs text-slate-500">
                          {item.description}
                        </span>
                      </span>
                    </Link>
                  );
                }),
              )}
            </div>
          )}
        </Card>

        <Card title="Statuts partagés" subtitle="Palette validée M1 / M2 / M3">
          <ul className="space-y-3 text-sm">
            <li className="flex items-center justify-between gap-3">
              <span className="text-slate-600">Présence / validation</span>
              <StatusBadge status="Présent" />
            </li>
            <li className="flex items-center justify-between gap-3">
              <span className="text-slate-600">En cours de traitement</span>
              <StatusBadge status="En attente" />
            </li>
            <li className="flex items-center justify-between gap-3">
              <span className="text-slate-600">Publication différée</span>
              <StatusBadge status="Programmé" />
            </li>
            <li className="flex items-center justify-between gap-3">
              <span className="text-slate-600">Refus / absence</span>
              <StatusBadge status="Absent" />
            </li>
          </ul>
          <Link
            to="/design-system"
            className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:text-brand-800"
          >
            Voir tous les composants
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
          <p className="mt-4 flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
            <Sparkles aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
            P2 et P3 peuvent réutiliser ces composants dès maintenant via
            <code className="mx-1 rounded bg-white px-1 py-0.5 text-[11px] text-slate-700 ring-1 ring-slate-200 ring-inset">
              ../design_system
            </code>
          </p>
        </Card>
      </div>
    </>
  );
}
