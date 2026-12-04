import { useState } from "react";
import { Building2, CheckCircle2, RefreshCw, XCircle } from "lucide-react";

import { Alert, Button, Modal, StatusBadge } from "../../design_system";
import { verifierDisponibiliteR13 } from "../../services/timetableApi";

export default function SallesR13Modal({ open, salles = [], onClose }) {
  const [verifications, setVerifications] = useState({});
  const [enCours, setEnCours] = useState(null);
  const [erreur, setErreur] = useState(null);

  async function testerR13(code) {
    setEnCours(code);
    setErreur(null);
    try {
      const res = await verifierDisponibiliteR13(code);
      setVerifications((courant) => ({ ...courant, [code]: res }));
    } catch (error) {
      setErreur(error?.message ?? "Service R13 indisponible.");
    } finally {
      setEnCours(null);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title="Référentiel des salles (intégration R13)"
      description="Disponibilité temps réel des amphithéâtres, salles de TD et laboratoires."
      footer={
        <Button variant="secondary" onClick={onClose}>
          Fermer
        </Button>
      }
    >
      {erreur ? (
        <Alert tone="error" title="Erreur R13" className="mb-3" onDismiss={() => setErreur(null)}>
          {erreur}
        </Alert>
      ) : null}

      <div className="divide-y divide-hairline rounded-xl border border-hairline">
        {salles.length === 0 ? (
          <p className="px-4 py-8 text-center text-sm text-slate-500">
            Aucune salle enregistrée.
          </p>
        ) : (
          salles.map((salle) => {
            const verif = verifications[salle.code];
            const enMaintenance = salle.statut === "MAINTENANCE";
            return (
              <div
                key={salle.id}
                className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-ink">
                      <Building2 aria-hidden="true" className="size-3.5 text-slate-400" />
                      {salle.code}
                    </span>
                    <StatusBadge
                      status={enMaintenance ? "En maintenance" : "Disponible"}
                      tone={enMaintenance ? "danger" : "success"}
                      size="sm"
                    />
                    <span className="text-xs text-slate-500">
                      {salle.capacite} places · {salle.batiment}
                    </span>
                  </div>
                  {salle.equipement ? (
                    <p className="mt-1 text-xs text-slate-500">{salle.equipement}</p>
                  ) : null}
                  {verif ? (
                    <p
                      className={`mt-1 inline-flex items-center gap-1 text-xs font-medium ${
                        verif.disponible ? "text-emerald-700" : "text-rose-700"
                      }`}
                    >
                      {verif.disponible ? (
                        <CheckCircle2 aria-hidden="true" className="size-3.5" />
                      ) : (
                        <XCircle aria-hidden="true" className="size-3.5" />
                      )}
                      {verif.motif || (verif.disponible ? "Disponible (R13)" : "Indisponible")}
                      <span className="text-slate-400">({verif.source})</span>
                    </p>
                  ) : null}
                </div>

                <Button
                  size="sm"
                  variant="secondary"
                  loading={enCours === salle.code}
                  onClick={() => testerR13(salle.code)}
                  leftIcon={<RefreshCw aria-hidden="true" className="size-3.5" />}
                >
                  Vérifier R13
                </Button>
              </div>
            );
          })
        )}
      </div>
    </Modal>
  );
}
