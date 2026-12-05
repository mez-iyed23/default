import { useCallback, useEffect, useState } from "react";

import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";

const WEEKDAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"];

function ConflictCard({ debt, onChosen }) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const choose = useCallback(
    async (sessionId) => {
      setSaving(true);
      setError("");
      try {
        const updated = await scheduleApi.chooseDebtSession(debt.debt_enrollment, sessionId);
        onChosen(updated);
      } catch (err) {
        setError(err.message || "Impossible d'enregistrer ce choix.");
      } finally {
        setSaving(false);
      }
    },
    [debt.debt_enrollment, onChosen],
  );

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-slate-200 p-4">
      <header>
        <p className="text-sm font-semibold text-ink">Module en dette #{debt.module}</p>
        <p className="text-xs text-slate-500">
          {debt.group_label ? `Groupe ${debt.group_label}` : "Toute la promotion"}
        </p>
      </header>
      {error ? <ErrorBanner message={error} onDismiss={() => setError("")} /> : null}
      {debt.conflicts.map((conflict, index) => (
        <div key={index} className="flex flex-col gap-2 rounded-md bg-amber-50 p-3">
          <p className="text-sm text-amber-900">
            Chevauchement le <strong>{WEEKDAYS[conflict.weekday]}</strong> de {conflict.start_time} a{" "}
            {conflict.end_time} entre votre module en dette et votre cohorte d'origine.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={saving}
              className={conflict.chosen_session === conflict.debt_session ? "btn-primary btn-small" : "btn-secondary btn-small"}
              onClick={() => choose(conflict.debt_session)}
            >
              Suivre la séance en dette
            </button>
            <button
              type="button"
              disabled={saving}
              className={conflict.chosen_session === conflict.home_session ? "btn-primary btn-small" : "btn-secondary btn-small"}
              onClick={() => choose(conflict.home_session)}
            >
              Suivre ma cohorte d'origine
            </button>
          </div>
          {conflict.chosen_session ? (
            <p className="text-xs text-emerald-700">
              Choix enregistré : vous suivrez{" "}
              {conflict.chosen_session === conflict.debt_session ? "la séance en dette" : "votre cohorte d'origine"} sur
              ce créneau, chaque semaine.
            </p>
          ) : (
            <p className="text-xs text-amber-700">Aucun choix enregistré pour ce creneau.</p>
          )}
        </div>
      ))}
    </div>
  );
}

/** CDC RG-21 / E-10 : l'etudiant endette choisit, en cas de chevauchement,
 * la seance (dette ou cohorte d'origine) qu'il suit a ce creneau hebdomadaire. */
export default function DebtChoicesPage() {
  const [debts, setDebts] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setError("");
    scheduleApi
      .myDebtChoices()
      .then((data) => setDebts(data.filter((debt) => debt.has_conflicts)))
      .catch((err) => setError(err.message || "Impossible de charger vos dettes."));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorBanner message={error} />;
  if (debts === null) return <p className="text-sm text-slate-500">Chargement...</p>;
  if (debts.length === 0) {
    return (
      <EmptyState
        title="Aucun choix a faire"
        description="Vous n'avez pas de module en dette dont l'horaire chevauche votre emploi du temps."
      />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-slate-600">
        Pour chaque chevauchement, choisissez la séance que vous suivrez chaque semaine (RG-21). Ce choix s'applique
        a toute la serie hebdomadaire, pas seulement a la date affichee.
      </p>
      {debts.map((debt) => (
        <ConflictCard
          key={debt.debt_enrollment}
          debt={debt}
          onChosen={(updated) =>
            setDebts((prev) => prev.map((item) => (item.debt_enrollment === updated.debt_enrollment ? updated : item)))
          }
        />
      ))}
    </div>
  );
}
