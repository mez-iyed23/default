import { useState } from "react";
import { ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { ConflictList, formatDate, SessionCard, WEEKDAYS } from "../components/ScheduleUi";
import { conflictPayload, durationOf, isSamePlacement, moveTarget, performMove } from "../calendar/dragMove";

function weekdayOf(iso) {
  return WEEKDAYS[(new Date(`${iso}T12:00:00`).getDay() + 6) % 7];
}

/**
 * Deplacement d'une seance par formulaire : confirmation apres un
 * glisser-deposer (seance publiee : motif obligatoire) et alternative
 * accessible au glisser-deposer (ecrans tactiles, clavier).
 */
export default function MoveDialog({ session, initialTarget, onMoved, onCancel, onPending }) {
  const [date, setDate] = useState(initialTarget?.date || session.date);
  const [start, setStart] = useState(initialTarget?.start_time || session.start_time.slice(0, 5));
  const [reason, setReason] = useState("");
  const [conflicts, setConflicts] = useState([]);
  const [checked, setChecked] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const requiresReason = Boolean(session.can_move?.requires_reason);
  const target = start ? moveTarget(session, date, start) : null;
  const unchanged = target ? isSamePlacement(session, target) : true;
  const overflow = target ? target.end_time < target.start_time || target.end_time > "23:59" : false;

  const reset = () => {
    setConflicts([]);
    setChecked(null);
    setError(null);
  };

  const check = async () => {
    reset();
    setBusy(true);
    try {
      const result = await scheduleApi.checkConflicts(conflictPayload(session, target));
      setConflicts(result.conflicts || []);
      setChecked(!result.has_conflicts);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const submit = async (event) => {
    event.preventDefault();
    reset();
    setBusy(true);
    const result = await performMove({ api: scheduleApi, session, target, reason: reason.trim(), onPending });
    setBusy(false);
    if (result.ok) {
      onMoved(result.session);
      return;
    }
    setConflicts(result.conflicts);
    if (!result.conflicts.length) setError(result.message);
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <SessionCard session={session} />
      <p className="text-sm text-slate-600">
        Actuellement : {weekdayOf(session.date)} {formatDate(session.date)}, {session.start_time}-{session.end_time} (
        {durationOf(session)} min, duree conservee).
      </p>
      <div className="grid grid-cols-2 gap-3">
        <label className="field">
          Nouveau jour
          <input type="date" value={date} onChange={(event) => (reset(), setDate(event.target.value))} required />
        </label>
        <label className="field">
          Nouvelle heure de debut
          <input type="time" step="300" value={start} onChange={(event) => (reset(), setStart(event.target.value))} required />
        </label>
      </div>
      {target ? (
        <p className="text-sm">
          Nouveau creneau : <strong>
            {weekdayOf(target.date)} {formatDate(target.date)}, {target.start_time}-{target.end_time}
          </strong>
        </p>
      ) : null}
      {requiresReason ? (
        <>
          <div role="note" className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            Seance publiee : la correction est tracee (audit), l'enseignant et les etudiants concernes sont notifies et
            l'evenement est transmis a R13.
          </div>
          <label className="field">
            Motif de la correction (obligatoire)
            <input value={reason} onChange={(event) => setReason(event.target.value)} required maxLength={255} />
          </label>
        </>
      ) : (
        <p className="text-xs text-slate-500">Brouillon : aucun destinataire n'est notifie avant la publication.</p>
      )}
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      <ConflictList conflicts={conflicts} title="Creneau en conflit - la seance reste a sa place :" />
      {checked ? <p className="text-sm text-emerald-700">Creneau libre (enseignant, salle et groupe).</p> : null}
      {overflow ? <p className="text-sm text-rose-700">La seance doit se terminer le jour meme.</p> : null}
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-primary" disabled={busy || unchanged || overflow || !target}>
          {busy ? "Enregistrement..." : requiresReason ? "Confirmer la correction" : "Deplacer"}
        </button>
        <button type="button" className="btn-secondary" disabled={busy || unchanged || overflow || !target} onClick={check}>
          Verifier le creneau
        </button>
        <button type="button" className="btn-secondary" disabled={busy} onClick={onCancel}>
          Annuler
        </button>
      </div>
    </form>
  );
}
