import { useCallback, useEffect, useState } from "react";
import attendanceApi, { authApi } from "../services/api";
import StatusPill from "../components/StatusPill";
import { EmptyState, ErrorBanner } from "../components/Feedback";
import TeacherAttendancePage from "./TeacherAttendancePage";
import QrSessionPanel from "../qr_attendance/QrSessionPanel";

const today = () => new Date().toISOString().slice(0, 10);

/**
 * Espace enseignant (P-01 / P-02).
 *
 * En attendant l'emploi du temps (P2), l'enseignant ouvre lui-meme la feuille
 * a partir de ses modules affectes (P1 : `teaching-assignments/my-modules/`).
 * Le parcours est deduit du module par le serveur ; la liste des etudiants
 * vient des inscriptions P1.
 */
export default function TeacherSessionsPage() {
  const [modules, setModules] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ module: "", level: 1, slot: "", session_date: today() });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [mode, setMode] = useState("manual");
  const [revision, setRevision] = useState(0);

  const loadSessions = useCallback(async () => {
    const data = await attendanceApi.listSessions();
    setSessions(Array.isArray(data) ? data : []);
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [moduleList] = await Promise.all([authApi.myModules(), loadSessions()]);
        if (cancelled) return;
        const list = Array.isArray(moduleList) ? moduleList : moduleList?.results || [];
        setModules(list);
        if (list.length) setForm((current) => ({ ...current, module: String(list[0].id) }));
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [loadSessions]);

  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  const openSheet = async (event) => {
    event.preventDefault();
    if (!form.module) return;
    setBusy(true);
    setError(null);
    try {
      const session = await attendanceApi.openSession({
        module: Number(form.module),
        level: Number(form.level) || 1,
        slot: form.slot.trim(),
        session_date: form.session_date || today(),
      });
      await loadSessions();
      setSelected(session.id);
      setMode("manual");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const refresh = async () => {
    try {
      await loadSessions();
      setRevision((value) => value + 1);
    } catch (err) {
      setError(err.message);
    }
  };

  if (loading) {
    return <p className="p-4 text-sm text-slate-500">Chargement de vos modules...</p>;
  }

  const current = sessions.find((item) => item.id === selected);

  return (
    <section className="flex w-full flex-col gap-4">
      <ErrorBanner message={error} onDismiss={() => setError(null)} />

      <form
        onSubmit={openSheet}
        className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-4"
      >
        <label className="field">
          Module
          <select value={form.module} onChange={update("module")} required disabled={!modules.length}>
            {modules.length === 0 ? <option value="">Aucun module affecte</option> : null}
            {modules.map((module) => (
              <option key={module.id} value={module.id}>
                {module.full_code} - {module.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Niveau
          <input type="number" min="1" max="8" value={form.level} onChange={update("level")} />
        </label>
        <label className="field">
          Creneau
          <input value={form.slot} onChange={update("slot")} placeholder="ex. 08h-09h30" maxLength={32} />
        </label>
        <label className="field">
          Date
          <input type="date" value={form.session_date} onChange={update("session_date")} />
        </label>
        <button type="submit" className="btn-primary self-start" disabled={busy || !modules.length}>
          Ouvrir la feuille
        </button>
      </form>

      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Mes feuilles de presence</h2>
          <button type="button" className="btn-secondary" onClick={refresh}>
            Rafraichir
          </button>
        </div>
        {sessions.length === 0 ? (
          <div className="mt-3">
            <EmptyState title="Aucune feuille" description="Ouvrez une feuille pour commencer l'appel." />
          </div>
        ) : (
          <ul className="mt-3 divide-y rounded-lg border border-slate-200">
            {sessions.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => setSelected(item.id)}
                  className={`flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm ${
                    item.id === selected ? "bg-sky-100" : "bg-white"
                  }`}
                  style={{ border: 0 }}
                >
                  <span className="min-w-0 truncate">
                    {item.session_date} - {item.module_label} - {item.group_label}
                    {item.slot ? ` (${item.slot})` : ""}
                  </span>
                  <StatusPill status={item.status} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {current ? (
        <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white">
          <div className="flex gap-2 px-4" style={{ paddingTop: 12 }}>
            <button
              type="button"
              className={mode === "manual" ? "btn-primary" : "btn-secondary"}
              onClick={() => setMode("manual")}
            >
              Appel manuel
            </button>
            <button
              type="button"
              className={mode === "qr" ? "btn-primary" : "btn-secondary"}
              onClick={() => setMode("qr")}
              disabled={current.status !== "OPEN"}
            >
              QR dynamique
            </button>
          </div>
          {mode === "manual" ? (
            <TeacherAttendancePage
              key={`${current.id}-${revision}`}
              sessionId={current.id}
              onChange={loadSessions}
            />
          ) : (
            <QrSessionPanel key={current.id} sessionId={current.id} />
          )}
        </div>
      ) : null}
    </section>
  );
}
