import { useEffect, useState } from "react";
import { Camera, Paperclip, Send } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card, DataTable, StatusBadge } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import { formatDateHeure } from "../../components/resources/format";
import {
  deposerJustificatif,
  mesAbsences,
  mesAlertes,
  mesCompteurs,
} from "../../services/attendanceApi";

const STATUTS = {
  NONE: "Absent",
  PENDING: "En attente",
  JUSTIFIED: "Justifié",
  UNJUSTIFIED: "Rejeté",
};

async function prendrePhotoCamera() {
  // Prefer Capacitor Camera on native Android/iOS.
  let plugin;
  try {
    const specifier = "@capacitor/camera";
    plugin = await import(/* @vite-ignore */ specifier);
  } catch {
    // Plugin absent (navigateur web) : repli sur le champ fichier avec capture.
    throw new Error("CAMERA_FALLBACK");
  }
  try {
    const { Camera: CapCamera, CameraResultType, CameraSource } = plugin;
    const photo = await CapCamera.getPhoto({
      quality: 80,
      allowEditing: false,
      resultType: CameraResultType.Uri,
      source: CameraSource.Camera,
      saveToGallery: false,
    });
    const webPath = photo.webPath;
    if (!webPath) throw new Error("Photo indisponible.");
    const res = await fetch(webPath);
    const blob = await res.blob();
    const ext = (blob.type && blob.type.split("/")[1]) || "jpg";
    return new File([blob], `justificatif-${Date.now()}.${ext}`, { type: blob.type || "image/jpeg" });
  } catch (e) {
    // If plugin is not available (web), signal caller to use file input fallback.
    if (String(e?.message || e).toLowerCase().includes("unimplemented") || String(e).includes("not implemented")) {
      throw new Error("CAMERA_FALLBACK");
    }
    // User cancelled is not an error to surface loudly.
    const msg = String(e?.message || e);
    if (msg.toLowerCase().includes("cancel")) return null;
    throw e;
  }
}

