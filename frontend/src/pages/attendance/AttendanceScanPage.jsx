import { useEffect, useRef, useState } from "react";
import { Camera, Keyboard, QrCode, RefreshCw, Send, TriangleAlert, Vibrate } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import { scannerQr } from "../../services/attendanceApi";

async function triggerHaptic() {
  try {
    const mod = await import("@capacitor/haptics");
    await mod.Haptics.impact({ style: mod.ImpactStyle.Medium });
  } catch {
    // Browser fallback: tiny vibration when supported.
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
      // Pause camera after a successful scan to avoid duplicate posts.
      await stopScanner();
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre r?le ne permet pas le pointage ?tudiant."
          : (error?.message ?? "Pointage refus?."),
      );
      // allow rescanning a different code after failure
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
      const mod = await import("html5-qrcode");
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
          /* scan miss; ignore */
        },
      );
    } catch (error) {
      setScanActif(false);
      scannerRef.current = null;
      const msg = String(error?.message || error || "");
      setCameraErreur(
        msg.toLowerCase().includes("permission")
          ? "Permission cam?ra refus?e. Autorisez la cam?ra puis r?essayez."
          : "Cam?ra indisponible sur cet appareil/navigateur. Utilisez la saisie manuelle.",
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
        eyebrow="M2 ? Pr?sences"
        title="Scanner un QR de pr?sence"
        description="Scannez le QR affich? par l'enseignant avec la cam?ra du t?l?phone pour ?tre marqu? pr?sent en temps r?el."
        actions={
          <div className="flex flex-wrap gap-2">
            {!scanActif ? (
              <Button size="sm" onClick={startScanner} leftIcon={<Camera aria-hidden="true" className="size-4" />}>
                Ouvrir la cam?ra
              </Button>
            ) : (
              <Button size="sm" variant="secondary" onClick={stopScanner}>
                Arr?ter la cam?ra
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
        <Alert tone="error" title="Pointage refus?" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
          {isDemo ? " D?marrez le backend Django pour un pointage r?el." : ""}
        </Alert>
      ) : null}

      {resultat ? (
        <Alert tone="success" title="Pr?sence enregistr?e (synchronis?e)" className="mb-4">
          <div className="space-y-1">
            <p className="font-medium">{resultat.module_label ?? resultat.detail ?? "Votre pr?sence a ?t? enregistr?e."}</p>
            <p className="text-xs">
              {resultat.group_label ? `Groupe : ${resultat.group_label}` : null}
              {resultat.status ? ` ? Statut : ${resultat.status}` : null}
              {resultat.registered != null ? ` ? Pointages : ${resultat.registered}` : null}
            </p>
            <p className="text-xs text-emerald-800">Visible imm?diatement c?t? web (enseignant / d?partement).</p>
          </div>
          <div className="mt-3">
            <Button
              size="sm"
              variant="secondary"
              onClick={startScanner}
              leftIcon={<RefreshCw aria-hidden="true" className="size-4" />}
            >
              Scanner une autre s?ance
            </Button>
          </div>
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" title="Cam?ra du t?l?phone" subtitle="Pointez vers le QR projet? par l'enseignant.">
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
                  Appuyez sur ? Ouvrir la cam?ra ? pour scanner. Le pointage utilise votre compte connect?
                  et se synchronise instantan?ment avec la base partag?e (web + mobile).
                </p>
                <Button onClick={startScanner} leftIcon={<Camera aria-hidden="true" className="size-4" />}>
                  Scanner le QR de pr?sence
                </Button>
              </div>
            ) : null}

            {cameraErreur ? (
              <Alert tone="warning" title="Cam?ra non disponible" className="w-full">
                <div className="flex items-start gap-2">
                  <TriangleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
                  <span>{cameraErreur}</span>
                </div>
              </Alert>
            ) : null}

            {envoi ? <p className="text-sm font-medium text-brand-700">Validation du pointage en cours?</p> : null}
          </div>

          {modeManuel || cameraErreur ? (
            <form className="mt-5 border-t border-hairline pt-4" onSubmit={soumettre}>
              <label htmlFor="code-seance" className="mb-1 block text-xs font-medium text-slate-600">
                Jeton du QR (secours / ?mulateur)
              </label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  id="code-seance"
                  name="code"
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  placeholder="Collez le jeton affich? par l'enseignant"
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

        <Card title="Comment ?a marche">
          <ol className="space-y-3 text-sm text-slate-600">
            <li className="flex gap-2"><span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700">1</span><span>L'enseignant ouvre la s?ance et affiche le QR (qui tourne toutes les 20 s).</span></li>
            <li className="flex gap-2"><span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700">2</span><span>Scannez avec ce t?l?phone : le token sign? est envoy? ? l'API avec votre compte A1.</span></li>
            <li className="flex gap-2"><span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700">3</span><span>Le serveur v?rifie le groupe, l'expiration et les doublons, puis marque ? Pr?sent ? dans la base partag?e.</span></li>
          </ol>
          <Alert tone="info" title="Synchronisation temps r?el" className="mt-4">
            Le web et le mobile utilisent la m?me API Django / m?me base SQLite : un scan mobile appara?t imm?diatement sur l'?cran web de l'enseignant (N1/A2).
          </Alert>
          <p className="mt-3 flex items-center gap-2 text-xs text-slate-500">
            <Vibrate aria-hidden="true" className="size-3.5" />
            Retour haptique ? la validation (sur mobile).
          </p>
        </Card>
      </div>
    </>
  );
}
