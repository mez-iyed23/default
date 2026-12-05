// Espace M1 : routes et roles (le serveur reste seul juge ; ici, l'affichage).
import assert from "node:assert/strict";
import { test } from "node:test";
import { roomState } from "./rooms/roomState.js";
import { SCHEDULE_ROUTES, scheduleRoutesFor } from "./routes.js";

const paths = (role) => scheduleRoutesFor(role).map((route) => route.to);

test("every M1 page is reachable under /emploi-du-temps with unique paths", () => {
  const all = SCHEDULE_ROUTES.map((route) => route.to);
  assert.equal(new Set(all).size, all.length);
  assert.ok(all.every((path) => path.startsWith("/emploi-du-temps")));
  assert.deepEqual(all, [
    "/emploi-du-temps",
    "/emploi-du-temps/planification",
    "/emploi-du-temps/examens",
    "/emploi-du-temps/salles",
    "/emploi-du-temps/absences",
    "/emploi-du-temps/rapports",
    "/emploi-du-temps/parametres",
    "/emploi-du-temps/dettes",
  ]);
});

test("routes follow the server rules for each role", () => {
  assert.deepEqual(paths("A1"), [
    "/emploi-du-temps",
    "/emploi-du-temps/examens",
    "/emploi-du-temps/dettes",
  ]);
  assert.deepEqual(paths("A2"), [
    "/emploi-du-temps",
    "/emploi-du-temps/examens",
    "/emploi-du-temps/salles",
    "/emploi-du-temps/absences",
  ]);
  for (const role of ["N1", "N2", "N3"]) {
    assert.deepEqual(paths(role), [
      "/emploi-du-temps",
      "/emploi-du-temps/planification",
      "/emploi-du-temps/examens",
      "/emploi-du-temps/salles",
      "/emploi-du-temps/absences",
      "/emploi-du-temps/rapports",
      "/emploi-du-temps/parametres",
    ]);
  }
  // A3 (support ATS) : lecture seule de l'EDT et des EMD (CDC §3, matrice RBAC).
  assert.deepEqual(paths("A3"), ["/emploi-du-temps", "/emploi-du-temps/examens"]);
  assert.deepEqual(paths(null), []);
});

test("room state reflects deactivation and maintenance", () => {
  assert.equal(roomState({ is_active: false, maintenance_start: "2026-12-01" }), "Desactivee");
  assert.equal(roomState({ is_active: true, under_maintenance_today: true, maintenance_start: "2026-12-01" }), "En maintenance");
  assert.equal(
    roomState({ is_active: true, maintenance_start: "2026-12-14", maintenance_end: "2026-12-18" }),
    "Maintenance prevue du 14/12/2026 au 18/12/2026",
  );
  assert.equal(roomState({ is_active: true, maintenance_start: "2026-12-14" }), "Maintenance prevue du 14/12/2026");
  assert.equal(roomState({ is_active: true }), "Active");
});
