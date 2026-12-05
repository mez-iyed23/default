import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Bell,
  BookOpen,
  CalendarDays,
  Camera,
  MapPin,
} from "lucide-react";
import { Link } from "react-router-dom";

import PageHeader from "../components/ui/PageHeader";
import { Alert, Card } from "../design_system";
import { formatDateHeure } from "../components/resources/format";
import { useAuth } from "../context/AuthContext";
import PilotageCharts from "../components/dashboard/PilotageCharts";
import UserProfileCard from "../layouts/UserProfileCard";
import { mesAlertes, mesCompteurs } from "../services/attendanceApi";
import { listerNotifications } from "../services/notificationsApi";
import scheduleApi from "../schedule/services/api";

// Semaine M1 : lundi (index 0) a dimanche (index 6), comme ``/schedule/timetable/week/``.
const JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"];
const CATEGORIE = {
  academique: "Pédagogie",
  workflow: "Validation",
  systeme: "Plateforme",
  authentification: "Compte",
  autorisation: "Accès",
  integration: "Synchronisation",
};

function initiales(nom = "") {
  return nom
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((mot) => mot[0]?.toUpperCase() ?? "")
    .join("");
}

function jourInitial() {
  return (new Date().getDay() + 6) % 7; // 0 = lundi
}

function aujourdhuiIso() {
  const maintenant = new Date();
  maintenant.setMinutes(maintenant.getMinutes() - maintenant.getTimezoneOffset());
  return maintenant.toISOString().slice(0, 10);
}

function ProgressRing({ value, tone = "brand", label }) {
  const rayon = 20;
  const tour = 2 * Math.PI * rayon;
  const progression = Math.min(100, Math.max(0, value));
  const couleurs = {
    brand: "#E2001A",
    warning: "#D97706",
    danger: "#E11D48",
  };

  return (
    <svg
      role="img"
      aria-label={label}
      viewBox="0 0 52 52"
      className="size-14 shrink-0 -rotate-90"
    >
      <circle cx="26" cy="26" r={rayon} fill="none" stroke="#F1F5F9" strokeWidth="5" />
      <circle
        cx="26"
        cy="26"
        r={rayon}
        fill="none"
        stroke={couleurs[tone]}
        strokeWidth="5"
        strokeLinecap="round"
        strokeDasharray={tour}
        strokeDashoffset={tour * (1 - progression / 100)}
        className="transition-[stroke-dashoffset] duration-700 ease-out"
      />
      <text
        x="26"
        y="27"
        dominantBaseline="middle"
        textAnchor="middle"
        transform="rotate(90 26 26)"
        fill="#334155"
        fontSize="10"
        fontWeight="600"
      >
        {Math.round(progression)}%
      </text>
    </svg>
  );
}

function ModuleCard({ module }) {
  const Icone = module.icon || BookOpen;
  return (
    <article className="min-w-0 rounded-card border border-hairline bg-white p-3.5 shadow-card sm:p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <span className="mb-2 grid size-8 place-items-center rounded-lg bg-brand-50 text-brand-700">
            <Icone aria-hidden="true" className="size-4" />
          </span>
          <h3 className="truncate text-sm font-semibold text-ink" title={module.label}>
            {module.label}
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-500">{module.detail}</p>
        </div>
        <ProgressRing value={module.progress} tone={module.tone} label={module.ringLabel} />
      </div>
    </article>
  );
}

function EmptyState({ children }) {
  return (
    <p className="rounded-lg border border-dashed border-hairline bg-canvas px-3 py-5 text-center text-xs text-slate-500">
      {children}
    </p>
  );
}

function LibelleType({ seance }) {
  return seance.session_type_label || seance.session_type || "—";
}

