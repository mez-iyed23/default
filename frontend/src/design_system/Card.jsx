/**
 * Card — conteneur de contenu avec en-tête (titre, sous-titre, actions),
 * corps et pied de page optionnels.
 */
export default function Card({
  title,
  subtitle,
  actions,
  children,
  footer,
  as: Tag = "section",
  padded = true,
  interactive = false,
  className = "",
}) {
  return (
    <Tag
      className={[
        "flex flex-col overflow-hidden rounded-card border border-hairline bg-white shadow-card",
        interactive ? "hover-lift" : "",
        className,
      ].join(" ")}
    >
      {title || subtitle || actions ? (
        <header className="flex flex-col gap-3 border-b border-hairline px-4 py-3.5 sm:flex-row sm:items-start sm:justify-between sm:px-5">
          <div className="min-w-0">
            {title ? (
              <h2 className="text-base font-semibold tracking-tight text-ink">
                {title}
              </h2>
            ) : null}
            {subtitle ? (
              <p className="mt-1 text-sm text-slate-500">{subtitle}</p>
            ) : null}
          </div>
          {actions ? (
            <div className="flex shrink-0 flex-wrap items-center gap-2">
              {actions}
            </div>
          ) : null}
        </header>
      ) : null}

      <div className={`flex-1 ${padded ? "px-4 py-4 sm:px-5 sm:py-5" : ""}`}>
        {children}
      </div>

      {footer ? (
        <footer className="border-t border-hairline bg-canvas px-4 py-3 sm:px-5">
          {footer}
        </footer>
      ) : null}
    </Tag>
  );
}
