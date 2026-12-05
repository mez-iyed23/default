const STYLES = {
  PRESENT: "bg-emerald-100 text-emerald-800",
  ABSENT: "bg-rose-100 text-rose-800",
  PENDING: "bg-amber-100 text-amber-800",
  ACCEPTED: "bg-emerald-100 text-emerald-800",
  REJECTED: "bg-rose-100 text-rose-800",
  JUSTIFIED: "bg-sky-100 text-sky-800",
  UNJUSTIFIED: "bg-rose-100 text-rose-800",
  PROPOSED: "bg-amber-100 text-amber-800",
  CONFIRMED: "bg-rose-100 text-rose-800",
  OPEN: "bg-emerald-100 text-emerald-800",
  CLOSED: "bg-slate-200 text-slate-700",
};

const LABELS = {
  PRESENT: "Present",
  ABSENT: "Absent",
  PENDING: "En attente",
  ACCEPTED: "Accepte",
  REJECTED: "Rejete",
  JUSTIFIED: "Justifiee",
  UNJUSTIFIED: "Non justifiee",
  PROPOSED: "Proposee",
  CONFIRMED: "Confirmee",
  OPEN: "Ouverte",
  CLOSED: "Fermee",
};

export default function StatusPill({ status, label }) {
  if (!status) {
    return <span className="text-xs text-slate-400">Non renseigne</span>;
  }
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
        STYLES[status] || "bg-slate-100 text-slate-700"
      }`}
    >
      {label || LABELS[status] || status}
    </span>
  );
}
