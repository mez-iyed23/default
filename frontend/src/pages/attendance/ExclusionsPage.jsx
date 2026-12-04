import { useCallback, useEffect, useState } from "react";
import { Check, Download, Plus, ShieldAlert, X } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, Modal, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import {
  deciderExclusion,
  listerExclusions,
  proposerExclusion,
  telechargerDocumentExclusion,
} from "../../services/attendanceApi";

const STATUT_LIBELLES = {
  PROPOSED: "En attente",
  CONFIRMED: "Confirmée",
  REJECTED: "Rejetée",
};

const STATUT_TONS = {
  PROPOSED: "warning",
  CONFIRMED: "danger",
  REJECTED: "neutral",
};

export default function ExclusionsPage() {
  const { activeRole } = useAuth();
  const peutProposer = activeRole === "N1" || activeRole === "N3";
  const peutDecider = activeRole === "N2" || activeRole === "N3";

  const [dossiers, setDossiers] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  const [propositionOuverte, setPropositionOuverte] = useState(false);
  const [form, setForm] = useState({
    student_id: "15",
    module_id: "1",
    group_label: "GL L3 — Groupe 1",
    reason: "",
  });

  const [decisionCible, setDecisionCible] = useState(null);
  const [motifDecision, setMotifDecision] = useState("");

  const charger = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      const liste = await listerExclusions();
      setDossiers(Array.isArray(liste) ? liste : []);
    } catch (error) {
      setErreur(error?.message ?? "Dossiers d'exclusion indisponibles.");
    } finally {
      setChargement(false);
    }
  }, []);

  useEffect(() => {
    charger();
  }, [charger]);

  async function soumettreProposition(event) {
    event.preventDefault();
    setEnvoi(true);
    setErreur(null);
    try {
      await proposerExclusion({
        student_id: Number(form.student_id),
        module_id: Number(form.module_id),
        group_label: form.group_label,
        reason: form.reason,
      });
      setPropositionOuverte(false);
      setForm({ student_id: "15", module_id: "1", group_label: "GL L3 — Groupe 1", reason: "" });
      setMessage("Proposition d'exclusion transmise à la faculté (N2).");
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Proposition impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  async function trancher(action) {
    if (!decisionCible) return;
    if (action === "REJECT" && !motifDecision.trim()) {
      setErreur("Un motif est obligatoire pour rejeter la proposition.");
      return;
    }
    setEnvoi(true);
    setErreur(null);
    try {
      await deciderExclusion(decisionCible.id, action, motifDecision.trim());
      setMessage(
        action === "CONFIRM"
          ? "Exclusion d'examen confirmée par la faculté (N2)."
          : "Proposition d'exclusion rejetée.",
      );
      setDecisionCible(null);
      setMotifDecision("");
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Décision impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  async function telechargerPdf(id) {
    setErreur(null);
    try {
      await telechargerDocumentExclusion(id);
    } catch (error) {
      setErreur(error?.message ?? "Document indisponible.");
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Exclusions d'examen"
        description="Workflow réglementaire : proposition par le département (N1), décision finale par la faculté (N2)."
        actions={
          peutProposer ? (
            <Button
              size="sm"
              onClick={() => setPropositionOuverte(true)}
              leftIcon={<Plus aria-hidden="true" className="size-4" />}
            >
              Proposer une exclusion
            </Button>
          ) : null
        }
      />

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
        </Alert>
      ) : null}

      {message ? (
        <Alert tone="success" title="Dossier mis à jour" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      <Card title="Dossiers d'exclusion" subtitle={`${dossiers.length} dossier(s)`} padded={false}>
        {chargement ? (
          <p className="px-4 py-10 text-center text-sm text-slate-500">Chargement…</p>
        ) : dossiers.length === 0 ? (
          <div className="flex flex-col items-center gap-2 px-4 py-12 text-center">
            <ShieldAlert aria-hidden="true" className="size-8 text-slate-300" />
            <p className="text-sm font-medium text-slate-600">
              Aucun dossier d'exclusion en cours.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-hairline">
            {dossiers.map((item) => (
              <li key={item.id} className="flex flex-col gap-2 px-4 py-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-ink">
                      {item.reference} — {item.student_name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {item.module_label || `Module #${item.module_id}`} · {item.group_label || "—"}
                    </p>
                  </div>
                  <StatusBadge
                    status={STATUT_LIBELLES[item.status] ?? item.status}
                    tone={STATUT_TONS[item.status] ?? "neutral"}
                    size="sm"
                  />
                </div>

                <p className="text-sm text-slate-700">{item.reason}</p>

                <p className="text-xs text-slate-500">
                  {item.total_sessions} séance(s) · {item.absent_count} absence(s) ·{" "}
                  {item.unjustified_count} non justifiée(s) · taux de présence {item.attendance_rate} %
                </p>

                {item.decision_reason ? (
                  <p className="rounded-lg bg-canvas px-3 py-2 text-xs text-slate-600">
                    Décision faculté : {item.decision_reason}
                  </p>
                ) : null}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => telechargerPdf(item.id)}
                    leftIcon={<Download aria-hidden="true" className="size-3.5" />}
                  >
                    Document officiel (PDF)
                  </Button>
                  {peutDecider && item.status === "PROPOSED" ? (
                    <Button
                      size="sm"
                      onClick={() => {
                        setDecisionCible(item);
                        setMotifDecision("");
                      }}
                    >
                      Statuer (N2)
                    </Button>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Modal
        open={propositionOuverte}
        onClose={() => setPropositionOuverte(false)}
        title="Proposer une exclusion d'examen (N1)"
        description="Le franchissement d'un seuil ne déclenche jamais d'exclusion automatique."
        footer={
          <>
            <Button variant="secondary" onClick={() => setPropositionOuverte(false)}>
              Annuler
            </Button>
            <Button type="submit" form="form-exclusion" loading={envoi}>
              Transmettre à la faculté
            </Button>
          </>
        }
      >
        <form id="form-exclusion" onSubmit={soumettreProposition} className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <label className="block">
              <span className="text-xs font-medium text-slate-600">ID Étudiant *</span>
              <input
                required
                inputMode="numeric"
                value={form.student_id}
                onChange={(e) => setForm((f) => ({ ...f, student_id: e.target.value }))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">ID Module *</span>
              <input
                required
                inputMode="numeric"
                value={form.module_id}
                onChange={(e) => setForm((f) => ({ ...f, module_id: e.target.value }))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Groupe</span>
              <input
                value={form.group_label}
                onChange={(e) => setForm((f) => ({ ...f, group_label: e.target.value }))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
              />
            </label>
          </div>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Motif de la proposition *</span>
            <textarea
              required
              rows={3}
              value={form.reason}
              onChange={(e) => setForm((f) => ({ ...f, reason: e.target.value }))}
              placeholder="Ex. Seuil réglementaire d'absences non justifiées dépassé…"
              className="mt-1 w-full rounded-lg border border-hairline px-3 py-2 text-sm"
            />
          </label>
        </form>
      </Modal>

      <Modal
        open={Boolean(decisionCible)}
        onClose={() => setDecisionCible(null)}
        title="Décision de la faculté (N2)"
        description={decisionCible ? `${decisionCible.reference} — ${decisionCible.student_name}` : ""}
        footer={
          <>
            <Button variant="secondary" onClick={() => setDecisionCible(null)}>
              Fermer
            </Button>
            <Button
              variant="secondary"
              loading={envoi}
              disabled={!motifDecision.trim()}
              leftIcon={<X aria-hidden="true" className="size-4" />}
              onClick={() => trancher("REJECT")}
            >
              Rejeter
            </Button>
            <Button
              variant="danger"
              loading={envoi}
              leftIcon={<Check aria-hidden="true" className="size-4" />}
              onClick={() => trancher("CONFIRM")}
            >
              Confirmer l'exclusion
            </Button>
          </>
        }
      >
        {decisionCible ? (
          <div className="space-y-3">
            <p className="rounded-lg bg-canvas px-3 py-2 text-sm text-slate-700">
              {decisionCible.reason}
            </p>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">
                Motif de la décision (obligatoire pour rejeter)
              </span>
              <textarea
                rows={2}
                value={motifDecision}
                onChange={(e) => setMotifDecision(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline px-3 py-2 text-sm"
              />
            </label>
          </div>
        ) : null}
      </Modal>
    </>
  );
}
