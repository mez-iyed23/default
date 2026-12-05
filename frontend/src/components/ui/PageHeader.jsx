/**
 * PageHeader — titre de page homogène sur tous les espaces.
 */
export default function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  icon: Icon,
  className = "",
}) {
  return (
    <div
      className={[
        "hero-banner mb-5 flex flex-col gap-4 rounded-card px-4 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-6 sm:py-6",
        className,
      ].join(" ")}
    >
      <div className="relative flex min-w-0 items-center gap-3.5 sm:gap-4">
        {Icon ? (
          <span className="grid size-12 shrink-0 place-items-center rounded-pill bg-white/15 text-white ring-1 ring-white/20 sm:size-14">
            <Icon aria-hidden="true" className="size-6 sm:size-7" />
          </span>
        ) : null}
        <div className="min-w-0">
          {eyebrow ? (
            <p className="text-[11px] font-semibold tracking-wide text-brand-100/80">
              {eyebrow}
            </p>
          ) : null}
          <h1 className="mt-0.5 text-xl font-bold tracking-tight text-white sm:text-2xl">
            {title}
          </h1>
          {description ? (
            <p className="mt-1 max-w-2xl text-sm text-brand-100/85">{description}</p>
          ) : null}
        </div>
      </div>
      {actions ? (
        <div className="relative flex flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </div>
  );
}
