// The decision sheet's fail-closed reader (decisionSheet.ts) against the golden reply that the server's reply shape is
// pinned to (SYNTHETIC: thesis v2 draft, magnitudes v1 draft), and the sheet's route.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { isDecisionSheet, lossLabelRepeatsHeading } from "../src/decisionSheet.ts";
import { matchRoute } from "../src/routes.ts";

const golden = JSON.parse(readFileSync(new URL("./fixtures/decision-sheet-view.json", import.meta.url), "utf-8"));
const copy = () => structuredClone(golden);

test("the golden reply reads", () => assert.ok(isDecisionSheet(golden)));
test("an extra key fails closed", () => assert.equal(isDecisionSheet({ ...golden, extra: 1 }), false));
test("a wrong view version or a provider call fails closed", () => {
  assert.equal(isDecisionSheet({ ...golden, view_version: "decision-sheet-0.2" }), false);
  assert.equal(isDecisionSheet({ ...golden, provider_called: true }), false);
});
test("a Filled with both text and problem fails closed", () => {
  const body = copy();
  body.grasberg.sentence.problem = "Not shown: x.";
  assert.equal(isDecisionSheet(body), false);
});
test("a Filled with neither text nor problem fails closed", () => {
  const body = copy();
  body.watch[0].observation.text = null;
  assert.equal(isDecisionSheet(body), false);
});
test("a reply carrying a stance or notes key fails closed", () => {
  assert.equal(isDecisionSheet({ ...golden, stance: "up" }), false);
  assert.equal(isDecisionSheet({ ...golden, notes: [] }), false);
  const body = copy();
  body.thesis.stance = null;
  assert.equal(isDecisionSheet(body), false);
});
test("null readings with a refused magnitudes reads", () => {
  const body = copy();
  const problem = "Not shown: No magnitudes version is held.";
  const none = { ref: null, measure: null, display: null, unit: null, period_end: null, problem };
  const withheld = { text: null, problem };
  body.watch_until = null;
  body.magnitudes = { state: "refused", problem, version: null, sha256: null, draft: null };
  body.price = { headline: none, through: null, days_old: null, others: [], thesis_record: { ...none } };
  body.tc = { text: withheld, quotes: [] };
  body.readings = null;
  body.observations = null;
  body.sheet_readings = [];
  body.watch = [];
  body.grasberg = { sentence: withheld, basis: withheld, scale_note: withheld, chain_note: withheld,
    not_measured: withheld, method: [], loss: { label: withheld, why: withheld, missing: withheld, examples: [] } };
  assert.ok(isDecisionSheet(body));
});
test("a refused magnitudes that still carries a figure fails closed", () => {
  const body = copy();
  body.magnitudes = { state: "refused", problem: "Not shown: x.", version: null, sha256: null, draft: null };
  assert.equal(isDecisionSheet(body), false);
});
test("a Line with both a display and a problem fails closed", () => {
  const body = copy();
  body.price.headline.problem = "Not shown: x.";
  assert.equal(isDecisionSheet(body), false);
});
test("readings the page cannot show fail closed", () => {
  const broken = [
    (body: any) => { delete body.readings.together.problems; },
    (body: any) => { body.readings.items[0].statement = { status: "interpretation" }; },
    (body: any) => { body.readings.items[0].weakened_by = [{ refs: [] }]; },
    (body: any) => { body.readings.items[0].title = 7; },
    (body: any) => { body.readings.items = []; },
  ];
  for (const breakIt of broken) {
    const body = copy();
    breakIt(body);
    assert.equal(isDecisionSheet(body), false);
  }
});
test("the route matches", () => {
  assert.deepEqual(matchRoute("/theses/copper/decision/"), { page: "copper-decision" });
  assert.deepEqual(matchRoute("/theses/copper/decision"), { page: "copper-decision" });
});
test("a loss label that repeats the heading is left out", () => {
  for (const text of ["Loss not computed", "loss not computed.", "  Loss Not Computed  "]) {
    assert.equal(lossLabelRepeatsHeading({ text, problem: null }), true, text);
  }
});
test("a loss label that says more than the heading is shown", () => {
  assert.equal(lossLabelRepeatsHeading({ text: "Synthetic: output lost to a halt is not measured here.", problem: null }), false);
  assert.equal(lossLabelRepeatsHeading({ text: "Loss not computed for 2025", problem: null }), false);
});
test("a withheld loss label is shown with its problem", () => {
  assert.equal(lossLabelRepeatsHeading({ text: null, problem: "Not shown: the label's record is missing." }), false);
});
