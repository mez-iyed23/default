// Tests de la grille officielle (runner integre : `npm test` = `node --test`).
import assert from "node:assert/strict";
import { test } from "node:test";
import { gridPlacements, isOfficialSlot, normalizedSlots } from "./slotGrid.js";

const CDC = [
  { index: 1, start: "08:00", end: "09:30" },
  { index: 2, start: "09:40", end: "11:10" },
  { index: 3, start: "11:20", end: "12:50" },
  { index: 4, start: "13:00", end: "14:30" },
];

test("the official payload is normalized and keeps only well formed slots", () => {
  const slots = normalizedSlots({
    slots: [...CDC, { index: 9, start: "14:00", end: "13:00" }, { start: null, end: "15:00" }],
    grid: "NORMAL",
  });
  assert.deepEqual(slots.map((slot) => `${slot.start}-${slot.end}`), ["08:00-09:30", "09:40-11:10", "11:20-12:50", "13:00-14:30"]);
  assert.deepEqual(normalizedSlots(null), []);
});

test("a 90 minute session lands on a full official slot, never across the break", () => {
  const targets = gridPlacements(normalizedSlots({ slots: CDC }), 90);
  assert.deepEqual(targets.map((t) => `${t.start_time}-${t.end_time}`), ["08:00-09:30", "09:40-11:10", "11:20-12:50", "13:00-14:30"]);
  // 09:40-11:10 est un creneau officiel ; 09:30-11:00 enjambe la pause et n'est jamais propose.
  assert.ok(!targets.some((t) => t.start_time === "09:30"));
});

test("a shorter session starts at the slot boundary and keeps its own duration", () => {
  const targets = gridPlacements(normalizedSlots({ slots: CDC }), 45);
  assert.deepEqual(targets.map((t) => `${t.start_time}-${t.end_time}`), ["08:00-08:45", "09:40-10:25", "11:20-12:05", "13:00-13:45"]);
});

test("a session longer than every slot has no valid target", () => {
  assert.deepEqual(gridPlacements(normalizedSlots({ slots: CDC }), 120), []);
  assert.deepEqual(gridPlacements([], 90), []);
});

test("official slot detection compares exact boundaries", () => {
  const slots = normalizedSlots({ slots: CDC });
  assert.ok(isOfficialSlot(slots, "09:40", "11:10"));
  assert.ok(!isOfficialSlot(slots, "09:40", "11:00"));
  assert.ok(!isOfficialSlot(slots, "09:30", "11:00"));
});
