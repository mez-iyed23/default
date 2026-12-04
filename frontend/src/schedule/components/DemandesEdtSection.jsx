import { useState } from "react";
import { Check, Plus, Send, X } from "lucide-react";

import { Alert, Button, Card, Modal, StatusBadge } from "../../design_system";
import { formatDateHeure } from "../../components/resources/format";
import { creerDemande, deciderDemande } from "../../services/timetableApi";

const CHAMP =
  "mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm text-ink focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none";

const STATUT_TON = {
  EN_ATTENTE: "warning",
  ACCEPTEE: "success",
  REFUSEE: "danger",
};

export default function DemandesEdtSection({
  demandes = [],
  seances = [],
  creneaux = [],
  salles = [],
  activeRole,
  user,
  onChanged,
}) {
  const peutSoumettre = ["A2", "N1"].includes(activeRole);
  const estN1 = activeRole === "N1";

  const [nouvelleOuverte, setNouvelleOuverte] = useState(false);
  const [selection, setSelection] = useState(null);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  const [form, setForm] = useState({
    seance: "",
    type: "RATTRAPAGE",
    motif: "",
    date_proposee: "",
    creneau_propose: "",
    salle_proposee: "",
  });
  const [commentaireDecision, setCommentaireDecision] = useState("");

  function ouvrirNouvelle() {
    setErreur(null);
    setForm({
      seance: String(seances[0]?.id ?? ""),
      type: "RATTRAPAGE",
      motif: "",
      date_proposee: new Date(Date.now() + 3 * 86_400_000).toISOString().slice(0, 10),
      creneau_propose: String(creneaux[0]?.id ?? ""),
      salle_proposee: String(salles.find((s) => s.statut !== "MAINTENANCE")?.id ?? ""),
    });
    setNouvelleOuverte(true);
  }

  async function soumettreDemande(event) {
    event.preventDefault();
    setErreur(null);
    setEnvoi(true);
    try {
      await creerDemande(
        {
          seance: Number(form.seance),
          type: form.type,
          motif: form.motif,
          date_proposee: form.date_proposee || null,
          creneau_propose: form.creneau_propose ? Number(form.creneau_propose) : null,
          salle_proposee: form.salle_proposee ? Number(form.salle_proposee) : null,
        },
        user?.full_name || "Enseignant",
      );
      setMessage("Demande de modification transmise au département (N1).");
      setNouvelleOuverte(false);
      await onChanged?.();
    } catch (error) {
      setErreur(error?.message ?? "Envoi de la demande impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  async function trancher(decision) {
    if (!selection) return;
    setErreur(null);
    setEnvoi(true);
    try {
      await deciderDemande(selection.id, {
        decision,
        commentaire: commentaireDecision,
      });
      setMessage(
        decision === "ACCEPTER"
          ? "Demande acceptée : le planning a été mis à jour."
          : "Demande refusée.",
      );
      setSelection(null);
      setCommentaireDecision("");
      await onChanged?.();
    } catch (error) {
      setErreur(error?.message ?? "Décision impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <>
      <Card
        title="Demandes de modification, absences & rattrapages"
        subtitle={`${demandes.length} demande(s) enregistrée(s)`}
        className="mt-4"
        actions={
          peutSoumettre && seances.length > 0 ? (
            <Button
              size="sm"
              variant="secondary"
              onClick={ouvrirNouvelle}
              leftIcon={<Plus aria-hidden="true" className="size-4" />}
            >
              Nouvelle demande
            </Button>
          ) : null
        }
        padded={false}
      >
        {message ? (
          <div className="px-4 pt-3">
            <Alert tone="success" onDismiss={() => setMessage(null)}>
              {message}
            </Alert>
          </div>
        ) : null}

        {erreur ? (
          <div className="px-4 pt-3">
            <Alert tone="error" onDismiss={() => setErreur(null)}>
              {erreur}
            </Alert>
          </div>
        ) : null}

        {demandes.length === 0 ? (
          <p className="px-4 py-8 text-center text-sm text-slate-500">
            Aucune demande de modification en cours.
          </p>
        ) : (
          <ul className="divide-y divide-hairline">
            {demandes.map((demande) => (
              <li
                key={demande.id}
                className="flex flex-wrap items-start justify-between gap-3 px-4 py-3"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-ink">
                      {demande.type_libelle || demande.type}
                    </span>
                    <StatusBadge
                      status={demande.statut_libelle || demande.statut}
                      tone={STATUT_TON[demande.statut] ?? "neutral"}
                      size="sm"
                    />
                    <span className="text-xs text-slate-400">
                      {formatDateHeure(demande.created_at)}
                    </span>
                  </div>
                  <p className="text-xs font-medium text-slate-700">
                    {demande.seance_libelle} · par {demande.demandeur_nom || "Enseignant"}
                  </p>
                  <p className="text-xs text-slate-600">{demande.motif}</p>
                  {demande.date_proposee ? (
                    <p className="text-[11px] text-slate-500">
                      Créneau souhaité : {demande.date_proposee}
                      {demande.creneau_libelle ? ` (${demande.creneau_libelle})` : ""}
                      {demande.salle_code ? ` · ${demande.salle_code}` : ""}
                    </p>
                  ) : null}
                  {demande.commentaire_decision ? (
                    <p className="text-[11px] text-slate-500">
                      Décision N1 : {demande.commentaire_decision}
                    </p>
                  ) : null}
                </div>

                {estN1 && demande.statut === "EN_ATTENTE" ? (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setSelection(demande);
                      setCommentaireDecision("");
                      setErreur(null);
                    }}
                  >
                    Instruire (N1)
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Modal
        open={nouvelleOuverte}
        onClose={() => setNouvelleOuverte(false)}
        title="Nouvelle demande de modification"
        description="Déclaration d'absence, remplacement ou demande de séance de rattrapage."
        footer={
          <>
            <Button variant="secondary" onClick={() => setNouvelleOuverte(false)}>
              Annuler
            </Button>
            <Button
              type="submit"
              form="form-demande-edt"
              loading={envoi}
              leftIcon={<Send aria-hidden="true" className="size-4" />}
            >
              Transmettre
            </Button>
          </>
        }
      >
        <form id="form-demande-edt" onSubmit={soumettreDemande} className="space-y-3">
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Séance concernée *</span>
            <select
              value={form.seance}
              onChange={(e) => setForm((f) => ({ ...f, seance: e.target.value }))}
              required
              className={CHAMP}
            >
              {seances.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.module_code} {s.type} — {s.jour_libelle}{" "}
                  {String(s.heure_debut ?? "").slice(0, 5)} ({s.salle_code})
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="text-xs font-medium text-slate-600">Type de demande *</span>
            <select
              value={form.type}
              onChange={(e) => setForm((f) => ({ ...f, type: e.target.value }))}
              className={CHAMP}
            >
              <option value="RATTRAPAGE">Séance de rattrapage</option>
              <option value="REMPLACEMENT">Remplacement</option>
              <option value="ABSENCE">Absence de l'enseignant</option>
            </select>
          </label>

          {form.type !== "ABSENCE" ? (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <label className="block">
                <span className="text-xs font-medium text-slate-600">Date proposée *</span>
                <input
                  type="date"
                  required
                  value={form.date_proposee}
                  onChange={(e) => setForm((f) => ({ ...f, date_proposee: e.target.value }))}
                  className={CHAMP}
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-600">Créneau *</span>
                <select
                  value={form.creneau_propose}
                  onChange={(e) => setForm((f) => ({ ...f, creneau_propose: e.target.value }))}
                  required
                  className={CHAMP}
                >
                  {creneaux.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.libelle}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-600">Salle souhaitée</span>
                <select
                  value={form.salle_proposee}
                  onChange={(e) => setForm((f) => ({ ...f, salle_proposee: e.target.value }))}
                  className={CHAMP}
                >
                  {salles.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code} {s.statut === "MAINTENANCE" ? "(Maintenance)" : ""}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          ) : null}

          <label className="block">
            <span className="text-xs font-medium text-slate-600">Motif *</span>
            <textarea
              required
              rows={3}
              value={form.motif}
              onChange={(e) => setForm((f) => ({ ...f, motif: e.target.value }))}
              placeholder="Précisez la raison et les contraintes éventuelles…"
              className="mt-1 w-full rounded-lg border border-hairline px-3 py-2 text-sm text-ink focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none"
            />
          </label>
        </form>
      </Modal>

      <Modal
        open={Boolean(selection)}
        onClose={() => setSelection(null)}
        title="Instruire la demande (N1)"
        description={selection?.seance_libelle ?? ""}
        footer={
          <>
            <Button variant="secondary" onClick={() => setSelection(null)}>
              Annuler
            </Button>
            <Button
              variant="danger"
              loading={envoi}
              leftIcon={<X aria-hidden="true" className="size-4" />}
              onClick={() => trancher("REFUSER")}
            >
              Refuser
            </Button>
            <Button
              loading={envoi}
              leftIcon={<Check aria-hidden="true" className="size-4" />}
              onClick={() => trancher("ACCEPTER")}
            >
              Accepter
            </Button>
          </>
        }
      >
        {selection ? (
          <div className="space-y-3 text-sm">
            <p className="rounded-lg bg-canvas px-3 py-2 text-slate-700">{selection.motif}</p>
            <div>
              <label htmlFor="commentaire-n1" className="mb-1 block text-xs font-medium text-slate-600">
                Commentaire de décision
              </label>
              <textarea
                id="commentaire-n1"
                rows={2}
                value={commentaireDecision}
                onChange={(e) => setCommentaireDecision(e.target.value)}
                placeholder="Ex. Salle S-204 confirmée pour le rattrapage."
                className="w-full rounded-lg border border-hairline px-3 py-2 text-sm text-ink focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none"
              />
            </div>
          </div>
        ) : null}
      </Modal>
    </>
  );
}
