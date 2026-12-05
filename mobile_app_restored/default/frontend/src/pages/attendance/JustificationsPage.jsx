import { useEffect, useState } from "react";
import { Paperclip, Send } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import { formatDateHeure } from "../../components/resources/format";
import {
  deposerJustificatif,
  mesAbsences,
  mesAlertes,
  mesCompteurs,
} from "../../services/attendanceApi";

const STATUTS = {
  NONE: "Absent",
  PENDING: "En attente",
  JUSTIFIED: "Justifié",
  UNJUSTIFIED: "Rejeté",
};

export default function JustificationsPage() {
  const { isDemo } = useAuth();
  const [absences, setAbsences] = useState([]);
  const [compteurs, setCompteurs] = useState([]);
  const [alertes, setAlertes] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);

  const [recordId, setRecordId] = useState("");
  const [motif, setMotif] = useState("");
  const [fichier, setFichier] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  async function charger() {
    setChargement(true);
    setErreur(null);
    try {
      const [donnees, listeCompteurs, listeAlertes] = await Promise.all([
        mesAbsences(),
        mesCompteurs().catch(() => []),
        mesAlertes().catch(() => []),
      ]);
      setAbsences(Array.isArray(donnees?.absences) ? donnees.absences : []);
      setCompteurs(Array.isArray(listeCompteurs) ? listeCompteurs : []);
      setAlertes(Array.isArray(listeAlertes) ? listeAlertes : []);
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre rôle ne permet pas de consulter des absences."
          : (error?.message ?? "Absences indisponibles."),
      );
      setAbsences([]);
    } finally {
      setChargement(false);
    }
  }

  useEffect(() => {
    charger();
  }, []);

  const justifiables = absences.filter((absence) => absence.can_submit);
  const alerteParModule = new Map(
    alertes
      .filter((alerte) => alerte.audience === "STUDENT")
      .map((alerte) => [alerte.module, alerte]),
  );
  const etapeTone = (etape) =>
    etape.fait ? "bg-brand-600" : "bg-slate-200";

  useEffect(() => {
    if (!recordId && justifiables.length) setRecordId(String(justifiables[0].record_id));
  }, [justifiables, recordId]);

  async function soumettre(event) {
    event.preventDefault();
    setErreur(null);
    setMessage(null);
    setEnvoi(true);
    try {
      await deposerJustificatif(Number(recordId), { reason: motif, document: fichier });
      setMessage("Justificatif transmis : il est en attente de décision du département (N1).");
      setMotif("");
      setFichier(null);
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Envoi impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  const colonnes = [
    {
      key: "session_date",
      header: "Séance",
      render: (absence) => (
        <span className="whitespace-nowrap text-slate-700">
          {absence.session_date} — {absence.module_label}
        </span>
      ),
    },
    {
      key: "justification",
      header: "Motif",
      render: (absence) => (
        <span className="block max-w-56 truncate text-slate-600">
          {absence.justification?.reason ?? "—"}
        </span>
      ),
    },
    {
      key: "absence_state",
      header: "Statut",
      render: (absence) => (
        <StatusBadge status={STATUTS[absence.absence_state] ?? "En attente"} size="sm" />
      ),
    },
  ];

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Mes justifications"
        description="Déposez un justificatif pour une absence ; le chef de département (N1) le valide."
      />

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4">
          {erreur}
          {isDemo ? " Démarrez le backend Django pour vos absences réelles." : ""}
        </Alert>
      ) : null}
      {message ? (
        <Alert tone="success" title="Justificatif transmis" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      {compteurs.length ? (
        <Card
          title="Taux d'absentéisme par module"
          subtitle="Seuil d'alerte : 2 absences non justifiées"
          className="mb-4"
          padded={false}
        >
          <ul className="divide-y divide-hairline">
            {compteurs.map((compteur) => {
              const alerte = alerteParModule.get(compteur.module);
              return (
                <li
                  key={compteur.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">
                      {compteur.module_label}
                    </p>
                    <p className="text-xs text-slate-500">
                      {compteur.present_count} présent(s) · {compteur.absent_count} absence(s) ·{" "}
                      {compteur.unjustified_count} non justifiée(s)
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-lg font-semibold tabular-nums text-ink">
                      {Number(compteur.absence_rate ?? 0).toFixed(1)} %
                    </span>
                    {alerte || compteur.threshold_reached ? (
                      <StatusBadge status="Seuil atteint" tone="danger" size="sm" />
                    ) : (
                      <StatusBadge status="Sous le seuil" tone="success" size="sm" />
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
        <Card title="Nouveau justificatif" subtitle="PDF, 5 Mo maximum" className="xl:col-span-2">
          {justifiables.length === 0 ? (
            <p className="text-sm text-slate-500">
              Aucune absence à justifier pour le moment.
            </p>
          ) : (
            <form className="space-y-3" onSubmit={soumettre}>
              <div>
                <label htmlFor="seance" className="mb-1 block text-xs font-medium text-slate-600">
                  Séance concernée
                </label>
                <select
                  id="seance"
                  value={recordId}
                  onChange={(event) => setRecordId(event.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
                >
                  {justifiables.map((absence) => (
                    <option key={absence.record_id} value={absence.record_id}>
                      {absence.session_date} — {absence.module_label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="motif" className="mb-1 block text-xs font-medium text-slate-600">
                  Motif
                </label>
                <textarea
                  id="motif"
                  rows={3}
                  required
                  value={motif}
                  onChange={(event) => setMotif(event.target.value)}
                  placeholder="Décrivez brièvement la raison de l'absence…"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
                />
              </div>

              <div>
                <span className="mb-1 block text-xs font-medium text-slate-600">Pièce jointe</span>
                <label
                  htmlFor="piece-jointe"
                  className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-4 text-xs text-slate-500 transition hover:border-brand-300 hover:bg-brand-50/40"
                >
                  <Paperclip aria-hidden="true" className="size-4" />
                  {fichier ? fichier.name : "Choisir un fichier PDF"}
                </label>
                <input
                  id="piece-jointe"
                  type="file"
                  accept="application/pdf"
                  className="sr-only"
                  onChange={(event) => setFichier(event.target.files?.[0] ?? null)}
                />
              </div>

              <Button
                type="submit"
                fullWidth
                loading={envoi}
                leftIcon={<Send aria-hidden="true" className="size-4" />}
              >
                Envoyer le justificatif
              </Button>
            </form>
          )}
        </Card>

        <Card title="Historique" subtitle="Vos absences" className="xl:col-span-3" padded={false}>
          <div className="p-3 sm:p-4">
            <DataTable
              columns={colonnes}
              rows={absences}
              rowKey="record_id"
              loading={chargement}
              caption="Historique des absences"
              emptyMessage="Aucune absence enregistrée."
            />
          </div>
        </Card>
      </div>

      <Card
        title="Chronologie du dossier"
        subtitle="Absence enregistrée → Justificatif déposé → Décision N1"
        className="mt-4"
      >
        {absences.length === 0 ? (
          <p className="text-sm text-slate-500">Aucune absence enregistrée.</p>
        ) : (
          <ul className="space-y-4">
            {absences.map((absence) => (
              <li key={absence.record_id}>
                <p className="mb-2 text-xs font-semibold text-ink">
                  {absence.session_date} — {absence.module_label}
                </p>
                <ol className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {(absence.timeline ?? []).map((etape) => (
                    <li
                      key={etape.etape}
                      className="rounded-lg border border-hairline bg-canvas px-3 py-2"
                    >
                      <span className="flex items-center gap-1.5">
                        <span
                          aria-hidden="true"
                          className={`size-2 rounded-full ${etapeTone(etape)}`}
                        />
                        <span className="text-[11px] font-semibold text-ink">
                          {etape.libelle}
                        </span>
                      </span>
                      <span className="mt-1 block text-[11px] text-slate-500">
                        {etape.fait ? formatDateHeure(etape.horodatage) : "En attente"}
                      </span>
                      {etape.acteur ? (
                        <span className="mt-0.5 block truncate text-[11px] text-slate-400">
                          {etape.acteur}
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ol>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
