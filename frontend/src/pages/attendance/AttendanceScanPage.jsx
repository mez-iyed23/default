import { useEffect, useRef, useState } from "react";
import { Camera, Keyboard, QrCode, RefreshCw, Send, TriangleAlert, Vibrate } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import { scannerQr } from "../../services/attendanceApi";

/**
 * CDC M2 / RG-10 : pointage étudiant par caméra en direct, avec repli en
 * saisie manuelle quand la caméra est indisponible ou refusée.
 */
async function triggerHaptic() {
  try {
    const specifier = "@capacitor/haptics";
    const mod = await import(specifier);
    await mod.Haptics.impact({ style: mod.ImpactStyle.Medium });
  } catch {
    // Repli navigateur : courte vibration quand elle est supportée.
    if (navigator?.vibrate) navigator.vibrate(60);
  }
}

export default function AttendanceScanPage() {
  const { isDemo } = useAuth();
  const [token, setToken] = useState("");
  const [resultat, setResultat] = useState(null);
  const [erreur, setErreur] = useState(null);
  const [envoi, setEnvoi] = useState(false);
  const [scanActif, setScanActif] = useState(false);
  const [cameraErreur, setCameraErreur] = useState(null);
  const [modeManuel, setModeManuel] = useState(false);
  const scannerRef = useRef(null);
  const regionIdRef = useRef(`qr-reader-${Math.random().toString(36).slice(2)}`);
  const lastTokenRef = useRef("");
  const busyRef = useRef(false);

  async function soumettreValeur(valeur) {
    const cleaned = String(valeur || "").trim();
    if (!cleaned || busyRef.current) return;
    if (cleaned === lastTokenRef.current && resultat) return;
    busyRef.current = true;
    setErreur(null);
    setResultat(null);
    setEnvoi(true);
    try {
      const data = await scannerQr(cleaned);
      setResultat(data);
      setToken("");
      lastTokenRef.current = cleaned;
      await triggerHaptic();
      // Coupe la caméra après un scan réussi pour éviter un double envoi.
      await stopScanner();
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre rôle ne permet pas le pointage étudiant."
          : (error?.message ?? "Pointage refusé."),
      );
      // Permet de rescanner un autre code après un échec.
      lastTokenRef.current = "";
      await triggerHaptic();
    } finally {
      setEnvoi(false);
      busyRef.current = false;
    }
  }

  async function soumettre(event) {
    event.preventDefault();
    await soumettreValeur(token);
  }

  async function stopScanner() {
    const scanner = scannerRef.current;
    scannerRef.current = null;
    if (scanner) {
      try {
        const state = scanner.getState?.();
        // 2 = SCANNING, 3 = PAUSED (html5-qrcode)
        if (state === 2 || state === 3) await scanner.stop();
      } catch {
        /* ignore */
      }
      try {
        await scanner.clear();
      } catch {
        /* ignore */
      }
    }
    setScanActif(false);
  }

  async function startScanner() {
    setCameraErreur(null);
    setErreur(null);
    setResultat(null);
    lastTokenRef.current = "";
    await stopScanner();
    try {
      const specifier = "html5-qrcode";
      const mod = await import(specifier);
      const Html5Qrcode = mod.Html5Qrcode;
      const scanner = new Html5Qrcode(regionIdRef.current);
      scannerRef.current = scanner;
      setScanActif(true);
      await scanner.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 220, height: 220 }, aspectRatio: 1.0 },
        async (decodedText) => {
          if (decodedText) {
            await soumettreValeur(decodedText);
          }
        },
        () => {
          /* échec de lecture ponctuel : on ignore. */
        },
      );
    } catch (error) {
      setScanActif(false);
      scannerRef.current = null;
      const msg = String(error?.message || error || "");
      setCameraErreur(
        msg.toLowerCase().includes("permission")
          ? "Permission caméra refusée. Autorisez la caméra puis réessayez."
          : "Caméra indisponible sur cet appareil/navigateur. Utilisez la saisie manuelle.",
      );
      setModeManuel(true);
    }
  }

  useEffect(() => {
    return () => {
      void stopScanner();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Scanner un QR de présence"
        description="Scannez le QR affiché par l'enseignant avec la caméra du téléphone pour être marqué présent en temps réel."
        actions={
          <div className="flex flex-wrap gap-2">
            {!scanActif ? (
              <Button size="sm" onClick={startScanner} leftIcon={<Camera aria-hidden="true" className="size-4" />}>
                Ouvrir la caméra
              </Button>
            ) : (
              <Button size="sm" variant="secondary" onClick={stopScanner}>
                Arrêter la caméra
              </Button>
            )}
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setModeManuel((v) => !v)}
              leftIcon={<Keyboard aria-hidden="true" className="size-4" />}
            >
              {modeManuel ? "Masquer saisie" : "Saisie manuelle"}
            </Button>
          </div>
        }
      />

      {erreur ? (
        <Alert tone="error" title="Pointage refusé" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
          {isDemo ? " Démarrez le backend Django pour un pointage réel." : ""}
        </Alert>
      ) : null}

      {resultat ? (
        <Alert tone="success" title="Présence enregistrée (synchronisée)" className="mb-4">
          <div className="space-y-1">
            <p className="font-medium">{resultat.module_label ?? resultat.detail ?? "Votre présence a été enregistrée."}</p>
            <p className="text-xs">
              {resultat.group_label ? `Groupe : ${resultat.group_label}` : null}
              {resultat.status ? ` — Statut : ${resultat.status}` : null}
              {resultat.registered != null ? ` — Pointages : ${resultat.registered}` : null}
            </p>
            <p className="text-xs text-emerald-800">Visible immédiatement côté web (enseignant / département).</p>
          </div>
          <div className="mt-3">
            <Button
              size="sm"
              variant="secondary"
              onClick={startScanner}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Scanner une autre séance
            </Button>
          </div>
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" title="Caméra du téléphone" subtitle="Pointez vers le QR projeté par l'enseignant.">
          <div className="flex flex-col items-center gap-4">
            <div className="w-full max-w-sm overflow-hidden rounded-2xl border border-hairline bg-slate-950">
              <div id={regionIdRef.current} className="min-h-[280px] w-full" />
            </div>

            {!scanActif && !cameraErreur ? (
              <div className="flex flex-col items-center gap-3 py-2 text-center">
                <span className="grid size-20 place-items-center rounded-2xl bg-brand-50 text-brand-600">
                  <QrCode aria-hidden="true" className="size-10" />
                </span>
                <p className="max-w-sm text-sm text-slate-500">
                  Appuyez sur « Ouvrir la caméra » pour scanner. Le pointage utilise votre compte connecté
                  et se synchronise instantanément avec la base partagée (web + mobile).
                </p>
                <Button onClick={startScanner} leftIcon={<Camera aria-hidden="true" className="size-4" />}>
                  Scanner le QR de présence
                </Button>
              </div>
            ) : null}

            {cameraErreur ? (
              <Alert tone="warning" title="Caméra non disponible" className="w-full">
                <div className="flex items-start gap-2">
                  <TriangleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
                  <span>{cameraErreur}</span>
                </div>
              </Alert>
            ) : null}

            {envoi ? <p className="text-sm font-medium text-brand-700">Validation du pointage en cours…</p> : null}
          </div>

          {modeManuel || cameraErreur ? (
            <form className="mt-5 border-t border-hairline pt-4" onSubmit={soumettre}>
              <label htmlFor="code-seance" className="mb-1 block text-xs font-medium text-slate-600">
                Jeton du QR (secours / émulateur)
              </label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  id="code-seance"
                  name="code"
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  placeholder="Collez le jeton affiché par l'enseignant"
                  className="h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 font-mono text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
                />
                <Button
                  type="submit"
                  loading={envoi}
                  disabled={!token.trim()}
                  leftIcon={<Send aria-hidden="true" className="size-4" />}
                >
                  Valider
                </Button>
              </div>
            </form>
          ) : null}
        </Card>

        <div className="space-y-4">
          <Card title="Comment ça marche">
            <ol className="space-y-3 text-sm text-slate-600">
              <li className="flex gap-2">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700">1</span>
                <span>L'enseignant ouvre la séance et affiche le QR (qui tourne toutes les 20 s).</span>
              </li>
              <li className="flex gap-2">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700">2</span>
                <span>Scannez avec ce téléphone : le token signé est envoyé à l'API avec votre compte A1.</span>
              </li>
              <li className="flex gap-2">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700">3</span>
                <span>Le serveur vérifie le groupe, l'expiration et les doublons, puis marque « Présent » dans la base partagée.</span>
              </li>
            </ol>
            <Alert tone="info" title="Synchronisation temps réel" className="mt-4">
              Le web et le mobile utilisent la même API Django / même base : un scan mobile apparaît immédiatement sur l'écran web de l'enseignant (N1/A2).
            </Alert>
            <p className="mt-3 flex items-center gap-2 text-xs text-slate-500">
              <Vibrate aria-hidden="true" className="size-3.5" />
              Retour haptique à la validation (sur mobile).
            </p>
          </Card>

          <Card title="Justificatif d'absence">
            <p className="text-sm text-slate-600">
              L'historique de vos absences et justificatifs est disponible dans « Mes justifications ».
            </p>
            <Alert tone="info" title="Justificatif" className="mt-4">
              Une absence peut être justifiée depuis « Mes justifications », dans les
              3 jours ouvrés suivant la séance.
            </Alert>
          </Card>
        </div>
      </div>
    </>
  );
}
