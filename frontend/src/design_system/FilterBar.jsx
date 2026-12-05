import { RotateCcw } from "lucide-react";

import Button from "./Button";

/**
 * FilterBar — bandeau de filtres : champs à gauche, actions à droite, repli
 * vertical sur mobile. Ne contient aucune logique : les champs restent ceux
 * de la page.
 */
export default function FilterBar({
  children,
  actions,
  onReset,
  resetLabel = "Réinitialiser",
  className = "",
}) {
  return (
    <div
      role="group"
      aria-label="Filtres"
      className={[
        "flex flex-col gap-3 rounded-card border border-hairline bg-white p-3 sm:flex-row sm:items-end sm:justify-between sm:p-4",
        className,
      ].join(" ")}
    >
      <div className="flex min-w-0 flex-1 flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end">
        {children}
      </div>
      {actions || onReset ? (
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {onReset ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={onReset}
              leftIcon={<RotateCcw aria-hidden="true" className="size-4" />}
            >
              {resetLabel}
            </Button>
          ) : null}
          {actions}
        </div>
      ) : null}
    </div>
  );
}
