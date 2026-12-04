import { EmptyState } from "../../attendance/components/Feedback";
import { formatDate, SessionCard, todayIso, WEEKDAYS } from "../components/ScheduleUi";

/**
 * Grille hebdomadaire : une colonne par jour sur ecran large, une liste par
 * jour sur mobile (meme composant, mise en page CSS). Samedi et dimanche ne
 * sont affiches que s'ils portent des seances.
 */
export default function WeekTimetable({ week, renderActions }) {
  if (!week) return null;
  const summary = (
    <p className="text-sm text-slate-600">
      Semaine du {formatDate(week.week_start)} au {formatDate(week.week_end)} - {week.count} seance(s)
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
  const days = week.days.filter((day, index) => index < 5 || day.sessions.length);
  return (
    <>
      {summary}
      <div className="week-grid" style={{ "--days": days.length }}>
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
            {day.sessions.length === 0 ? (
              <p className="px-2 py-3 text-xs text-slate-400">Libre</p>
            ) : (
              day.sessions.map((session) => (
                <SessionCard key={session.id} session={session} actions={renderActions?.(session)} />
              ))
            )}
          </section>
        ))}
      </div>
    </>
  );
}
