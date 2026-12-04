import { useState } from "react";
import { ScanLine, Send } from "lucide-react";

import PageHeader from "../../components/ui/PageHeader";
import { Alert, Button, Card } from "../../design_system";
import { useAuth } from "../../context/AuthContext";
import { scannerQr } from "../../services/attendanceApi";

export default function AttendanceScanPage() {
  const { isDemo } = useAuth();
  const [token, setToken] = useState("");
  const [resultat, setResultat] = useState(null);
  const [erreur, setErreur] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  async function soumettre(event) {
    event.preventDefault();
    setErreur(null);
    setResultat(null);
    setEnvoi(true);
    try {
      setResultat(await scannerQr(token.trim()));
      setToken("");
    } catch (error) {
      setErreur(
        error?.status === 403
          ? "Votre rôle ne permet pas le pointage étudiant."
          : (error?.message ?? "Pointage refusé."),
      );
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="M2 · Présences"
        title="Scanner un QR de présence"
        description="Saisissez le jeton affiché par l'enseignant pendant la séance pour être marqué présent."
      />

      {erreur ? (
        <Alert tone="error" title="Pointage refusé" className="mb-4">
          {erreur}
          {isDemo ? " Démarrez le backend Django pour un pointage réel." : ""}
        </Alert>
      ) : null}

      {resultat ? (
        <Alert tone="success" title="Présence enregistrée" className="mb-4">
          {resultat.module_label ?? resultat.detail ?? "Votre présence a été enregistrée."}
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" padded={false}>
          <div className="flex flex-col items-center gap-4 px-4 py-10">
            <span className="grid size-40 place-items-center rounded-3xl bg-brand-50 text-brand-600 sm:size-48">
              <ScanLine aria-hidden="true" className="size-20" />
            </span>
            <p className="max-w-sm text-center text-sm text-slate-500">
              Collez le jeton du QR affiché par l'enseignant. Le serveur vérifie
              qu'il est actif et que vous êtes inscrit au groupe.
            </p>
            <form className="flex w-full max-w-md flex-col gap-2 sm:flex-row" onSubmit={soumettre}>
              <label htmlFor="code-seance" className="sr-only">
                Jeton du QR
              </label>
              <input
                id="code-seance"
                name="code"
                required
                value={token}
                onChange={(event) => setToken(event.target.value)}
                placeholder="Jeton affiché par l'enseignant"
                className="h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 font-mono text-sm shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none"
              />
              <Button
                type="submit"
                loading={envoi}
                leftIcon={<Send aria-hidden="true" className="size-4" />}
              >
                Valider
              </Button>
            </form>
          </div>
        </Card>

        <Card title="Ma dernière présence">
          <p className="text-sm text-slate-600">
            L'historique de vos absences et justificatifs est disponible dans
            « Mes justifications ».
          </p>
          <Alert tone="info" title="Justificatif" className="mt-4">
            Une absence peut être justifiée depuis « Mes justifications ».
          </Alert>
        </Card>
      </div>
    </>
  );
}
