import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, Sparkles, WifiOff } from "lucide-react";
import { Link } from "react-router-dom";

import PageHeader from "../components/ui/PageHeader";
import { Alert, Card } from "../design_system";
import { roleLabel, useAuth } from "../context/AuthContext";
import { navigationPourRole } from "../layouts/navigation";
import { api } from "../services/api";
import { listerModules } from "../services/resourcesApi";
import { listerSeances } from "../services/timetableApi";
import { listerJustificatifs, listerSessions, mesAbsences } from "../services/attendanceApi";

/**
 * Tableau de bord `/` : les indicateurs et les raccourcis dépendent du rôle
 * actif. Les compteurs sont lus sur l'API réelle ; en cas d'indisponibilité ils
 * affichent « — » plutôt qu'une valeur inventée.
 */
export default function DashboardPage() {
  const { user, activeRole, isDemo, roles } = useAuth();
  const [indicateurs, setIndicateurs] = useState(null);
  const [sante, setSante] = useState(null);

  useEffect(() => {
    let annule = false;

    (async () => {
      const valeurs = {
        modules: "—",
        seances: "—",
        presences: "—",
        justifications: "—",
      };

      const taches = [api.get("/health/").then(() => true).catch(() => false)];

      if (roles.some((code) => ["A1", "A2", "N1", "N2", "N3"].includes(code))) {
        taches.push(
          listerModules()
            .then((liste) => {
              valeurs.modules = liste.length;
            })
            .catch(() => {}),
        );
      }
      taches.push(
        listerSeances()
          .then((liste) => {
            valeurs.seances = Array.isArray(liste) ? liste.length : 0;
          })
          .catch(() => {}),
      );

      if (activeRole === "A2") {
        taches.push(
          listerSessions()
            .then((liste) => {
              valeurs.presences = Array.isArray(liste) ? liste.length : 0;
            })
            .catch(() => {}),
        );
      }
      if (activeRole === "A1") {
        taches.push(
          mesAbsences()
            .then((donnees) => {
              valeurs.presences = donnees?.total ?? 0;
            })
            .catch(() => {}),
        );
      }
      if (["N1", "N2", "N3"].includes(activeRole)) {
        taches.push(
          listerJustificatifs({ status: "PENDING" })
            .then((liste) => {
              valeurs.justifications = Array.isArray(liste) ? liste.length : 0;
            })
            .catch(() => {}),
        );
      }

      const [enLigne] = await Promise.all(taches);
      if (annule) return;
      setSante(Boolean(enLigne));
      setIndicateurs(valeurs);
    })();

    return () => {
      annule = true;
    };
  }, [activeRole, roles]);

  const sections = navigationPourRole(activeRole).filter(
    (section) => section.id !== "general" && section.id !== "commun",
  );

  const cartes = [
    { label: "Modules accessibles", valeur: indicateurs?.modules ?? "—" },
    { label: "Séances planifiées", valeur: indicateurs?.seances ?? "—" },
    {
      label: activeRole === "A1" ? "Mes absences" : "Feuilles de présence",
      valeur: indicateurs?.presences ?? "—",
    },
    { label: "Justifications en attente", valeur: indicateurs?.justifications ?? "—" },
  ];

  return (
    <>
      <PageHeader
        eyebrow={`Vue ${activeRole ?? "—"} · ${roleLabel(activeRole)}`}
        title={`Bonjour ${user?.full_name?.split(" ")[0] ?? ""}`}
        description="Emploi du temps (M1), présences (M2) et ressources pédagogiques (M3) selon le rôle accordé à votre compte."
      />

      {isDemo ? (
        <Alert tone="warning" title="Aperçu local" className="mb-4">
          L'API Django n'est pas joignable : le profil de démonstration est utilisé.
          Démarrez le backend puis reconnectez-vous pour des données réelles.
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {cartes.map((carte) => (
          <Card key={carte.label} padded={false} className="p-4">
            <p className="text-xs font-medium text-slate-500">{carte.label}</p>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">
              {carte.valeur}
            </p>
          </Card>
        ))}
      </div>

      <div className="mt-5 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card
          title="Espaces disponibles"
          subtitle="Filtrés selon le rôle actif"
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

        <Card title="État du socle">
          <div className="flex items-start gap-3">
            {sante ? (
              <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-600">
                <CheckCircle2 aria-hidden="true" className="size-5" />
              </span>
            ) : (
              <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-amber-50 text-amber-600">
                <WifiOff aria-hidden="true" className="size-5" />
              </span>
            )}
            <div className="text-sm">
              <p className="font-medium text-slate-800">
                {sante ? "API Django joignable" : "API Django injoignable"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {sante
                  ? "Les données affichées proviennent du backend unifié."
                  : "Démarrez python manage.py runserver pour les données réelles."}
              </p>
            </div>
          </div>

          <p className="mt-4 flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
            <Sparkles aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
            Rôles accordés à ce compte : {roles.join(", ") || "aucun"}.
          </p>

          <Link
            to="/design-system"
            className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:text-brand-800"
          >
            Voir le design system
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
        </Card>
      </div>
    </>
  );
}
