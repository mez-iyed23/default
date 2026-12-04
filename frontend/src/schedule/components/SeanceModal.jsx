import { useEffect, useState } from "react";
import { AlertTriangle, CalendarPlus, Save } from "lucide-react";

import { Alert, Button, Modal } from "../../design_system";
import { JOURS_EDT } from "../../mocks/p2MockData";
import { creerSeance, modifierSeance } from "../../services/timetableApi";

const CHAMP =
  "mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm text-ink focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none";

const ETIQUETTE = "text-xs font-medium text-slate-600";

export default function SeanceModal({
  open,
  seance = null,
  semestreId,
  modules = [],
  groupes = [],
  enseignants = [],
  salles = [],
  creneaux = [],
  onClose,
  onSaved,
}) {
  const estEdition = Boolean(seance?.id);

  const [form, setForm] = useState({
    module: "",
    type: "CM",
    groupe: "",
    enseignant: "",
    salle: "",
    jour: "0",
    creneau: "",
    date_ponctuelle: "",
  });
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState(null);
  const [conflits, setConflits] = useState([]);

  useEffect(() => {
    if (!open) return;
    setErreur(null);
    setConflits([]);
    if (seance) {
      setForm({
        module: String(seance.module ?? modules[0]?.id ?? ""),
        type: seance.type ?? "CM",
        groupe: seance.groupe ? String(seance.groupe) : "",
        enseignant: String(seance.enseignant ?? enseignants[0]?.id ?? ""),
        salle: String(seance.salle ?? salles[0]?.id ?? ""),
        jour: String(seance.jour ?? 0),
        creneau: String(seance.creneau ?? creneaux[0]?.id ?? ""),
        date_ponctuelle: seance.date_ponctuelle ?? "",
      });
    } else {
      setForm({
        module: String(modules[0]?.id ?? ""),
        type: "CM",
        groupe: "",
        enseignant: String(enseignants[0]?.id ?? ""),
        salle: String(salles[0]?.id ?? ""),
        jour: "0",
        creneau: String(creneaux[0]?.id ?? ""),
        date_ponctuelle: "",
      });
    }
  }, [open, seance, modules, enseignants, salles, creneaux]);

  const modifier = (champ, valeur) => {
    setForm((courant) => ({ ...courant, [champ]: valeur }));
  };

  const groupesFiltres = groupes.filter(
    (g) => !g.module || !form.module || Number(g.module) === Number(form.module),
  );

  const salleSelectionnee = salles.find((s) => String(s.id) === String(form.salle));

  async function soumettre(event) {
    event.preventDefault();
    setErreur(null);
    setConflits([]);
    setEnvoi(true);

    const payload = {
      semestre: Number(semestreId),
      module: Number(form.module),
      type: form.type,
      groupe: form.type === "CM" || !form.groupe ? null : Number(form.groupe),
      enseignant: Number(form.enseignant),
      salle: Number(form.salle),
      jour: Number(form.jour),
      creneau: Number(form.creneau),
      date_ponctuelle: form.date_ponctuelle || null,
    };

    try {
      const resultat = estEdition
        ? await modifierSeance(seance.id, payload)
        : await creerSeance(payload);
      onSaved?.(resultat, estEdition);
      onClose?.();
    } catch (error) {
      setErreur(error?.message ?? "Enregistrement impossible.");
      const listeConflits = error?.data?.conflits;
      setConflits(Array.isArray(listeConflits) ? listeConflits : []);
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title={estEdition ? "Modifier la séance" : "Planifier une séance"}
      description="Contrôle automatique des conflits (enseignant, salle, groupe) et disponibilité R13."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={envoi}>
            Annuler
          </Button>
          <Button
            type="submit"
            form="form-seance-edt"
            loading={envoi}
            leftIcon={
              estEdition ? (
                <Save aria-hidden="true" className="size-4" />
              ) : (
                <CalendarPlus aria-hidden="true" className="size-4" />
              )
            }
          >
            {estEdition ? "Enregistrer" : "Créer la séance"}
          </Button>
        </>
      }
    >
      {erreur ? (
        <Alert tone="error" title="Planification refusée" className="mb-4">
          <p>{erreur}</p>
          {conflits.length ? (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs">
              {conflits.map((c, idx) => (
                <li key={idx}>{c.message}</li>
              ))}
            </ul>
          ) : null}
        </Alert>
      ) : null}

      {salleSelectionnee?.statut === "MAINTENANCE" ? (
        <Alert tone="warning" title="Alerte R13" className="mb-4">
          <span className="inline-flex items-center gap-1.5">
            <AlertTriangle aria-hidden="true" className="size-4 shrink-0" />
            {salleSelectionnee.code} est signalée en maintenance dans R13 : la
            réservation sera bloquée à la validation.
          </span>
        </Alert>
      ) : null}

      <form id="form-seance-edt" onSubmit={soumettre} className="space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block">
            <span className={ETIQUETTE}>Module *</span>
            <select
              value={form.module}
              onChange={(e) => modifier("module", e.target.value)}
              required
              className={CHAMP}
            >
              {modules.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.code} — {m.nom}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className={ETIQUETTE}>Type de séance *</span>
            <select
              value={form.type}
              onChange={(e) => modifier("type", e.target.value)}
              className={CHAMP}
            >
              <option value="CM">CM — Cours magistral</option>
              <option value="TD">TD — Travaux dirigés</option>
              <option value="TP">TP — Travaux pratiques</option>
            </select>
          </label>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block">
            <span className={ETIQUETTE}>
              Groupe {form.type === "CM" ? "(promotion complète)" : ""}
            </span>
            <select
              value={form.type === "CM" ? "" : form.groupe}
              onChange={(e) => modifier("groupe", e.target.value)}
              disabled={form.type === "CM"}
              className={`${CHAMP} disabled:bg-canvas disabled:text-slate-400`}
            >
              <option value="">Toute la promotion</option>
              {groupesFiltres.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.libelle || g.nom}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className={ETIQUETTE}>Enseignant *</span>
            <select
              value={form.enseignant}
              onChange={(e) => modifier("enseignant", e.target.value)}
              required
              className={CHAMP}
            >
              {enseignants.map((ens) => (
                <option key={ens.id} value={ens.id}>
                  {ens.nom} ({ens.matricule})
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <label className="block">
            <span className={ETIQUETTE}>Jour *</span>
            <select
              value={form.jour}
              onChange={(e) => modifier("jour", e.target.value)}
              className={CHAMP}
            >
              {JOURS_EDT.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.libelle}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className={ETIQUETTE}>Créneau *</span>
            <select
              value={form.creneau}
              onChange={(e) => modifier("creneau", e.target.value)}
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
            <span className={ETIQUETTE}>Salle (R13) *</span>
            <select
              value={form.salle}
              onChange={(e) => modifier("salle", e.target.value)}
              required
              className={CHAMP}
            >
              {salles.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code} ({s.capacite} pl.)
                  {s.statut === "MAINTENANCE" ? " — MAINTENANCE" : ""}
                </option>
              ))}
            </select>
          </label>
        </div>

        <label className="block">
          <span className={ETIQUETTE}>Date ponctuelle (facultatif — rattrapage unique)</span>
          <input
            type="date"
            value={form.date_ponctuelle}
            onChange={(e) => modifier("date_ponctuelle", e.target.value)}
            className={CHAMP}
          />
        </label>
      </form>
    </Modal>
  );
}
