import { useCallback, useEffect, useState } from "react";

import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { formatDate } from "../components/ScheduleUi";

const KINDS = [
  ["HOLIDAY", "Jour ferie"],
  ["VACATION", "Vacances"],
  ["RAMADAN", "Periode de Ramadan"],
  ["EXAM", "Periode d'examens"],
  ["OTHER", "Autre periode"],
];

const KIND_LABEL = Object.fromEntries(KINDS);

/**
 * CDC M1 : calendrier academique (jours feries, vacances, Ramadan).
 * Les periodes bloquantes interdisent la creation de seances et sont sautees
 * lors de la generation d'une serie hebdomadaire (regle appliquee cote serveur).
 */
export default function CalendarPanel({ canWrite = true }) {
  const [years, setYears] = useState([]);
  const [yearId, setYearId] = useState("");
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [form, setForm] = useState({
    kind: "HOLIDAY",
    label: "",
    start_date: "",
    end_date: "",
    blocks_sessions: true,
  });

  useEffect(() => {
    (async () => {
      try {
        const list = await scheduleApi.academicYears();
        setYears(list);
        const current = list.find((item) => item.is_current) ?? list[0];
        if (current) setYearId(String(current.id));
      } catch (err) {
        setError(err.message);
      }
    })();
  }, []);

  const load = useCallback(async () => {
    if (!yearId) return;
    setLoading(true);
    setError(null);
    try {
      setEntries(await scheduleApi.calendar({ academic_year: yearId }));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [yearId]);

  useEffect(() => {
    load();
  }, [load]);

  async function create(event) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await scheduleApi.createCalendarEntry({
        ...form,
        academic_year: Number(yearId),
        end_date: form.end_date || form.start_date,
      });
      setNotice("Periode ajoutee au calendrier academique.");
      setForm({ kind: "HOLIDAY", label: "", start_date: "", end_date: "", blocks_sessions: true });
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function remove(id) {
    setError(null);
    try {
      await scheduleApi.deleteCalendarEntry(id);
      setNotice("Periode supprimee du calendrier.");
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="card flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Calendrier academique</h2>
        <label className="field">
          <span className="sr-only">Annee academique</span>
          <select value={yearId} onChange={(event) => setYearId(event.target.value)}>
            {years.map((year) => (
              <option key={year.id} value={year.id}>
                {year.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {notice ? <p className="text-sm text-emerald-700">{notice}</p> : null}

      {loading ? (
        <p className="text-sm text-slate-500">Chargement...</p>
      ) : entries.length === 0 ? (
        <EmptyState
          title="Aucune periode"
          description="Ajoutez les jours feries, vacances et la periode de Ramadan pour cette annee."
        />
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Periode</th>
                <th>Type</th>
                <th>Du</th>
                <th>Au</th>
                <th>Seances</th>
                {canWrite ? <th>Actions</th> : null}
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id}>
                  <td>{entry.label}</td>
                  <td>{KIND_LABEL[entry.kind] || entry.kind}</td>
                  <td>{formatDate(entry.start_date)}</td>
                  <td>{formatDate(entry.end_date)}</td>
                  <td>{entry.blocks_sessions ? "Interdites" : "Autorisees"}</td>
                  {canWrite ? (
                    <td>
                      <button type="button" className="btn-danger btn-small" onClick={() => remove(entry.id)}>
                        Supprimer
                      </button>
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {canWrite ? (
        <form className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5" onSubmit={create}>
          <label className="field">
            Type
            <select
              value={form.kind}
              onChange={(event) => {
                const kind = event.target.value;
                setForm({ ...form, kind, blocks_sessions: kind === "HOLIDAY" || kind === "VACATION" });
              }}
            >
              {KINDS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Libelle
            <input
              required
              maxLength={120}
              value={form.label}
              onChange={(event) => setForm({ ...form, label: event.target.value })}
            />
          </label>
          <label className="field">
            Du
            <input
              type="date"
              required
              value={form.start_date}
              onChange={(event) => setForm({ ...form, start_date: event.target.value })}
            />
          </label>
          <label className="field">
            Au
            <input
              type="date"
              value={form.end_date}
              onChange={(event) => setForm({ ...form, end_date: event.target.value })}
            />
          </label>
          <div className="flex flex-col justify-end gap-1">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.blocks_sessions}
                onChange={(event) => setForm({ ...form, blocks_sessions: event.target.checked })}
              />
              Interdit les seances
            </label>
            <button type="submit" className="btn-primary btn-small" disabled={!yearId}>
              Ajouter
            </button>
          </div>
        </form>
      ) : null}
      <p className="text-xs text-slate-500">
        Semaine universitaire : dimanche a jeudi. Les vendredis, samedis et periodes bloquantes
        sont refuses a la creation et sautes dans les series hebdomadaires.
      </p>
    </div>
  );
}