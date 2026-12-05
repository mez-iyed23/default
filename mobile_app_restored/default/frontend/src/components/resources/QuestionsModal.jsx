import { useCallback, useEffect, useState } from "react";
import { Loader2, MessageCircle, Send } from "lucide-react";

import { Alert, Button, Modal, StatusBadge } from "../../design_system";
import {
  listerQuestions,
  poserQuestion,
  repondreQuestion,
} from "../../services/resourcesApi";
import { formatDateHeure, peutGererRessources } from "./format";

const CHAMP =
  "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 shadow-xs focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 focus:outline-none";

/**
 * Forum de questions/réponses du module (R-06).
 *
 * - tout utilisateur autorisé sur le module peut poser une question ;
 * - seul l'enseignant (A2) répond depuis cette interface ;
 * - le statut « Résolu » / « En attente » utilise la pastille partagée.
 */
export default function QuestionsModal({
  open,
  ressource,
  moduleId,
  activeRole,
  user,
  onClose,
}) {
  const [fils, setFils] = useState([]);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState(null);
  const [message, setMessage] = useState(null);
  const [question, setQuestion] = useState({ titre: "", contenu: "" });
  const [reponses, setReponses] = useState({});
  const [envoi, setEnvoi] = useState(false);
  const [reponseEnCours, setReponseEnCours] = useState(null);

  const enseignant = peutGererRessources(activeRole);

  const charger = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      setFils(
        await listerQuestions({ ressourceId: ressource?.id, moduleId }),
      );
    } catch (error) {
      setErreur(error?.message ?? "Questions indisponibles.");
    } finally {
      setChargement(false);
    }
  }, [moduleId, ressource?.id]);

  useEffect(() => {
    if (!open) {
      setFils([]);
      setQuestion({ titre: "", contenu: "" });
      setReponses({});
      setErreur(null);
      setMessage(null);
      return;
    }
    charger();
  }, [open, charger]);

  async function soumettreQuestion(event) {
    event.preventDefault();
    setErreur(null);
    setMessage(null);

    if (!question.titre.trim() || !question.contenu.trim()) {
      setErreur("Le titre et le contenu de la question sont obligatoires.");
      return;
    }

    setEnvoi(true);
    try {
      await poserQuestion({
        ressourceId: ressource?.id,
        moduleId,
        titre: question.titre,
        contenu: question.contenu,
        auteur: { nom: user?.full_name ?? "vous", role: activeRole },
      });
      setQuestion({ titre: "", contenu: "" });
      setMessage("Question publiée dans le forum du module.");
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Publication de la question impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  async function soumettreReponse(fil) {
    const contenu = (reponses[fil.id] ?? "").trim();
    if (!contenu) {
      setErreur("La réponse ne peut pas être vide.");
      return;
    }

    setReponseEnCours(fil.id);
    setErreur(null);
    try {
      await repondreQuestion({
        questionId: fil.id,
        contenu,
        auteur: { nom: user?.full_name ?? "enseignant.demo", role: activeRole },
      });
      setReponses((courant) => ({ ...courant, [fil.id]: "" }));
      await charger();
    } catch (error) {
      setErreur(error?.message ?? "Réponse impossible.");
    } finally {
      setReponseEnCours(null);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title="Questions & réponses"
      description={
        ressource
          ? `${ressource.titre} — forum du module`
          : "Forum du module"
      }
      footer={
        <Button variant="secondary" onClick={onClose}>
          Fermer
        </Button>
      }
    >
      {erreur ? (
        <Alert tone="error" className="mb-3" title="Action impossible">
          {erreur}
        </Alert>
      ) : null}
      {message ? (
        <Alert
          tone="success"
          className="mb-3"
          onDismiss={() => setMessage(null)}
        >
          {message}
        </Alert>
      ) : null}

      <form
        onSubmit={soumettreQuestion}
        className="rounded-xl border border-slate-200 bg-slate-50/70 p-3"
      >
        <p className="flex items-center gap-1.5 text-sm font-semibold text-slate-800">
          <MessageCircle aria-hidden="true" className="size-4 text-brand-600" />
          Poser une question
        </p>
        <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
          <input
            value={question.titre}
            onChange={(event) =>
              setQuestion((courant) => ({ ...courant, titre: event.target.value }))
            }
            maxLength={255}
            placeholder="Titre de la question"
            aria-label="Titre de la question"
            className={CHAMP}
          />
          <input
            value={question.contenu}
            onChange={(event) =>
              setQuestion((courant) => ({ ...courant, contenu: event.target.value }))
            }
            placeholder="Votre question…"
            aria-label="Contenu de la question"
            className={CHAMP}
          />
        </div>
        <div className="mt-2 flex justify-end">
          <Button
            type="submit"
            size="sm"
            loading={envoi}
            leftIcon={<Send aria-hidden="true" className="size-4" />}
          >
            Publier
          </Button>
        </div>
      </form>

      <div className="mt-4">
        {chargement ? (
          <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
            <Loader2 aria-hidden="true" className="size-5 animate-spin" />
            Chargement des questions…
          </div>
        ) : fils.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 px-3 py-8 text-center text-sm text-slate-500">
            Aucune question pour le moment. Soyez le premier à en poser une.
          </p>
        ) : (
          <ul className="space-y-3">
            {fils.map((fil) => (
              <li
                key={fil.id}
                className="rounded-xl border border-slate-200 p-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900">{fil.titre}</p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      {fil.auteur_nom ?? "—"}
                      {fil.auteur_role ? ` (${fil.auteur_role})` : ""} ·{" "}
                      {formatDateHeure(fil.created_at)}
                    </p>
                  </div>
                  <StatusBadge
                    status={fil.est_resolu ? "Résolu" : "En attente"}
                    size="sm"
                  />
                </div>

                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {fil.contenu}
                </p>

                {fil.reponses?.length ? (
                  <ul className="mt-2 space-y-2">
                    {fil.reponses.map((reponse) => (
                      <li
                        key={reponse.id}
                        className={[
                          "rounded-lg border px-2.5 py-2 text-sm",
                          reponse.est_reponse_enseignant
                            ? "border-brand-100 bg-brand-50/60 text-slate-700"
                            : "border-slate-200 bg-slate-50 text-slate-700",
                        ].join(" ")}
                      >
                        <p className="text-[11px] font-medium text-slate-600">
                          {reponse.auteur_nom ?? "—"}
                          {reponse.auteur_role ? ` (${reponse.auteur_role})` : ""} ·{" "}
                          {formatDateHeure(reponse.created_at)}
                        </p>
                        <p className="mt-1 leading-relaxed">{reponse.contenu}</p>
                      </li>
                    ))}
                  </ul>
                ) : null}

                {enseignant && !fil.est_resolu ? (
                  <div className="mt-2">
                    <label className="block">
                      <span className="sr-only">
                        Répondre à « {fil.titre} »
                      </span>
                      <textarea
                        value={reponses[fil.id] ?? ""}
                        onChange={(event) =>
                          setReponses((courant) => ({
                            ...courant,
                            [fil.id]: event.target.value,
                          }))
                        }
                        rows={2}
                        placeholder="Réponse de l'enseignant…"
                        className={CHAMP}
                      />
                    </label>
                    <div className="mt-1.5 flex justify-end">
                      <Button
                        size="sm"
                        variant="secondary"
                        loading={reponseEnCours === fil.id}
                        onClick={() => soumettreReponse(fil)}
                        leftIcon={<Send aria-hidden="true" className="size-4" />}
                      >
                        Répondre
                      </Button>
                    </div>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}
