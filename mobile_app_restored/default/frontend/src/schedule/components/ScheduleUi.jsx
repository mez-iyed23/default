/** Composants partages du module emploi du temps (meme systeme visuel que P3). */

const STATUS = {
  DRAFT: ["Brouillon", "bg-slate-200 text-slate-700"],
  PUBLISHED: ["Publiee", "bg-emerald-100 text-emerald-800"],
  CANCELLED: ["Annulee", "bg-rose-100 text-rose-800"],
  REQUESTED: ["Rattrapage demande", "bg-amber-100 text-amber-800"],
  REJECTED: ["Refusee", "bg-rose-100 text-rose-800"],
  PENDING: ["En attente", "bg-amber-100 text-amber-800"],
};

export const WEEKDAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"];

export function formatDate(iso) {
  if (!iso) return "";
  const [year, month, day] = iso.slice(0, 10).split("-");
  return `${day}/${month}/${year}`;
}

export function toIsoDate(date) {
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 10);
}

export function addDays(iso, days) {
  const date = new Date(`${iso}T12:00:00`);
  date.setDate(date.getDate() + days);
  return toIsoDate(date);
}

export const todayIso = () => toIsoDate(new Date());

export function ScheduleStatus({ status, label }) {
  const [text, style] = STATUS[status] || [label || status, "bg-slate-100 text-slate-700"];
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${style}`}>
      {text}
    </span>
  );
}

export function Notice({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div
      role="status"
      className="flex items-start justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800"
    >
      <span>{message}</span>
      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          className="text-emerald-800"
          style={{ border: 0, background: "transparent" }}
          aria-label="Fermer"
        >
          x
        </button>
      ) : null}
    </div>
  );
}

const CONFLICT_TYPES = { teacher: "enseignant", room: "salle", group: "groupe" };

/** Liste des conflits renvoyes par l'API (409 ou verification prealable). */
export function ConflictList({ conflicts, title }) {
  if (!conflicts?.length) return null;
  return (
    <div role="alert" className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
      <p className="font-medium">{title || "Conflit(s) detecte(s) - rien n'a ete enregistre :"}</p>
      <ul className="mt-1 space-y-1">
        {conflicts.map((conflict) => (
          <li key={`${conflict.session_id}-${conflict.date}-${conflict.start_time}`}>
            <strong>{conflict.types.map((type) => CONFLICT_TYPES[type] || type).join(", ")}</strong> :{" "}
            {conflict.module} le {formatDate(conflict.date)} de {conflict.start_time} a {conflict.end_time} (salle{" "}
            {conflict.room}, {conflict.teacher}, {conflict.group})
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Conflits portes par une erreur API 409 (format d'erreur P1). */
export function conflictsOf(error) {
  return error?.status === 409 ? error.payload?.error?.details?.conflicts || [] : [];
}

/** RG-08 : avertissements non bloquants (charge quotidienne, ...). */
export function WarningList({ warnings }) {
  if (!warnings?.length) return null;
  return (
    <div role="status" className="rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-900">
      <p className="font-medium">Avertissements (la seance reste enregistrable) :</p>
      <ul className="mt-1 list-disc space-y-1 ps-5">
        {warnings.map((warning) => (
          <li key={warning.code}>{warning.message}</li>
        ))}
      </ul>
    </div>
  );
}

/** CDC M1 : solutions de resolution proposees et justifiees par le serveur. */
export function SuggestionList({ suggestions, onApply }) {
  if (!suggestions?.length) return null;
  return (
    <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
      <p className="font-medium">Solutions possibles (verifiees par le serveur) :</p>
      <ul className="mt-1 space-y-2">
        {suggestions.map((item, index) => (
          <li key={`${item.kind}-${item.date}-${item.start_time}-${item.room_id}-${index}`}>
            <p>{item.reason}</p>
            {onApply ? (
              <button type="button" className="btn-secondary btn-small mt-1" onClick={() => onApply(item)}>
                Appliquer cette solution
              </button>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Carte de seance du systeme monochrome : l'encre, le charbon et les gris
 * portent la hierarchie (horaire, module, groupe/salle/enseignant, statut) ;
 * la couleur reste reservee au statut et aux conflits.
 */
export function SessionCard({ session, actions }) {
  const cancelled = session.status === "CANCELLED";
  const type = (session.session_type || "CM").toUpperCase();
  return (
    <article
      className={`schedule-card schedule-card--${type.toLowerCase()} ${cancelled ? "is-cancelled" : ""}`}
      data-status={session.status}
    >
      <div className="schedule-card__top">
        <span className="schedule-card__time">
          {session.start_time} - {session.end_time}
        </span>
        <span className="schedule-card__type">{type}</span>
      </div>
      <p className="schedule-card__title">
        {session.is_makeup ? <span className="schedule-card__flag">Rattrapage</span> : null}
        {session.module_name}
      </p>
      <dl className="schedule-card__meta">
        <div>
          <dt>Salle</dt>
          <dd>{session.room_code || "-"}</dd>
        </div>
        <div>
          <dt>Groupe</dt>
          <dd>{session.group || "-"}</dd>
        </div>
        <div className="is-wide">
          <dt>Enseignant</dt>
          <dd>{session.teacher_name || "-"}</dd>
        </div>
      </dl>
      <div className="schedule-card__footer">
        <ScheduleStatus status={session.status} />
        {session.is_locked ? <span className="schedule-card__lock">Verrouillee</span> : null}
      </div>
      {cancelled && session.cancellation_reason ? (
        <p className="schedule-card__note is-danger">Motif : {session.cancellation_reason}</p>
      ) : null}
      {cancelled && session.active_makeup_id ? (
        <p className="schedule-card__note">Rattrapage programme ou demande.</p>
      ) : null}
      {session.is_makeup && session.original ? (
        <p className="schedule-card__note">Remplace la seance du {formatDate(session.original.date)}</p>
      ) : null}
      {actions ? <div className="schedule-card__actions">{actions}</div> : null}
    </article>
  );
}

/** Fenetre modale simple (formulaires d'edition, annulation, rattrapage). */
export function Modal({ title, onClose, children }) {
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={title}>
      <div className="modal flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button type="button" className="btn-secondary btn-small" onClick={onClose}>
            Fermer
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
