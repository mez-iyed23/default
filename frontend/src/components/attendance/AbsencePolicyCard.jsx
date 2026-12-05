import { useCallback, useEffect, useState } from "react";
import { Save } from "lucide-react";

import { Alert, Button, Card } from "../../design_system";
import {
  lirePolitiqueAbsences,
  majPolitiqueAbsences,
} from "../../services/attendanceApi";

/**
 * RG-11 / RG-12 : réglage N1 du comptage des absences d'un module.
 * Par défaut le module compte, les CM ne comptent pas et le seuil vaut 5
 * (avertissement à la 5e absence comptée, alerte au-delà).
 */
export default function AbsencePolicyCard({ moduleId, moduleLabel, onSaved }) {
  const [politique, setPolitique] = useState(null);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  const charger = useCallback(async () => {
    setErreur(null);
    setMessage(null);
    try {
      setPolitique(await lirePolitiqueAbsences(moduleId));
    } catch (error) {
      setErreur(error?.message ?? "Réglage indisponible.");
    }
  }, [moduleId]);

  useEffect(() => {
    if (moduleId) charger();
    else setPolitique(null);
  }, [moduleId, charger]);

  async function enregistrer(event) {
    event.preventDefault();
    setEnvoi(true);
    setErreur(null);
    setMessage(null);
    try {
      const donnees = await majPolitiqueAbsences(moduleId, {
        counts_toward_threshold: Boolean(politique.counts_toward_threshold),
        cm_counted: Boolean(politique.cm_counted),
        threshold: Number(politique.threshold),
      });
      setPolitique(donnees);
      setMessage("Réglage enregistré : les compteurs et alertes ont été recalculés.");
      onSaved?.();
    } catch (error) {
      setErreur(error?.message ?? "Enregistrement refusé.");
    } finally {
      setEnvoi(false);
    }
  }

  if (!moduleId) return null;

  return (
    <Card
      title="Comptage des absences"
      subtitle={moduleLabel ? `${moduleLabel} — réglage département (N1)` : "Réglage département (N1)"}
      className="mb-4"
    >
      {erreur ? (
        <Alert tone="error" title="Réglage refusé" className="mb-3">
          {erreur}
        </Alert>
      ) : null}
      {message ? (
        <Alert tone="success" title="Réglage appliqué" className="mb-3">
          {message}
        </Alert>
      ) : null}

      {politique ? (
        <form className="grid grid-cols-1 gap-3 sm:grid-cols-3" onSubmit={enregistrer}>
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(politique.counts_toward_threshold)}
              onChange={(e) =>
                setPolitique((p) => ({ ...p, counts_toward_threshold: e.target.checked }))
              }
              className="mt-0.5 size-4 rounded border-hairline"
            />
            <span>
              Ce module compte dans le seuil d&apos;absences
              <span className="block text-xs text-slate-500">
                Décoché : aucune alerte de seuil sur ce module.
              </span>
            </span>
          </label>

          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(politique.cm_counted)}
              onChange={(e) => setPolitique((p) => ({ ...p, cm_counted: e.target.checked }))}
              className="mt-0.5 size-4 rounded border-hairline"
            />
            <span>
              Compter les absences en CM
              <span className="block text-xs text-slate-500">
                Par défaut les cours magistraux ne comptent pas (RG-11).
              </span>
            </span>
          </label>

          <label className="block">
            <span className="text-xs font-medium text-slate-600">Seuil d&apos;absences</span>
            <input
              type="number"
              min={1}
              max={100}
              required
              value={politique.threshold}
              onChange={(e) => setPolitique((p) => ({ ...p, threshold: e.target.value }))}
              className="mt-1 h-9 w-full rounded-lg border border-hairline px-3 text-sm"
            />
            <span className="mt-1 block text-xs text-slate-500">
              Avertissement à la {politique.threshold}
              <sup>e</sup> absence comptée, alerte au-delà.
            </span>
          </label>

          <div className="sm:col-span-3">
            <Button
              type="submit"
              size="sm"
              loading={envoi}
              leftIcon={<Save aria-hidden="true" className="size-4" />}
            >
              Enregistrer le réglage
            </Button>
          </div>
        </form>
      ) : (
        <p className="text-sm text-slate-500">Chargement du réglage…</p>
      )}
    </Card>
  );
}