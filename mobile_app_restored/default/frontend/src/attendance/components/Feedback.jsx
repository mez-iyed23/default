export { default as EmptyState } from "../../design_system/EmptyState";

/**
 * ErrorBanner — message d'erreur non bloquant, conservé tel quel pour les
 * pages existantes (API `{ message, onDismiss }`).
 */
export function ErrorBanner({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800"
    >
      <span>{message}</span>
      {onDismiss ? (
        <button type="button" onClick={onDismiss} className="text-rose-600 hover:text-rose-800">
          x
        </button>
      ) : null}
    </div>
  );
}
