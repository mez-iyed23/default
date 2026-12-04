import { useEffect, useId } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";

const SIZES = {
  sm: "max-w-sm",
  md: "max-w-lg",
  lg: "max-w-2xl",
};

/**
 * Modal — boîte de dialogue centrée, fermable par Échap, clic sur l'arrière-plan
 * ou bouton de fermeture. Le défilement de la page est bloqué pendant l'ouverture.
 */
export default function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  size = "md",
  closeOnBackdrop = true,
}) {
  const titreId = useId();

  useEffect(() => {
    if (!open) return undefined;

    const surTouche = (event) => {
      if (event.key === "Escape") onClose?.();
    };
    document.addEventListener("keydown", surTouche);

    const overflowInitial = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    return () => {
      document.removeEventListener("keydown", surTouche);
      document.body.style.overflow = overflowInitial;
    };
  }, [open, onClose]);

  if (!open) return null;

  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/40 p-0 backdrop-blur-[2px] sm:items-center sm:p-6"
      onMouseDown={(event) => {
        if (closeOnBackdrop && event.target === event.currentTarget) onClose?.();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={title ? titreId : undefined}
        className={[
          "relative flex max-h-[92dvh] w-full flex-col overflow-hidden rounded-t-lg border border-hairline bg-white shadow-xl sm:rounded-card",
          SIZES[size] ?? SIZES.md,
        ].join(" ")}
      >
        <header className="flex items-start justify-between gap-4 border-b border-hairline px-4 py-4 sm:px-6">
          <div className="min-w-0">
            {title ? (
              <h2 id={titreId} className="text-base font-semibold tracking-tight text-ink">
                {title}
              </h2>
            ) : null}
            {description ? (
              <p className="mt-1 text-sm text-slate-500">{description}</p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fermer la fenêtre"
            className="-mr-1 rounded-md p-1.5 text-slate-400 transition hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </header>

        <div className="scrollbar-thin flex-1 overflow-y-auto px-4 py-4 text-sm text-ink sm:px-6 sm:py-5">
          {children}
        </div>

        {footer ? (
          <footer className="flex flex-col-reverse gap-2 border-t border-hairline bg-canvas px-4 py-3 sm:flex-row sm:justify-end sm:px-6">
            {footer}
          </footer>
        ) : null}
      </div>
    </div>,
    document.body,
  );
}
