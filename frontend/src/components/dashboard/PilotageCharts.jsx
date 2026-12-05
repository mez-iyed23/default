import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { Card, ErrorState, Skeleton } from "../../design_system";
import { rapportPresences } from "../../services/attendanceApi";
import scheduleApi from "../../schedule/services/api";

// Couleurs validées (lightness, chroma, séparation daltonisme) : voir PR.
const SERIE = "#257de0";
const ETATS = [
  { cle: "present", libelle: "Présent", couleur: "#0aac23" },
  { cle: "justified", libelle: "Absence justifiée", couleur: "#257de0" },
  { cle: "unjustified", libelle: "Absence non justifiée", couleur: "#dc3c3d" },
  { cle: "pending", libelle: "Justificatif en attente", couleur: "#f2a600" },
];
const CHARGE = {
  OVERLOAD: "Surcharge",
  UNDERLOAD: "Sous-charge",
  BALANCED: "Équilibrée",
};

const nombre = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

function periodeAcademique() {
  const aujourdhui = new Date();
  const annee = aujourdhui.getMonth() >= 8 ? aujourdhui.getFullYear() : aujourdhui.getFullYear() - 1;
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  return { date_from: `${annee}-09-01`, date_to: iso(aujourdhui) };
}

function formatJour(iso) {
  const [a, m, j] = iso.split("-");
  return `${j}/${m}/${a}`;
}

