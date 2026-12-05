import { useCallback, useEffect, useMemo, useState } from "react";

import { EmptyState, ErrorBanner } from "../../attendance/components/Feedback";
import scheduleApi from "../services/api";
import { Notice } from "../components/ScheduleUi";

const GRADES = [
  ["PROFESSEUR", "Professeur"],
  ["MCA", "Maitre de conferences classe A"],
  ["MCB", "Maitre de conferences classe B"],
  ["MAA", "Maitre assistant classe A"],
  ["MAB", "Maitre assistant classe B"],
  ["ASSISTANT", "Assistant"],
  ["VACATAIRE", "Vacataire"],
];

function SlotRow({ slot, onChange, onRemove }) {
  return (
    <div className="flex items-center gap-2">
      <input
        type="time"
        value={slot.start}
        onChange={(event) => onChange({ ...slot, start: event.target.value })}
        className="rounded border border-slate-300 px-2 py-1 text-sm"
      />
      <span className="text-slate-500">-</span>
      <input
        type="time"
        value={slot.end}
        onChange={(event) => onChange({ ...slot, end: event.target.value })}
        className="rounded border border-slate-300 px-2 py-1 text-sm"
      />
      <button type="button" className="btn-secondary btn-small" onClick={onRemove}>
        Retirer
      </button>
    </div>
  );
}

function SlotEditor({ title, hint, slots, setSlots }) {
  return (
    <fieldset className="flex flex-col gap-2 rounded-lg border border-slate-200 p-3">
      <legend className="px-1 text-sm font-semibold text-ink">{title}</legend>
      {hint ? <p className="text-xs text-slate-500">{hint}</p> : null}
      <div className="flex flex-col gap-2">
        {slots.map((slot, index) => (
          <SlotRow
            key={index}
            slot={slot}
            onChange={(next) => setSlots(slots.map((item, i) => (i === index ? next : item)))}
            onRemove={() => setSlots(slots.filter((_, i) => i !== index))}
          />
        ))}
      </div>
      <button
        type="button"
        className="btn-secondary btn-small self-start"
        onClick={() => setSlots([...slots, { start: "08:00", end: "09:30" }])}
      >
        + Ajouter un créneau
      </button>
    </fieldset>
  );
}

/**
 * CDC M0 / RG-02, RG-15, RG-18 : ecran de parametrage du departement.
 *
 * N1 ne configure que son propre departement (le serveur revérifie) ; N2/N3
 * peuvent choisir un departement de leur perimetre pour consultation ou
 * correction. Les grilles, la pause et les ponderations saisies ici
 * influencent reellement la creation des seances, les conflits, les
 * editions et les charges (pas seulement l'affichage de cet ecran).
 */
