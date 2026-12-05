import { useCallback, useEffect, useMemo, useState } from "react";

import { EmptyState, ErrorBanner } from "../attendance/components/Feedback";
import { useAuth } from "../context/AuthContext";
import { Notice, formatDate } from "../schedule/components/ScheduleUi";
import chargesApi from "./services/api";

const WEEKDAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"];
const TIME_SLOTS = [
  ["08:00", "09:30"],
  ["09:40", "11:10"],
  ["11:20", "12:50"],
  ["13:00", "14:30"],
  ["14:40", "16:10"],
  ["16:20", "17:50"],
];
const RAMADAN_SLOTS = [
  ["08:00", "09:15"],
  ["09:25", "10:40"],
  ["10:50", "12:05"],
  ["12:15", "13:30"],
  ["13:40", "14:55"],
  ["15:05", "16:20"],
];

const SLOT_OPTIONS = WEEKDAYS.flatMap((day) =>
  [...TIME_SLOTS, ...RAMADAN_SLOTS].map(([start, end]) => `${day} ${start}-${end}`),
);

const CAMPAIGN_STATUS = {
  DRAFT: ["Brouillon", "bg-slate-100 text-slate-700"],
  OPEN: ["Ouverte", "bg-emerald-100 text-emerald-800"],
  CLOSED: ["Fermee", "bg-rose-100 text-rose-800"],
};

const LOAD_STATUS = {
  OVERLOAD: ["Surcharge", "bg-rose-100 text-rose-800"],
  UNDERLOAD: ["Sous-charge", "bg-amber-100 text-amber-800"],
  BALANCED: ["Equilibree", "bg-emerald-100 text-emerald-800"],
};

const PROPOSAL_STATUS = {
  PROPOSED: ["Proposee", "bg-sky-100 text-sky-800"],
  CONFIRMED: ["Confirmee", "bg-emerald-100 text-emerald-800"],
  REJECTED: ["Rejetee", "bg-rose-100 text-rose-800"],
};

