import { useEffect, useState } from "react";
import { CheckCircle2, Clock, QrCode, RefreshCw, Square, Users } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import QrNoShowCounter from "../../attendance/qr_attendance/QrNoShowCounter";
import { Alert, Button, Card, EmptyState, Skeleton, StatusBadge, useToast } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import scheduleApi from "../../schedule/services/api";
import {
  demarrerQr,
  etatQr,
  fermerQr,
  lireRoster,
  listerSessions,
} from "../../services/attendanceApi";

export default function AttendanceQrPage() {
  const { isDemo } = useAuth();
  const { toast } = useToast();
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [qr, setQr] = useState(null);
  const [roster, setRoster] = useState([]);
  const [erreur, setErreur] = useState(null);
  const [loadingRoster, setLoadingRoster] = useState(false);
  const [chargement, setChargement] = useState(true);
  const [compteurTick, setCompteurTick] = useState(0);

  // Choisir une autre seance dans le selecteur repart sur un compteur QR
  // frais pour cette seance-la (utile en demonstration : pas besoin de
  // cliquer "Reinitialiser" a chaque changement de seance).
  function changerSession(event) {
    const id = Number(event.target.value);
    setSessionId(id);
    const choisie = sessions.find((item) => item.id === id);
    const timetableId = choisie?.timetable_session_id;
    if (timetableId) {
      scheduleApi
        .resetQrDeadline(timetableId)
        .catch(() => {})
        .finally(() => setCompteurTick((n) => n + 1));
    }
  }

  useEffect(() => {
    let annule = false;
    (async () => {
      try {
        const liste = await listerSessions();
        const normalisees = Array.isArray(liste) ? liste : [];
        if (annule) return;
        setSessions(normalisees);
        setSessionId((normalisees.find((item) => item.is_open) ?? normalisees[0])?.id ?? null);
      } catch (error) {
        if (!annule) setErreur(error?.message ?? "Feuilles de présence indisponibles.");
      } finally {
        if (!annule) setChargement(false);
      }
    })();
    return () => {
      annule = true;
    };
  }, []);

  async function chargerRoster(id = sessionId) {
    if (!id) return;
    setLoadingRoster(true);
    try {
      const data = await lireRoster(id);
      const students = data?.students ?? data?.roster ?? [];
      setRoster(Array.isArray(students) ? students : []);
    } catch {
      /* roster indisponible (démo ou QR pas encore démarré). */
    } finally {
      setLoadingRoster(false);
    }
  }

  useEffect(() => {
    if (!sessionId) return;
    void chargerRoster(sessionId);
  }, [sessionId]);

  // RG-10 : le jeton tourne toutes les 20 s. On rafraichit exactement a la
  // fin de la fenetre courante (expires_in) plutot qu'a intervalle fixe, et
  // on actualise le roster de pointages au meme rythme.
  useEffect(() => {
    if (!sessionId || !qr) return undefined;
    let annule = false;
    const rotation = Number(qr.rotation_seconds) > 0 ? Number(qr.rotation_seconds) : 20;
    const attente = Math.max(1, Number(qr.expires_in) || rotation);
    const minuterie = window.setTimeout(async () => {
      try {
        const [suivant] = await Promise.all([etatQr(sessionId), chargerRoster(sessionId)]);
        if (!annule) setQr(suivant);
      } catch {
        /* QR fermé : le prochain démarrage le rouvrira. */
      }
    }, attente * 1000);
    return () => {
      annule = true;
      window.clearTimeout(minuterie);
    };
  }, [sessionId, qr]);

  async function demarrer() {
    if (!sessionId) return;
    setErreur(null);
    try {
      const resultat = await demarrerQr(sessionId);
      setQr(resultat);
      await chargerRoster(sessionId);
      toast({ tone: "success", title: "QR démarré", description: "Le jeton tourne toutes les 20 secondes." });
    } catch (error) {
      setErreur(error?.message ?? "Impossible de démarrer le QR.");
    }
  }

  async function arreter() {
    if (!sessionId) return;
    try {
      await fermerQr(sessionId);
      setQr(null);
      await chargerRoster(sessionId);
      toast({ tone: "info", title: "QR fermé." });
    } catch (error) {
      setErreur(error?.message ?? "Impossible de fermer le QR.");
    }
  }

  const presents = roster.filter((s) => s.status === "PRESENT" || s.status === "present");

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Générer un QR de pointage"
        description="Le jeton tourne toutes les 20 secondes : un QR photographié hors séance devient inutilisable."
        actions={
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:flex-wrap sm:items-center">
            {sessions.length > 1 ? (
              <select
                value={sessionId ?? ""}
                onChange={changerSession}
                aria-label="Choisir une séance"
                className="h-10 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-800 sm:h-9 sm:w-auto sm:max-w-56"
              >
                {sessions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.session_date} — {item.slot || item.group_label}
                  </option>
                ))}
              </select>
            ) : null}
            <div className="flex gap-2">
              <Button
                size="sm"
                className="flex-1 sm:flex-none"
                onClick={demarrer}
                disabled={!sessionId}
                leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
              >
                {qr ? "Régénérer" : "Démarrer le QR"}
              </Button>
              {qr ? (
                <Button
                  size="sm"
                  variant="secondary"
                  className="flex-1 sm:flex-none"
                  onClick={arreter}
                  leftIcon={<Square aria-hidden="true" className="size-4" />}
                >
                  Fermer
                </Button>
              ) : null}
            </div>
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="QR indisponible" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
          {isDemo ? " Démarrez le backend Django pour générer un QR réel." : ""}
        </Alert>
      ) : null}

      {/* M2/M3 : compteur de 20 minutes - sans QR, l'enseignant est declare
          absent et le departement comme les etudiants sont notifies. */}
      <QrNoShowCounter qrActive={Boolean(qr)} refreshTrigger={`${qr?.token ?? ""}:${compteurTick}`} />

      {chargement ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <Skeleton className="h-80 lg:col-span-2" />
          <Skeleton className="h-80" />
        </div>
      ) : !erreur && sessions.length === 0 ? (
        <EmptyState
          title="Aucune séance de présence"
          description="Aucune feuille de présence n'est disponible pour générer un QR aujourd'hui."
        />
      ) : (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card
          title="QR de la séance"
          subtitle={qr ? `${qr.module_label} — ${qr.group_label}` : "Aucun QR actif"}
          className="lg:col-span-2"
        >
          <div className="flex flex-col items-center gap-4 py-2 sm:py-4">
            {qr?.data_url ? (
              <img
                src={qr.data_url}
                alt="QR code de pointage de la séance"
                className="w-full max-w-[280px] rounded-2xl border border-slate-200 bg-white p-3 sm:max-w-[320px]"
              />
            ) : (
              <div className="grid aspect-square w-full max-w-[260px] place-items-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 text-slate-400">
                <QrCode aria-hidden="true" className="size-16" />
              </div>
            )}

            <div className="flex flex-wrap items-center justify-center gap-2">
              <StatusBadge status={qr ? "Présent" : "En attente"} />
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <Clock aria-hidden="true" className="size-3.5" />
                {qr
                  ? `${qr.registered ?? presents.length} pointage(s) — rotation ${qr.rotation_seconds ?? "—"} s`
                  : "Aucun QR actif"}
              </span>
            </div>

            {qr?.token ? (
              <p className="w-full max-w-full truncate rounded-lg bg-slate-50 px-3 py-2 text-center font-mono text-[11px] text-slate-600">
                {qr.token}
              </p>
            ) : null}
            <p className="text-center text-[11px] text-slate-500">
              Le QR se rafraîchit automatiquement. Les étudiants scannent depuis leur téléphone (ou le web).
            </p>
          </div>
        </Card>

        <div className="space-y-4">
          <Card title="Présences en temps réel" subtitle={`${presents.length} présent(s) / ${roster.length} inscrit(s)`}>
            <div className="mb-3 flex items-center gap-2 text-xs text-slate-500">
              <Users aria-hidden="true" className="size-4" />
              <span>{loadingRoster ? "Actualisation..." : "Mise à jour automatique pendant le QR."}</span>
            </div>
            <div className="max-h-72 space-y-1.5 overflow-auto pr-1">
              {roster.length === 0 ? (
                <p className="text-sm text-slate-500">Aucun inscrit chargé. Ouvrez/démarrez la séance.</p>
              ) : (
                roster.map((s) => {
                  const present = s.status === "PRESENT" || s.status === "present";
                  return (
                    <div
                      key={s.student_id ?? s.id ?? s.matricule}
                      className="flex items-center justify-between gap-2 rounded-lg border border-hairline bg-white px-2.5 py-2"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-slate-800">
                          {s.name ?? s.full_name ?? s.student_name}
                        </p>
                        <p className="truncate text-[11px] text-slate-500">{s.matricule}</p>
                      </div>
                      {present ? (
                        <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                          <CheckCircle2 aria-hidden="true" className="size-3" /> Présent
                        </span>
                      ) : (
                        <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-500">
                          En attente
                        </span>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </Card>

          <Card title="Bon à savoir">
            <Alert tone="warning" title="Vigilance fraude">
              Le pointage est horodaté et limité au groupe inscrit ; un QR partagé
              hors séance est rejeté côté serveur.
            </Alert>
            <ul className="mt-4 space-y-2 text-sm text-slate-600">
              <li>• Jeton à rotation de 20 secondes.</li>
              <li>• Un seul pointage par étudiant et par séance.</li>
              <li>• Les absents restent modifiables manuellement.</li>
            </ul>
          </Card>
        </div>
      </div>
      )}
    </>
  );
}
