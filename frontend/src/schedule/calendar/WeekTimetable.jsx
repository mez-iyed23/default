import { useEffect, useMemo, useState } from "react";
import { GripVertical } from "lucide-react";
import { EmptyState } from "../../attendance/components/Feedback";
import { formatDate, SessionCard, todayIso, WEEKDAYS } from "../components/ScheduleUi";
import {
  canDrag,
  describeLocalConflicts,
  durationOf,
  isSamePlacement,
  localConflicts,
} from "./dragMove";
import { gridPlacements } from "./slotGrid";

/**
 * Grille hebdomadaire : une colonne par jour sur ecran large, une liste par
 * jour sur mobile (meme composant, mise en page CSS). Samedi et dimanche ne
 * sont affiches que s'ils portent des seances (ou pendant un glisser-deposer).
 *
 * Glisser-deposer (``onDropMove``) : seules les seances que le serveur declare
 * deplacables (``can_move.allowed``) sont saisissables. Les cibles de depot
 * sont les creneaux officiels servis par ``loadGrid`` (grille du departement,
 * variante Ramadan, pause comprise) : aucun creneau fixe code en dur, et aucun
 * creneau qui ne pourrait pas accueillir la duree de la seance. Un apercu
 * flottant suit le pointeur et un statut ``aria-live`` annonce la cible ; le
 * bouton « Deplacer » reste l'alternative tactile et clavier.
 * ``pending`` montre la seance a sa nouvelle place pendant l'enregistrement ;
 * sans confirmation serveur elle revient a sa position d'origine.
 */
