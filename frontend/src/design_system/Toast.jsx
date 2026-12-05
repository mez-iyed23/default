import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";

const TONES = {
  info: { Icon: Info, wrapper: "border-hairline bg-white text-ink", icon: "text-info-600" },
  success: {
    Icon: CheckCircle2,
    wrapper: "border-success-100 bg-white text-ink",
    icon: "text-success-700",
  },
  warning: {
    Icon: AlertTriangle,
    wrapper: "border-warning-100 bg-white text-ink",
    icon: "text-warning-700",
  },
  error: { Icon: XCircle, wrapper: "border-danger-100 bg-white text-ink", icon: "text-danger-700" },
};

const DUREE_PAR_DEFAUT = 5000;

const ToastContext = createContext(null);

/**
 * ToastProvider — notifications éphémères non bloquantes.
 * `useToast().toast({ title, description, tone })` ; `dismiss(id)` pour fermer.
 */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const compteur = useRef(0);

  const dismiss = useCallback((id) => {
    setToasts((liste) => liste.filter((toast) => toast.id !== id));
  }, []);

  const toast = useCallback(
    ({ title, description, tone = "info", duration = DUREE_PAR_DEFAUT } = {}) => {
      const id = ++compteur.current;
      setToasts((liste) => [...liste, { id, title, description, tone }]);
      if (duration > 0) {
        window.setTimeout(() => dismiss(id), duration);
      }
      return id;
    },
    [dismiss],
  );

  const valeur = useMemo(() => ({ toast, dismiss }), [toast, dismiss]);

  return (
    <ToastContext.Provider value={valeur}>
      {children}
      <div
        aria-live="polite"
        aria-atomic="false"
        className="pointer-events-none fixed inset-x-0 bottom-0 z-50 flex flex-col items-center gap-2 p-4 sm:inset-x-auto sm:end-4 sm:items-end"
      >
        {toasts.map((element) => {
          const config = TONES[element.tone] ?? TONES.info;
          const { Icon } = config;
          return (
            <div
              key={element.id}
              role={element.tone === "error" ? "alert" : "status"}
              className={[
                "pointer-events-auto toast-in flex w-full max-w-sm items-start gap-3 rounded-card border p-3 shadow-overlay",
                config.wrapper,
              ].join(" ")}
            >
              <Icon aria-hidden="true" className={`mt-0.5 size-5 shrink-0 ${config.icon}`} />
              <div className="min-w-0 flex-1">
                {element.title ? (
                  <p className="text-sm font-medium">{element.title}</p>
                ) : null}
                {element.description ? (
                  <p className="mt-0.5 text-xs text-muted">{element.description}</p>
                ) : null}
              </div>
              <button
                type="button"
                onClick={() => dismiss(element.id)}
                aria-label="Fermer la notification"
                className="rounded-sm p-1 text-muted transition hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
              >
                <X aria-hidden="true" className="size-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const contexte = useContext(ToastContext);
  if (!contexte) {
    throw new Error("useToast doit être utilisé à l'intérieur de <ToastProvider>.");
  }
  return contexte;
}

export default ToastProvider;