function Badge({ map, value, fallback }) {
  const [text, style] = map[value] || [fallback || value, "bg-slate-100 text-slate-700"];
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${style}`}>{text}</span>;
}

const toIso = (local) => (local ? new Date(local).toISOString() : "");

const moduleLabel = (item) =>
  `${item.full_code || item.code} - ${item.name}${item.department_name ? ` (${item.department_name})` : ""}`;

/* ------------------------------------------------------------------ */
/* Fiche de voeux (A2)                                                 */
/* ------------------------------------------------------------------ */
function WishSheet({ campaign, modules, onSaved }) {
  const [sheet, setSheet] = useState(null);
  const [choices, setChoices] = useState([]);
  const [preferred, setPreferred] = useState([]);
  const [unavailable, setUnavailable] = useState([]);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const data = await chargesApi.mySheet(campaign.id);
      setSheet(data);
      setChoices(
        (data.choices || []).map((item) => ({
          module: String(item.module),
          rank: item.rank,
          session_type: item.session_type,
          weekly_sessions: item.weekly_sessions,
        })),
      );
      setPreferred(data.preferred_slots || []);
      setUnavailable(data.unavailable_slots || []);
    } catch (err) {
      setError(err.message);
    }
  }, [campaign.id]);

  useEffect(() => {
    load();
  }, [load]);

  const closed = campaign.status !== "OPEN";

  const addChoice = () => {
    setChoices((current) => [
      ...current,
      { module: "", rank: current.length + 1, session_type: "CM", weekly_sessions: 1 },
    ]);
  };

  const removeChoice = (index) => {
    setChoices((current) =>
      current.filter((_, position) => position !== index).map((item, position) => ({ ...item, rank: position + 1 })),
    );
  };

  const updateChoice = (index, patch) => {
    setChoices((current) =>
      current.map((item, position) => (position === index ? { ...item, ...patch } : item)),
    );
  };

  const submit = async (submitFlag) => {
    setError(null);
    setNotice(null);
    if (submitFlag && choices.length < 3) {
      setError("Une fiche soumise doit contenir au moins 3 voeux classes.");
      return;
    }
    if (choices.some((item) => !item.module)) {
      setError("Choisissez un module pour chaque voeu.");
      return;
    }
    setBusy(true);
    try {
      await chargesApi.saveWishes(campaign.id, {
        choices: choices.map((item) => ({
          module: Number(item.module),
          rank: Number(item.rank),
          session_type: item.session_type,
          weekly_sessions: Number(item.weekly_sessions),
        })),
        preferred_slots: preferred,
        unavailable_slots: unavailable,
        submit: submitFlag,
      });
      setNotice(submitFlag ? "Fiche de voeux soumise." : "Brouillon enregistre.");
      await load();
      onSaved?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const selectedList = (event) => Array.from(event.target.selectedOptions, (option) => option.value);

  return (
    <div className="card flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">Ma fiche de voeux - {campaign.title}</h2>
          <p className="text-xs text-slate-500">
            Cloture le {formatDate(campaign.closes_at)} - etat :{" "}
            {sheet?.status ? <Badge map={{ SUBMITTED: ["Soumise", "bg-emerald-100 text-emerald-800"], DRAFT: ["Brouillon", "bg-slate-100 text-slate-700"] }} value={sheet.status} /> : "non commencee"}
          </p>
        </div>
        <Badge map={CAMPAIGN_STATUS} value={campaign.status} />
      </div>

      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <p className="text-sm text-slate-600">
        Classez au moins 3 voeux. Vous pouvez modifier la fiche jusqu'a la cloture de la campagne.
      </p>

      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Rang</th>
              <th>Module</th>
              <th>Type</th>
              <th>Seances / semaine</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {choices.map((item, index) => (
              <tr key={index}>
                <td>{item.rank}</td>
                <td>
                  <select
                    aria-label={`Module du voeu ${item.rank}`}
                    value={item.module}
                    onChange={(event) => updateChoice(index, { module: event.target.value })}
                    disabled={closed}
                    required
                  >
                    <option value="">- choisir -</option>
                    {modules.map((module) => (
                      <option key={module.id} value={module.id}>
                        {moduleLabel(module)}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <select
                    aria-label={`Type du voeu ${item.rank}`}
                    value={item.session_type}
                    onChange={(event) => updateChoice(index, { session_type: event.target.value })}
                    disabled={closed}
                  >
                    <option value="CM">CM</option>
                    <option value="TD">TD</option>
                    <option value="TP">TP</option>
                  </select>
                </td>
                <td>
                  <input
                    aria-label={`Seances hebdomadaires du voeu ${item.rank}`}
                    type="number"
                    min="1"
                    max="10"
                    value={item.weekly_sessions}
                    onChange={(event) => updateChoice(index, { weekly_sessions: event.target.value })}
                    disabled={closed}
                    style={{ width: "5rem" }}
                  />
                </td>
                <td>
                  <button
                    type="button"
                    className="btn-secondary btn-small"
                    onClick={() => removeChoice(index)}
                    disabled={closed}
                  >
                    Retirer
                  </button>
                </td>
              </tr>
            ))}
            {!choices.length ? (
              <tr>
                <td colSpan="5" className="text-sm text-slate-500">
                  Aucun voeu enregistre pour le moment.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-secondary btn-small" onClick={addChoice} disabled={closed}>
          Ajouter un voeu
        </button>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <label className="field">
          Creneaux preferes
          <select
            multiple
            size="6"
            value={preferred}
            onChange={(event) => setPreferred(selectedList(event))}
            disabled={closed}
          >
            {SLOT_OPTIONS.map((slot) => (
              <option key={slot} value={slot}>
                {slot}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Creneaux indisponibles
          <select
            multiple
            size="6"
            value={unavailable}
            onChange={(event) => setUnavailable(selectedList(event))}
            disabled={closed}
          >
            {SLOT_OPTIONS.map((slot) => (
              <option key={slot} value={slot}>
                {slot}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-secondary" onClick={() => submit(false)} disabled={busy || closed}>
          Enregistrer le brouillon
        </button>
        <button type="button" className="btn-primary" onClick={() => submit(true)} disabled={busy || closed}>
          Soumettre la fiche
        </button>
        {closed ? <p className="text-sm text-rose-700">Campagne fermee : la fiche n'est plus modifiable.</p> : null}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Propositions et affectation                                         */
/* ------------------------------------------------------------------ */
function ProposalBoard({ campaign, candidates, modules, onChanged }) {
  const [proposals, setProposals] = useState([]);
  const [selected, setSelected] = useState([]);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [direct, setDirect] = useState({ module: "", session_type: "CM", weekly_sessions: 1, teacher: "" });

  const load = useCallback(async () => {
    setError(null);
    try {
      setProposals(await chargesApi.proposals(campaign.id));
    } catch (err) {
      setError(err.message);
    }
  }, [campaign.id]);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (action, message) => {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      await action();
      setNotice(message);
      await load();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const adjust = (proposal, patch) => {
    run(() => chargesApi.adjustProposal(proposal.id, patch), "Proposition ajustee.");
  };

  const confirmSelection = () => run(() => chargesApi.confirm(campaign.id, selected), "Propositions confirmees et affectations creees.");

  const submitDirect = (event) => {
    event.preventDefault();
    if (!direct.module || !direct.teacher) {
      setError("Module et enseignant sont obligatoires.");
      return;
    }
    run(
      () =>
        chargesApi.assign(campaign.id, {
          module: Number(direct.module),
          session_type: direct.session_type,
          weekly_sessions: Number(direct.weekly_sessions),
          teacher: Number(direct.teacher),
        }),
      "Affectation directe enregistree.",
    ).then(() => setDirect({ module: "", session_type: "CM", weekly_sessions: 1, teacher: "" }));
  };

  const toggle = (id) => {
    setSelected((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  };

  return (
    <div className="card flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Propositions d'affectation ({proposals.length})</h2>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="btn-secondary btn-small"
            onClick={() => run(() => chargesApi.generate(campaign.id), "Propositions generees a partir des voeux.")}
            disabled={busy}
          >
            Generer les propositions
          </button>
          <button
            type="button"
            className="btn-primary btn-small"
            onClick={confirmSelection}
            disabled={busy || !selected.length}
          >
            Confirmer la selection ({selected.length})
          </button>
          <button
            type="button"
            className="btn-secondary btn-small"
            onClick={() => run(() => chargesApi.confirm(campaign.id, []), "Toutes les propositions ont ete confirmees.")}
            disabled={busy}
          >
            Tout confirmer
          </button>
        </div>
      </div>

      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      {!proposals.length ? (
        <EmptyState
          title="Aucune proposition"
          description="Ajoutez des besoins puis lancez la generation a partir des voeux soumis."
        />
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th aria-label="Selection" />
                <th>Module</th>
                <th>Type</th>
                <th>Enseignant</th>
                <th>Seances</th>
                <th>Source</th>
                <th>Etat</th>
                <th>Ajuster</th>
              </tr>
            </thead>
            <tbody>
              {proposals.map((proposal) => {
                const editable = proposal.status === "PROPOSED";
                return (
                  <tr key={proposal.id}>
                    <td>
                      <input
                        type="checkbox"
                        aria-label={`Selectionner ${proposal.module_name}`}
                        checked={selected.includes(proposal.id)}
                        onChange={() => toggle(proposal.id)}
                        disabled={!editable}
                      />
                    </td>
                    <td>
                      {proposal.module_code} - {proposal.module_name}
                    </td>
                    <td>{proposal.session_type}</td>
                    <td>{proposal.teacher_name}</td>
                    <td>{proposal.weekly_sessions}</td>
                    <td className="text-xs">{proposal.source_label}</td>
                    <td>
                      <Badge map={PROPOSAL_STATUS} value={proposal.status} />
                    </td>
                    <td>
                      {editable ? (
                        <div className="flex flex-wrap items-center gap-1">
                          <select
                            aria-label={`Enseignant pour ${proposal.module_name}`}
                            defaultValue={String(proposal.teacher)}
                            onChange={(event) => adjust(proposal, { teacher: Number(event.target.value) })}
                            disabled={busy}
                          >
                            {candidates.map((teacher) => (
                              <option key={teacher.id} value={teacher.id}>
                                {teacher.name}
                                {teacher.is_vacataire ? " (vacataire)" : ""}
                              </option>
                            ))}
                          </select>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-500">-</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <form onSubmit={submitDirect} className="flex flex-col gap-2 border-t border-slate-200 pt-3">
        <h3 className="text-sm font-semibold">Affectation directe (vacataire, RG-22)</h3>
        <div className="flex flex-wrap items-end gap-2">
          <label className="field">
            Module
            <select value={direct.module} onChange={(event) => setDirect({ ...direct, module: event.target.value })} required>
              <option value="">- choisir -</option>
              {modules.map((module) => (
                <option key={module.id} value={module.id}>
                  {moduleLabel(module)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Type
            <select
              value={direct.session_type}
              onChange={(event) => setDirect({ ...direct, session_type: event.target.value })}
            >
              <option value="CM">CM</option>
              <option value="TD">TD</option>
              <option value="TP">TP</option>
            </select>
          </label>
          <label className="field">
            Seances
            <input
              type="number"
              min="1"
              max="10"
              value={direct.weekly_sessions}
              onChange={(event) => setDirect({ ...direct, weekly_sessions: event.target.value })}
              style={{ width: "5rem" }}
            />
          </label>
          <label className="field">
            Enseignant
            <select value={direct.teacher} onChange={(event) => setDirect({ ...direct, teacher: event.target.value })} required>
              <option value="">- choisir -</option>
              {candidates.map((teacher) => (
                <option key={teacher.id} value={teacher.id}>
                  {teacher.name}
                  {teacher.is_vacataire ? " (vacataire)" : ""}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="btn-secondary" disabled={busy}>
            Affecter directement
          </button>
        </div>
      </form>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* TB-03                                                               */
/* ------------------------------------------------------------------ */
function Dashboard({ campaign }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setData(null);
    setError(null);
    chargesApi
      .dashboard(campaign.id)
      .then(setData)
      .catch((err) => setError(err.message));
  }, [campaign.id]);

  if (error) return <ErrorBanner message={error} />;
  if (!data) return <p className="text-sm text-slate-500">Chargement du tableau de bord...</p>;

  return (
    <div className="card flex flex-col gap-3">
      <h2 className="text-lg font-semibold">Tableau de bord des charges (TB-03)</h2>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        {[
          ["Enseignants", data.teacher_count],
          ["Fiches soumises", data.submitted_count],
          ["En attente", data.pending_count],
          ["Besoins couverts", `${data.covered_count} / ${data.needs_count}`],
        ].map(([label, value]) => (
          <div key={label} className="rounded-lg border border-slate-200 px-3 py-2">
            <p className="text-xs text-slate-500">{label}</p>
            <p className="text-lg font-semibold">{value}</p>
          </div>
        ))}
      </div>

      <h3 className="text-sm font-semibold">Besoins non couverts</h3>
      {!data.uncovered.length ? (
        <p className="text-sm text-slate-600">Tous les besoins sont couverts.</p>
      ) : (
        <ul className="list-disc space-y-1 ps-5 text-sm">
          {data.uncovered.map((need) => (
            <li key={`${need.module_id}-${need.session_type}`}>
              {need.module} - {need.session_type} ({need.weekly_sessions} seance(s))
            </li>
          ))}
        </ul>
      )}

      <h3 className="text-sm font-semibold">Charge par enseignant</h3>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Enseignant</th>
              <th>Grade</th>
              <th>Fiche</th>
              <th>CM</th>
              <th>TD</th>
              <th>TP</th>
              <th>Total</th>
              <th>Reference</th>
              <th>Ecart</th>
              <th>Etat</th>
            </tr>
          </thead>
          <tbody>
            {data.results.map((row) => (
              <tr key={row.teacher_id}>
                <td>
                  {row.teacher}
                  {row.is_vacataire ? " (vacataire)" : ""}
                </td>
                <td className="text-xs">{row.grade}</td>
                <td className="text-xs">{row.wish_submitted ? "Soumise" : "Manquante"}</td>
                <td>{row.CM}</td>
                <td>{row.TD}</td>
                <td>{row.TP}</td>
                <td>{row.total_hours} h</td>
                <td>{row.reference_hours} h</td>
                <td>
                  {row.difference_hours > 0 ? "+" : ""}
                  {row.difference_hours} h
                </td>
                <td>
                  <Badge map={LOAD_STATUS} value={row.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Gestion de campagne (N1/N2/N3)                                      */
/* ------------------------------------------------------------------ */
function CampaignAdmin({ campaign, modules, candidates, onChanged }) {
  const [needs, setNeeds] = useState([]);
  const [sheets, setSheets] = useState(null);
  const [need, setNeed] = useState({ module: "", session_type: "CM", weekly_sessions: 1 });
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [needList, sheetData] = await Promise.all([chargesApi.needs(campaign.id), chargesApi.sheets(campaign.id)]);
      setNeeds(needList);
      setSheets(sheetData);
    } catch (err) {
      setError(err.message);
    }
  }, [campaign.id]);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (action, message) => {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      await action();
      setNotice(message);
      await load();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const submitNeed = (event) => {
    event.preventDefault();
    if (!need.module) {
      setError("Choisissez un module pour le besoin.");
      return;
    }
    run(
      () =>
        chargesApi.addNeed(campaign.id, {
          module: Number(need.module),
          session_type: need.session_type,
          weekly_sessions: Number(need.weekly_sessions),
        }),
      "Besoin ajoute.",
    ).then(() => setNeed({ module: "", session_type: "CM", weekly_sessions: 1 }));
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="card flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Besoins d'enseignement ({needs.length})</h2>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="btn-secondary btn-small"
              onClick={() => run(() => chargesApi.remind(campaign.id), "Rappels envoyes aux enseignants en attente.")}
              disabled={busy || campaign.status !== "OPEN"}
            >
              Rappeler
            </button>
            <button
              type="button"
              className="btn-secondary btn-small"
              onClick={() => run(() => chargesApi.closeCampaign(campaign.id), "Campagne fermee.")}
              disabled={busy || campaign.status !== "OPEN"}
            >
              Fermer la campagne
            </button>
          </div>
        </div>

        <Notice message={notice} onDismiss={() => setNotice(null)} />
        <ErrorBanner message={error} onDismiss={() => setError(null)} />

        {!needs.length ? (
          <p className="text-sm text-slate-600">Aucun besoin declare : ajoutez les modules a attribuer.</p>
        ) : (
          <ul className="flex flex-wrap gap-2 text-sm">
            {needs.map((item) => (
              <li key={item.id} className="rounded-full bg-slate-100 px-3 py-1">
                {item.module_code} - {item.session_type} x{item.weekly_sessions}
              </li>
            ))}
          </ul>
        )}

        <form onSubmit={submitNeed} className="flex flex-wrap items-end gap-2 border-t border-slate-200 pt-3">
          <label className="field">
            Module
            <select value={need.module} onChange={(event) => setNeed({ ...need, module: event.target.value })} required>
              <option value="">- choisir -</option>
              {modules.map((module) => (
                <option key={module.id} value={module.id}>
                  {moduleLabel(module)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Type
            <select value={need.session_type} onChange={(event) => setNeed({ ...need, session_type: event.target.value })}>
              <option value="CM">CM</option>
              <option value="TD">TD</option>
              <option value="TP">TP</option>
            </select>
          </label>
          <label className="field">
            Seances / semaine
            <input
              type="number"
              min="1"
              max="10"
              value={need.weekly_sessions}
              onChange={(event) => setNeed({ ...need, weekly_sessions: event.target.value })}
              style={{ width: "6rem" }}
            />
          </label>
          <button type="submit" className="btn-secondary" disabled={busy}>
            Ajouter le besoin
          </button>
        </form>
      </div>

      <ProposalBoard campaign={campaign} candidates={candidates} modules={modules} onChanged={() => load()} />

      <Dashboard campaign={campaign} />

      <div className="card flex flex-col gap-3">
        <h2 className="text-lg font-semibold">
          Fiches deposees ({sheets?.submitted ?? 0} soumises / {sheets?.count ?? 0})
        </h2>
        {!sheets?.results?.length ? (
          <EmptyState title="Aucune fiche" description="Aucun enseignant n'a encore depose de fiche." />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Enseignant</th>
                  <th>Etat</th>
                  <th>Voeux</th>
                  <th>Creneaux preferes</th>
                  <th>Creneaux indisponibles</th>
                </tr>
              </thead>
              <tbody>
                {sheets.results.map((sheet) => (
                  <tr key={sheet.id}>
                    <td>
                      {sheet.teacher_name}
                      <p className="text-xs text-slate-500">{sheet.teacher_matricule}</p>
                    </td>
                    <td>
                      <Badge
                        map={{
                          SUBMITTED: ["Soumise", "bg-emerald-100 text-emerald-800"],
                          DRAFT: ["Brouillon", "bg-slate-100 text-slate-700"],
                        }}
                        value={sheet.status}
                      />
                    </td>
                    <td className="text-xs">
                      {sheet.choices
                        .slice()
                        .sort((a, b) => a.rank - b.rank)
                        .map((choice) => `${choice.rank}. ${choice.module_code} ${choice.session_type}`)
                        .join(" | ")}
                    </td>
                    <td className="text-xs">{sheet.preferred_slots.join(", ") || "-"}</td>
                    <td className="text-xs">{sheet.unavailable_slots.join(", ") || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */
export default function ChargesPage() {
  const { activeRole, user } = useAuth();
  const isTeacher = activeRole === "A2";
  const isAdmin = ["N1", "N2", "N3"].includes(activeRole) || Boolean(user?.is_superuser);

  const [campaigns, setCampaigns] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [campaign, setCampaign] = useState(null);
  const [modules, setModules] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [years, setYears] = useState([]);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    department: "",
    academic_year: "",
    title: "",
    opens_at: "",
    closes_at: "",
  });

  const loadCampaigns = useCallback(async () => {
    setError(null);
    try {
      const rows = await chargesApi.campaigns(isTeacher ? { mine: 1 } : undefined);
      setCampaigns(rows);
      setSelectedId((current) => current || (rows[0] ? String(rows[0].id) : ""));
    } catch (err) {
      setError(err.message);
    }
  }, [isTeacher]);

  useEffect(() => {
    loadCampaigns();
    chargesApi.modules().then(setModules).catch(() => setModules([]));
    if (isAdmin) {
      chargesApi.departments().then(setDepartments).catch(() => setDepartments([]));
      chargesApi.academicYears().then(setYears).catch(() => setYears([]));
    }
  }, [loadCampaigns, isAdmin]);

  useEffect(() => {
    if (!selectedId) {
      setCampaign(null);
      return;
    }
    setCampaign(null);
    chargesApi
      .campaign(selectedId)
      .then(setCampaign)
      .catch((err) => setError(err.message));
    if (isAdmin) {
      chargesApi.candidates(selectedId).then(setCandidates).catch(() => setCandidates([]));
    }
  }, [selectedId, isAdmin]);

  const activeCampaigns = useMemo(() => campaigns, [campaigns]);

  const create = async (event) => {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (!form.department || !form.academic_year || !form.title || !form.opens_at || !form.closes_at) {
      setError("Tous les champs de la campagne sont obligatoires.");
      return;
    }
    setBusy(true);
    try {
      const created = await chargesApi.createCampaign({
        department: Number(form.department),
        academic_year: Number(form.academic_year),
        title: form.title,
        opens_at: toIso(form.opens_at),
        closes_at: toIso(form.closes_at),
      });
      setNotice("Campagne ouverte : les enseignants sont notifies.");
      setForm({ department: "", academic_year: "", title: "", opens_at: "", closes_at: "" });
      await loadCampaigns();
      setSelectedId(String(created.id));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="flex w-full flex-col gap-4">
      <Notice message={notice} onDismiss={() => setNotice(null)} />
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <div className="card flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Campagne de voeux</h2>
        {!activeCampaigns.length ? (
          <EmptyState
            title="Aucune campagne"
            description={
              isAdmin
                ? "Creez une campagne pour ouvrir la saisie des voeux du departement."
                : "Votre departement n'a pas encore de campagne de voeux."
            }
          />
        ) : (
          <label className="field">
            Campagne
            <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>
              {activeCampaigns.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.title} - {item.department_code} ({item.status_label})
                </option>
              ))}
            </select>
          </label>
        )}
        {campaign ? (
          <p className="text-xs text-slate-500">
            {campaign.department_code} - {campaign.academic_year_label} - du {formatDate(campaign.opens_at)} au{" "}
            {formatDate(campaign.closes_at)} - {campaign.submitted_count}/{campaign.teacher_count} fiche(s) soumise(s).
          </p>
        ) : null}
      </div>

      {isAdmin ? (
        <form onSubmit={create} className="card flex flex-col gap-3">
          <h2 className="text-lg font-semibold">Ouvrir une campagne (N1)</h2>
          <div className="flex flex-wrap items-end gap-2">
            <label className="field">
              Departement
              <select
                value={form.department}
                onChange={(event) => setForm({ ...form, department: event.target.value })}
                required
              >
                <option value="">- choisir -</option>
                {departments.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.code} - {item.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Annee universitaire
              <select
                value={form.academic_year}
                onChange={(event) => setForm({ ...form, academic_year: event.target.value })}
                required
              >
                <option value="">- choisir -</option>
                {years.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.label}
                    {item.is_current ? " (en cours)" : ""}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Titre
              <input
                type="text"
                value={form.title}
                onChange={(event) => setForm({ ...form, title: event.target.value })}
                required
                placeholder="Voeux de charges 2026-2027"
              />
            </label>
            <label className="field">
              Ouverture
              <input
                type="datetime-local"
                value={form.opens_at}
                onChange={(event) => setForm({ ...form, opens_at: event.target.value })}
                required
              />
            </label>
            <label className="field">
              Cloture
              <input
                type="datetime-local"
                value={form.closes_at}
                onChange={(event) => setForm({ ...form, closes_at: event.target.value })}
                required
              />
            </label>
            <button type="submit" className="btn-primary" disabled={busy}>
              Ouvrir la campagne
            </button>
          </div>
        </form>
      ) : null}

      {campaign && isTeacher ? <WishSheet campaign={campaign} modules={modules} onSaved={loadCampaigns} /> : null}

      {campaign && isAdmin ? (
        <CampaignAdmin
          campaign={campaign}
          modules={modules}
          candidates={candidates}
          onChanged={() => {
            loadCampaigns();
            chargesApi.campaign(selectedId).then(setCampaign).catch(() => {});
          }}
        />
      ) : null}
    </section>
  );
}
