import { ChevronLeft, ChevronRight } from "lucide-react";

/**
 * Pagination — navigation entre pages de résultats.
 * `page` est 1-indexé ; `onChange(page)` reçoit la nouvelle page.
 */
export default function Pagination({
  page = 1,
  pageCount = 1,
  onChange,
  total,
  pageSize,
  className = "",
}) {
  if (pageCount <= 1) return null;

  const precedent = page > 1;
  const suivant = page < pageCount;

  return (
    <nav
      aria-label="Pagination"
      className={["flex flex-wrap items-center justify-between gap-3", className].join(" ")}
    >
      <p className="text-xs text-muted ltr-nums">
        Page {page} sur {pageCount}
        {typeof total === "number" ? ` · ${total} résultat(s)` : ""}
        {typeof pageSize === "number" ? ` · ${pageSize} par page` : ""}
      </p>

      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={() => precedent && onChange?.(page - 1)}
          disabled={!precedent}
          aria-label="Page précédente"
          className="inline-flex min-h-11 items-center gap-1 rounded-control border border-hairline bg-white px-3 text-sm text-ink transition-colors hover:bg-canvas focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 disabled:cursor-not-allowed disabled:text-slate-400 sm:min-h-9"
        >
          <ChevronLeft aria-hidden="true" className="rtl-flip size-4" />
          <span className="hidden sm:inline">Précédent</span>
        </button>
        <button
          type="button"
          onClick={() => suivant && onChange?.(page + 1)}
          disabled={!suivant}
          aria-label="Page suivante"
          className="inline-flex min-h-11 items-center gap-1 rounded-control border border-hairline bg-white px-3 text-sm text-ink transition-colors hover:bg-canvas focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 disabled:cursor-not-allowed disabled:text-slate-400 sm:min-h-9"
        >
          <span className="hidden sm:inline">Suivant</span>
          <ChevronRight aria-hidden="true" className="rtl-flip size-4" />
        </button>
      </div>
    </nav>
  );
}
