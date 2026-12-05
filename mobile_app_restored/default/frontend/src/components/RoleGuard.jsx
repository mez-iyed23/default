import { ShieldAlert } from "lucide-react";
import { Navigate, useLocation } from "react-router-dom";

import { Button, Card } from "../design_system";
import { roleLabel, useAuth } from "../context/AuthContext";

/** Bloque une route quand aucun compte n'est connecté. */
export function RequireAuth({ children }) {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="grid min-h-dvh place-items-center bg-slate-50">
        <p className="text-sm text-slate-500">Chargement de la session…</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return children;
}

function CarteRefus({ roles }) {
  const { activeRole, switchActiveRole, roles: rolesAccordes } = useAuth();
  const alternatives = roles.filter((code) => rolesAccordes.includes(code));

  return (
    <Card className="mx-auto mt-6 max-w-xl">
      <div className="flex items-start gap-3">
        <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-rose-50 text-rose-600">
          <ShieldAlert aria-hidden="true" className="size-5" />
        </span>
        <div>
          <h1 className="text-base font-semibold text-slate-900">Accès refusé (403)</h1>
          <p className="mt-1 text-sm text-slate-600">
            Le rôle actif <strong>{activeRole ?? "—"}</strong>
            {activeRole ? ` (${roleLabel(activeRole)})` : ""} n'a pas accès à cet
            espace. Rôles autorisés : {roles.join(", ")}.
          </p>

          {alternatives.length ? (
            <div className="mt-4 flex flex-wrap gap-2">
              {alternatives.map((code) => (
                <Button key={code} size="sm" variant="secondary" onClick={() => switchActiveRole(code)}>
                  Continuer en {code}
                </Button>
              ))}
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-500">
              Aucun de vos rôles ne couvre cette page. Le backend applique de toute
              façon le même refus.
            </p>
          )}
        </div>
      </div>
    </Card>
  );
}

/**
 * N'affiche la page que si le rôle actif fait partie de `roles`.
 * Ce contrôle d'interface double toujours le 403 du serveur.
 */
export default function RoleGuard({ roles = [], children }) {
  const { activeRole, isLoading } = useAuth();

  if (isLoading) {
    return <p className="text-sm text-slate-500">Chargement…</p>;
  }

  if (!activeRole || !roles.includes(activeRole)) {
    return <CarteRefus roles={roles} />;
  }

  return children;
}
