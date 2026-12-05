import { Inbox } from "lucide-react";

/**
 * EmptyState — état vide explicite, avec action optionnelle.
 * `message` est accepté comme alias de `description` (utilisé par
 * DepartmentSettingsPage).
 */
export default function EmptyState({
  title,
  description,
  message,
  icon,
  action,
  className = "",
}) {
  const texte = description ?? message;

  return (
    <div
      className={[
        "flex flex-col items-center gap-2 rounded-card border border-dashed border-hairline bg-white px-4 py-8 text-center",
        className,
      ].join(" ")}
    >
      <span
        aria-hidden="true"
        className="grid size-10 place-items-center rounded-pill bg-canvas text-slate-400 ring-1 ring-hairline"
      >
        {icon ?? <Inbox className="size-5" />}
      </span>
      {title ? <p className="text-sm font-medium text-ink">{title}</p> : null}
      {texte ? <p className="max-w-md text-xs text-muted">{texte}</p> : null}
      {action ? <div className="mt-1 flex flex-wrap justify-center gap-2">{action}</div> : null}
    </div>
  );
}
