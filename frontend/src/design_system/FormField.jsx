import { Children, cloneElement, isValidElement, useId } from "react";

/**
 * FormField — libellé, aide et message de validation pour un contrôle.
 * Le contrôle enfant reçoit `id`, `aria-invalid` et `aria-describedby` ; le
 * message d'erreur est annoncé (role="alert").
 */
export default function FormField({
  label,
  htmlFor,
  hint,
  error,
  required = false,
  children,
  className = "",
}) {
  const autoId = useId();
  const champId = htmlFor ?? autoId;
  const hintId = hint ? `${champId}-hint` : undefined;
  const errorId = error ? `${champId}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

  const enfant = Children.only(children);
  const controle = isValidElement(enfant)
    ? cloneElement(enfant, {
        id: enfant.props.id ?? champId,
        "aria-invalid": error ? true : enfant.props["aria-invalid"],
        "aria-describedby": [enfant.props["aria-describedby"], describedBy]
          .filter(Boolean)
          .join(" ") || undefined,
        required: required || enfant.props.required,
      })
    : enfant;

  return (
    <div className={["flex flex-col gap-1.5", className].join(" ")}>
      {label ? (
        <label htmlFor={champId} className="text-[13px] font-medium text-ink">
          {label}
          {required ? (
            <span aria-hidden="true" className="ms-1 text-danger-700">
              *
            </span>
          ) : null}
        </label>
      ) : null}

      {controle}

      {hint ? (
        <p id={hintId} className="text-xs text-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} role="alert" className="text-xs font-medium text-danger-700">
          {error}
        </p>
      ) : null}
    </div>
  );
}
