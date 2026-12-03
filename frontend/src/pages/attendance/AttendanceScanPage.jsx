import { ScanLine } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, StatusBadge } from "../../design_system";

export default function AttendanceScanPage() {
  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Scanner un QR de présence"
        description="Scannez le QR affiché par l'enseignant pendant la séance pour être marqué présent."
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" padded={false}>
          <div className="flex flex-col items-center gap-4 px-4 py-10">
            <span className="grid size-40 place-items-center rounded-3xl bg-brand-50 text-brand-600 sm:size-48">
              <ScanLine aria-hidden="true" className="size-20" />
            </span>
            <p className="max-w-sm text-center text-sm text-slate-500">
              L'accès à la caméra sera activé avec l'API M2. En attendant, vous
              pouvez saisir le code affiché par l'enseignant.
            </p>
            <form
              className="flex w-full max-w-sm flex-col gap-2 sm:flex-row"
              onSubmit={(event) => event.preventDefault()}
            >
              <label htmlFor="code-seance" className="sr-only">
                Code de la séance
              </label>
              <input
                id="code-seance"
                name="code"
                inputMode="numeric"
                placeholder="Code à 6 chiffres"
                className="h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
              />
              <Button type="submit" disabled title="Disponible avec l'API M2">
                Valider
              </Button>
            </form>
          </div>
        </Card>

        <Card title="Ma dernière présence">
          <ul className="space-y-3 text-sm">
            <li className="flex items-center justify-between gap-2">
              <span className="text-slate-600">GL301 · TD</span>
              <StatusBadge status="Présent" size="sm" />
            </li>
            <li className="flex items-center justify-between gap-2">
              <span className="text-slate-600">GL301 · Cours</span>
              <StatusBadge status="Présent" size="sm" />
            </li>
            <li className="flex items-center justify-between gap-2">
              <span className="text-slate-600">GL302 · TP</span>
              <StatusBadge status="Absent" size="sm" />
            </li>
          </ul>
          <Alert tone="info" title="Justificatif" className="mt-4">
            Une absence peut être justifiée depuis « Mes justifications ».
          </Alert>
        </Card>
      </div>
    </>
  );
}
