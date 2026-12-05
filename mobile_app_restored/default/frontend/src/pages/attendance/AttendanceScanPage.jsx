import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, ScanLine, Square } from "lucide-react";

import useQrScanner from "../../attendance/hooks/useQrScanner";
import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import { scannerQr } from "../../services/attendanceApi";

/**
 * CDC M2 / RG-10 : pointage etudiant par camera en direct uniquement.
 * Aucun collage de jeton, aucun upload d'image : le QR est lu dans le flux
 * video puis valide cote serveur (signature HMAC, fenetre de 20 s, groupe).
 */
export default function AttendanceScanPage() {
  const { isDemo } = useAuth();
  const [resultat, setResultat] = useState(null);
  const [erreur, setErreur] = useState(null);
  const stopRef = useRef(null);

  const onToken = useCallback(async (token) => {
    try {
      const data = await scannerQr(token);
      setResultat(data);
      setErreur(null);
      stopRef.current?.();
    } catch (error) {
      const statut = error?.status;
      setErreur(
        statut === 403
          ? "Votre rôle ne permet pas le pointage étudiant."
          : (error?.message ?? "Pointage refusé."),
      );
      // Jeton expire ou seance fermee : on arrete, l'etudiant relance le scan.
      if (statut === 403 || statut === 404 || statut === 409) stopRef.current?.();
    }
  }, []);

  const { videoRef, active, error, start, stop } = useQrScanner({ onToken });

  useEffect(() => {
    stopRef.current = stop;
  }, [stop]);

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Scanner un QR de présence"
        description="Placez le QR code affiché par l'enseignant devant la caméra. Le jeton change toutes les 20 secondes."
      />

      {erreur ? (
        <Alert tone="error" title="Pointage refusé" className="mb-4">
          {erreur}
          {isDemo ? " Démarrez le backend Django pour un pointage réel." : ""}
        </Alert>
      ) : null}

      {error ? (
        <Alert tone="error" title="Caméra indisponible" className="mb-4">
          {error}
        </Alert>
      ) : null}

      {resultat ? (
        <Alert tone="success" title="Présence enregistrée" className="mb-4">
          {resultat.module_label ?? resultat.detail ?? "Votre présence a été enregistrée."}
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" padded={false}>
          <div className="flex flex-col items-center gap-4 px-4 py-6">
            <div className="relative w-full max-w-md overflow-hidden rounded-2xl bg-slate-900">
              <video
                ref={videoRef}
                playsInline
                muted
                aria-label="Flux vidéo de la caméra pour lire le QR code"
                className="aspect-square w-full object-cover"
              />
              {!active ? (
                <span className="absolute inset-0 grid place-items-center text-slate-300">
                  <ScanLine aria-hidden="true" className="size-16" />
                </span>
              ) : null}
            </div>

            <p className="max-w-sm text-center text-sm text-slate-500">
              La caméra sert uniquement à lire le QR projeté en séance. Le serveur
              vérifie le jeton, sa fenêtre de validité et votre inscription au groupe.
            </p>

            <div className="flex flex-wrap items-center justify-center gap-2">
              {active ? (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={stop}
                  leftIcon={<Square aria-hidden="true" className="size-4" />}
                >
                  Arrêter la caméra
                </Button>
              ) : (
                <Button
                  type="button"
                  onClick={start}
                  leftIcon={<Camera aria-hidden="true" className="size-4" />}
                >
                  Activer la caméra
                </Button>
              )}
            </div>
            <p aria-live="polite" className="sr-only">
              {active ? "Caméra active, scan en cours." : "Caméra arrêtée."}
            </p>
          </div>
        </Card>

        <Card title="Ma dernière présence">
          <p className="text-sm text-slate-600">
            L'historique de vos absences et justificatifs est disponible dans
            « Mes justifications ».
          </p>
          <Alert tone="info" title="Justificatif" className="mt-4">
            Une absence peut être justifiée depuis « Mes justifications », dans les
            3 jours ouvrés suivant la séance.
          </Alert>
        </Card>
      </div>
    </>
  );
}