/**
 * Skeleton — placeholder de chargement. Purement décoratif : les parents
 * doivent exposer un état de chargement accessible (aria-busy / role="status").
 */
export default function Skeleton({ className = "", variant = "block" }) {
  const forme =
    variant === "circle"
      ? "rounded-pill"
      : variant === "text"
        ? "h-3 rounded-sm"
        : "rounded-control";

  return (
    <div
      aria-hidden="true"
      className={["animate-pulse bg-slate-200/70", forme, className].join(" ")}
    />
  );
}

/** Squelette de carte (titre + lignes). */
export function SkeletonCard({ lines = 3, className = "" }) {
  return (
    <div
      className={[
        "flex flex-col gap-3 rounded-card border border-hairline bg-white p-4",
        className,
      ].join(" ")}
    >
      <Skeleton variant="text" className="w-1/3" />
      {Array.from({ length: lines }).map((_, index) => (
        <Skeleton key={index} variant="text" className={index === lines - 1 ? "w-2/3" : "w-full"} />
      ))}
    </div>
  );
}

/** Squelette de lignes de tableau. */
export function SkeletonRows({ rows = 5, columns = 4, className = "" }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={["flex flex-col divide-y divide-hairline rounded-card border border-hairline bg-white", className].join(" ")}
    >
      <span className="sr-only">Chargement…</span>
      {Array.from({ length: rows }).map((_, ligne) => (
        <div key={ligne} className="flex items-center gap-3 p-3">
          {Array.from({ length: columns }).map((__, colonne) => (
            <Skeleton
              key={colonne}
              variant="text"
              className={colonne === 0 ? "w-1/4" : "flex-1"}
            />
          ))}
        </div>
      ))}
    </div>
  );
}
