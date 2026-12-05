// Lecture des erreurs de l'API : enveloppe P1 `{ error: { code, message, details } }`.
import assert from "node:assert/strict";
import { test } from "node:test";
import { extraireMessage } from "./errors.js";

const p1 = (code, message, details = null) => ({ error: { code, message, details, request_id: "r" } });

test("conflict (409) keeps the server message, whatever its details", () => {
  const maintenance = p1("conflict", "La salle A101 est en maintenance : reservation refusee.", {
    room: "A101",
    dates: ["2026-12-14"],
  });
  assert.equal(extraireMessage(maintenance, "x"), "La salle A101 est en maintenance : reservation refusee.");
  const conflicts = p1("conflict", "Enseignant deja occupe.", { conflicts: [{ types: ["teacher"] }] });
  assert.equal(extraireMessage(conflicts, "x"), "Enseignant deja occupe.");
});

test("validation errors surface the first field message", () => {
  const body = p1("validation_error", "Donnees invalides.", { change_reason: ["Le motif est obligatoire."] });
  assert.equal(extraireMessage(body, "x"), "Le motif est obligatoire.");
  assert.equal(extraireMessage(p1("validation_error", "Donnees invalides.", {}), "x"), "Donnees invalides.");
});

test("permission errors and legacy DRF bodies stay readable", () => {
  assert.equal(extraireMessage(p1("permission_denied", "Acces refuse."), "x"), "Acces refuse.");
  assert.equal(extraireMessage({ detail: "Non authentifie." }, "x"), "Non authentifie.");
  assert.equal(extraireMessage("Erreur brute", "x"), "Erreur brute");
  assert.equal(extraireMessage(null, "Erreur 500"), "Erreur 500");
});
