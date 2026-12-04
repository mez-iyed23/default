import { useState } from "react";
import { Eye } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import {
  Alert,
  Button,
  Card,
  DataTable,
  Modal,
  StatusBadge,
} from "../../design_system";

const DEMANDES = [
  {
    id: 1,
    etudiant: "Lina Haddad",
    matricule: "ETU-2026-014",
    seance: "GL301 · TD 19 nov.",
    motif: "Certificat médical — grippe",
    statut: "En attente",
  },
  {
    id: 2,
    etudiant: "Sami Bouzid",
    matricule: "ETU-2026-021",
    seance: "GL302 · TP 21 nov.",
    motif: "Convocation administrative",
    statut: "En attente",
  },
  {
    id: 3,
    etudiant: "Nora Kaci",
    matricule: "ETU-2026-033",
    seance: "GL301 · Cours 14 nov.",
    motif: "Transport interrompu",
    statut: "Accepté",
  },
];

const COLONNES = [
  {
    key: "etudiant",
    header: "Étudiant",
    render: (ligne) => (
      <div className="min-w-0">
        <p className="font-medium text-slate-800">{ligne.etudiant}</p>
        <p className="text-xs text-slate-500">{ligne.matricule}</p>
      </div>
    ),
  },
  { key: "seance", header: "Séance" },
  {
    key: "motif",
    header: "Motif",
    render: (ligne) => (
      <span className="block max-w-56 truncate text-slate-600">{ligne.motif}</span>
    ),
  },
  {
    key: "statut",
    header: "Statut",
    render: (ligne) => <StatusBadge status={ligne.statut} size="sm" />,
  },
];

export default function JustificationsReviewPage() {
  const [selection, setSelection] = useState(null);

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Justifications à valider"
        description="File de validation du département — décision finale contrôlée par N1 côté serveur."
      />

      <Alert tone="info" title="Action groupée à venir" className="mb-4">
        La validation multiple sera branchée sur
        <code className="mx-1">POST /api/v1/attendance/justifications/&lt;id&gt;/review/</code>.
      </Alert>

      <Card
        title="Demandes reçues"
        subtitle={`${DEMANDES.filter((d) => d.statut === "En attente").length} en attente`}
        padded={false}
      >
        <div className="p-3 sm:p-4">
          <DataTable
            columns={[
              ...COLONNES,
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
            ]}
            rows={DEMANDES}
            caption="Justifications à valider"
            emptyMessage="Aucune justification en attente."
          />
        </div>
      </Card>

      <Modal
        open={Boolean(selection)}
        onClose={() => setSelection(null)}
        title="Examiner la justification"
        description={selection ? `${selection.etudiant} — ${selection.seance}` : ""}
        footer={
          <>
            <Button variant="secondary" onClick={() => setSelection(null)}>
              Fermer
            </Button>
            <Button variant="danger" onClick={() => setSelection(null)}>
              Rejeter
            </Button>
            <Button onClick={() => setSelection(null)}>Accepter</Button>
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
                  <StatusBadge status={selection.statut} size="sm" />
                </dd>
              </div>
            </dl>
            <div>
              <p className="text-xs text-slate-500">Motif déclaré</p>
              <p className="mt-1 rounded-lg bg-slate-50 px-3 py-2 text-slate-700">
                {selection.motif}
              </p>
            </div>
            <Alert tone="warning" title="Écran de démonstration">
              Les boutons ferment la fenêtre : la décision sera persistée par l'API M2.
            </Alert>
          </div>
        ) : null}
      </Modal>
    </>
  );
}