export default function DepartmentSettingsPage({ profile }) {
  const roles = profile?.roles || [];
  const canChooseDepartment = roles.includes("N3") || profile?.user?.is_superuser;
  // Doyen (N2) : parametrage en lecture seule ; N1 configure son departement.
  const canWrite = roles.includes("N1") || roles.includes("N3") || profile?.user?.is_superuser;

  const [programs, setPrograms] = useState([]);
  const [years, setYears] = useState([]);
  const [department, setDepartment] = useState("");
  const [academicYear, setAcademicYear] = useState("");
  const [config, setConfig] = useState(null);
  const [slotsNormal, setSlotsNormal] = useState([]);
  const [slotsRamadan, setSlotsRamadan] = useState([]);
  const [breakStart, setBreakStart] = useState("12:50");
  const [breakDuration, setBreakDuration] = useState(10);
  const [tdWeight, setTdWeight] = useState(1);
  const [tpWeight, setTpWeight] = useState(0.5);
  const [gradeReference, setGradeReference] = useState({});
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([scheduleApi.programs(), scheduleApi.academicYears()])
      .then(([programList, yearList]) => {
        setPrograms(programList);
        setYears(yearList);
        const departments = new Map(programList.map((item) => [item.department, item.department_code]));
        const firstDepartment = departments.keys().next().value;
        if (firstDepartment) setDepartment(String(firstDepartment));
        const current = yearList.find((item) => item.is_current) || yearList[0];
        if (current) setAcademicYear(String(current.id));
      })
      .catch((err) => setError(err.message));
  }, []);

  const departmentOptions = useMemo(() => {
    const seen = new Map();
    programs.forEach((item) => seen.set(item.department, item.department_code));
    return [...seen.entries()];
  }, [programs]);

  const load = useCallback(async (dep, year) => {
    if (!dep || !year) return;
    setLoading(true);
    setError(null);
    try {
      const data = await scheduleApi.departmentSettings(dep, year);
      setConfig(data);
      setSlotsNormal(data.slots.NORMAL.map((slot) => ({ ...slot })));
      setSlotsRamadan(data.slots.RAMADAN.map((slot) => ({ ...slot })));
      setBreakStart(data.break.start);
      setBreakDuration(data.break.duration_minutes);
      setTdWeight(data.workload_weights.TD);
      setTpWeight(data.workload_weights.TP);
      setGradeReference(data.grade_reference);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(department, academicYear);
  }, [department, academicYear, load]);

  const save = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const data = await scheduleApi.updateDepartmentSettings(department, academicYear, {
        break_start: breakStart,
        break_duration_minutes: Number(breakDuration),
        slots_normal: slotsNormal,
        slots_ramadan: slotsRamadan.length ? slotsRamadan : null,
        workload_td_weight: Number(tdWeight),
        workload_tp_weight: Number(tpWeight),
        grade_reference: gradeReference,
      });
      setConfig(data);
      setNotice("Paramétrage enregistre.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (loading && !config) {
    return <EmptyState message="Chargement du parametrage…" />;
  }

  return (
    <div className="flex flex-col gap-4">
      <ErrorBanner message={error} />
      <Notice message={notice} onDismiss={() => setNotice(null)} />

      <div className="flex flex-wrap items-end gap-3">
        {canChooseDepartment ? (
          <label className="flex flex-col gap-1 text-sm">
            Departement
            <select
              value={department}
              onChange={(event) => setDepartment(event.target.value)}
              className="rounded border border-slate-300 px-2 py-1"
            >
              {departmentOptions.map(([id, code]) => (
                <option key={id} value={id}>
                  {code}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        <label className="flex flex-col gap-1 text-sm">
          Annee academique
          <select
            value={academicYear}
            onChange={(event) => setAcademicYear(event.target.value)}
            className="rounded border border-slate-300 px-2 py-1"
          >
            {years.map((year) => (
              <option key={year.id} value={year.id}>
                {year.label}
              </option>
            ))}
          </select>
        </label>
        {config ? (
          <span className="text-xs text-slate-500">
            {config.is_customized ? "Paramétrage personnalise." : "Valeurs par défaut du CDC (non paramétré)."}
          </span>
        ) : null}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <SlotEditor
          title="Grille normale (RG-02)"
          slots={slotsNormal}
          setSlots={setSlotsNormal}
        />
        <SlotEditor
          title="Grille Ramadan (RG-02)"
          hint="Laissez vide pour garder la grille normale pendant le Ramadan."
          slots={slotsRamadan}
          setSlots={setSlotsRamadan}
        />
      </div>

      <fieldset className="flex flex-wrap items-end gap-3 rounded-lg border border-slate-200 p-3">
        <legend className="px-1 text-sm font-semibold text-ink">Pause dejeuner</legend>
        <label className="flex flex-col gap-1 text-sm">
          Début
          <input
            type="time"
            value={breakStart}
            onChange={(event) => setBreakStart(event.target.value)}
            className="rounded border border-slate-300 px-2 py-1"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          Durée (minutes)
          <input
            type="number"
            min="0"
            value={breakDuration}
            onChange={(event) => setBreakDuration(event.target.value)}
            className="w-24 rounded border border-slate-300 px-2 py-1"
          />
        </label>
      </fieldset>

      <fieldset className="flex flex-wrap items-end gap-3 rounded-lg border border-slate-200 p-3">
        <legend className="px-1 text-sm font-semibold text-ink">Ponderations (RG-15)</legend>
        <label className="flex flex-col gap-1 text-sm">
          TD
          <input
            type="number"
            step="0.1"
            min="0"
            value={tdWeight}
            onChange={(event) => setTdWeight(event.target.value)}
            className="w-24 rounded border border-slate-300 px-2 py-1"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          TP
          <input
            type="number"
            step="0.1"
            min="0"
            value={tpWeight}
            onChange={(event) => setTpWeight(event.target.value)}
            className="w-24 rounded border border-slate-300 px-2 py-1"
          />
        </label>
        <span className="text-xs text-slate-500">CM reste a 1,0 (formule du CDC).</span>
      </fieldset>

      <fieldset className="flex flex-col gap-2 rounded-lg border border-slate-200 p-3">
        <legend className="px-1 text-sm font-semibold text-ink">Charge de reference par grade (RG-18)</legend>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {GRADES.map(([code, label]) => (
            <label key={code} className="flex flex-col gap-1 text-sm">
              {label}
              <input
                type="number"
                step="0.5"
                min="0"
                value={gradeReference[code] ?? ""}
                onChange={(event) =>
                  setGradeReference({ ...gradeReference, [code]: event.target.value })
                }
                className="rounded border border-slate-300 px-2 py-1"
              />
            </label>
          ))}
        </div>
      </fieldset>

      <div>
        {canWrite ? (
          <button type="button" className="btn-primary" disabled={busy || !department || !academicYear} onClick={save}>
            {busy ? "Enregistrement…" : "Enregistrer le parametrage"}
          </button>
        ) : (
          <p className="text-sm text-slate-500">
            Consultation seule : le paramétrage est réservé au département (N1).
          </p>
        )}
      </div>
    </div>
  );
}
