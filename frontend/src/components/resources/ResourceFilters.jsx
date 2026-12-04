import { Pin, Search, X } from "lucide-react";

import { FILTRES_CATEGORIES } from "./format";

/**
 * Barre de filtres du module M3 : module, recherche, catégories et épinglés.
 * Le bouton de dépôt (A2) vit dans l'en-tête de page.
 */
export default function ResourceFilters({
  modules = [],
  specialites = [],
  specialite = "TOUS",
  onSpecialiteChange,
  niveaux = [],
  niveau = "TOUS",
  onNiveauChange,
  moduleCode,
  onModuleChange,
  categorie,
  onCategorieChange,
  recherche,
  onRechercheChange,
  epingleSeule,
  onEpingleChange,
  total = 0,
  chargement = false,
}) {
  const moduleActif = modules.find((module) => module.code === moduleCode);

  return (
    <section
      aria-label="Filtres des ressources"
      className="rounded-card border border-slate-200 bg-white p-3 shadow-card sm:p-4"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:flex lg:items-end">
          {/* R-02 : cascade Spécialité → Niveau → Module */}
          <label className="block">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Spécialité
            </span>
            <select
              value={specialite}
              onChange={(event) => onSpecialiteChange?.(event.target.value)}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-800 shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none sm:w-48"
            >
              <option value="TOUS">Toutes</option>
              {specialites.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Niveau
            </span>
            <select
              value={niveau}
              onChange={(event) => onNiveauChange?.(event.target.value)}
              disabled={niveaux.length === 0}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-800 shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none disabled:text-slate-400 sm:w-36"
            >
              <option value="TOUS">Tous</option>
              {niveaux.map((item) => (
                <option key={item} value={item}>
                  Niveau {item}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Module
            </span>
            <select
              value={moduleCode ?? ""}
              onChange={(event) => onModuleChange(event.target.value)}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-800 shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none sm:w-64"
            >
              {modules.length === 0 ? <option value="">Aucun module</option> : null}
              {modules.map((module) => (
                <option key={module.id ?? module.code} value={module.code}>
                  {module.code} — {module.nom}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Recherche
            </span>
            <span className="relative mt-1 block">
              <Search
                aria-hidden="true"
                className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-slate-400"
              />
              <input
                type="search"
                value={recherche}
                onChange={(event) => onRechercheChange(event.target.value)}
                placeholder="Titre, description, note…"
                className="h-9 w-full rounded-lg border border-slate-300 pr-2.5 pl-8 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none sm:w-60"
              />
            </span>
          </label>
        </div>

        <button
          type="button"
          onClick={onEpingleChange}
          aria-pressed={epingleSeule}
          className={[
            "inline-flex h-9 items-center gap-1.5 self-start rounded-lg border px-3 text-xs font-medium transition sm:self-auto",
            epingleSeule
              ? "border-brand-300 bg-brand-50 text-brand-700"
              : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50",
          ].join(" ")}
        >
          <Pin aria-hidden="true" className="size-3.5" />
          Épinglés uniquement
        </button>
      </div>

      <div className="scrollbar-thin mt-3 flex items-center gap-1.5 overflow-x-auto pb-1">
        {FILTRES_CATEGORIES.map((filtre) => (
          <button
            key={filtre.code}
            type="button"
            onClick={() => onCategorieChange(filtre.code)}
            aria-pressed={categorie === filtre.code}
            className={[
              "shrink-0 rounded-full px-3 py-1.5 text-xs font-medium transition",
              categorie === filtre.code
                ? "bg-slate-900 text-white"
                : "bg-slate-100 text-slate-600 hover:bg-slate-200",
            ].join(" ")}
          >
            {filtre.label}
          </button>
        ))}
        {recherche ? (
          <button
            type="button"
            onClick={() => onRechercheChange("")}
            className="ml-auto inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1.5 text-xs text-slate-500 hover:bg-slate-100 hover:text-slate-700"
          >
            <X aria-hidden="true" className="size-3.5" />
            Effacer
          </button>
        ) : null}
      </div>

      <p className="mt-2 text-xs text-slate-500" aria-live="polite">
        {chargement
          ? "Chargement des ressources…"
          : `${total} ressource(s) affichée(s)`}
        {moduleActif ? (
          <>
            {" · "}
            <span className="font-mono text-[11px] text-slate-600">
              {moduleActif.code}
            </span>
          </>
        ) : null}
        {epingleSeule ? " · épinglées uniquement" : ""}
      </p>
    </section>
  );
}
