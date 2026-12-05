import { forwardRef } from "react";
import { Loader2 } from "lucide-react";

const VARIANTS = {
  primary:
    "bg-brand-600 text-white hover:bg-brand-700 active:bg-brand-800 focus-visible:outline-brand-600 disabled:bg-slate-200 disabled:text-slate-400",
  secondary:
    "border border-hairline bg-white text-ink hover:border-slate-300 hover:bg-canvas active:bg-slate-100 focus-visible:outline-brand-600 disabled:border-hairline disabled:text-slate-400",
  danger:
    "bg-rose-600 text-white hover:bg-rose-700 active:bg-rose-800 focus-visible:outline-rose-600 disabled:bg-rose-200 disabled:text-white",
  ghost:
    "bg-transparent text-slate-600 hover:bg-slate-100 hover:text-ink focus-visible:outline-brand-600 disabled:text-slate-400",
};

const SIZES = {
  sm: "h-8 gap-1.5 rounded-md px-3 text-xs",
  md: "h-10 gap-2 rounded-md px-4 text-sm",
  lg: "h-11 gap-2 rounded-md px-5 text-sm sm:text-base",
};

/**
 * Button — action principale du design system.
 * `loading` désactive le bouton et affiche un indicateur accessible.
 */
const Button = forwardRef(function Button(
  {
    children,
    variant = "primary",
    size = "md",
    loading = false,
    disabled = false,
    type = "button",
    leftIcon,
    rightIcon,
    fullWidth = false,
    className = "",
    ...props
  },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={[
        "inline-flex items-center justify-center font-medium press-scale",
        "focus-visible:outline-2 focus-visible:outline-offset-2",
        "disabled:cursor-not-allowed disabled:active:scale-100",
        VARIANTS[variant] ?? VARIANTS.primary,
        SIZES[size] ?? SIZES.md,
        fullWidth ? "w-full" : "",
        className,
      ].join(" ")}
      {...props}
    >
      {loading ? (
        <Loader2 aria-hidden="true" className="size-4 animate-spin" />
      ) : (
        leftIcon
      )}
      <span>{children}</span>
      {loading ? (
        <span className="sr-only">Chargement…</span>
      ) : (
        rightIcon
      )}
    </button>
  );
});

export default Button;
