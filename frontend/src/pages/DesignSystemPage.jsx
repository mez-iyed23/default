import { useState } from "react";
import { ArrowRight, Download, Plus, Trash2 } from "lucide-react";

import PageHeader from "../components/ui/PageHeader";
import {
  Alert,
  Button,
  Card,
  DataTable,
  Modal,
  StatusBadge,
} from "../design_system";

const STATUTS_SUCCESS = ["Présent", "Justifié", "Accepté", "Publié", "Résolu"];
const STATUTS_WARNING = ["Pending", "En attente", "Programmé"];
const STATUTS_DANGER = ["Absent", "Non justifié", "Rejeté"];

const LIGNES = [
  { id: 1, ressource: "Support de cours", categorie: "COURS", statut: "Publié" },
  { id: 2, ressource: "TD 1 — exercices", categorie: "TD", statut: "Programmé" },
  { id: 3, ressource: "TP 2 — Docker", categorie: "TP", statut: "En attente" },
];

const COLONNES = [
  { key: "ressource", header: "Ressource" },
  {
    key: "categorie",
    header: "Catégorie",
    render: (ligne) => (
      <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
        {ligne.categorie}
      </span>
    ),
  },
  {
    key: "statut",
    header: "Statut",
    render: (ligne) => <StatusBadge status={ligne.statut} size="sm" />,
  },
];

function Section({ id, title, description, children }) {
  return (
    <section id={id} className="scroll-mt-24">
      <div className="mb-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
          {title}
        </h2>
        {description ? (
          <p className="mt-1 text-sm text-slate-500">{description}</p>
        ) : null}
      </div>
      <Card>{children}</Card>
    </section>
  );
}

export default function DesignSystemPage() {
  const [modalOuvert, setModalOuvert] = useState(false);
  const [alerteVisible, setAlerteVisible] = useState(true);

  return (
    <>
      <PageHeader
        eyebrow="Design system partagé"
        title="Composants communs P2 / P3 / M1 / M2 / M3"
        description="Source unique : frontend/src/design_system. Importez depuis l'index, sans dupliquer les styles."
        actions={
          <Button
            size="sm"
            variant="secondary"
            leftIcon={<Download aria-hidden="true" className="size-4" />}
            onClick={() => {
              const module = "../design_system";
              navigator.clipboard?.writeText(
                `import { Button, Card, StatusBadge } from "${module}";`,
              );
            }}
          >
            Copier l'import
          </Button>
        }
      />

      {alerteVisible ? (
        <Alert
          tone="success"
          title="Prêt pour l'intégration"
          className="mb-5"
          onDismiss={() => setAlerteVisible(false)}
        >
          Tous les composants sont responsive dès 360 px et sans dépendance autre
          que React, Tailwind et lucide-react.
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Section
          id="status-badge"
          title="StatusBadge"
          description="Couleurs harmonisées : émeraude (positif), ambre (en cours), rose (négatif)."
        >
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              {STATUTS_SUCCESS.map((statut) => (
                <StatusBadge key={statut} status={statut} />
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {STATUTS_WARNING.map((statut) => (
                <StatusBadge key={statut} status={statut} />
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {STATUTS_DANGER.map((statut) => (
                <StatusBadge key={statut} status={statut} />
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
              <StatusBadge status="Statut libre" tone="neutral" />
              <StatusBadge status="Publié" label="Sans pastille" withDot={false} />
              <StatusBadge status="Petit" size="sm" />
            </div>
          </div>
        </Section>

        <Section
          id="button"
          title="Button"
          description="4 variantes, 3 tailles, état de chargement bloquant."
        >
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Button>Primaire</Button>
              <Button variant="secondary">Secondaire</Button>
              <Button variant="danger">Danger</Button>
              <Button variant="ghost">Ghost</Button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm">Petit</Button>
              <Button size="md">Moyen</Button>
              <Button size="lg">Grand</Button>
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
              <Button loading>Enregistrement…</Button>
              <Button variant="secondary" disabled>
                Désactivé
              </Button>
              <Button leftIcon={<Plus aria-hidden="true" className="size-4" />}>
                Avec icône
              </Button>
              <Button
                variant="secondary"
                rightIcon={<ArrowRight aria-hidden="true" className="size-4" />}
              >
                Suivant
              </Button>
            </div>
          </div>
        </Section>

        <Section
          id="card"
          title="Card"
          description="Titre, sous-titre, actions d'en-tête, corps et pied de page."
        >
          <Card
            title="Carte de démonstration"
            subtitle="Sous-titre explicatif"
            actions={
              <Button size="sm" variant="secondary">
                Action
              </Button>
            }
            footer={<span className="text-xs text-slate-500">Pied de carte</span>}
            className="shadow-none"
          >
            <p className="text-sm text-slate-600">
              Le corps accepte n'importe quel contenu : listes, formulaires,
              tableaux ou graphiques.
            </p>
          </Card>
        </Section>

        <Section
          id="alert"
          title="Alert"
          description="Info, succès, avertissement et erreur, avec fermeture optionnelle."
        >
          <div className="space-y-2">
            <Alert tone="info" title="Information">
              L'emploi du temps a été mis à jour.
            </Alert>
            <Alert tone="success" title="Succès">
              Ressource publiée avec succès.
            </Alert>
            <Alert tone="warning" title="Avertissement">
              Publication programmée : invisible pour les A1 avant la date.
            </Alert>
            <Alert tone="error" title="Erreur" onDismiss={() => {}}>
              Cette ressource n'est pas encore disponible.
            </Alert>
          </div>
        </Section>

        <Section
          id="data-table"
          title="DataTable"
          description="Défilement horizontal garanti à 360 px, état vide intégré."
        >
          <div className="space-y-3">
            <DataTable columns={COLONNES} rows={LIGNES} caption="Exemple" />
            <DataTable
              columns={COLONNES}
              rows={[]}
              emptyMessage="Aucune ressource pour ce module."
            />
          </div>
        </Section>

        <Section
          id="modal"
          title="Modal"
          description="Dialogue accessible : Échap, clic extérieur, verrouillage du défilement."
        >
          <Button onClick={() => setModalOuvert(true)}>Ouvrir la fenêtre</Button>
          <Modal
            open={modalOuvert}
            onClose={() => setModalOuvert(false)}
            title="Confirmer la publication"
            description="La ressource sera visible par tous les étudiants inscrits au module."
            footer={
              <>
                <Button variant="secondary" onClick={() => setModalOuvert(false)}>
                  Annuler
                </Button>
                <Button onClick={() => setModalOuvert(false)}>Confirmer</Button>
              </>
            }
          >
            <div className="space-y-3">
              <p>
                La publication planifiée conserve le même endpoint protégé : aucun
                fichier n'est exposé via <code>/media/</code>.
              </p>
              <Alert tone="info">
                Sur mobile, la fenêtre occupe le bas de l'écran et reste défilable.
              </Alert>
            </div>
          </Modal>

          <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-3">
            <Button
              variant="danger"
              leftIcon={<Trash2 aria-hidden="true" className="size-4" />}
              onClick={() => setModalOuvert(true)}
            >
              Action destructive
            </Button>
          </div>
        </Section>
      </div>
    </>
  );
}
