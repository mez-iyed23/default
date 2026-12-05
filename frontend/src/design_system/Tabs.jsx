import { useRef } from "react";

/**
 * Tabs — liste d'onglets accessible (flèches gauche/droite, Début/Fin).
 * `tabs` : [{ id, label, icon?, badge?, disabled? }]
 * Le rendu du panneau reste à la charge de l'appelant.
 */
export default function Tabs({
  tabs = [],
  value,
  onChange,
  ariaLabel = "Onglets",
  className = "",
}) {
  const refs = useRef([]);

  const activer = (index) => {
    const cible = tabs[index];
    if (!cible || cible.disabled) return;
    onChange?.(cible.id);
    refs.current[index]?.focus();
  };

  const surTouche = (event, index) => {
    const dernier = tabs.length - 1;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      activer(index === dernier ? 0 : index + 1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      activer(index === 0 ? dernier : index - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      activer(0);
    } else if (event.key === "End") {
      event.preventDefault();
      activer(dernier);
    }
  };

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={["scrollbar-thin flex gap-1 overflow-x-auto", className].join(" ")}
    >
      {tabs.map((tab, index) => {
        const selectionne = tab.id === value;
        return (
          <button
            key={tab.id}
            ref={(element) => {
              refs.current[index] = element;
            }}
            type="button"
            role="tab"
            id={`tab-${tab.id}`}
            aria-selected={selectionne}
            aria-controls={`panel-${tab.id}`}
            tabIndex={selectionne ? 0 : -1}
            disabled={tab.disabled}
            onClick={() => onChange?.(tab.id)}
            onKeyDown={(event) => surTouche(event, index)}
            className={[
              "inline-flex min-h-11 shrink-0 items-center gap-2 rounded-control px-3 text-sm font-medium transition-colors sm:min-h-9",
              "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
              "disabled:cursor-not-allowed disabled:text-slate-400",
              selectionne
                ? "bg-brand-50 text-brand-700"
                : "text-muted hover:bg-canvas hover:text-ink",
            ].join(" ")}
          >
            {tab.icon ? <span aria-hidden="true">{tab.icon}</span> : null}
            <span className="whitespace-nowrap">{tab.label}</span>
            {tab.badge !== undefined && tab.badge !== null ? (
              <span className="rounded-pill bg-white px-1.5 py-0.5 font-mono text-[11px] text-muted ring-1 ring-hairline ltr-nums">
                {tab.badge}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
