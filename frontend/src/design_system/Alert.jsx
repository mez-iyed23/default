import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";

const TONES = {
  info: {
    Icon: Info,
    wrapper: "border-brand-200 bg-brand-50 text-brand-900",
    icon: "text-brand-600",
  },
  success: {
    Icon: CheckCircle2,
    wrapper: "border-emerald-200 bg-emerald-50 text-emerald-900",
    icon: "text-emerald-600",
  },
  warning: {
    Icon: AlertTriangle,
    wrapper: "border-amber-200 bg-amber-50 text-amber-900",
    icon: "text-amber-600",
  },
  error: {
    Icon: XCircle,
    wrapper: "border-rose-200 bg-rose-50 text-rose-900",
    icon: "text-rose-600",
  },
};

/**
 * Alert — message contextuel non bloquant.
 * `onDismiss` ajoute un bouton de fermeture accessible.
 */
export default function Alert({
  tone = "info",
  title,
  children,
  onDismiss,
  className = "",
}) {
  const config = TONES[tone] ?? TONES.info;
  const { Icon } = config;

  return (
    <div
      role={tone === "error" || tone === "warning" ? "alert" : "status"}
      className={[
        "flex items-start gap-3 rounded-xl border px-4 py-3 text-sm",
        config.wrapper,
        className,
      ].join(" ")}
    >
      <Icon aria-hidden="true" className={`mt-0.5 size-5 shrink-0 ${config.icon}`} />
      <div className="min-w-0 flex-1">
        {title ? <p className="font-semibold">{title}</p> : null}
        {children ? (
          <div className={title ? "mt-0.5 leading-relaxed" : "leading-relaxed"}>
            {children}
          </div>
        ) : null}
      </div>
      {onDismiss ? (
        <button
          type="button"
          onClick={onDismiss}
          className="-mr-1 -mt-1 rounded-lg p-1 opacity-70 transition hover:bg-black/5 hover:opacity-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current"
          aria-label="Fermer le message"
        >
          <X aria-hidden="true" className="size-4" />
        </button>
      ) : null}
    </div>
  );
}