export default function WeekTimetable({ week, renderActions, onDropMove, loadGrid, pending, busy }) {
  const [dragging, setDragging] = useState(null);
  const [hover, setHover] = useState(null);
  const [pointer, setPointer] = useState(null);
  const [grids, setGrids] = useState(null);
  const [gridState, setGridState] = useState("idle");
  const [gridError, setGridError] = useState(null);
  const allSessions = useMemo(() => (week ? week.days.flatMap((day) => day.sessions) : []), [week]);

  // Grille officielle des jours affiches, chargee au premier glisser puis
  // gardee en memoire tant que la semaine ne change pas.
  useEffect(() => {
    if (!dragging || !week) return undefined;
    if (!loadGrid) {
      // Aucune grille disponible : on ne propose aucune cible plutot qu'une
      // grille codee en dur.
      setGrids(null);
      setGridState("error");
      setGridError("Grille horaire indisponible.");
      return undefined;
    }
    let alive = true;
    setGridState("loading");
    setGridError(null);
    Promise.all(
      week.days.map((day) =>
        Promise.resolve()
          .then(() => loadGrid(day.date, dragging))
          .then((slots) => [day.date, slots || []]),
      ),
    )
      .then((entries) => {
        if (!alive) return;
        setGrids(Object.fromEntries(entries));
        setGridState("ready");
      })
      .catch((error) => {
        if (!alive) return;
        setGrids(null);
        setGridState("error");
        setGridError(error?.message || "Grille horaire indisponible.");
      });
    return () => {
      alive = false;
    };
  }, [dragging, loadGrid, week]);

  if (!week) return null;

  const summary = (
    <p className="text-sm text-slate-600">
      Semaine du {formatDate(week.week_start)} au {formatDate(week.week_end)} - {week.count} seance(s)
      {onDropMove && allSessions.some(canDrag) ? (
        <span className="drag-hint"> - glissez une séance vers un autre créneau (ou bouton « Déplacer »)</span>
      ) : null}
    </p>
  );
  if (!week.count) {
    return (
      <>
        {summary}
        <EmptyState title="Aucune séance cette semaine" description="Changez de semaine ou de filtres." />
      </>
    );
  }

  const today = todayIso();
  const days = week.days.filter((day, index) => index < 5 || day.sessions.length || dragging);
  const dragEnabled = Boolean(onDropMove) && !busy;
  const pendingSession = pending ? allSessions.find((item) => item.id === pending.id) : null;
  const duration = dragging ? durationOf(dragging) : 0;

  const placementsFor = (date) => (dragging && grids?.[date] ? gridPlacements(grids[date], duration) : []);

  const zoneState = (date, placement) => {
    const target = { date, start_time: placement.start_time, end_time: placement.end_time };
    if (isSamePlacement(dragging, target)) return { target, current: true, conflicts: [] };
    return { target, current: false, conflicts: localConflicts(dragging, target, allSessions) };
  };

  const endDrag = () => {
    setDragging(null);
    setHover(null);
    setPointer(null);
  };

  const hoverLabel = !dragging
    ? ""
    : !hover
      ? "Choisissez un créneau de destination."
      : hover.conflicts.length
        ? `Cible ${formatDate(hover.target.date)} ${hover.target.start_time} : conflit, dépôt refusé (${describeLocalConflicts(
            hover.conflicts,
          )}).`
        : `Cible ${formatDate(hover.target.date)} ${hover.target.start_time} - ${hover.target.end_time} : depot possible.`;

  const zonesFor = (day) => {
    if (gridState === "loading" || gridState === "idle") {
      return <p className="drop-zones__status">Chargement de la grille officielle...</p>;
    }
    if (gridState === "error") {
      return <p className="drop-zones__status is-error">Grille horaire indisponible : {gridError}</p>;
    }
    const placements = placementsFor(day.date);
    if (!placements.length) {
      return (
        <p className="drop-zones__status">
          Aucun créneau officiel de {duration} min ce jour - utilisez « Déplacer ».
        </p>
      );
    }
    return (
      <div className="drop-zones" role="list" aria-label={`Creneaux officiels du ${formatDate(day.date)}`}>
        {placements.map((placement) => {
          const { target, current, conflicts } = zoneState(day.date, placement);
          const key = `${day.date}-${placement.start_time}`;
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
              data-drop-start={placement.start_time}
              title={label}
              aria-label={`${placement.slot_label} : ${label}`}
              className={`drop-zone ${current ? "is-current" : invalid ? "is-invalid" : "is-valid"} ${
                hover?.key === key ? "is-hover" : ""
              }`}
              onDragOver={(event) => {
                if (current || invalid) {
                  // Cible refusee : l'apercu doit tout de meme la designer.
                  if (hover?.key !== key) setHover({ key, target, conflicts });
                  return; // pas de preventDefault : dépôt refusé
                }
                event.preventDefault();
                event.dataTransfer.dropEffect = "move";
                if (hover?.key !== key) setHover({ key, target, conflicts });
              }}
              onDragLeave={() => setHover((value) => (value?.key === key ? null : value))}
              onDrop={(event) => {
                event.preventDefault();
                const session = dragging;
                endDrag();
                if (!current && !invalid) onDropMove(session, target);
              }}
            >
              <span>{placement.start_time}</span>
              {invalid ? <span aria-hidden="true">x</span> : null}
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <>
      {summary}
      <p className="drag-status" aria-live="polite">
        {hoverLabel}
      </p>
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
              <span className="week-day__date">{formatDate(day.date)}</span>
            </header>

            {dragging ? zonesFor(day) : null}

            {pending && pendingSession && pending.date === day.date ? (
              <div className="schedule-card-pending" aria-live="polite">
                <SessionCard session={{ ...pendingSession, start_time: pending.start_time, end_time: pending.end_time }} />
                <p className="schedule-card-pending__label">Enregistrement du deplacement...</p>
              </div>
            ) : null}

            {day.sessions.length === 0 && !(pending && pending.date === day.date) ? (
              <p className="week-day__empty">Libre</p>
            ) : (
              day.sessions.map((session) => {
                const draggable = dragEnabled && session.status !== "CANCELLED";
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
                      if (event.clientX || event.clientY) setPointer({ x: event.clientX, y: event.clientY });
                      // Differe : modifier le DOM pendant dragstart annule le glisser (Chrome).
                      window.setTimeout(() => setDragging(session), 0);
                    }}
                    onDrag={(event) => {
                      // Apercu flottant : position du pointeur (clientX/Y peut etre absent selon le navigateur).
                      if (event.clientX || event.clientY) setPointer({ x: event.clientX, y: event.clientY });
                    }}
                    onDragEnd={endDrag}
                  >
                    <SessionCard
                      session={session}
                      actions={
                        <>
                          {draggable ? (
                            <button
                              type="button"
                              className="schedule-drag-handle"
                              title="Maintenir et glisser pour changer l'horaire ou le jour"
                            >
                              <GripVertical aria-hidden="true" className="size-3.5" />
                              <span>Déplacer</span>
                            </button>
                          ) : null}
                          {renderActions?.(session)}
                        </>
                      }
                    />
                  </div>
                );
              })
            )}
          </section>
        ))}

        {dragging && pointer && hover ? (
          <div className="drag-ghost" style={{ left: pointer.x + 14, top: pointer.y + 12 }} aria-hidden="true">
            <div className={`drag-ghost__card ${hover.conflicts.length ? "is-invalid" : "is-valid"}`}>
              <span className="drag-ghost__time">
                {hover.target.start_time} - {hover.target.end_time}
              </span>
              <span className="drag-ghost__module">{dragging.module_name}</span>
              <span className="drag-ghost__meta">
                {hover.conflicts.length
                  ? `Conflit : ${describeLocalConflicts(hover.conflicts)}`
                  : `${dragging.room_code || "-"} - ${dragging.group || "-"}`}
              </span>
            </div>
          </div>
        ) : null}
      </div>
    </>
  );
}
