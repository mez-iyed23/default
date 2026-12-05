import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Scan du QR code avec la camera en direct.
 * Aucun upload d'image ni selection depuis la galerie n'est possible :
 * le flux passe uniquement par getUserMedia + BarcodeDetector.
 */
export default function useQrScanner({ onToken, fps = 4 } = {}) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const timerRef = useRef(null);
  const detectorRef = useRef(null);
  const lastTokenRef = useRef(null);
  const busyRef = useRef(false);
  const onTokenRef = useRef(onToken);
  const [active, setActive] = useState(false);
  const [error, setError] = useState(null);

  // Toujours appeler le dernier callback (evite une fermeture perimee).
  useEffect(() => {
    onTokenRef.current = onToken;
  }, [onToken]);

  const stop = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    lastTokenRef.current = null;
    busyRef.current = false;
    setActive(false);
  }, []);

  const start = useCallback(async () => {
    setError(null);
    if (streamRef.current) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Ce navigateur ne permet pas l'acces a la camera.");
      return;
    }
    if (!("BarcodeDetector" in window)) {
      setError(
        "La lecture de QR code en direct n'est pas disponible dans ce navigateur. Utilisez Chrome ou Edge recent.",
      );
      return;
    }
    try {
      detectorRef.current = new window.BarcodeDetector({ formats: ["qr_code"] });
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => {});
      }
      setActive(true);
      timerRef.current = setInterval(async () => {
        const video = videoRef.current;
        // Une seule soumission a la fois : pas de requetes concurrentes.
        if (busyRef.current || !video || video.readyState < 2 || !detectorRef.current) return;
        busyRef.current = true;
        try {
          const codes = await detectorRef.current.detect(video);
          const value = codes?.[0]?.rawValue;
          if (!value || value === lastTokenRef.current) return;
          lastTokenRef.current = value;
          await onTokenRef.current?.(value);
        } catch {
          /* image non exploitable : on retente au tick suivant */
        } finally {
          busyRef.current = false;
        }
      }, Math.max(200, Math.round(1000 / fps)));
    } catch (err) {
      setError(
        err?.name === "NotAllowedError"
          ? "Acces a la camera refuse. Autorisez la camera pour scanner le QR code."
          : "Impossible d'ouvrir la camera.",
      );
      stop();
    }
  }, [fps, stop]);

  useEffect(() => stop, [stop]);

  return { videoRef, active, error, start, stop };
}
