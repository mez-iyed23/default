import { Inbox } from "lucide-react";

/**
 * DataTable — tableau responsive.
 *
 * Dès 360 px la zone défile horizontalement (jamais de colonnes écrasées).
 * `columns` : [{ key, header, render?, align?, className?, width? }]
 * `rowKey`   : nom de champ ou fonction renvoyant une clé stable.
 */
export default function DataTable({
  columns = [],
  rows = [],
  rowKey = "id",
  emptyMessage = "Aucune donnée à afficher.",
  caption,
  dense = false,
  loading = false,
  className = "",
}) {
  const cleLigne = (row, index) =>
    typeof rowKey === "function" ? rowKey(row, index) : (row?.[rowKey] ?? index);

  const alignement = (align) =>
    align === "right" ? "text-right" : align === "center" ? "text-center" : "text-left";

  const cellules = columns.map((colonne) => (
    <th
      key={colonne.key}
      scope="col"
      style={colonne.width ? { width: colonne.width } : undefined}
      className={[
        "whitespace-nowrap px-3 py-2.5 text-xs font-semibold uppercase tracking-wide text-slate-500",
        alignement(colonne.align),
      ].join(" ")}
    >
      {colonne.header}
    </th>
  ));

  return (
    <div
      className={[
        "overflow-hidden rounded-xl border border-slate-200 bg-white",
        className,
      ].join(" ")}
    >
      <div className="scrollbar-thin overflow-x-auto">
        <table className="min-w-full border-separate border-spacing-0 text-sm">
          {caption ? <caption className="sr-only">{caption}</caption> : null}
          <thead className="bg-slate-50/80">
            <tr>{cellules}</tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td
                  colSpan={Math.max(columns.length, 1)}
                  className="px-3 py-10 text-center text-sm text-slate-500"
                >
                  Chargement…
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={Math.max(columns.length, 1)} className="px-3 py-12">
                  <div className="flex flex-col items-center gap-2 text-center">
                    <span className="grid size-10 place-items-center rounded-full bg-slate-100">
                      <Inbox aria-hidden="true" className="size-5 text-slate-400" />
                    </span>
                    <p className="text-sm font-medium text-slate-600">
                      {emptyMessage}
                    </p>
                  </div>
                </td>
              </tr>
            ) : (
              rows.map((row, index) => (
                <tr
                  key={cleLigne(row, index)}
                  className="group border-t border-slate-100 transition-colors hover:bg-slate-50/70"
                >
                  {columns.map((colonne) => (
                    <td
                      key={colonne.key}
                      className={[
                        "border-t border-slate-100 px-3 text-slate-700",
                        dense ? "py-2" : "py-3",
                        alignement(colonne.align),
                        colonne.className ?? "",
                      ].join(" ")}
                    >
                      {colonne.render
                        ? colonne.render(row, index)
                        : (row?.[colonne.key] ?? "—")}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
