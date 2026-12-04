import { useEffect, useState } from "react";
import { Check, Eye, X } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, Modal, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import {
  deciderJustificatif,
  listerJustificatifs,
} from "../../services/attendanceApi";

const STATUTS = {
  PENDING: "En attente",
  ACCEPTED: "Accepté",
  REJECTED: "Rejeté",
};

export default function JustificationsReviewPage() {
  const { isDemo } = useAuth();
  const [demandes, setDemandes] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [selection, setSelection] = useState(null);
  const [motifRejet, setMotifRejet] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function charger() {
    setChargement(true);
    setErreur(null);
    try {
      const liste = await listerJustificatifs({ status: "PENDING" });
      setDemandes(Array.isArray(liste) ? liste : []);
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre rôle ne permet pas d'instruire les justificatifs."
          : (error?.message ?? "Justificatifs indisponibles."),
      );
      setDemandes([]);
    } finally {
      setChargement(false);
    }
  }

  useEffect(() => {
    charger();
  }, []);

  async function decider(action) {
    if (!selection) return;
    setEnvoi(true);
    setErreur(null);
    try {
      await deciderJustificatif(
        selection.id,
        action,
        action === "REJECT" ? motifRejet : "",
      );
      setMessage(
        action === "ACCEPT"
          ? "Justificatif accepté : l'absence est désormais justifiée."
          : "Justificatif rejeté.",
      );
      setSelection(null);
      setMotifRejet("");
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Décision impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  const colonnes = [
    {
      key: "student_name",
      header: "Étudiant",
      render: (ligne) => (
        <div className="min-w-0">
          <p className="font-medium text-slate-800">{ligne.student_name}</p>
          <p className="text-xs text-slate-500">{ligne.matricule}</p>
        </div>
      ),
    },
    {
      key: "session_date",
      header: "Séance",
      render: (ligne) => (
        <span className="whitespace-nowrap text-slate-600">
          {ligne.module_label} — {ligne.session_date}
        </span>
      ),
    },
    {
      key: "reason",
      header: "Motif",
      render: (ligne) => (
        <span className="block max-w-56 truncate text-slate-600">{ligne.reason}</span>
      ),
    },
    {
      key: "status",
      header: "Statut",
      render: (ligne) => <StatusBadge status={STATUTS[ligne.status] ?? "En attente"} size="sm" />,
    },
    {
      key: "actions",
      header: "",
      align: "right",
      render: (ligne) => (
        <Button
          variant="ghost"
          size="sm"
          leftIcon={<Eye aria-hidden="true" className="size-4" />}
          onClick={() => setSelection(ligne)}
        >
          Examiner
        </Button>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Justifications à valider"
        description="File de validation du département — la décision est enregistrée et auditée côté serveur."
        actions={
          <Button size="sm" variant="secondary" onClick={charger}>
            Actualiser
          </Button>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4">
          {erreur}
          {isDemo ? " Démarrez le backend Django pour la file réelle." : ""}
        </Alert>
      ) : null}
      {message ? (
        <Alert tone="success" title="Décision enregistrée" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      <Card
        title="Demandes reçues"
        subtitle={`${demandes.length} en attente`}
        padded={false}
      >
        <div className="p-3 sm:p-4">
          <DataTable
            columns={colonnes}
            rows={demandes}
            loading={chargement}
            caption="Justifications à valider"
            emptyMessage="Aucune justification en attente."
          />
        </div>
      </Card>

      <Modal
        open={Boolean(selection)}
        onClose={() => setSelection(null)}
        title="Examiner la justification"
        description={
          selection ? `${selection.student_name} — ${selection.module_label}` : ""
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setSelection(null)}>
              Fermer
            </Button>
            <Button
              variant="danger"
              loading={envoi}
              leftIcon={<X aria-hidden="true" className="size-4" />}
              onClick={() => decider("REJECT")}
            >
              Rejeter
            </Button>
            <Button
              loading={envoi}
              leftIcon={<Check aria-hidden="true" className="size-4" />}
              onClick={() => decider("ACCEPT")}
            >
              Accepter
            </Button>
          </>
        }
      >
        {selection ? (
          <div className="space-y-3">
            <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <dt className="text-xs text-slate-500">Matricule</dt>
                <dd className="font-medium text-slate-800">{selection.matricule}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Statut actuel</dt>
                <dd className="mt-1">
                  <StatusBadge status={STATUTS[selection.status] ?? "En attente"} size="sm" />
                </dd>
              </div>
            </dl>
            <div>
              <p className="text-xs text-slate-500">Motif déclaré</p>
              <p className="mt-1 rounded-lg bg-slate-50 px-3 py-2 text-slate-700">
                {selection.reason}
              </p>
            </div>
            <div>
              <label htmlFor="motif-rejet" className="mb-1 block text-xs font-medium text-slate-600">
                Motif du rejet (obligatoire pour rejeter)
              </label>
              <textarea
                id="motif-rejet"
                rows={2}
                value={motifRejet}
                onChange={(event) => setMotifRejet(event.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
              />
            </div>
          </div>
        ) : null}
      </Modal>
    </>
  );
}
