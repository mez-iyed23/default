import { useCallback, useEffect, useState } from "react";
import { Check, Download, Eye, X } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, Modal, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import {
  deciderJustificatif,
  listerJustificatifs,
  telechargerDocumentJustificatif,
} from "../../services/attendanceApi";

const STATUTS = {
  PENDING: "En attente",
  ACCEPTED: "Approuvé",
  REJECTED: "Rejeté",
};

const ONGLETS = [
  { code: "PENDING", label: "En attente" },
  { code: "ACCEPTED", label: "Acceptés" },
  { code: "REJECTED", label: "Rejetés" },
  { code: "", label: "Tous" },
];

export default function JustificationsReviewPage() {
  const { activeRole, isDemo } = useAuth();
  const peutDecider = activeRole === "N1";

  const [statutFiltre, setStatutFiltre] = useState("PENDING");
  const [demandes, setDemandes] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [selection, setSelection] = useState(null);
  const [motifRejet, setMotifRejet] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const charger = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      const params = statutFiltre ? { status: statutFiltre } : {};
      const liste = await listerJustificatifs(params);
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
  }, [statutFiltre]);

  useEffect(() => {
    charger();
  }, [charger]);

  async function decider(action) {
    if (!selection) return;
    if (action === "REJECT" && !motifRejet.trim()) {
      setErreur("Veuillez préciser un motif de rejet.");
      return;
    }
    setEnvoi(true);
    setErreur(null);
    try {
      await deciderJustificatif(
        selection.id,
        action,
        action === "REJECT" ? motifRejet.trim() : "",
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

  async function telechargerPiece(item) {
    try {
      await telechargerDocumentJustificatif(item.id);
    } catch (error) {
      setErreur(error?.message ?? "Téléchargement du document impossible.");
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
          onClick={() => {
            setSelection(ligne);
            setMotifRejet("");
            setErreur(null);
          }}
        >
          {peutDecider && ligne.status === "PENDING" ? "Examiner" : "Consulter"}
        </Button>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Justifications à valider"
        description={
          peutDecider
            ? "File de validation du département — la décision est enregistrée et auditée côté serveur."
            : "Consultation en lecture seule de l'état des justificatifs."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {!peutDecider ? (
              <span className="inline-flex items-center rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-300/60 ring-inset">
                Lecture seule ({activeRole})
              </span>
            ) : null}
            <div className="inline-flex overflow-hidden rounded-lg border border-hairline">
              {ONGLETS.map((onglet) => (
                <button
                  key={onglet.code || "ALL"}
                  type="button"
                  onClick={() => setStatutFiltre(onglet.code)}
                  className={[
                    "px-2.5 py-1.5 text-xs font-medium transition",
                    statutFiltre === onglet.code
                      ? "bg-brand-600 text-white"
                      : "bg-white text-slate-600 hover:bg-canvas",
                  ].join(" ")}
                >
                  {onglet.label}
                </button>
              ))}
            </div>
            <Button size="sm" variant="secondary" onClick={charger}>
              Actualiser
            </Button>
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4" onDismiss={() => setErreur(null)}>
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
        subtitle={`${demandes.length} dossier(s)`}
        padded={false}
      >
        <div className="p-3 sm:p-4">
          <DataTable
            columns={colonnes}
            rows={demandes}
            loading={chargement}
            caption="Justifications à valider"
            emptyMessage="Aucune justification pour ce filtre."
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
            {peutDecider && selection?.status === "PENDING" ? (
              <>
                <Button
                  variant="danger"
                  loading={envoi}
                  disabled={!motifRejet.trim()}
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
            ) : null}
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
            {selection.original_filename || selection.has_document ? (
              <div>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => telechargerPiece(selection)}
                  leftIcon={<Download aria-hidden="true" className="size-4" />}
                >
                  Télécharger la pièce ({selection.original_filename || "justificatif.pdf"})
                </Button>
              </div>
            ) : null}
            {selection.rejection_reason ? (
              <div>
                <p className="text-xs text-slate-500">Motif du rejet</p>
                <p className="mt-1 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-800">
                  {selection.rejection_reason}
                </p>
              </div>
            ) : null}
            {peutDecider && selection.status === "PENDING" ? (
              <div>
                <label htmlFor="motif-rejet" className="mb-1 block text-xs font-medium text-slate-600">
                  Motif du rejet (obligatoire pour rejeter)
                </label>
                <textarea
                  id="motif-rejet"
                  rows={2}
                  value={motifRejet}
                  onChange={(event) => setMotifRejet(event.target.value)}
                  placeholder="Précisez la raison en cas de refus…"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
                />
              </div>
            ) : null}
          </div>
        ) : null}
      </Modal>
    </>
  );
}
