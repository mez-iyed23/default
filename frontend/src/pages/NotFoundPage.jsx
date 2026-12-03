import { ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";

export default function NotFoundPage() {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center py-16 text-center">
      <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">
        Erreur 404
      </p>
      <h1 className="mt-2 text-2xl font-semibold text-slate-900">
        Cette page n'existe pas
      </h1>
      <p className="mt-2 text-sm text-slate-500">
        La route demandée n'appartient à aucun espace M1 / M2 / M3, ou n'est pas
        disponible pour le rôle actif.
      </p>
      <Link
        to="/"
        className="mt-6 inline-flex h-10 items-center gap-2 rounded-lg bg-brand-600 px-4 text-sm font-medium text-white shadow-sm transition hover:bg-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
      >
        <ArrowLeft aria-hidden="true" className="size-4" />
        Retour à la vue d'ensemble
      </Link>
    </div>
  );
}
