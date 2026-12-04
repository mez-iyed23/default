import { useEffect, useMemo, useState } from "react";
import { Check, RefreshCw, Save, X } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import {
  fermerSession,
  listerSessions,
  marquerEtudiant,
  lireRoster,
} from "../../services/attendanceApi";

const STATUTS = [
  { code: "PRESENT", label: "Présent", icone: Check },
  { code: "ABSENT", label: "Absent", icone: X },
];

export default function AttendancePage() {
  const { activeRole, isDemo } = useAuth();
  const peutMarquer = activeRole === "A2";

  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);

  async function chargerSessions() {
    setChargement(true);
    setErreur(null);
    try {
      const liste = await listerSessions();
      const normalisees = Array.isArray(liste) ? liste : [];
      setSessions(normalisees);
      const ouverte = normalisees.find((session) => session.is_open) ?? normalisees[0];
      setSessionId(ouverte?.id ?? null);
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
  const etudiants = detail?.students ?? [];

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

  async function cloturer() {
    if (!session) return;
    setErreur(null);
    try {
      const resultat = await fermerSession(session.id);
      setMessage(`Feuille fermée — ${resultat?.registered ?? 0} étudiant(s) enregistré(s).`);
      await chargerSessions();
    } catch (error) {
      setErreur(error?.message ?? "Fermeture impossible.");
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
            : "Sélectionnez une feuille de présence."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {sessions.length > 1 ? (
              <select
                value={sessionId ?? ""}
                onChange={(event) => setSessionId(Number(event.target.value))}
                aria-label="Choisir une feuille de présence"
                className="h-9 max-w-56 rounded-lg border border-slate-300 bg-white px-2 text-sm"
              >
                {sessions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.session_date} — {item.slot || item.group_label}
                  </option>
                ))}
              </select>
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
        <Alert tone="error" title="Action impossible" className="mb-4">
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
          Ouvrez une séance depuis l'emploi du temps, ou lancez{" "}
          <code>python manage.py seed_demo</code>.
        </Alert>
      ) : null}

      <Card
        title={session?.group_label ?? "Groupe"}
        subtitle={`${etudiants.length} étudiant(s) — ${detail?.registered ?? 0} enregistré(s)`}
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
    </>
  );
}
