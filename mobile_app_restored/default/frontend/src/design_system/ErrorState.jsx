import { AlertTriangle, RefreshCw } from "lucide-react";

import Button from "./Button";

/**
 * ErrorState — état d'erreur actionnable : message lisible + reprise.
 * `error` peut être une chaîne, une Error ou un ApiError.
 */
export default function ErrorState({
  title = "Une erreur est survenue",
  description,
  error,
  onRetry,
  retryLabel = "Réessayer",
  className = "",
}) {
  const message =
    description ??
    (typeof error === "string" ? error : error?.message) ??
    "Impossible de charger les données.";

  return (
    <div
      role="alert"
      className={[
        "flex flex-col items-start gap-3 rounded-card border border-danger-100 bg-danger-50 p-4 text-sm text-danger-800 sm:flex-row sm:items-center sm:justify-between",
        className,
      ].join(" ")}
    >
      <div className="flex items-start gap-3">
        <AlertTriangle aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-danger-700" />
        <div className="min-w-0">
          <p className="font-medium text-danger-800">{title}</p>
          <p className="mt-0.5 text-xs text-danger-700">{message}</p>
        </div>
      </div>
      {onRetry ? (
        <Button
          variant="secondary"
          size="sm"
          onClick={onRetry}
          leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
        >
          {retryLabel}
        </Button>
      ) : null}
    </div>
  );
}
