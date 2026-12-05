import { forwardRef, useId } from "react";

const BASE =
  "w-full rounded-control border border-hairline bg-white text-sm text-ink transition-colors placeholder:text-slate-400 hover:border-slate-300 focus:border-brand-600 focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-brand-600 disabled:cursor-not-allowed disabled:bg-canvas disabled:text-slate-400 aria-[invalid=true]:border-danger-600";

/** Input — champ texte monoligne. `invalid` active aria-invalid. */
const Input = forwardRef(function Input(
  { invalid = false, className = "", type = "text", ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      type={type}
      aria-invalid={invalid || undefined}
      className={["h-11 px-3 sm:h-10", BASE, className].join(" ")}
      {...props}
    />
  );
});

export default Input;

/** Textarea — champ multiligne. */
export const Textarea = forwardRef(function Textarea(
  { invalid = false, className = "", rows = 4, ...props },
  ref,
) {
  return (
    <textarea
      ref={ref}
      rows={rows}
      aria-invalid={invalid || undefined}
      className={["py-2.5 px-3", BASE, className].join(" ")}
      {...props}
    />
  );
});

/** Select — liste déroulante native (accessible au clavier par défaut). */
export const Select = forwardRef(function Select(
  { invalid = false, className = "", children, ...props },
  ref,
) {
  return (
    <select
      ref={ref}
      aria-invalid={invalid || undefined}
      className={["h-11 px-3 sm:h-10", BASE, className].join(" ")}
      {...props}
    >
      {children}
    </select>
  );
});

/** Checkbox — case à cocher avec libellé et cible tactile de 44 px. */
export function Checkbox({ label, description, className = "", id, ...props }) {
  const autoId = useId();
  const champId = id ?? autoId;
  const descriptionId = description ? `${champId}-description` : undefined;

  return (
    <div className={["flex items-start gap-2.5", className].join(" ")}>
      <input
        id={champId}
        type="checkbox"
        aria-describedby={descriptionId}
        className="mt-0.5 size-5 shrink-0 rounded-sm border-hairline text-brand-600 accent-brand-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
        {...props}
      />
      <label htmlFor={champId} className="min-w-0 text-sm text-ink">
        <span className="block">{label}</span>
        {description ? (
          <span id={descriptionId} className="mt-0.5 block text-xs text-muted">
            {description}
          </span>
        ) : null}
      </label>
    </div>
  );
}
