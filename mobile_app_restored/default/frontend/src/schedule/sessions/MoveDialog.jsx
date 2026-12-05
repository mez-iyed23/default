import { useEffect, useMemo, useState } from "react";
import { ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { ConflictList, formatDate, SessionCard, WEEKDAYS } from "../components/ScheduleUi";
import { conflictPayload, durationOf, isSamePlacement, moveTarget, performMove } from "../calendar/dragMove";
import { gridPlacements } from "../calendar/slotGrid";

function weekdayOf(iso) {
  return WEEKDAYS[(new Date(`${iso}T12:00:00`).getDay() + 6) % 7];
}

/**
 * Deplacement d'une seance par formulaire : confirmation apres un
 * glisser-deposer (seance publiee : motif obligatoire) et alternative
 * accessible au glisser-deposer (ecrans tactiles, clavier).
 *
 * Le creneau d'arrivee se choisit parmi les creneaux officiels servis par
 * ``loadGrid`` (grille du departement, Ramadan, pause) : seuls les creneaux
 * assez longs pour la duree de la seance sont proposes, au clavier comme au
 * doigt. Si la grille est indisponible, la saisie libre d'origine reste
 * disponible et un avertissement l'indique.
 */
export default function MoveDialog({ session, initialTarget, onMoved, onCancel, onPending, loadGrid }) {
  const [date, setDate] = useState(initialTarget?.date || session.date);
  const [start, setStart] = useState(initialTarget?.start_time || session.start_time.slice(0, 5));
  const [reason, setReason] = useState("");
  const [conflicts, setConflicts] = useState([]);
  const [checked, setChecked] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [slots, setSlots] = useState(null);
  const [slotState, setSlotState] = useState(loadGrid ? "loading" : "unavailable");
  const [slotError, setSlotError] = useState(null);

  const duration = durationOf(session);
  const requiresReason = Boolean(session.can_move?.requires_reason);
  const target = start ? moveTarget(session, date, start) : null;
  const unchanged = target ? isSamePlacement(session, target) : true;
  const overflow = target ? target.end_time < target.start_time || target.end_time > "23:59" : false;

  // Creneaux officiels du jour vise (grille du departement / Ramadan).
  useEffect(() => {
    if (!loadGrid) {
      setSlotState("unavailable");
      return undefined;
    }
    let alive = true;
    setSlotState("loading");
    setSlotError(null);
    loadGrid(date, session)
      .then((list) => {
        if (!alive) return;
        setSlots(list || []);
        setSlotState("ready");
      })
      .catch((err) => {
        if (!alive) return;
        setSlots(null);
        setSlotState("error");
        setSlotError(err.message);
      });
    return () => {
      alive = false;
    };
  }, [date, loadGrid, session]);

  const placements = useMemo(() => gridPlacements(slots || [], duration), [slots, duration]);

  const reset = () => {
    setConflicts([]);
    setChecked(null);
    setError(null);
  };

  const chooseDay = (value) => {
    reset();
    setDate(value);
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

      <div className="move-summary" aria-label="Deplacement : depart et arrivee">
        <div className="move-summary__side">
          <span className="move-summary__label">Depart</span>
          <span className="move-summary__value">
            {weekdayOf(session.date)} {formatDate(session.date)}
          </span>
          <span className="move-summary__time">
            {session.start_time} - {session.end_time}
          </span>
        </div>
        <span className="move-summary__arrow" aria-hidden="true">
          &rarr;
        </span>
        <div className="move-summary__side is-target">
          <span className="move-summary__label">Arrivee</span>
          <span className="move-summary__value">
            {weekdayOf(date)} {formatDate(date)}
          </span>
          <span className="move-summary__time">{target ? `${target.start_time} - ${target.end_time}` : "-"}</span>
        </div>
      </div>

      <p className="text-xs text-slate-500">
        Duree conservee : {duration} min. Aucun destinataire n'est notifie pour un brouillon ; une seance publiee
        notifie l'enseignant et les etudiants.
      </p>

      <label className="field">
        Nouveau jour
        <input type="date" value={date} onChange={(event) => chooseDay(event.target.value)} required />
      </label>

      {slotState === "loading" ? <p className="slot-picker__status">Chargement de la grille officielle...</p> : null}

      {slotState === "ready" && placements.length > 0 ? (
        <fieldset className="slot-picker">
          <legend>Creneau officiel d'arrivee</legend>
          {placements.map((placement) => {
            const selected = start === placement.start_time;
            return (
              <button
                key={placement.start_time}
                type="button"
                className="slot-choice"
                aria-pressed={selected}
                title={`${placement.start_time} - ${placement.end_time} (creneau ${placement.slot_label})`}
                onClick={() => {
                  reset();
                  setStart(placement.start_time);
                }}
              >
                {placement.start_time} - {placement.end_time}
              </button>
            );
          })}
        </fieldset>
      ) : null}

      {slotState === "ready" && placements.length === 0 ? (
        <p className="slot-picker__status is-warning">
          Aucun creneau officiel de {duration} min ce jour : choisissez un autre jour.
        </p>
      ) : null}

      {slotState === "error" || slotState === "unavailable" ? (
        <>
          <p className="slot-picker__status is-warning">
            Grille officielle indisponible{slotError ? ` (${slotError})` : ""} : saisie libre de l'heure. Le serveur
            revalide le creneau.
          </p>
          <label className="field">
            Nouvelle heure de debut
            <input type="time" step="300" value={start} onChange={(event) => (reset(), setStart(event.target.value))} required />
          </label>
        </>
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
      ) : null}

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
