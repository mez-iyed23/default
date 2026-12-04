import { useEffect, useState } from "react";
import { History } from "lucide-react";

import { Alert, Button, Modal } from "../../design_system";
import { formatDateHeure } from "../../components/resources/format";
import { listerJournalEdt } from "../../services/timetableApi";

export default function JournalEdtModal({ open, onClose }) {
  const [actions, setActions] = useState([]);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState(null);

  useEffect(() => {
    if (!open) return;
    let annule = false;
    setChargement(true);
    setErreur(null);
    listerJournalEdt()
      .then((liste) => {
        if (!annule) setActions(Array.isArray(liste) ? liste : []);
      })
      .catch((error) => {
        if (!annule) setErreur(error?.message ?? "Journal indisponible.");
      })
      .finally(() => {
        if (!annule) setChargement(false);
      });
    return () => {
      annule = true;
    };
  }, [open]);

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title="Journal d'audit M1"
      description="Traçabilité horodatée des créations, validations, publications et demandes."
      footer={
        <Button variant="secondary" onClick={onClose}>
          Fermer
        </Button>
      }
    >
      {erreur ? (
        <Alert tone="error" title="Erreur" className="mb-3">
          {erreur}
        </Alert>
      ) : null}

      {chargement ? (
        <p className="py-8 text-center text-sm text-slate-500">Chargement du journal…</p>
      ) : actions.length === 0 ? (
        <p className="py-8 text-center text-sm text-slate-500">
          Aucune action journalisée pour le moment.
        </p>
      ) : (
        <ul className="divide-y divide-hairline rounded-xl border border-hairline">
          {actions.map((item) => (
            <li key={item.id} className="flex items-start gap-3 px-4 py-3 text-xs">
              <History aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-slate-400" />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-ink">{item.action}</span>
                  <span className="text-slate-400">{formatDateHeure(item.created_at)}</span>
                </div>
                <p className="mt-0.5 text-slate-600">
                  {item.utilisateur_nom || "Système"} · {item.cible_type} #{item.cible_id}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}