function TableDonnees({ colonnes, lignes }) {
  return (
    <details className="mt-3 text-xs">
      <summary className="cursor-pointer select-none font-medium text-slate-600 hover:text-ink">
        Voir les données
      </summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full text-start">
          <thead>
            <tr className="text-slate-500">
              {colonnes.map((c) => (
                <th key={c} className="py-1 pe-3 text-start font-medium">{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lignes.map((ligne, i) => (
              <tr key={i} className="border-t border-hairline">
                {ligne.map((v, j) => (
                  <td key={j} className="py-1 pe-3 tabular-nums text-slate-700">{v}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/** Barres horizontales à une série, valeur en fin de barre, info-bulle au survol/focus. */
function Barres({ items, max, format, unite = "", legendeVide }) {
  const [actif, setActif] = useState(null);
  if (!items.length) {
    return <p className="py-6 text-center text-sm text-slate-500">{legendeVide}</p>;
  }
  const plafond = max ?? Math.max(...items.map((i) => i.valeur), 1);
  return (
    <ul className="space-y-2.5">
      {items.map((item, index) => {
        const largeur = Math.max(0, Math.min(100, (item.valeur / plafond) * 100));
        return (
          <li
            key={item.cle}
            tabIndex={0}
            onMouseEnter={() => setActif(index)}
            onMouseLeave={() => setActif(null)}
            onFocus={() => setActif(index)}
            onBlur={() => setActif(null)}
            aria-label={`${item.libelle} : ${format(item.valeur)}${unite}${item.detail ? `, ${item.detail}` : ""}`}
            className="relative grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)_3.5rem] items-center gap-3 rounded-md outline-none focus-visible:ring-2 focus-visible:ring-brand-600/30"
          >
            <span className="truncate text-xs text-slate-600" title={item.libelle}>{item.libelle}</span>
            <span className="relative h-3 rounded-e-[4px] bg-slate-100">
              <span
                className="absolute inset-y-0 start-0 rounded-e-[4px] transition-[width] duration-300"
                style={{ width: `${largeur}%`, backgroundColor: item.couleur ?? SERIE, minWidth: item.valeur > 0 ? 3 : 0 }}
              />
              {item.repere != null ? (
                <span
                  aria-hidden="true"
                  className="absolute -inset-y-1 w-0.5 rounded bg-ink"
                  style={{ insetInlineStart: `${Math.min(100, (item.repere / plafond) * 100)}%` }}
                />
              ) : null}
            </span>
            <span className="text-end text-xs font-medium tabular-nums text-ink">
              {format(item.valeur)}{unite}
            </span>
            {actif === index ? (
              <span
                role="tooltip"
                className="pointer-events-none absolute -top-9 start-36 z-10 whitespace-nowrap rounded-md bg-ink px-2.5 py-1.5 text-[11px] text-white shadow-overlay"
              >
                <strong className="font-semibold">{item.libelle}</strong> · {format(item.valeur)}{unite}
                {item.detail ? ` · ${item.detail}` : ""}
              </span>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}

function RepartitionPointages({ totaux }) {
  const [actif, setActif] = useState(null);
  const total = ETATS.reduce((s, e) => s + (totaux?.[e.cle] ?? 0), 0);
  if (!total) {
    return <p className="py-6 text-center text-sm text-slate-500">Aucun pointage enregistré sur la période.</p>;
  }
  return (
    <div>
      <div className="relative flex h-4 w-full gap-0.5" role="img" aria-label={ETATS.map((e) => `${e.libelle} ${totaux[e.cle] ?? 0}`).join(", ")}>
        {ETATS.map((e) => {
          const v = totaux[e.cle] ?? 0;
          if (!v) return null;
          return (
            <span
              key={e.cle}
              onMouseEnter={() => setActif(e.cle)}
              onMouseLeave={() => setActif(null)}
              className="h-full first:rounded-s-[4px] last:rounded-e-[4px]"
              style={{ width: `${(v / total) * 100}%`, backgroundColor: e.couleur }}
            />
          );
        })}
        {actif ? (
          <span role="tooltip" className="pointer-events-none absolute -top-9 start-0 z-10 whitespace-nowrap rounded-md bg-ink px-2.5 py-1.5 text-[11px] text-white shadow-overlay">
            {ETATS.find((e) => e.cle === actif).libelle} · {totaux[actif]} ({nombre.format((totaux[actif] / total) * 100)} %)
          </span>
        ) : null}
      </div>
      <ul className="mt-3 grid grid-cols-1 gap-x-4 gap-y-1.5 sm:grid-cols-2">
        {ETATS.map((e) => {
          const v = totaux[e.cle] ?? 0;
          return (
            <li key={e.cle} className="flex items-center gap-2 text-xs text-slate-600">
              <span aria-hidden="true" className="size-2.5 shrink-0 rounded-sm" style={{ backgroundColor: e.couleur }} />
              <span className="min-w-0 flex-1 truncate">{e.libelle}</span>
              <span className="font-medium tabular-nums text-ink">{v}</span>
              <span className="w-12 text-end tabular-nums text-slate-500">{nombre.format((v / total) * 100)} %</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Tuile({ libelle, valeur, detail }) {
  return (
    <div className="rounded-card border border-hairline bg-white px-4 py-3">
      <p className="text-xs text-slate-500">{libelle}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-ink">{valeur}</p>
      {detail ? <p className="mt-0.5 text-[11px] text-slate-500">{detail}</p> : null}
    </div>
  );
}

function BlocCarte({ titre, sousTitre, etat, onRetry, lien, children, className = "" }) {
  return (
    <Card
      title={titre}
      subtitle={sousTitre}
      className={className}
      actions={lien ? <Link to={lien.to} className="text-xs font-medium text-brand-700 hover:underline">{lien.libelle}</Link> : null}
    >
      {etat.chargement ? (
        <div className="space-y-2.5">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-3" />)}
        </div>
      ) : etat.erreur ? (
        <ErrorState title="Données indisponibles" description={etat.erreur} onRetry={onRetry} />
      ) : (
        children
      )}
    </Card>
  );
}

function useDonnees(charger) {
  const [etat, setEtat] = useState({ chargement: true, erreur: null, donnees: null });
  const relancer = useCallback(() => {
    setEtat({ chargement: true, erreur: null, donnees: null });
    charger()
      .then((donnees) => setEtat({ chargement: false, erreur: null, donnees }))
      .catch((e) => setEtat({ chargement: false, erreur: e?.message ?? "Erreur de chargement.", donnees: null }));
  }, [charger]);
  useEffect(() => {
    relancer();
  }, [relancer]);
  return [etat, relancer];
}

/**
 * Tableau de bord de pilotage (N1 département, N2 faculté) : indicateurs
 * calculés par l'API dans le périmètre du rôle actif.
 */
export default function PilotageCharts({ role }) {
  const [periode] = useState(periodeAcademique);
  const estFaculte = role === "N2";

  const chargerPresences = useCallback(() => rapportPresences(), []);
  const chargerSalles = useCallback(() => scheduleApi.occupancy(periode), [periode]);
  const chargerCharge = useCallback(() => scheduleApi.workload(periode), [periode]);
  const chargerDepartements = useCallback(() => scheduleApi.departments(periode), [periode]);

  const [presences, relancerPresences] = useDonnees(chargerPresences);
  const [salles, relancerSalles] = useDonnees(chargerSalles);
  const [charge, relancerCharge] = useDonnees(estFaculte ? chargerDepartements : chargerCharge);

  const totaux = presences.donnees?.totals;
  const sousTitrePeriode = `Du ${formatJour(periode.date_from)} au ${formatJour(periode.date_to)}`;

  const itemsSalles = (salles.donnees?.results ?? [])
    .slice()
    .sort((a, b) => b.occupancy_pct - a.occupancy_pct)
    .map((s) => ({
      cle: s.room_id,
      libelle: s.code,
      valeur: s.occupancy_pct,
      detail: `${nombre.format(s.booked_hours)} h sur ${nombre.format(s.offer_hours)} h · ${s.session_count} séance(s)`,
    }));

  const itemsEtudiants = (presences.donnees?.students ?? [])
    .filter((s) => s.total_sessions > 0)
    .sort((a, b) => a.attendance_rate - b.attendance_rate)
    .slice(0, 8)
    .map((s) => ({
      cle: s.student_id,
      libelle: s.name,
      valeur: s.attendance_rate,
      detail: `${s.present}/${s.total_sessions} présent(s) · ${s.unjustified} non justifiée(s)`,
    }));

  const itemsCharge = (charge.donnees?.results ?? []).map((t) =>
    estFaculte
      ? {
          cle: t.department_id,
          libelle: t.department,
          valeur: t.booked_hours,
          detail: `${t.session_count} séance(s) · occupation ${nombre.format(t.occupancy_pct)} %`,
        }
      : {
          cle: t.teacher_id,
          libelle: t.teacher,
          valeur: t.total_hours,
          repere: t.reference_hours,
          detail: `référence ${nombre.format(t.reference_hours)} h · ${CHARGE[t.status] ?? t.status}`,
        },
  );
  const maxCharge = estFaculte
    ? undefined
    : Math.max(1, ...itemsCharge.map((i) => Math.max(i.valeur, i.repere ?? 0)));

  return (
    <section aria-label="Indicateurs de pilotage" className="mb-4 space-y-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {presences.chargement ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-[88px] rounded-card" />)
        ) : totaux ? (
          <>
            <Tuile libelle="Taux de présence" valeur={`${nombre.format(totaux.attendance_rate ?? 0)} %`} detail={`${totaux.students} étudiant(s) suivis`} />
            <Tuile libelle="Pointages enregistrés" valeur={totaux.sessions} detail={`${totaux.present} présence(s)`} />
            <Tuile libelle="Absences non justifiées" valeur={totaux.unjustified} detail={`${totaux.absent} absence(s) au total`} />
            <Tuile libelle="Justificatifs en attente" valeur={totaux.pending} detail="À traiter par le département" />
          </>
        ) : null}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <BlocCarte
          titre="Répartition des pointages"
          sousTitre={estFaculte ? "Périmètre faculté" : "Périmètre département"}
          etat={presences}
          onRetry={relancerPresences}
          lien={{ to: "/attendance/reports", libelle: "Rapport complet" }}
        >
          <RepartitionPointages totaux={totaux} />
          <TableDonnees
            colonnes={["État", "Nombre"]}
            lignes={ETATS.map((e) => [e.libelle, totaux?.[e.cle] ?? 0])}
          />
        </BlocCarte>

        <BlocCarte
          titre="Occupation des salles"
          sousTitre={`${sousTitrePeriode} · % des heures disponibles`}
          etat={salles}
          onRetry={relancerSalles}
          lien={{ to: "/emploi-du-temps/rapports", libelle: "Rapports" }}
        >
          <Barres items={itemsSalles} max={100} format={nombre.format} unite=" %" legendeVide="Aucune salle dans votre périmètre." />
          <TableDonnees
            colonnes={["Salle", "Occupation", "Heures réservées", "Séances"]}
            lignes={(salles.donnees?.results ?? []).map((s) => [s.code, `${nombre.format(s.occupancy_pct)} %`, nombre.format(s.booked_hours), s.session_count])}
          />
        </BlocCarte>

        {!estFaculte ? (
          <BlocCarte
            titre="Étudiants les moins assidus"
            sousTitre="Taux de présence, 8 plus faibles"
            etat={presences}
            onRetry={relancerPresences}
          >
            <Barres items={itemsEtudiants} max={100} format={nombre.format} unite=" %" legendeVide="Aucun pointage étudiant sur la période." />
            <TableDonnees
              colonnes={["Étudiant", "Présence", "Présent", "Non justifiées"]}
              lignes={(presences.donnees?.students ?? []).map((s) => [s.name, `${nombre.format(s.attendance_rate)} %`, `${s.present}/${s.total_sessions}`, s.unjustified])}
            />
          </BlocCarte>
        ) : null}

        <BlocCarte
          titre={estFaculte ? "Comparaison des départements" : "Charge enseignante"}
          sousTitre={
            estFaculte
              ? `${sousTitrePeriode} · heures de salle réservées`
              : `${sousTitrePeriode} · heures hebdomadaires, trait = référence`
          }
          etat={charge}
          onRetry={relancerCharge}
          lien={{ to: "/emploi-du-temps/rapports", libelle: "Détail" }}
          className={estFaculte ? "lg:col-span-2" : ""}
        >
          <Barres
            items={itemsCharge}
            max={maxCharge}
            format={nombre.format}
            unite=" h"
            legendeVide={estFaculte ? "Aucun département dans votre périmètre." : "Aucun enseignant dans votre périmètre."}
          />
          <TableDonnees
            colonnes={estFaculte ? ["Département", "Heures", "Séances", "Occupation", "Étudiants"] : ["Enseignant", "Heures/sem.", "Référence", "Statut"]}
            lignes={(charge.donnees?.results ?? []).map((t) =>
              estFaculte
                ? [t.department, nombre.format(t.booked_hours), t.session_count, `${nombre.format(t.occupancy_pct)} %`, t.student_count]
                : [t.teacher, nombre.format(t.total_hours), nombre.format(t.reference_hours), CHARGE[t.status] ?? t.status],
            )}
          />
        </BlocCarte>
      </div>
    </section>
  );
}
