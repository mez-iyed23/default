import { useState } from "react";
import { GripVertical } from "lucide-react";
import { EmptyState } from "../../attendance/components/Feedback";
import { formatDate, SessionCard, todayIso, WEEKDAYS } from "../components/ScheduleUi";
import { moveTarget } from "./dragMove";

/**
 * Emploi du temps en grille : une ligne par horaire de debut, une colonne par
 * jour. C'est la lecture « emploi du temps » classique (creneaux x jours), en
 * complement de la vue cartes par jour. Les actions (deplacer, appel, motif)
 * restent celles du tableau de cartes, donc les memes droits serveur.
 */
export default function WeekGrid({ week, renderActions, onDropMove, busy }) {
  const [dragging, setDragging] = useState(null);
  const [overKey, setOverKey] = useState(null);
  if (!week) return null;
  if (!week.count) {
    return (
      <EmptyState title="Aucune seance cette semaine" description="Changez de semaine ou de filtres." />
    );
  }

  const today = todayIso();
  const days = week.days.filter((day, index) => index < 5 || day.sessions.length);
  const defaultStarts = ["08:00", "09:40", "11:20", "13:00", "14:40", "16:20"];
  const starts = [
    ...new Set([
      ...defaultStarts,
      ...days.flatMap((day) => day.sessions.map((session) => session.start_time)),
    ]),
  ].sort();

  return (
    <div className="table-scroll">
      <table className="data-table week-grid-table">
        <caption className="sr-only">
          Emploi du temps de la semaine du {formatDate(week.week_start)} au {formatDate(week.week_end)}
        </caption>
        <thead>
          <tr>
            <th scope="col" className="week-grid-table__corner">
              Horaire
            </th>
            {days.map((day) => (
              <th
                key={day.date}
                scope="col"
                className={day.date === today ? "is-today" : undefined}
              >
                {WEEKDAYS[day.weekday - 1]}
                <span className="week-grid-table__date">{formatDate(day.date)}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {starts.map((start) => (
            <tr key={start}>
              <th scope="row" className="week-grid-table__hour">
                {start}
              </th>
              {days.map((day) => {
                const items = day.sessions.filter((session) => session.start_time === start);
                const cellKey = `${day.date}-${start}`;
                const dragEnabled = Boolean(onDropMove) && !busy;
                return (
                  <td
                    key={cellKey}
                    className={`week-grid-table__cell ${day.date === today ? "is-today" : ""} ${overKey === cellKey ? "bg-amber-50/70" : ""}`}
                    onDragOver={(event) => {
                      if (!dragEnabled || !dragging) return;
                      event.preventDefault();
                      event.dataTransfer.dropEffect = "move";
                      if (overKey !== cellKey) setOverKey(cellKey);
                    }}
                    onDragLeave={() => {
                      if (overKey === cellKey) setOverKey(null);
                    }}
                    onDrop={(event) => {
                      if (!dragEnabled || !dragging) return;
                      event.preventDefault();
                      setOverKey(null);
                      const target = moveTarget(dragging, day.date, start);
                      const current = dragging;
                      setDragging(null);
                      onDropMove(current, target);
                    }}
                  >
                    {items.length === 0 ? (
                      <span className="week-grid-table__free" aria-hidden="true">
                        —
                      </span>
                    ) : (
                      items.map((session) => {
                        const draggable = dragEnabled && session.status !== "CANCELLED";
                        return (
                          <div
                            key={session.id}
                            className={`schedule-card-wrapper ${draggable ? "is-draggable" : ""} ${dragging?.id === session.id ? "is-moving" : ""}`}
                            draggable={draggable}
                            onDragStart={(event) => {
                              if (!draggable) return;
                              event.dataTransfer.effectAllowed = "move";
                              event.dataTransfer.setData("text/plain", String(session.id));
                              window.setTimeout(() => setDragging(session), 0);
                            }}
                            onDragEnd={() => {
                              setDragging(null);
                              setOverKey(null);
                            }}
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
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
