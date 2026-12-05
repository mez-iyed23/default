import { forwardRef } from "react";
import { Loader2 } from "lucide-react";

const VARIANTS = {
  primary:
    "bg-brand-600 text-white hover:bg-brand-700 active:bg-brand-800 focus-visible:outline-brand-600 disabled:bg-slate-200 disabled:text-slate-400",
  secondary:
    "border border-hairline bg-white text-ink hover:border-slate-300 hover:bg-canvas active:bg-slate-100 focus-visible:outline-brand-600 disabled:border-hairline disabled:text-slate-400",
  danger:
    "bg-danger-600 text-white hover:bg-danger-700 active:bg-danger-800 focus-visible:outline-danger-600 disabled:bg-danger-100 disabled:text-white",
  ghost:
    "bg-transparent text-slate-600 hover:bg-slate-100 hover:text-ink focus-visible:outline-brand-600 disabled:text-slate-400",
};

const SIZES = {
  sm: "size-9 rounded-md",
  md: "size-11 rounded-control sm:size-10",
  lg: "size-12 rounded-control",
};

/**
 * IconButton — action icône seule. `label` est obligatoire : il devient le nom
 * accessible (aria-label) et l'infobulle.
 */
const IconButton = forwardRef(function IconButton(
  {
    label,
    children,
    variant = "ghost",
    size = "md",
    loading = false,
    disabled = false,
    type = "button",
    className = "",
    ...props
  },
  ref,
) {
  if (!label) {
    throw new Error("IconButton requiert une prop `label` (nom accessible).");
  }

  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      aria-label={label}
      title={label}
      className={[
        "inline-flex shrink-0 items-center justify-center press-scale",
        "focus-visible:outline-2 focus-visible:outline-offset-2",
        "disabled:cursor-not-allowed disabled:active:scale-100",
        VARIANTS[variant] ?? VARIANTS.ghost,
        SIZES[size] ?? SIZES.md,
        className,
      ].join(" ")}
      {...props}
    >
      {loading ? (
        <Loader2 aria-hidden="true" className="size-4 animate-spin" />
      ) : (
        children
      )}
    </button>
  );
});

export default IconButton;