export default function DashboardPage() {
  const { user, activeRole, roles, isDemo } = useAuth();
  const [semaine, setSemaine] = useState(null);
  const [compteurs, setCompteurs] = useState([]);
  const [alertes, setAlertes] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [demandes, setDemandes] = useState([]);
  const [jourIndex, setJourIndex] = useState(jourInitial);
  const [chargement, setChargement] = useState(true);
  const [erreurPlanning, setErreurPlanning] = useState("");
  const [erreurAcces, setErreurAcces] = useState(false);

  useEffect(() => {
    let annule = false;
    const estEtudiant = activeRole === "A1";
    // A3 n'a pas acces a M1 (403 serveur) ; enseignants et responsables suivent les rattrapages.
    const peutLireDemandes = ["A2", "N1", "N2", "N3"].includes(activeRole);

    const resultats = Promise.all([
      scheduleApi
        .week({ date: aujourdhuiIso() })
        .then((data) => ({ data }))
        .catch((error) => ({ error })),
      listerNotifications({ limite: 6 })
        .then((data) => ({ data }))
        .catch(() => ({ data: [] })),
      estEtudiant
        ? mesCompteurs()
            .then((data) => ({ data: Array.isArray(data) ? data : [] }))
            .catch(() => ({ data: [] }))
        : Promise.resolve({ data: [] }),
      estEtudiant
        ? mesAlertes()
            .then((data) => ({ data: Array.isArray(data) ? data : [] }))
            .catch(() => ({ data: [] }))
        : Promise.resolve({ data: [] }),
      peutLireDemandes
        ? scheduleApi
            .sessions({ status: "REQUESTED", is_makeup: "true", page_size: 5 })
            .then((data) => ({ data: Array.isArray(data) ? data : data?.results ?? [] }))
            .catch(() => ({ data: [] }))
        : Promise.resolve({ data: [] }),
    ]);

    resultats.then(([planning, fil, indicateurs, alertesReponse, demandesReponse]) => {
      if (annule) return;
      setErreurAcces(planning.error?.status === 403);
      if (planning.error) {
        setErreurPlanning(
          planning.error?.status === 403
            ? "Votre rôle ne permet pas de consulter l'emploi du temps."
            : planning.error?.message || "Emploi du temps indisponible.",
        );
      } else {
        setSemaine(planning.data);
        setErreurPlanning("");
      }
      setNotifications(Array.isArray(fil.data) ? fil.data : Array.isArray(fil.data?.results) ? fil.data.results : []);
      setCompteurs(indicateurs.data);
      setAlertes(alertesReponse.data);
      setDemandes(demandesReponse.data);
      setChargement(false);
    });

    return () => {
      annule = true;
    };
  }, [activeRole]);

  const estEtudiant = activeRole === "A1";
  const seances = useMemo(() => semaine?.days?.flatMap((jour) => jour.sessions) ?? [], [semaine]);
  const alertesParModule = useMemo(
    () => new Map(alertes.filter((alerte) => alerte.audience === "STUDENT").map((alerte) => [alerte.module, alerte])),
    [alertes],
  );

  const modules = useMemo(() => {
    if (estEtudiant && compteurs.length) {
      return compteurs.map((compteur) => {
        const total = Number(compteur.total_sessions) || 0;
        const presentes = Number(compteur.present_count) || 0;
        const taux = total ? (presentes / total) * 100 : 0;
        const seuilAtteint =
          compteur.threshold_reached ||
          Number(compteur.unjustified_count) >= Number(compteur.threshold_value || 2);
        const seuilApproche = !seuilAtteint && Number(compteur.unjustified_count) > 0;
        const alerte = alertesParModule.get(compteur.module);
        return {
          key: compteur.id,
          label: compteur.module_label || "Module",
          detail: `${presentes}/${total} séances suivies`,
          progress: taux,
          tone: seuilAtteint || alerte ? "danger" : seuilApproche ? "warning" : "brand",
          ringLabel: `${Math.round(taux)} % de présence`,
        };
      });
    }

    const parModule = new Map();
    seances.forEach((seance) => {
      const code = String(seance.module ?? seance.module_code ?? "");
      if (!code) return;
      const module = parModule.get(code) || {
        key: code,
        label: seance.module_name || seance.module_code || "Module",
        count: 0,
      };
      module.count += 1;
      parModule.set(code, module);
    });
    const total = [...parModule.values()].reduce((somme, module) => somme + module.count, 0);
    return [...parModule.values()]
      .sort((a, b) => a.label.localeCompare(b.label, "fr"))
      .slice(0, 6)
      .map((module) => {
        const progress = total ? (module.count / total) * 100 : 0;
        return {
          ...module,
          detail: `${module.count} séance(s) cette semaine`,
          progress,
          tone: "brand",
          ringLabel: `${Math.round(progress)} % des séances de la semaine`,
        };
      });
  }, [activeRole, alertesParModule, compteurs, estEtudiant, seances]);

  const seancesDuJour = useMemo(
    () =>
      [...(semaine?.days?.[jourIndex]?.sessions ?? [])].sort((a, b) =>
        String(a.start_time || "").localeCompare(String(b.start_time || "")),
      ),
    [jourIndex, semaine],
  );

  // Demandes de rattrapage en attente (M1) : enseignant = les siennes, N1-N3 = leur portee.
  const activitesEnseignants = useMemo(
    () =>
      demandes.slice(0, 5).map((seance) => ({
        key: `rattrapage-${seance.id}`,
        nom: seance.teacher_name || "",
        module: seance.module_name || seance.module_code || "",
        statut: "Rattrapage demandé",
        etat: `${seance.date} ${String(seance.start_time || "").slice(0, 5)}`,
      })),
    [demandes],
  );

  function prevDay() {
    setJourIndex((index) => (index + JOURS.length - 1) % JOURS.length);
  }

  function nextDay() {
    setJourIndex((index) => (index + 1) % JOURS.length);
  }

  return (
    <>
      <PageHeader
        eyebrow="PUI · R2 Pédagogie"
        title={`Bonjour ${user?.full_name?.split(" ")[0] || ""}`}
        description="Votre espace pédagogique, les séances et les informations récentes."
      />

      {isDemo ? (
        <Alert tone="warning" title="Aperçu local" className="mb-4">
          Les informations pédagogiques restent chargées depuis les services disponibles ; les
          fonctionnalités de compte en mode aperçu ne remplacent pas une session authentifiée.
        </Alert>
      ) : null}
      {erreurPlanning ? (
        <Alert tone="error" title="Emploi du temps indisponible" className="mb-4">
          {erreurPlanning}
        </Alert>
      ) : null}

      {activeRole === "N1" || activeRole === "N2" ? <PilotageCharts role={activeRole} /> : null}

      <div className="grid min-w-0 grid-cols-1 items-start gap-4 xl:grid-cols-[260px_minmax(0,1fr)_300px]">
        <aside className="hidden min-w-0 xl:block">
          <UserProfileCard />
        </aside>

        <section aria-label="Activité pédagogique" className="min-w-0 space-y-4">
          <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2">
            {chargement && !modules.length ? (
              Array.from({ length: 4 }).map((_, index) => (
                <div
                  key={index}
                  className="h-28 animate-pulse rounded-card border border-hairline bg-white"
                />
              ))
            ) : modules.length ? (
              modules.map((module) => <ModuleCard key={module.key} module={module} />)
            ) : (
              <div className="sm:col-span-2">
                <Card title={estEtudiant ? "Présences par module" : "Séances par module"}>
                  <EmptyState>
                    {estEtudiant
                      ? "Aucun indicateur de présence disponible pour le moment."
                      : "Aucune séance planifiée pour le moment."}
                  </EmptyState>
                </Card>
              </div>
            )}
          </div>

          <Card
            title="Emploi du temps du jour"
            subtitle={`${seancesDuJour.length} séance(s) · ${semaine?.days?.[jourIndex]?.date ?? "semaine en cours"}`}
            padded={false}
          >
            <div className="flex items-center justify-between gap-2 border-b border-hairline px-3 py-2.5 sm:px-4">
              <button
                type="button"
                onClick={prevDay}
                aria-label="Jour précédent"
                className="grid size-8 place-items-center rounded-lg border border-hairline text-slate-600 transition hover:bg-canvas hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
              >
                <ArrowLeft aria-hidden="true" className="size-4" />
              </button>
              <p aria-live="polite" className="text-sm font-semibold text-ink">
                {JOURS[jourIndex]}
              </p>
              <button
                type="button"
                onClick={nextDay}
                aria-label="Jour suivant"
                className="grid size-8 place-items-center rounded-lg border border-hairline text-slate-600 transition hover:bg-canvas hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
              >
                <ArrowRight aria-hidden="true" className="size-4" />
              </button>
            </div>
            {chargement ? (
              <p className="px-4 py-8 text-center text-xs text-slate-500">Chargement des séances…</p>
            ) : seancesDuJour.length ? (
              <div className="px-2 py-2 sm:px-3">
                <table className="w-full table-fixed text-left text-xs">
                  <caption className="sr-only">Séances du {JOURS[jourIndex]}</caption>
                  <thead>
                    <tr className="text-[10px] font-semibold tracking-wide text-slate-500">
                      <th className="w-[22%] px-1.5 py-2 sm:px-2">Créneau</th>
                      <th className="w-[14%] px-1.5 py-2 sm:px-2">Salle</th>
                      <th className="w-[28%] px-1.5 py-2 sm:px-2">Module</th>
                      <th className="w-[14%] px-1.5 py-2 sm:px-2">Type</th>
                      <th className="w-[22%] px-1.5 py-2 sm:px-2">Statut</th>
                    </tr>
                  </thead>
                  <tbody>
                    {seancesDuJour.map((seance) => (
                      <tr key={seance.id} className="border-t border-hairline align-top">
                        <td className="px-1.5 py-2.5 font-medium text-slate-700 sm:px-2">
                          <span className="block">
                            {String(seance.start_time || "").slice(0, 5)}
                          </span>
                          <span className="block text-slate-400">
                            {String(seance.end_time || "").slice(0, 5)}
                          </span>
                        </td>
                        <td className="px-1.5 py-2.5 text-slate-600 sm:px-2">
                          <span className="inline-flex items-center gap-1">
                            <MapPin aria-hidden="true" className="hidden size-3 shrink-0 sm:block" />
                            <span className="truncate">{seance.room_code || "—"}</span>
                          </span>
                        </td>
                        <td className="px-1.5 py-2.5 font-medium text-ink sm:px-2">
                          <span className="block truncate" title={seance.module_name || seance.module_code}>
                            {seance.module_name || seance.module_code || "—"}
                          </span>
                        </td>
                        <td className="px-1.5 py-2.5 text-slate-600 sm:px-2">
                          <span className="block truncate">
                            <LibelleType seance={seance} />
                          </span>
                        </td>
                        <td className="px-1.5 py-2.5 text-slate-600 sm:px-2">
                          <span className="block break-words">{seance.status_label || seance.status || "—"}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="px-3 py-4">
                <EmptyState>
                  {erreurPlanning || "Aucune séance pour ce jour."}
                </EmptyState>
              </div>
            )}
            {erreurAcces ? null : (
            <div className="border-t border-hairline px-3 py-3 text-right sm:px-4">
              <Link
                to="/emploi-du-temps"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 transition hover:text-brand-800"
              >
                <CalendarDays aria-hidden="true" className="size-4" />
                Ouvrir l'emploi du temps complet
                <ArrowRight aria-hidden="true" className="size-3.5" />
              </Link>
            </div>
            )}
          </Card>
        </section>

        <aside className="min-w-0 space-y-4">
          <Card
            title="Annonces & notifications"
            actions={<Bell aria-hidden="true" className="size-4 text-brand-600" />}
            padded={false}
          >
            {notifications.length ? (
              <ul className="divide-y divide-hairline">
                {notifications.slice(0, 6).map((notification) => (
                  <li key={notification.id} className="px-3 py-3 sm:px-4">
                    <p className="text-[10px] font-semibold tracking-wide text-brand-700">
                      {CATEGORIE[notification.category] || notification.category || "Information"}
                    </p>
                    <h3 className="mt-1 text-xs font-semibold leading-snug text-ink">
                      {notification.title}
                    </h3>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600">
                      {notification.message}
                    </p>
                    <time
                      dateTime={notification.created_at}
                      className="mt-1.5 block text-[10px] text-slate-400"
                    >
                      {formatDateHeure(notification.created_at)}
                    </time>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="p-3 sm:p-4">
                <EmptyState>Aucune annonce ou notification récente.</EmptyState>
              </div>
            )}
          </Card>

          <Card title="Enseignants absents / Rattrapages" padded={false}>
            {activitesEnseignants.length ? (
              <ul className="divide-y divide-hairline">
                {activitesEnseignants.map((activite) => (
                  <li key={activite.key} className="flex items-start gap-2.5 px-3 py-3 sm:px-4">
                    <span className="grid size-8 shrink-0 place-items-center rounded-full bg-brand-50 text-[10px] font-semibold text-brand-700">
                      {initiales(activite.nom) || <BookOpen aria-hidden="true" className="size-3.5" />}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold text-ink">
                        {activite.nom || "Enseignant non renseigné"}
                      </p>
                      <p className="mt-0.5 truncate text-[11px] text-slate-500">
                        {activite.module || activite.statut}
                      </p>
                      <p className="mt-1 text-[10px] font-medium text-brand-700">
                        {activite.statut}
                        {activite.etat ? ` · ${activite.etat}` : ""}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="p-3 sm:p-4">
                <EmptyState>Aucune absence ou séance de rattrapage à signaler.</EmptyState>
              </div>
            )}
          </Card>

                    {activeRole === "A1" ? (
            <div className="space-y-2">
              <Link
                to="/attendance/qr/scan"
                className="flex items-center justify-between gap-3 rounded-card border border-brand-200 bg-brand-600 px-4 py-4 text-sm font-semibold text-white shadow-card transition hover:bg-brand-700"
              >
                <span className="flex items-center gap-3">
                  <span className="grid size-10 place-items-center rounded-xl bg-white/15">
                    <Camera aria-hidden="true" className="size-5" />
                  </span>
                  <span>
                    Scanner QR Présence
                    <span className="mt-0.5 block text-xs font-normal text-white/85">Marquez votre présence en 1 scan</span>
                  </span>
                </span>
                <ArrowRight aria-hidden="true" className="size-5 shrink-0" />
              </Link>
              <Link
                to="/attendance/justifications"
                className="block rounded-card border border-brand-100 bg-brand-50 px-3 py-3 text-xs font-semibold text-brand-800 transition hover:border-brand-200"
              >
                Suivre mes justificatifs
                <span className="mt-1 block font-normal text-brand-700">
                  {compteurs.reduce((total, compteur) => total + Number(compteur.pending_count || 0), 0)} absence(s) en attente
                </span>
              </Link>
            </div>
          ) : activeRole === "A2" ? (
            <div className="space-y-2">
              <Link
                to="/attendance"
                className="block rounded-card border border-brand-100 bg-brand-50 px-3 py-3 text-xs font-semibold text-brand-800 transition hover:border-brand-200"
              >
                Faire l'appel / QR dynamique
                <span className="mt-1 block font-normal text-brand-700">
                  Gérer les feuilles de présence
                </span>
              </Link>
              <Link
                to="/resources"
                className="block rounded-card border border-hairline bg-white px-3 py-2.5 text-xs font-semibold text-ink transition hover:border-brand-200 hover:bg-brand-50/40"
              >
                Déposer ou épingler une ressource
              </Link>
            </div>
          ) : activeRole === "A3" ? (
            <Link
              to="/emploi-du-temps"
              className="block rounded-card border border-brand-100 bg-brand-50 px-3 py-3 text-xs font-semibold text-brand-800 transition hover:border-brand-200"
            >
              Consulter les salles &amp; l'EDT
              <span className="mt-1 block font-normal text-brand-700">
                Vérifier la disponibilité R13
              </span>
            </Link>
          ) : activeRole === "N1" || activeRole === "N2" || activeRole === "N3" ? (
            <div className="space-y-2">
              <Link
                to="/attendance/justifications/review"
                className="block rounded-card border border-brand-100 bg-brand-50 px-3 py-3 text-xs font-semibold text-brand-800 transition hover:border-brand-200"
              >
                Accéder au workflow {activeRole}
                <span className="mt-1 block font-normal text-brand-700">
                  Justificatifs &amp; suivi département
                </span>
              </Link>
              <Link
                to="/attendance/exclusions"
                className="block rounded-card border border-hairline bg-white px-3 py-2.5 text-xs font-semibold text-ink transition hover:border-brand-200 hover:bg-brand-50/40"
              >
                Exclusions d'examen &amp; Rapports
              </Link>
            </div>
          ) : null}
        </aside>
      </div>
    </>
  );
}
