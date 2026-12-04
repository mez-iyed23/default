import { useMemo, useState } from "react";
import { EmptyState } from "../../attendance/components/Feedback";
import { formatDate, SessionCard, todayIso, WEEKDAYS } from "../components/ScheduleUi";
import {
  buildSlots,
  canDrag,
  describeLocalConflicts,
  durationOf,
  localConflicts,
  moveTarget,
  isSamePlacement,
} from "./dragMove";

/**
 * Grille hebdomadaire : une colonne par jour sur ecran large, une liste par
 * jour sur mobile (meme composant, mise en page CSS). Samedi et dimanche ne
 * sont affiches que s'ils portent des seances (ou pendant un glisser-deposer).
 *
 * Glisser-deposer (``onDropMove``) : seules les seances que le serveur declare
 * deplacables (``can_move.allowed``) sont saisissables. Pendant le glisser,
 * chaque jour affiche ses creneaux de depart ; ceux en conflit probable avec
 * les seances chargees sont refuses. ``pending`` montre la seance a sa
 * nouvelle place pendant l'enregistrement ; sans confirmation serveur elle
 * revient a sa position d'origine.
 */
export default function WeekTimetable({ week, renderActions, onDropMove, pending, busy }) {
  const [dragging, setDragging] = useState(null);
  const [hover, setHover] = useState(null);
  const allSessions = useMemo(() => (week ? week.days.flatMap((day) => day.sessions) : []), [week]);

  if (!week) return null;
  const summary = (
    <p className="text-sm text-slate-600">
      Semaine du {formatDate(week.week_start)} au {formatDate(week.week_end)} - {week.count} seance(s)
      {onDropMove && allSessions.some(canDrag) ? (
        <span className="drag-hint"> - glissez une seance vers un autre creneau pour la deplacer</span>
      ) : null}
    </p>
  );
  if (!week.count) {
    return (
      <>
        {summary}
        <EmptyState title="Aucune seance cette semaine" description="Changez de semaine ou de filtres." />
      </>
    );
  }

  const today = todayIso();
  const days = week.days.filter((day, index) => index < 5 || day.sessions.length || dragging);
  const dragEnabled = Boolean(onDropMove) && !busy;
  const slots = dragging ? buildSlots(durationOf(dragging)) : [];
  const pendingSession = pending ? allSessions.find((item) => item.id === pending.id) : null;

  const zoneState = (date, start) => {
    const target = moveTarget(dragging, date, start);
    if (isSamePlacement(dragging, target)) return { target, current: true, conflicts: [] };
    return { target, current: false, conflicts: localConflicts(dragging, target, allSessions) };
  };

  const endDrag = () => {
    setDragging(null);
    setHover(null);
  };

  return (
    <>
      {summary}
      <div className={`week-grid ${dragging ? "is-dragging" : ""}`} style={{ "--days": days.length }}>
        {days.map((day) => (
          <section
            key={day.date}
            className={`week-day ${day.date === today ? "is-today" : ""}`}
            aria-label={`${WEEKDAYS[day.weekday - 1]} ${formatDate(day.date)}`}
            aria-current={day.date === today ? "date" : undefined}
          >
            <header className="week-day__header">
              <span>
                {WEEKDAYS[day.weekday - 1]}
                {day.date === today ? <span className="today-badge">Aujourd'hui</span> : null}
              </span>
              <span className="text-xs text-slate-500">{formatDate(day.date)}</span>
            </header>

            {dragging ? (
              <div className="drop-zones" role="list" aria-label={`Creneaux du ${formatDate(day.date)}`}>
                {slots.map((start) => {
                  const { target, current, conflicts } = zoneState(day.date, start);
                  const key = `${day.date}-${start}`;
                  const invalid = conflicts.length > 0;
                  const label = current
                    ? "Position actuelle"
                    : invalid
                      ? `Conflit : ${describeLocalConflicts(conflicts)}`
                      : `Deposer ${target.start_time}-${target.end_time}`;
                  return (
                    <div
                      key={key}
                      role="listitem"
                      data-drop-date={day.date}
                      data-drop-start={start}
                      title={label}
                      aria-label={`${start} : ${label}`}
                      className={`drop-zone ${current ? "is-current" : invalid ? "is-invalid" : "is-valid"} ${
                        hover === key ? "is-hover" : ""
                      }`}
                      onDragOver={(event) => {
                        if (current || invalid) return; // pas de preventDefault : depot refuse
                        event.preventDefault();
                        event.dataTransfer.dropEffect = "move";
                        if (hover !== key) setHover(key);
                      }}
                      onDragLeave={() => setHover((value) => (value === key ? null : value))}
                      onDrop={(event) => {
                        event.preventDefault();
                        const session = dragging;
                        endDrag();
                        if (!current && !invalid) onDropMove(session, target);
                      }}
                    >
                      <span>{start}</span>
                      {invalid ? <span aria-hidden="true">x</span> : null}
                    </div>
                  );
                })}
              </div>
            ) : null}

            {pending && pendingSession && pending.date === day.date ? (
              <div className="schedule-card-pending" aria-live="polite">
                <SessionCard session={{ ...pendingSession, start_time: pending.start_time, end_time: pending.end_time }} />
                <p className="text-xs font-medium text-sky-700">Enregistrement du deplacement...</p>
              </div>
            ) : null}

            {day.sessions.length === 0 && !(pending && pending.date === day.date) ? (
              <p className="px-2 py-3 text-xs text-slate-400">Libre</p>
            ) : (
              day.sessions.map((session) => {
                const draggable = dragEnabled && canDrag(session);
                const moving = pending?.id === session.id || dragging?.id === session.id;
                return (
                  <div
                    key={session.id}
                    className={`schedule-card-wrapper ${draggable ? "is-draggable" : ""} ${moving ? "is-moving" : ""}`}
                    draggable={draggable}
                    data-session-id={session.id}
                    aria-grabbed={draggable ? dragging?.id === session.id : undefined}
                    title={
                      draggable
                        ? session.can_move.requires_reason
                          ? "Glisser pour corriger (motif demande)"
                          : "Glisser pour deplacer"
                        : session.can_move && !session.can_move.allowed && onDropMove
                          ? session.can_move.reason
                          : undefined
                    }
                    onDragStart={(event) => {
                      event.dataTransfer.effectAllowed = "move";
                      event.dataTransfer.setData("text/plain", String(session.id));
                      // Differe : modifier le DOM pendant dragstart annule le glisser (Chrome).
                      window.setTimeout(() => setDragging(session), 0);
                    }}
                    onDragEnd={endDrag}
                  >
                    <SessionCard session={session} actions={renderActions?.(session)} />
                  </div>
                );
              })
            )}
          </section>
        ))}
      </div>
    </>
  );
}
