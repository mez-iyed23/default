import { useCallback, useEffect, useMemo, useState } from "react";
import { Check, Download, Eye, Lock, RefreshCw, Send, X } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import AbsencePolicyCard from "../../components/attendance/AbsencePolicyCard";
import { Alert, Button, Card, DataTable, Modal, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import { formatDateHeure } from "../../components/resources/format";
import {
  deciderRapportItem,
  listerCompteurs,
  rapportPresences,
  statutProgres,
  synchroniserProgres,
  telechargerRapportPresences,
} from "../../services/attendanceApi";

const STATUT_LIBELLE = {
  PENDING: "En attente",
  APPROVED: "Approuvé",
  ACCEPTED: "Approuvé",
  REJECTED: "Rejeté",
};

export default function AttendanceReportsPage() {
  const { activeRole } = useAuth();
  const peutDecider = activeRole === "N1";
  const peutSyncProgres = ["N1", "N2", "N3"].includes(activeRole);
  const peutVoirTB01 = ["N1", "N2", "N3"].includes(activeRole);

  const [filtres, setFiltres] = useState({
    module_id: "",
    group_id: "",
    date_from: "",
    date_to: "",
  });
  const [rapport, setRapport] = useState(null);
  const [depasses, setDepasses] = useState([]);
  const [progres, setProgres] = useState(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [syncEnCours, setSyncEnCours] = useState(false);

  const [rejetCible, setRejetCible] = useState(null); // { item_type, item_id, label }
  const [motifRejet, setMotifRejet] = useState("");
  const [decisionEnCours, setDecisionEnCours] = useState(false);

  const params = useMemo(
    () => Object.fromEntries(Object.entries(filtres).filter(([, v]) => v !== "")),
    [filtres],
  );

  // Réinitialiser les filtres si le rôle actif change pour éviter un 403 sur un module hors périmètre.
  useEffect(() => {
    setFiltres({ module_id: "", group_id: "", date_from: "", date_to: "" });
  }, [activeRole]);

  const charger = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      const [donnees, etatProgres, compteurs] = await Promise.all([
        rapportPresences(params),
        peutSyncProgres ? statutProgres().catch(() => null) : Promise.resolve(null),
        peutVoirTB01
          ? listerCompteurs(filtres.module_id ? { module_id: filtres.module_id } : {}).catch(() => [])
          : Promise.resolve([]),
      ]);
      setRapport(donnees);
      setProgres(etatProgres);
      setDepasses((compteurs || []).filter((item) => item.threshold_reached));
    } catch (error) {
      setErreur(error?.message ?? "Rapports indisponibles.");
      setRapport(null);
      setDepasses([]);
    } finally {
      setChargement(false);
    }
  }, [params, filtres.module_id, peutSyncProgres, peutVoirTB01]);

  useEffect(() => {
    charger();
  }, [charger]);

  async function exporter(format) {
    setErreur(null);
    try {
      await telechargerRapportPresences(params, format);
    } catch (error) {
      setErreur(error?.message ?? "Export impossible.");
    }
  }

  async function lancerSync() {
    setSyncEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      const res = await synchroniserProgres();
      setMessage(
        `Synchronisation PROGRES terminée (${res?.synced ?? 0} envoyé(s), ${res?.failed ?? 0} échec(s)).`,
      );
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Synchronisation PROGRES impossible.");
    } finally {
      setSyncEnCours(false);
    }
  }

  async function approuver(itemType, itemId, label) {
    if (!peutDecider) return;
    setDecisionEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      await deciderRapportItem({
        item_type: itemType,
        item_id: itemId,
        action: "APPROVE",
      });
      setMessage(`${label} approuvé(e) par le département (N1).`);
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Approbation impossible.");
    } finally {
      setDecisionEnCours(false);
    }
  }

  async function confirmerRejet(event) {
    event.preventDefault();
    if (!peutDecider || !rejetCible) return;
    if (!motifRejet.trim()) {
      setErreur("Le motif de rejet est obligatoire.");
      return;
    }
    setDecisionEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      await deciderRapportItem({
        item_type: rejetCible.item_type,
        item_id: rejetCible.item_id,
        action: "REJECT",
        reason: motifRejet.trim(),
      });
      setMessage(`${rejetCible.label} rejeté(e) avec motif.`);
      setRejetCible(null);
      setMotifRejet("");
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Rejet impossible.");
    } finally {
      setDecisionEnCours(false);
    }
  }

  const colonnes = [
    {
      key: "matricule",
      header: "Matricule",
      render: (r) => <span className="font-mono text-xs font-semibold text-ink">{r.matricule}</span>,
    },
    { key: "name", header: "Étudiant" },
    { key: "total_sessions", header: "Séances", align: "right" },
    { key: "present", header: "Présents", align: "right" },
    { key: "absent", header: "Absents", align: "right" },
    { key: "justified", header: "Justifiées", align: "right" },
    {
      key: "unjustified",
      header: "Non justifiées",
      align: "right",
      render: (r) => <span className="font-semibold text-rose-700">{r.unjustified}</span>,
    },
    {
      key: "attendance_rate",
      header: "Taux",
      align: "right",
      render: (r) => <span className="font-semibold tabular-nums">{r.attendance_rate} %</span>,
    },
  ];

  const colonnesDepasses = [
    {
      key: "student_name",
      header: "Étudiant",
      render: (r) => <span className="text-xs font-semibold text-ink">{r.student_name}</span>,
    },
    { key: "module_label", header: "Module", render: (r) => <span className="text-xs">{r.module_label}</span> },
    {
      key: "counted_unjustified_count",
      header: "Absences comptées",
      align: "right",
      render: (r) => <span className="font-semibold text-rose-700">{r.counted_unjustified_count}</span>,
    },
    { key: "threshold_value", header: "Seuil", align: "right" },
    {
      key: "absence_rate",
      header: "Taux d'absence",
      align: "right",
      render: (r) => <span className="tabular-nums">{r.absence_rate} %</span>,
    },
  ];

  const modulesDisponibles = rapport?.available_modules ?? [];
  const groupesDisponibles = rapport?.available_groups ?? [];
  const alertes = rapport?.alerts ?? [];
  const justificatifs = rapport?.justifications ?? [];

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Rapports de présence"
        description={
          peutDecider
            ? "Pilotage département (N1) : consultation, export et validation des alertes/justificatifs."
            : "Consultation en lecture seule selon votre périmètre académique."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {!peutDecider ? (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-300/60 ring-inset">
                <Lock aria-hidden="true" className="size-3.5 text-slate-500" />
                Lecture seule ({activeRole})
              </span>
            ) : (
              <StatusBadge status="Validation N1 active" tone="success" size="sm" />
            )}
            <Button
              size="sm"
              variant="secondary"
              onClick={() => exporter("csv")}
              leftIcon={<Download aria-hidden="true" className="size-4" />}
            >
              Export CSV
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => exporter("pdf")}
              leftIcon={<Download aria-hidden="true" className="size-4" />}
            >
              Export PDF
            </Button>
            <Button
              size="sm"
              onClick={charger}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Actualiser
            </Button>
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Erreur" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
        </Alert>
      ) : null}

      {message ? (
        <Alert tone="success" title="Décision enregistrée" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      <Card className="mb-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Module (périmètre {activeRole})</span>
            <select
              value={filtres.module_id}
              onChange={(e) => setFiltres((f) => ({ ...f, module_id: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm"
            >
              <option value="">Tous les modules autorisés</option>
              {modulesDisponibles.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.code} — {m.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Parcours / Groupe</span>
            <select
              value={filtres.group_id}
              onChange={(e) => setFiltres((f) => ({ ...f, group_id: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm"
            >
              <option value="">Tous les groupes autorisés</option>
              {groupesDisponibles.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.code} — {g.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Du</span>
            <input
              type="date"
              value={filtres.date_from}
              onChange={(e) => setFiltres((f) => ({ ...f, date_from: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
            />
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Au</span>
            <input
              type="date"
              value={filtres.date_to}
              onChange={(e) => setFiltres((f) => ({ ...f, date_to: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
            />
          </label>
        </div>
      </Card>

      {peutDecider ? (
        <AbsencePolicyCard
          moduleId={filtres.module_id}
          moduleLabel={
            modulesDisponibles.find((m) => String(m.id) === String(filtres.module_id))?.name
          }
          onSaved={charger}
        />
      ) : null}

      {rapport?.totals ? (
        <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ["Séances", rapport.totals.sessions],
            ["Présences", rapport.totals.present],
            ["Absences", rapport.totals.absent],
            ["Taux moyen", `${rapport.totals.attendance_rate} %`],
          ].map(([label, valeur]) => (
            <Card key={label} padded={false} className="p-4">
              <p className="text-xs text-slate-500">{label}</p>
              <p className="mt-1 text-2xl font-semibold text-ink tabular-nums">{valeur}</p>
            </Card>
          ))}
        </div>
      ) : null}

      <Card title="Détail par étudiant" padded={false}>
        <div className="p-3 sm:p-4">
          <DataTable
            columns={colonnes}
            rows={rapport?.students ?? []}
            rowKey="student_id"
            loading={chargement}
            caption="Rapport d'assiduité"
            emptyMessage="Aucun enregistrement pour ces filtres."
          />
        </div>
      </Card>

      {peutVoirTB01 ? (
        <Card
          className="mt-4"
          title="Étudiants au-delà du seuil (TB-01)"
          subtitle={`${depasses.length} étudiant(s) — absences non justifiées comptées dans votre périmètre`}
          padded={false}
        >
          <div className="p-3 sm:p-4">
            <DataTable
              columns={colonnesDepasses}
              rows={depasses}
              rowKey="id"
              loading={chargement}
              caption="Étudiants au-delà du seuil d'absences"
              emptyMessage="Aucun étudiant n'a dépassé le seuil sur ce périmètre."
            />
          </div>
        </Card>
      ) : null}

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card
          title="Alertes de seuil"
          subtitle={
            peutDecider
              ? `${alertes.length} alerte(s) — validation département (N1)`
              : `${alertes.length} alerte(s) — lecture seule`
          }
          padded={false}
        >
          {alertes.length === 0 ? (
            <p className="px-4 py-8 text-center text-sm text-slate-500">
              Aucune alerte de seuil dans votre périmètre.
            </p>
          ) : (
            <ul className="divide-y divide-hairline">
              {alertes.map((alerte) => {
                const statut = alerte.review_status || "PENDING";
                return (
                  <li key={alerte.id} className="flex flex-col gap-2 px-4 py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-ink">
                        {alerte.student_name || alerte.matricule || `Étudiant #${alerte.student_id}`}
                        {alerte.module_code ? ` · ${alerte.module_code}` : ""}
                      </span>
                      <StatusBadge
                        status={STATUT_LIBELLE[statut] ?? "En attente"}
                        size="sm"
                      />
                    </div>
                    <p className="text-xs text-slate-600">{alerte.message}</p>
                    {alerte.review_reason ? (
                      <p className="rounded bg-rose-50 px-2.5 py-1.5 text-[11px] text-rose-800">
                        Motif : {alerte.review_reason}
                      </p>
                    ) : null}
                    {alerte.reviewed_by_name ? (
                      <p className="text-[11px] text-slate-400">
                        Traité par {alerte.reviewed_by_name}
                        {alerte.reviewed_at ? ` · ${formatDateHeure(alerte.reviewed_at)}` : ""}
                      </p>
                    ) : null}
                    {peutDecider && statut === "PENDING" ? (
                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        <Button
                          size="sm"
                          loading={decisionEnCours}
                          leftIcon={<Check aria-hidden="true" className="size-3.5" />}
                          onClick={() => approuver("alert", alerte.id, "L'alerte")}
                        >
                          Approuver
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          disabled={decisionEnCours}
                          leftIcon={<X aria-hidden="true" className="size-3.5" />}
                          onClick={() => {
                            setRejetCible({
                              item_type: "alert",
                              item_id: alerte.id,
                              label: "L'alerte",
                            });
                            setMotifRejet("");
                          }}
                        >
                          Rejeter
                        </Button>
                      </div>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card
          title="Justificatifs du périmètre"
          subtitle={
            peutDecider
              ? `${justificatifs.length} dossier(s) — instruction N1`
              : `${justificatifs.length} dossier(s) — lecture seule`
          }
          padded={false}
        >
          {justificatifs.length === 0 ? (
            <p className="px-4 py-8 text-center text-sm text-slate-500">
              Aucun justificatif dans votre périmètre.
            </p>
          ) : (
            <ul className="divide-y divide-hairline">
              {justificatifs.map((item) => (
                <li key={item.id} className="flex flex-col gap-2 px-4 py-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink">
                      {item.student_name} ({item.matricule}) · {item.module_label}
                    </span>
                    <StatusBadge
                      status={STATUT_LIBELLE[item.status] ?? "En attente"}
                      size="sm"
                    />
                  </div>
                  <p className="text-xs text-slate-600">{item.reason}</p>
                  {item.rejection_reason ? (
                    <p className="rounded bg-rose-50 px-2.5 py-1.5 text-[11px] text-rose-800">
                      Motif du rejet : {item.rejection_reason}
                    </p>
                  ) : null}
                  {item.decided_by_name ? (
                    <p className="text-[11px] text-slate-400">
                      Décidé par {item.decided_by_name}
                      {item.decided_at ? ` · ${formatDateHeure(item.decided_at)}` : ""}
                    </p>
                  ) : null}
                  {peutDecider && item.status === "PENDING" ? (
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <Button
                        size="sm"
                        loading={decisionEnCours}
                        leftIcon={<Check aria-hidden="true" className="size-3.5" />}
                        onClick={() => approuver("justification", item.id, "Le justificatif")}
                      >
                        Approuver
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        disabled={decisionEnCours}
                        leftIcon={<X aria-hidden="true" className="size-3.5" />}
                        onClick={() => {
                          setRejetCible({
                            item_type: "justification",
                            item_id: item.id,
                            label: "Le justificatif",
                          });
                          setMotifRejet("");
                        }}
                      >
                        Rejeter
                      </Button>
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {progres ? (
        <Card
          title="Synchronisation PROGRES"
          subtitle={progres.configured ? "Passerelle PROGRES active" : "Mode simulation local"}
          className="mt-4"
          actions={
            peutDecider ? (
              <Button
                size="sm"
                loading={syncEnCours}
                onClick={lancerSync}
                leftIcon={<Send aria-hidden="true" className="size-4" />}
              >
                Synchroniser
              </Button>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                <Eye aria-hidden="true" className="size-3.5" />
                Supervision
              </span>
            )
          }
        >
          <div className="flex flex-wrap gap-4 text-xs text-slate-600">
            {Object.entries(progres.counts ?? {}).map(([statut, total]) => (
              <span key={statut} className="rounded-lg bg-canvas px-3 py-1.5 font-medium">
                {statut} : <strong className="text-ink">{total}</strong>
              </span>
            ))}
          </div>
        </Card>
      ) : null}

      <Modal
        open={Boolean(rejetCible)}
        onClose={() => setRejetCible(null)}
        title="Motif de rejet obligatoire"
        description={rejetCible?.label ?? ""}
        footer={
          <>
            <Button variant="secondary" onClick={() => setRejetCible(null)}>
              Annuler
            </Button>
            <Button
              type="submit"
              form="form-rejet-rapport"
              variant="danger"
              loading={decisionEnCours}
              disabled={!motifRejet.trim()}
              leftIcon={<X aria-hidden="true" className="size-4" />}
            >
              Confirmer le rejet
            </Button>
          </>
        }
      >
        <form id="form-rejet-rapport" onSubmit={confirmerRejet} className="space-y-3">
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Motif du rejet (N1) *</span>
            <textarea
              required
              rows={3}
              value={motifRejet}
              onChange={(e) => setMotifRejet(e.target.value)}
              placeholder="Précisez la raison du rejet…"
              className="mt-1 w-full rounded-lg border border-hairline px-3 py-2 text-sm focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15 focus:outline-none"
            />
          </label>
        </form>
      </Modal>
    </>
  );
}
