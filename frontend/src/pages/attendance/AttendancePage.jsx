import { useEffect, useMemo, useState } from "react";
import { Check, CheckCheck, Plus, RefreshCw, Save, Search, X } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, Modal, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import {
  fermerSession,
  lireRoster,
  listerSessions,
  marquerEtudiant,
  marquerGroupe,
  ouvrirSession,
} from "../../services/attendanceApi";
import { listerModules } from "../../services/referentielApi";

const STATUTS = [
  { code: "PRESENT", label: "Présent", icone: Check },
  { code: "ABSENT", label: "Absent", icone: X },
];

export default function AttendancePage() {
  const { activeRole, isDemo } = useAuth();
  const peutMarquer = activeRole === "A2" || activeRole === "N3";

  const [sessions, setSessions] = useState([]);
  const [modules, setModules] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [recherche, setRecherche] = useState("");
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);

  const [ouverture, setOuverture] = useState(false);
  const [envoiOuverture, setEnvoiOuverture] = useState(false);
  const [formOuverture, setFormOuverture] = useState({
    module: "",
    level: "3",
    slot: "TD 10:15",
    session_date: new Date().toISOString().slice(0, 10),
    method: "MANUAL",
  });

  async function chargerSessions() {
    setChargement(true);
    setErreur(null);
    try {
      const [liste, listeModules] = await Promise.all([
        listerSessions(),
        listerModules().catch(() => []),
      ]);
      const normalisees = Array.isArray(liste) ? liste : [];
      const mods = Array.isArray(listeModules) ? listeModules : [];
      setSessions(normalisees);
      setModules(mods);
      if (mods.length) {
        setFormOuverture((f) => (f.module ? f : { ...f, module: String(mods[0].id) }));
      }
      const ouverte = normalisees.find((session) => session.is_open) ?? normalisees[0];
      setSessionId((courant) =>
        courant && normalisees.some((s) => s.id === courant) ? courant : (ouverte?.id ?? null),
      );
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre rôle ne permet pas de gérer les feuilles de présence."
          : (error?.message ?? "Feuilles de présence indisponibles."),
      );
      setSessions([]);
    } finally {
      setChargement(false);
    }
  }

  async function chargerRoster(id) {
    if (!id) {
      setDetail(null);
      return;
    }
    setErreur(null);
    try {
      setDetail(await lireRoster(id));
    } catch (error) {
      setErreur(error?.message ?? "Liste des inscrits indisponible.");
      setDetail(null);
    }
  }

  useEffect(() => {
    chargerSessions();
  }, []);

  useEffect(() => {
    chargerRoster(sessionId);
  }, [sessionId]);

  const session = detail?.session ?? sessions.find((item) => item.id === sessionId) ?? null;

  // Poll roster while session is open so phone QR scans appear in real time.
  useEffect(() => {
    if (!sessionId || !session?.is_open) return undefined;
    const t = window.setInterval(() => { void chargerRoster(sessionId); }, 8000);
    return () => window.clearInterval(t);
  }, [sessionId, session?.is_open]);
  const etudiants = useMemo(() => {
    const liste = detail?.students ?? [];
    const q = recherche.trim().toLowerCase();
    if (!q) return liste;
    return liste.filter(
      (e) =>
        String(e.name || "").toLowerCase().includes(q) ||
        String(e.matricule || "").toLowerCase().includes(q),
    );
  }, [detail?.students, recherche]);

  const colonnes = useMemo(
    () => [
      {
        key: "name",
        header: "Étudiant",
        render: (etudiant) => (
          <div className="min-w-0">
            <p className="truncate font-medium text-slate-800">{etudiant.name}</p>
            <p className="text-xs text-slate-500">{etudiant.matricule}</p>
          </div>
        ),
      },
      {
        key: "status",
        header: "Statut",
        render: (etudiant) => (
          <StatusBadge
            status={
              etudiant.status === "PRESENT"
                ? "Présent"
                : etudiant.status === "ABSENT"
                  ? "Absent"
                  : "En attente"
            }
            size="sm"
          />
        ),
      },
      {
        key: "actions",
        header: "",
        align: "right",
        render: (etudiant) =>
          peutMarquer && session?.is_open ? (
            <div className="inline-flex overflow-hidden rounded-lg border border-slate-200">
              {STATUTS.map((statut) => {
                const Icone = statut.icone;
                const actif = etudiant.status === statut.code;
                return (
                  <button
                    key={statut.code}
                    type="button"
                    aria-pressed={actif}
                    onClick={() => marquer(etudiant, statut.code)}
                    className={[
                      "inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium transition",
                      actif
                        ? statut.code === "PRESENT"
                          ? "bg-emerald-600 text-white"
                          : "bg-rose-600 text-white"
                        : "bg-white text-slate-600 hover:bg-slate-50",
                    ].join(" ")}
                  >
                    <Icone aria-hidden="true" className="size-3.5" />
                    {statut.label}
                  </button>
                );
              })}
            </div>
          ) : (
            <span className="text-xs text-slate-400">Lecture seule</span>
          ),
      },
    ],
    [peutMarquer, session?.is_open],
  );

  async function marquer(etudiant, statut) {
    if (!session) return;
    setErreur(null);
    try {
      await marquerEtudiant(session.id, { student_id: etudiant.student_id, status: statut });
      setMessage(`${etudiant.name} — ${statut === "PRESENT" ? "présent" : "absent"}.`);
      await chargerRoster(session.id);
    } catch (error) {
      setErreur(error?.message ?? "Enregistrement impossible.");
    }
  }

  async function toutMarquerPresent() {
    if (!session) return;
    const nonMarques = (detail?.students ?? []).filter((e) => !e.status);
    if (!nonMarques.length) {
      setMessage("Tous les étudiants sont déjà pointés.");
      return;
    }
    setErreur(null);
    try {
      await marquerGroupe(
        session.id,
        nonMarques.map((e) => ({ student_id: e.student_id, status: "PRESENT" })),
      );
      setMessage(`${nonMarques.length} étudiant(s) marqué(s) présent(s).`);
      await chargerRoster(session.id);
    } catch (error) {
      setErreur(error?.message ?? "Marquage groupé impossible.");
    }
  }

  async function cloturer() {
    if (!session) return;
    setErreur(null);
    try {
      const resultat = await fermerSession(session.id);
      const absents = resultat?.created_absent ?? 0;
      setMessage(`Feuille fermée — ${absents} absence(s) non pointée(s) finalisée(s).`);
      await chargerSessions();
    } catch (error) {
      setErreur(error?.message ?? "Fermeture impossible.");
    }
  }

  async function creerFeuille(event) {
    event.preventDefault();
    setErreur(null);
    setEnvoiOuverture(true);
    try {
      const nouvelle = await ouvrirSession({
        module: Number(formOuverture.module),
        level: Number(formOuverture.level) || 3,
        slot: formOuverture.slot.trim(),
        session_date: formOuverture.session_date,
        method: formOuverture.method,
      });
      setOuverture(false);
      setMessage("Feuille de présence ouverte.");
      await chargerSessions();
      if (nouvelle?.id) setSessionId(nouvelle.id);
    } catch (error) {
      setErreur(error?.message ?? "Ouverture de la feuille impossible.");
    } finally {
      setEnvoiOuverture(false);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Faire l'appel"
        description={
          session
            ? `${session.module_label} — ${session.group_label}, ${session.session_date}.`
            : "Sélectionnez ou ouvrez une feuille de présence."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {sessions.length > 0 ? (
              <select
                value={sessionId ?? ""}
                onChange={(event) => setSessionId(Number(event.target.value))}
                aria-label="Choisir une feuille de présence"
                className="h-9 max-w-56 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-800"
              >
                {sessions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.session_date} — {item.slot || item.group_label} ({item.is_open ? "Ouverte" : "Fermée"})
                  </option>
                ))}
              </select>
            ) : null}
            {peutMarquer ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setOuverture(true)}
                leftIcon={<Plus aria-hidden="true" className="size-4" />}
              >
                Ouvrir une feuille
              </Button>
            ) : null}
            <Button
              size="sm"
              variant="secondary"
              onClick={chargerSessions}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Actualiser
            </Button>
            {peutMarquer && session?.is_open ? (
              <Button
                size="sm"
                onClick={cloturer}
                leftIcon={<Save aria-hidden="true" className="size-4" />}
              >
                Clôturer l'appel
              </Button>
            ) : null}
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
          {isDemo ? " Démarrez le backend Django pour les données réelles." : ""}
        </Alert>
      ) : null}
      {message ? (
        <Alert tone="success" title="Enregistré" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      {!chargement && !sessions.length && !erreur ? (
        <Alert tone="info" title="Aucune feuille de présence" className="mb-4">
          {peutMarquer
            ? "Cliquez sur « Ouvrir une feuille » pour démarrer l'appel d'un module."
            : "Aucune feuille de présence enregistrée pour le moment."}
        </Alert>
      ) : null}

      <Card
        title={session?.group_label ?? "Groupe"}
        subtitle={`${detail?.students?.length ?? 0} étudiant(s) — ${detail?.registered ?? 0} enregistré(s)`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search
                aria-hidden="true"
                className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-slate-400"
              />
              <input
                type="search"
                value={recherche}
                onChange={(e) => setRecherche(e.target.value)}
                placeholder="Nom ou matricule…"
                className="h-8 w-44 rounded-lg border border-hairline bg-white pr-2 pl-8 text-xs focus:border-brand-600 focus:outline-none"
              />
            </div>
            {peutMarquer && session?.is_open ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={toutMarquerPresent}
                leftIcon={<CheckCheck aria-hidden="true" className="size-3.5" />}
              >
                Tout marquer présent
              </Button>
            ) : null}
          </div>
        }
        padded={false}
      >
        <div className="p-3 sm:p-4">
          <DataTable
            columns={colonnes}
            rows={etudiants}
            rowKey="student_id"
            loading={chargement}
            caption="Liste des inscrits"
            emptyMessage="Aucun étudiant dans cette feuille."
          />
        </div>
      </Card>

      <Modal
        open={ouverture}
        onClose={() => setOuverture(false)}
        title="Ouvrir une feuille de présence"
        description="Initialise le roster figé des étudiants inscrits au module."
        footer={
          <>
            <Button variant="secondary" onClick={() => setOuverture(false)}>
              Annuler
            </Button>
            <Button
              type="submit"
              form="form-ouverture-feuille"
              loading={envoiOuverture}
              leftIcon={<Plus aria-hidden="true" className="size-4" />}
            >
              Ouvrir la feuille
            </Button>
          </>
        }
      >
        <form id="form-ouverture-feuille" onSubmit={creerFeuille} className="space-y-3">
          <label className="block">
            <span className="text-xs font-medium text-slate-600">Module *</span>
            <select
              required
              value={formOuverture.module}
              onChange={(e) => setFormOuverture((f) => ({ ...f, module: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm"
            >
              {modules.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.code} — {m.nom}
                </option>
              ))}
            </select>
          </label>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Niveau *</span>
              <input
                type="number"
                min="1"
                max="8"
                required
                value={formOuverture.level}
                onChange={(e) => setFormOuverture((f) => ({ ...f, level: e.target.value }))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Méthode</span>
              <select
                value={formOuverture.method}
                onChange={(e) => setFormOuverture((f) => ({ ...f, method: e.target.value }))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm"
              >
                <option value="MANUAL">Appel manuel</option>
                <option value="QR">QR dynamique</option>
              </select>
            </label>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Créneau</span>
              <input
                value={formOuverture.slot}
                onChange={(e) => setFormOuverture((f) => ({ ...f, slot: e.target.value }))}
                placeholder="Ex. TD mardi 10:15"
                maxLength={32}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Date *</span>
              <input
                type="date"
                required
                value={formOuverture.session_date}
                onChange={(e) => setFormOuverture((f) => ({ ...f, session_date: e.target.value }))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-white px-2.5 text-sm"
              />
            </label>
          </div>
        </form>
      </Modal>
    </>
  );
}
