import { Clock, QrCode, RefreshCw } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, StatusBadge } from "../../design_system";

export default function AttendanceQrPage() {
  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Générer un QR de pointage"
        description="Le QR reste valable 5 minutes et n'autorise qu'un seul pointage par étudiant."
        actions={
          <Button
            size="sm"
            variant="secondary"
            leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            disabled
            title="Disponible avec l'API M2"
          >
            Régénérer
          </Button>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card title="QR de la séance" subtitle="GL301 · TD mardi 10:15" className="lg:col-span-2">
          <div className="flex flex-col items-center gap-4 py-4">
            <div className="grid size-44 place-items-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 text-slate-400 sm:size-52">
              <QrCode aria-hidden="true" className="size-16" />
            </div>
            <p className="text-center text-sm text-slate-500">
              Le QR réel sera fourni par M2 (<code>POST /api/v1/attendance/qr/</code>).
            </p>
            <div className="flex items-center gap-2">
              <StatusBadge status="En attente" />
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <Clock aria-hidden="true" className="size-3.5" />
                Aucun QR actif
              </span>
            </div>
          </div>
        </Card>

        <Card title="Bon à savoir">
          <Alert tone="warning" title="Vigilance fraude">
            Le pointage QR est horodaté et limité au groupe inscrit ; un QR partagé
            hors séance est rejeté côté serveur.
          </Alert>
          <ul className="mt-4 space-y-2 text-sm text-slate-600">
            <li>• Durée de vie : 5 minutes.</li>
            <li>• Un seul pointage par étudiant et par séance.</li>
            <li>• Les absents restent modifiables manuellement.</li>
          </ul>
        </Card>
      </div>
    </>
  );
}
