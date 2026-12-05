import { Inbox } from "lucide-react";

import Skeleton from "./Skeleton";

/**
 * DataTable — tableau responsive.
 *
 * À partir de `md` : tableau classique (défilement horizontal si nécessaire).
 * En dessous : cartes empilées (une carte par ligne, libellé + valeur), pour
 * éviter tout défilement horizontal de page à 360 px.
 *
 * `columns` : [{ key, header, render?, align?, className?, width?,
 *                mobile?: false, mobileLabel?, primary? }]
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
    align === "right" ? "text-right" : align === "center" ? "text-center" : "text-start";

  const valeur = (colonne, row, index) =>
    colonne.render ? colonne.render(row, index) : (row?.[colonne.key] ?? "—");

  const colonnesMobile = columns.filter((colonne) => colonne.mobile !== false);
  const colonneTitre = colonnesMobile.find((colonne) => colonne.primary) ?? colonnesMobile[0];
  const colonnesDetail = colonnesMobile.filter((colonne) => colonne !== colonneTitre);

  const cellules = columns.map((colonne) => (
    <th
      key={colonne.key}
      scope="col"
      style={colonne.width ? { width: colonne.width } : undefined}
      className={[
        "whitespace-nowrap border-b border-hairline px-3 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-muted",
        alignement(colonne.align),
      ].join(" ")}
    >
      {colonne.header}
    </th>
  ));

  const blocVide = (
    <div className="flex flex-col items-center gap-2 px-3 py-12 text-center">
      <span className="grid size-10 place-items-center rounded-pill bg-canvas ring-1 ring-hairline">
        <Inbox aria-hidden="true" className="size-5 text-slate-400" />
      </span>
      <p className="text-sm font-medium text-muted">{emptyMessage}</p>
    </div>
  );

  return (
    <div
      className={[
        "overflow-hidden rounded-card border border-hairline bg-white",
        className,
      ].join(" ")}
    >
      {caption ? <caption className="sr-only">{caption}</caption> : null}

      {loading ? (
        <div role="status" aria-live="polite" className="divide-y divide-hairline">
          <span className="sr-only">Chargement…</span>
          {Array.from({ length: 4 }).map((_, index) => (
            <div key={index} className="flex items-center gap-3 p-3">
              {columns.slice(0, 4).map((colonne) => (
                <Skeleton key={colonne.key} variant="text" className="flex-1" />
              ))}
            </div>
          ))}
        </div>
      ) : rows.length === 0 ? (
        blocVide
      ) : (
        <>
          {/* Tableau : à partir de md */}
          <div className="scrollbar-thin hidden overflow-x-auto md:block">
            <table className="min-w-full border-separate border-spacing-0 text-sm">
              {caption ? <caption className="sr-only">{caption}</caption> : null}
              <thead className="bg-canvas">
                <tr>{cellules}</tr>
              </thead>
              <tbody>
                {rows.map((row, index) => (
                  <tr key={cleLigne(row, index)} className="transition-colors hover:bg-canvas">
                    {columns.map((colonne) => (
                      <td
                        key={colonne.key}
                        className={[
                          "border-t border-hairline px-3 text-ink first:border-t-0",
                          dense ? "py-2" : "py-3",
                          alignement(colonne.align),
                          colonne.className ?? "",
                        ].join(" ")}
                      >
                        {valeur(colonne, row, index)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Cartes empilées : sous md */}
          <ul className="divide-y divide-hairline md:hidden">
            {rows.map((row, index) => (
              <li key={cleLigne(row, index)} className="flex flex-col gap-2 p-3">
                {colonneTitre ? (
                  <div className="text-sm font-medium text-ink">
                    {valeur(colonneTitre, row, index)}
                  </div>
                ) : null}
                {colonnesDetail.map((colonne) => (
                  <div
                    key={colonne.key}
                    className="flex items-start justify-between gap-3 text-xs"
                  >
                    <span className="shrink-0 text-muted">
                      {colonne.mobileLabel ?? colonne.header}
                    </span>
                    <span className="min-w-0 text-end text-ink">
                      {valeur(colonne, row, index)}
                    </span>
                  </div>
                ))}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
