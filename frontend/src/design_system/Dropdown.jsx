import { useEffect, useId, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";

/**
 * Dropdown — menu contextuel accessible (Échap, flèches, clic extérieur).
 * `items` : [{ label, onSelect?, to?, icon?, disabled?, danger?, separator? }]
 */
export default function Dropdown({
  label,
  items = [],
  align = "end",
  className = "",
  buttonClassName = "",
  children,
}) {
  const [ouvert, setOuvert] = useState(false);
  const conteneur = useRef(null);
  const declencheur = useRef(null);
  const elements = useRef([]);
  const menuId = useId();

  useEffect(() => {
    if (!ouvert) return undefined;

    const surClicExterieur = (event) => {
      if (!conteneur.current?.contains(event.target)) setOuvert(false);
    };
    const surTouche = (event) => {
      if (event.key === "Escape") {
        setOuvert(false);
        declencheur.current?.focus();
      }
    };

    document.addEventListener("mousedown", surClicExterieur);
    document.addEventListener("keydown", surTouche);
    return () => {
      document.removeEventListener("mousedown", surClicExterieur);
      document.removeEventListener("keydown", surTouche);
    };
  }, [ouvert]);

  const itemsActionnables = items.filter((item) => !item.separator && !item.disabled);

  const surToucheMenu = (event) => {
    const index = elements.current.indexOf(document.activeElement);
    if (event.key === "ArrowDown") {
      event.preventDefault();
      const suivant = index + 1;
      elements.current[suivant < itemsActionnables.length ? suivant : 0]?.focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      const precedent = index - 1;
      elements.current[
        precedent >= 0 ? precedent : itemsActionnables.length - 1
      ]?.focus();
    }
  };

  return (
    <div ref={conteneur} className={["relative", className].join(" ")}>
      <button
        ref={declencheur}
        type="button"
        aria-haspopup="menu"
        aria-expanded={ouvert}
        aria-controls={menuId}
        onClick={() => setOuvert((valeur) => !valeur)}
        className={[
          "inline-flex min-h-11 items-center gap-2 rounded-control border border-hairline bg-white px-3 text-sm font-medium text-ink transition-colors sm:min-h-10",
          "hover:border-slate-300 hover:bg-canvas focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
          buttonClassName,
        ].join(" ")}
      >
        {children ?? label}
        <ChevronDown
          aria-hidden="true"
          className={`size-4 text-muted transition-transform ${ouvert ? "rotate-180" : ""}`}
        />
      </button>

      {ouvert ? (
        <div
          id={menuId}
          role="menu"
          onKeyDown={surToucheMenu}
          className={[
            "absolute z-40 mt-1 min-w-56 overflow-hidden rounded-card border border-hairline bg-white shadow-overlay",
            align === "start" ? "start-0" : "end-0",
          ].join(" ")}
        >
          {items.map((item, index) =>
            item.separator ? (
              <div key={`sep-${index}`} role="separator" className="h-px bg-hairline" />
            ) : (
              <button
                key={item.label}
                ref={(element) => {
                  if (!item.disabled) elements.current[itemsActionnables.indexOf(item)] = element;
                }}
                type="button"
                role="menuitem"
                disabled={item.disabled}
                onClick={() => {
                  setOuvert(false);
                  item.onSelect?.();
                }}
                className={[
                  "flex w-full items-center gap-2 px-3 py-2.5 text-start text-sm transition-colors",
                  "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600",
                  "disabled:cursor-not-allowed disabled:text-slate-400",
                  item.danger
                    ? "text-danger-700 hover:bg-danger-50"
                    : "text-ink hover:bg-canvas",
                ].join(" ")}
              >
                {item.icon ? <span aria-hidden="true">{item.icon}</span> : null}
                <span className="min-w-0 truncate">{item.label}</span>
              </button>
            ),
          )}
        </div>
      ) : null}
    </div>
  );
}
