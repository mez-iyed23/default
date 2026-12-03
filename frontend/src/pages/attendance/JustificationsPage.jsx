import { useState } from "react";
import { Paperclip, Send } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, StatusBadge } from "../../design_system";

const COLONNES = [
  { key: "date", header: "Séance" },
  { key: "module", header: "Module" },
  {
    key: "motif",
    header: "Motif",
    render: (ligne) => (
      <span className="block max-w-52 truncate text-slate-600">{ligne.motif}</span>
    ),
  },
  {
    key: "statut",
    header: "Statut",
    render: (ligne) => <StatusBadge status={ligne.statut} size="sm" />,
  },
];

const HISTORIQUE = [
  {
    id: 1,
    date: "12 nov. 2026",
    module: "GL301",
    motif: "Certificat médical — grippe",
    statut: "Accepté",
  },
  {
    id: 2,
    date: "05 nov. 2026",
    module: "GL302",
    motif: "Convocation administrative",
    statut: "En attente",
  },
  {
    id: 3,
    date: "22 oct. 2026",
    module: "GL301",
    motif: "Panne de transport",
    statut: "Rejeté",
  },
];

export default function JustificationsPage() {
  const [envoye, setEnvoye] = useState(false);

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Mes justifications"
        description="Déposez un justificatif pour une absence ; le chef de département (N1) le valide."
      />

      {envoye ? (
        <Alert
          tone="success"
          title="Justificatif transmis"
          className="mb-4"
          onDismiss={() => setEnvoye(false)}
        >
          La demande apparaîtra en « En attente » jusqu'à la décision de N1.
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
        <Card
          title="Nouveau justificatif"
          subtitle="PDF ou image, 5 Mo maximum"
          className="xl:col-span-2"
        >
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              setEnvoye(true);
            }}
          >
            <div>
              <label
                htmlFor="seance"
                className="mb-1 block text-xs font-medium text-slate-600"
              >
                Séance concernée
              </label>
              <select
                id="seance"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
                defaultValue="GL301 · TD du 19 nov."
              >
                <option>GL301 · TD du 19 nov.</option>
                <option>GL302 · TP du 21 nov.</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="motif"
                className="mb-1 block text-xs font-medium text-slate-600"
              >
                Motif
              </label>
              <textarea
                id="motif"
                rows={3}
                required
                placeholder="Décrivez brièvement la raison de l'absence…"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
              />
            </div>

            <div>
              <span className="mb-1 block text-xs font-medium text-slate-600">
                Pièce jointe
              </span>
              <label
                htmlFor="piece-jointe"
                className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-4 text-xs text-slate-500 transition hover:border-brand-300 hover:bg-brand-50/40"
              >
                <Paperclip aria-hidden="true" className="size-4" />
                Choisir un fichier
              </label>
              <input id="piece-jointe" type="file" className="sr-only" />
            </div>

            <Button
              type="submit"
              fullWidth
              leftIcon={<Send aria-hidden="true" className="size-4" />}
            >
              Envoyer le justificatif
            </Button>
          </form>
        </Card>

        <Card
          title="Historique"
          subtitle="Vos trois dernières demandes"
          className="xl:col-span-3"
          padded={false}
        >
          <div className="p-3 sm:p-4">
            <DataTable
              columns={COLONNES}
              rows={HISTORIQUE}
              caption="Historique des justificatifs"
              emptyMessage="Aucun justificatif déposé."
            />
          </div>
        </Card>
      </div>
    </>
  );
}