export default function JustificationsPage() {
  const { isDemo } = useAuth();
  const [absences, setAbsences] = useState([]);
  const [compteurs, setCompteurs] = useState([]);
  const [alertes, setAlertes] = useState([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);

  const [recordId, setRecordId] = useState("");
  const [motif, setMotif] = useState("");
  const [fichier, setFichier] = useState(null);
  const [envoi, setEnvoi] = useState(false);
  const [cameraBusy, setCameraBusy] = useState(false);

  async function charger() {
    setChargement(true);
    setErreur(null);
    try {
      const [donnees, listeCompteurs, listeAlertes] = await Promise.all([
        mesAbsences(),
        mesCompteurs().catch(() => []),
        mesAlertes().catch(() => []),
      ]);
      setAbsences(Array.isArray(donnees?.absences) ? donnees.absences : []);
      setCompteurs(Array.isArray(listeCompteurs) ? listeCompteurs : []);
      setAlertes(Array.isArray(listeAlertes) ? listeAlertes : []);
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre rôle ne permet pas de consulter des absences."
          : (error?.message ?? "Absences indisponibles."),
      );
      setAbsences([]);
    } finally {
      setChargement(false);
    }
  }

  useEffect(() => {
    charger();
  }, []);

  const justifiables = absences.filter((absence) => absence.can_submit);
  const alerteParModule = new Map(
    alertes
      .filter((alerte) => alerte.audience === "STUDENT")
      .map((alerte) => [alerte.module, alerte]),
  );
  const etapeTone = (etape) =>
    etape.fait ? "bg-brand-600" : "bg-slate-200";

  useEffect(() => {
    if (!recordId && justifiables.length) setRecordId(String(justifiables[0].record_id));
  }, [justifiables, recordId]);

  async function onPrendrePhoto() {
    setErreur(null);
    setCameraBusy(true);
    try {
      const file = await prendrePhotoCamera();
      if (file) setFichier(file);
    } catch (e) {
      if (String(e?.message) === "CAMERA_FALLBACK") {
        // Trigger the native file input with capture as a web fallback.
        document.getElementById("piece-jointe-camera")?.click();
      } else {
        setErreur(e?.message ?? "Impossible d'accéder à la caméra.");
      }
    } finally {
      setCameraBusy(false);
    }
  }

  async function soumettre(event) {
    event.preventDefault();
    setErreur(null);
    setMessage(null);
    setEnvoi(true);
    try {
      await deposerJustificatif(Number(recordId), { reason: motif, document: fichier });
      setMessage("Justificatif transmis : il est en attente de décision du département (N1). Visible immédiatement sur le web.");
      setMotif("");
      setFichier(null);
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Envoi impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  const colonnes = [
    {
      key: "session_date",
      header: "Séance",
      render: (absence) => (
        <span className="whitespace-nowrap text-slate-700">
          {absence.session_date} — {absence.module_label}
        </span>
      ),
    },
    {
      key: "justification",
      header: "Motif",
      render: (absence) => (
        <span className="block max-w-56 truncate text-slate-600">
          {absence.justification?.reason ?? "—"}
        </span>
      ),
    },
    {
      key: "absence_state",
      header: "Statut",
      render: (absence) => (
        <StatusBadge status={STATUTS[absence.absence_state] ?? "En attente"} size="sm" />
      ),
    },
  ];

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Mes justifications"
        description="Déposez un justificatif (photo ou PDF) pour une absence ; le chef de département (N1) le valide sur le web."
      />

      {erreur ? (
        <Alert tone="error" title="Action impossible" className="mb-4" onDismiss={() => setErreur(null)}>
          {erreur}
          {isDemo ? " Démarrez le backend Django pour vos absences réelles." : ""}
        </Alert>
      ) : null}
      {message ? (
        <Alert tone="success" title="Justificatif transmis" className="mb-4" onDismiss={() => setMessage(null)}>
          {message}
        </Alert>
      ) : null}

      {compteurs.length ? (
        <Card
          title="Taux d'absentéisme par module"
          subtitle="Seuil d'alerte : 2 absences non justifiées"
          className="mb-4"
          padded={false}
        >
          <ul className="divide-y divide-hairline">
            {compteurs.map((compteur) => {
              const alerte = alerteParModule.get(compteur.module);
              return (
                <li
                  key={compteur.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">
                      {compteur.module_label}
                    </p>
                    <p className="text-xs text-slate-500">
                      {compteur.present_count} présent(s) · {compteur.absent_count} absence(s) ·{" "}
                      {compteur.unjustified_count} non justifiée(s)
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-lg font-semibold tabular-nums text-ink">
                      {Number(compteur.absence_rate ?? 0).toFixed(1)} %
                    </span>
                    {alerte || compteur.threshold_reached ? (
                      <StatusBadge status="Seuil atteint" tone="danger" size="sm" />
                    ) : (
                      <StatusBadge status="Sous le seuil" tone="success" size="sm" />
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
        <Card title="Nouveau justificatif" subtitle="Photo (caméra) ou PDF, 5 Mo max" className="xl:col-span-2">
          {justifiables.length === 0 ? (
            <p className="text-sm text-slate-500">
              Aucune absence à justifier pour le moment.
            </p>
          ) : (
            <form className="space-y-3" onSubmit={soumettre}>
              <div>
                <label htmlFor="seance" className="mb-1 block text-xs font-medium text-slate-600">
                  Séance concernée
                </label>
                <select
                  id="seance"
                  value={recordId}
                  onChange={(event) => setRecordId(event.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
                >
                  {justifiables.map((absence) => (
                    <option key={absence.record_id} value={absence.record_id}>
                      {absence.session_date} — {absence.module_label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="motif" className="mb-1 block text-xs font-medium text-slate-600">
                  Motif
                </label>
                <textarea
                  id="motif"
                  rows={3}
                  required
                  value={motif}
                  onChange={(event) => setMotif(event.target.value)}
                  placeholder="Décrivez brièvement la raison de l'absence…"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
                />
              </div>

              <div>
                <span className="mb-1 block text-xs font-medium text-slate-600">Pièce jointe (photo ou PDF)</span>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <Button
                    type="button"
                    variant="secondary"
                    className="flex-1"
                    onClick={onPrendrePhoto}
                    loading={cameraBusy}
                    leftIcon={<Camera aria-hidden="true" className="size-4" />}
                  >
                    Prendre une photo
                  </Button>
                  <label
                    htmlFor="piece-jointe"
                    className="inline-flex h-10 flex-1 cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 text-xs text-slate-600 transition hover:border-brand-300 hover:bg-brand-50/40"
                  >
                    <Paperclip aria-hidden="true" className="size-4" />
                    Choisir un fichier
                  </label>
                </div>
                <input
                  id="piece-jointe"
                  type="file"
                  accept="application/pdf,image/*"
                  className="sr-only"
                  onChange={(event) => setFichier(event.target.files?.[0] ?? null)}
                />
                {/* Fallback input for camera capture on plain mobile web browsers */}
                <input
                  id="piece-jointe-camera"
                  type="file"
                  accept="image/*"
                  capture="environment"
                  className="sr-only"
                  onChange={(event) => setFichier(event.target.files?.[0] ?? null)}
                />
                {fichier ? (
                  <p className="mt-2 truncate text-xs text-slate-600">
                    Fichier sélectionné : <span className="font-medium">{fichier.name}</span>
                  </p>
                ) : null}
              </div>

              <Button
                type="submit"
                fullWidth
                loading={envoi}
                leftIcon={<Send aria-hidden="true" className="size-4" />}
              >
                Envoyer le justificatif
              </Button>
            </form>
          )}
        </Card>

        <Card title="Historique" subtitle="Vos absences" className="xl:col-span-3" padded={false}>
          <div className="p-3 sm:p-4">
            <DataTable
              columns={colonnes}
              rows={absences}
              rowKey="record_id"
              loading={chargement}
              caption="Historique des absences"
              emptyMessage="Aucune absence enregistrée."
            />
          </div>
        </Card>
      </div>

      <Card
        title="Chronologie du dossier"
        subtitle="Absence enregistrée → Justificatif déposé → Décision N1"
        className="mt-4"
      >
        {absences.length === 0 ? (
          <p className="text-sm text-slate-500">Aucune absence enregistrée.</p>
        ) : (
          <ul className="space-y-4">
            {absences.map((absence) => (
              <li key={absence.record_id}>
                <p className="mb-2 text-xs font-semibold text-ink">
                  {absence.session_date} — {absence.module_label}
                </p>
                <ol className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {(absence.timeline ?? []).map((etape) => (
                    <li
                      key={etape.etape}
                      className="rounded-lg border border-hairline bg-canvas px-3 py-2"
                    >
                      <span className="flex items-center gap-1.5">
                        <span
                          aria-hidden="true"
                          className={`size-2 rounded-full ${etapeTone(etape)}`}
                        />
                        <span className="text-[11px] font-semibold text-ink">
                          {etape.libelle}
                        </span>
                      </span>
                      <span className="mt-1 block text-[11px] text-slate-500">
                        {etape.fait ? formatDateHeure(etape.horodatage) : "En attente"}
                      </span>
                      {etape.acteur ? (
                        <span className="mt-0.5 block truncate text-[11px] text-slate-400">
                          {etape.acteur}
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ol>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
