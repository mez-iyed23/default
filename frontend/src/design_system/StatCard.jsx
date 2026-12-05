const TONES = {
  neutral: "text-ink",
  success: "text-success-700",
  warning: "text-warning-700",
  danger: "text-danger-700",
  info: "text-info-700",
};

/**
 * StatCard — indicateur chiffré compact (compteurs, taux, alertes).
 */
export default function StatCard({
  label,
  value,
  hint,
  icon,
  tone = "neutral",
  className = "",
}) {
  return (
    <div
      className={[
        "flex flex-col gap-1 rounded-card border border-hairline bg-white p-4",
        className,
      ].join(" ")}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-[13px] font-medium text-muted">{label}</p>
        {icon ? (
          <span aria-hidden="true" className="text-slate-400">
            {icon}
          </span>
        ) : null}
      </div>
      <p
        className={[
          "font-mono text-2xl font-medium tracking-tight ltr-nums",
          TONES[tone] ?? TONES.neutral,
        ].join(" ")}
      >
        {value}
      </p>
      {hint ? <p className="text-xs text-muted">{hint}</p> : null}
    </div>
  );
}
