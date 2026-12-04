import { useState } from "react";
import { Check, Save, X } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, StatusBadge } from "../../design_system";

const ETUDIANTS_INITIAUX = [
  { id: 1, matricule: "ETU-2026-014", nom: "Lina Haddad", statut: "Présent" },
  { id: 2, matricule: "ETU-2026-021", nom: "Sami Bouzid", statut: "Absent" },
  { id: 3, matricule: "ETU-2026-033", nom: "Nora Kaci", statut: "Justifié" },
  { id: 4, matricule: "ETU-2026-047", nom: "Yanis Amrani", statut: "Présent" },
];

const CHOIX = ["Présent", "Absent", "Justifié"];

export default function AttendancePage() {
  const [etudiants, setEtudiants] = useState(ETUDIANTS_INITIAUX);

  const changerStatut = (id, statut) => {
    setEtudiants((liste) =>
      liste.map((etudiant) => (etudiant.id === id ? { ...etudiant, statut } : etudiant)),
    );
  };

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Faire l'appel"
        description="Séance GL301 — TD du mardi 10:15, Salle 204."
        actions={
          <Button size="sm" leftIcon={<Save aria-hidden="true" className="size-4" />}>
            Enregistrer l'appel
          </Button>
        }
      />

      <Alert tone="info" title="Écran de démonstration" className="mb-4">
        Le statut de chaque étudiant est modifiable localement. La validation
        définitive passera par <code>POST /api/v1/attendance/</code> (M2).
      </Alert>

      <Card
        title="Groupe 1"
        subtitle={`${etudiants.length} étudiants inscrits`}
        padded={false}
      >
        <ul className="divide-y divide-slate-100">
          {etudiants.map((etudiant) => (
            <li
              key={etudiant.id}
              className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-slate-800">
                  {etudiant.nom}
                </p>
                <p className="text-xs text-slate-500">{etudiant.matricule}</p>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={etudiant.statut} size="sm" />
                <div className="inline-flex overflow-hidden rounded-lg border border-slate-200">
                  {CHOIX.map((choix) => (
                    <button
                      key={choix}
                      type="button"
                      onClick={() => changerStatut(etudiant.id, choix)}
                      aria-pressed={etudiant.statut === choix}
                      className={[
                        "px-2.5 py-1.5 text-xs font-medium transition",
                        etudiant.statut === choix
                          ? "bg-slate-900 text-white"
                          : "bg-white text-slate-600 hover:bg-slate-50",
                      ].join(" ")}
                    >
                      {choix === "Présent" ? (
                        <Check aria-hidden="true" className="size-3.5" />
                      ) : null}
                      {choix === "Absent" ? (
                        <X aria-hidden="true" className="size-3.5" />
                      ) : null}
                      <span className={choix === "Présent" || choix === "Absent" ? "sr-only" : ""}>
                        {choix}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            </li>
          ))}
        </ul>
      </Card>
    </>
  );
}
