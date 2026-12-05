import { useEffect, useState } from "react";
import { Clock, QrCode, RefreshCw, Square } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import {
  demarrerQr,
  etatQr,
  fermerQr,
  listerSessions,
} from "../../services/attendanceApi";

export default function AttendanceQrPage() {
  const { isDemo } = useAuth();
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [qr, setQr] = useState(null);
  const [erreur, setErreur] = useState(null);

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
      }
    })();
    return () => {
      annule = true;
    };
  }, []);

  // RG-10 : le jeton tourne toutes les 20 s. On rafraichit exactement a la
  // fin de la fenetre courante (expires_in) plutot qu'a intervalle fixe.
  useEffect(() => {
    if (!sessionId || !qr) return undefined;
    let annule = false;
    const rotation = Number(qr.rotation_seconds) > 0 ? Number(qr.rotation_seconds) : 20;
    const attente = Math.max(1, Number(qr.expires_in) || rotation);
    const minuterie = window.setTimeout(async () => {
      try {
        const suivant = await etatQr(sessionId);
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
      setQr(await demarrerQr(sessionId));
    } catch (error) {
      setErreur(error?.message ?? "Impossible de démarrer le QR.");
    }
  }

  async function arreter() {
    if (!sessionId) return;
    try {
      await fermerQr(sessionId);
      setQr(null);
    } catch (error) {
      setErreur(error?.message ?? "Impossible de fermer le QR.");
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Générer un QR de pointage"
        description="Le jeton tourne toutes les 20 secondes : un QR photographié hors séance devient inutilisable."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {sessions.length > 1 ? (
              <select
                value={sessionId ?? ""}
                onChange={(event) => setSessionId(Number(event.target.value))}
                aria-label="Choisir une séance"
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
                onClick={arreter}
                leftIcon={<Square aria-hidden="true" className="size-4" />}
              >
                Fermer
              </Button>
            ) : null}
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="QR indisponible" className="mb-4">
          {erreur}
          {isDemo ? " Démarrez le backend Django pour générer un QR réel." : ""}
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card
          title="QR de la séance"
          subtitle={qr ? `${qr.module_label} — ${qr.group_label}` : "Aucun QR actif"}
          className="lg:col-span-2"
        >
          <div className="flex flex-col items-center gap-4 py-4">
            {qr?.data_url ? (
              <img
                src={qr.data_url}
                alt="QR code de pointage de la séance"
                className="size-52 rounded-2xl border border-slate-200 bg-white p-2"
              />
            ) : (
              <div className="grid size-44 place-items-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 text-slate-400 sm:size-52">
                <QrCode aria-hidden="true" className="size-16" />
              </div>
            )}

            <div className="flex items-center gap-2">
              <StatusBadge status={qr ? "Présent" : "En attente"} />
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <Clock aria-hidden="true" className="size-3.5" />
                {qr
                  ? `${qr.registered ?? 0} pointage(s) — rotation ${qr.rotation_seconds ?? "—"} s`
                  : "Aucun QR actif"}
              </span>
            </div>

            {qr?.token ? (
              <p className="max-w-full truncate rounded-lg bg-slate-50 px-3 py-2 font-mono text-xs text-slate-600">
                {qr.token}
              </p>
            ) : null}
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
    </>
  );
}
