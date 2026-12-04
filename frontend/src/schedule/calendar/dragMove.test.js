// Tests de la logique de glisser-deposer (runner integre : `npm test` = `node --test`).
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  buildSlots,
  canDrag,
  conflictPayload,
  durationOf,
  isSamePlacement,
  localConflicts,
  moveTarget,
  performMove,
} from "./dragMove.js";

const base = {
  id: 1, module: 10, module_name: "Algo", teacher: 100, room: 200, program: 5, level: 1, academic_year: 3,
  group_label: "G1", date: "2026-12-07", start_time: "08:00", end_time: "09:30", status: "DRAFT",
  can_move: { allowed: true, requires_reason: false, reason: "" },
};
const other = (fields) => ({ ...base, id: 2, teacher: 101, room: 201, group_label: "G2", ...fields });

test("moving keeps the original duration (day and start time change)", () => {
  assert.equal(durationOf(base), 90);
  assert.deepEqual(moveTarget(base, "2026-12-08", "10:30"), { date: "2026-12-08", start_time: "10:30", end_time: "12:00" });
  assert.ok(isSamePlacement(base, moveTarget(base, "2026-12-07", "08:00")));
  assert.ok(!isSamePlacement(base, moveTarget(base, "2026-12-07", "08:30")));
});

test("drop slots never end after the day boundary", () => {
  const slots = buildSlots(90);
  assert.equal(slots[0], "07:00");
  assert.equal(slots.at(-1), "18:30"); // 18:30 + 1h30 = 20:00
  assert.ok(!slots.includes("19:00"));
});

test("only sessions the server marks movable are draggable", () => {
  assert.ok(canDrag(base));
  assert.ok(!canDrag({ ...base, can_move: { allowed: false, reason: "Consultation seule." } }));
  assert.ok(!canDrag({ ...base, can_move: null })); // etudiant / donnees sans indication
});

test("local hints flag teacher, room and group conflicts", () => {
  const target = moveTarget(base, "2026-12-07", "10:00");
  const sessions = [
    base,
    other({ id: 3, teacher: 100, start_time: "10:30", end_time: "11:00" }),
    other({ id: 4, room: 200, start_time: "11:00", end_time: "12:00" }),
    other({ id: 5, group_label: "", start_time: "09:00", end_time: "10:30" }), // promotion entiere
  ];
  const found = Object.fromEntries(localConflicts(base, target, sessions).map((c) => [c.session.id, c.types]));
  assert.deepEqual(found, { 3: ["teacher"], 4: ["room"], 5: ["group"] });
});

test("adjacent slots, other subgroups, cancelled sessions and the session itself do not conflict", () => {
  const target = moveTarget(base, "2026-12-07", "10:00"); // 10:00-11:30
  const sessions = [
    base,
    other({ id: 6, teacher: 100, start_time: "11:30", end_time: "13:00" }),
    other({ id: 7, start_time: "10:00", end_time: "11:30" }),
    other({ id: 8, room: 200, status: "CANCELLED", start_time: "10:00", end_time: "11:30" }),
    other({ id: 9, teacher: 100, date: "2026-12-08", start_time: "10:00", end_time: "11:30" }),
  ];
  assert.deepEqual(localConflicts(base, target, sessions), []);
});

function fakeApi({ check = { has_conflicts: false, conflicts: [] }, update, checkError } = {}) {
  const calls = [];
  return {
    calls,
    async checkConflicts(body) {
      calls.push(["check", body]);
      if (checkError) throw checkError;
      return check;
    },
    async updateSession(id, body) {
      calls.push(["update", id, body]);
      if (update instanceof Error) throw update;
      return update || { ...base, ...body };
    },
  };
}

function pendingLog() {
  const states = [];
  return { states, onPending: (value) => states.push(value) };
}

test("successful move: pre-check, then PATCH with the new slot", async () => {
  const api = fakeApi();
  const pending = pendingLog();
  const target = moveTarget(base, "2026-12-08", "10:30");
  const result = await performMove({ api, session: base, target, onPending: pending.onPending });
  assert.equal(result.ok, true);
  assert.deepEqual(api.calls[0], ["check", conflictPayload(base, target)]);
  assert.equal(api.calls[0][1].exclude_session, 1);
  assert.deepEqual(api.calls[1], ["update", 1, { date: "2026-12-08", start_time: "10:30", end_time: "12:00" }]);
  assert.deepEqual(pending.states, [{ id: 1, ...target }, null]);
});

test("published correction sends the mandatory reason", async () => {
  const api = fakeApi();
  await performMove({ api, session: { ...base, status: "PUBLISHED" }, target: moveTarget(base, "2026-12-07", "10:00"), reason: "Salle indisponible" });
  assert.equal(api.calls[1][2].change_reason, "Salle indisponible");
});

test("conflict found by the pre-check: nothing saved, session restored", async () => {
  const conflicts = [{ types: ["room"], session_id: 9 }];
  const api = fakeApi({ check: { has_conflicts: true, conflicts } });
  const pending = pendingLog();
  const result = await performMove({ api, session: base, target: moveTarget(base, "2026-12-07", "10:00"), onPending: pending.onPending });
  assert.equal(result.ok, false);
  assert.deepEqual(result.conflicts, conflicts);
  assert.equal(api.calls.filter(([kind]) => kind === "update").length, 0);
  assert.equal(pending.states.at(-1), null); // retour a la position d'origine
});

test("server 409 (race after the pre-check): conflicts surfaced and position restored", async () => {
  const error = Object.assign(new Error("Conflit"), {
    status: 409,
    payload: { error: { details: { conflicts: [{ types: ["teacher"], session_id: 4 }] } } },
  });
  const pending = pendingLog();
  const result = await performMove({ api: fakeApi({ update: error }), session: base, target: moveTarget(base, "2026-12-07", "10:00"), onPending: pending.onPending });
  assert.deepEqual(result, { ok: false, conflicts: [{ types: ["teacher"], session_id: 4 }], message: "Conflit", status: 409 });
  assert.equal(pending.states.at(-1), null);
});

test("refused or failed request (403, network): message kept and position restored", async () => {
  const forbidden = Object.assign(new Error("Emploi du temps publie et verrouille"), { status: 403 });
  const pending = pendingLog();
  const result = await performMove({ api: fakeApi({ update: forbidden }), session: base, target: moveTarget(base, "2026-12-07", "10:00"), onPending: pending.onPending });
  assert.equal(result.ok, false);
  assert.equal(result.status, 403);
  assert.deepEqual(result.conflicts, []);
  assert.equal(pending.states.at(-1), null);

  const offline = await performMove({ api: fakeApi({ checkError: new TypeError("Failed to fetch") }), session: base, target: moveTarget(base, "2026-12-07", "10:00") });
  assert.deepEqual([offline.ok, offline.message], [false, "Failed to fetch"]);
});
