import { Link } from "react-router-dom";
import { ChevronRight } from "lucide-react";

/**
 * Breadcrumbs — fil d'Ariane. Les séparateurs directionnels sont retournés
 * en RTL via la classe `rtl-flip`.
 * `items` : [{ label, to? }] — le dernier élément est la page courante.
 */
export default function Breadcrumbs({
  items = [],
  ariaLabel = "Fil d'Ariane",
  className = "",
  tone = "light",
}) {
  if (items.length === 0) return null;
  const sombre = tone === "dark";

  return (
    <nav aria-label={ariaLabel} className={["min-w-0", className].join(" ")}>
      <ol className={`flex flex-wrap items-center gap-1 text-xs ${sombre ? "text-brand-100/80" : "text-muted"}`}>
        {items.map((item, index) => {
          const dernier = index === items.length - 1;
          return (
            <li key={`${item.label}-${index}`} className="flex min-w-0 items-center gap-1">
              {index > 0 ? (
                <ChevronRight
                  aria-hidden="true"
                  className={`rtl-flip size-3.5 shrink-0 ${sombre ? "text-brand-300/60" : "text-slate-400"}`}
                />
              ) : null}
              {dernier || !item.to ? (
                <span
                  aria-current={dernier ? "page" : undefined}
                  className={`truncate font-medium ${sombre ? "text-white" : "text-ink"}`}
                >
                  {item.label}
                </span>
              ) : (
                <Link
                  to={item.to}
                  className={[
                    "truncate rounded-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2",
                    sombre
                      ? "hover:text-white focus-visible:outline-white"
                      : "hover:text-ink focus-visible:outline-brand-600",
                  ].join(" ")}
                >
                  {item.label}
                </Link>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
