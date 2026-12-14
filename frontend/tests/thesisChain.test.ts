// thesis-view-0.2 replies the backend serves (captured by tests/test_thesis_chain_view.py into
// fixtures/thesis-v2-*.json): the SYNTHETIC thesis-0.2 version 2 with every retained source present, with one changed
// source (the World Bank workbook) and with that change plus one missing source (the 2026 USGS data release). Each test
// proves the rule it names: the refusal reads "<place>: <rule>".
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { elementsOf, thesisRefusal, type ThesisView } from "../src/thesis.ts";
import { chainElements, chainOf, coverageCounts, unverifiedCounts, type CoveredCell } from "../src/thesisChain.ts";

const fixture = <T>(name: string): T => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf8"));
const available = fixture<ThesisView>("thesis-v2-available.json");
const revalidation = fixture<ThesisView>("thesis-v2-revalidation.json");
const withheld = fixture<ThesisView>("thesis-v2-withheld.json");
const first = fixture<ThesisView>("thesis-version-1.json");
const SYNTHETIC = "synthetic-copper";
type Any = Record<string, any>;  // eslint-disable-line @typescript-eslint/no-explicit-any

function refusalOf(base: ThesisView, change: (view: Any) => void): string | null {
  const changed = structuredClone(base) as unknown as Any;
  change(changed);
  return thesisRefusal(changed, SYNTHETIC, null);
}
function refusedAt(place: string, base: ThesisView, change: (view: Any) => void): void {
  const refusal = refusalOf(base, change);
  assert.ok(refusal?.startsWith(`${place}: `), `expected a refusal at ${place}, got ${refusal}`);
}
const cell = (view: Any, id: string) => view.chain.cells.find((item: Any) => item.id === id);

test("the served thesis-0.2 replies are read, with their parts counted", () => {
  for (const [name, view] of [["available", available], ["revalidation", revalidation], ["withheld", withheld]]) {
    assert.equal(thesisRefusal(view, SYNTHETIC, null), null, `${name}`);
  }
  const parts = chainOf(available)!;
  assert.equal(parts.chain.cells.length, 25);
  assert.equal(parts.chain.cells.filter((item) => item.coverage === "covered").length, 5);
  // 5 covered and 1 partial cell, 2 readings, together, 1 observation, the line on how far they reach, 1 contrast.
  assert.equal(chainElements(available).length, 12);
  assert.equal(elementsOf(available).length, 18 + 12);
  assert.equal(chainOf(first), null);
  assert.deepEqual(chainElements(first), []);
});

test("the three counts come from the cells shown and add up to 25", () => {
  const counts = coverageCounts(chainOf(available)!.chain.cells);
  assert.deepEqual(counts, { covered: 5, partial: 1, not_covered: 19 });
  assert.equal(counts.covered + counts.partial + counts.not_covered, 25);
  const one = structuredClone(chainOf(available)!.chain.cells);
  one[0] = { ...one[1] };  // Counted from what is there, never from a stored number.
  assert.deepEqual(coverageCounts(one), { covered: 4, partial: 1, not_covered: 20 });
});

test("with a source missing or changed, coverage stays as stated and the cells not verified on this read are counted apart", () => {
  // Withheld fixture: usgs-2026 missing (mining quantity) and the World Bank workbook changed (smelting price).
  const cells = chainOf(withheld)!.chain.cells;
  assert.deepEqual(coverageCounts(cells), { covered: 5, partial: 1, not_covered: 19 });  // The class does not change.
  assert.deepEqual(unverifiedCounts(cells), { covered: 2, partial: 0 });
  assert.deepEqual(unverifiedCounts(chainOf(available)!.chain.cells), { covered: 0, partial: 0 });
  const partialWithheld = structuredClone(cells);
  const index = partialWithheld.findIndex((item) => item.id === "cell-end-use-price");
  partialWithheld[index] = { ...partialWithheld[index], state: "unavailable" } as CoveredCell;
  assert.deepEqual(unverifiedCounts(partialWithheld), { covered: 2, partial: 1 });
});

test("a partial cell says what was measured and what is missing", () => {
  const partial = cell(available, "cell-end-use-price");
  assert.equal(partial.coverage, "partial");
  assert.ok(partial.missing.length > 0 && partial.scope.length > 0);
  refusedAt("chain.cells[cell-end-use-price].missing", available, (view) => { cell(view, "cell-end-use-price").missing = ""; });
  refusedAt("chain.cells[cell-end-use-price].missing", available, (view) => {
    cell(view, "cell-end-use-price").missing = null;
  });
  refusedAt("chain.cells[cell-mining-quantity]", available, (view) => {
    cell(view, "cell-mining-quantity").missing = "Synthetic: the rest.";
  });
  refusedAt("chain.cells[cell-mining-price].missing", available, (view) => {
    cell(view, "cell-mining-price").missing = "Synthetic: all of it.";
  });
  refusedAt("chain.coverage_labels", available, (view) => { delete view.chain.coverage_labels.partial; });
  // What is missing is part of the cell's frame, so a withheld partial cell still shows it (server test:
  // test_a_withheld_partial_cell_still_says_what_is_missing).
});

test("the observations say how far they reach, and links shown apart are checked links", () => {
  const parts = chainOf(available)!;
  assert.equal(parts.observations.through.id, "observations-through");
  assert.deepEqual(parts.observations.separate, ["synthetic-balance-link"]);
  const later = chainOf(revalidation)!.observations.through;
  assert.equal(later.state, "needs_revalidation");
  assert.equal(later.statement, null);
  refusedAt("observations.through.statement", revalidation, (view) => {
    view.observations.through.statement = structuredClone(available).observations.through.statement;
  });
  refusedAt("observations.through.id", available, (view) => { view.observations.through.id = "through"; });
  refusedAt("observations.through.statement.status", available, (view) => {
    view.observations.through.statement.status = "stated";
  });
  refusedAt("observations", available, (view) => { delete view.observations.through; });
  refusedAt("observations.separate", available, (view) => { view.observations.separate = ["absent"]; });
  refusedAt("observations.separate", available, (view) => { view.observations.separate = ["synthetic-not-used"]; });
  refusedAt("observations.separate", available, (view) => {
    view.observations.separate = ["synthetic-balance-link", "synthetic-balance-link"];
  });
});

test("a withheld cell shows its frame only; a cell not covered always shows its reason", () => {
  const parts = chainOf(withheld)!;
  const mining = parts.chain.cells[0] as CoveredCell;
  assert.equal(mining.state, "unavailable");
  assert.equal(mining.statement, null);
  assert.equal(parts.chain.cells[1].coverage, "not_covered");
  refusedAt("chain.cells[cell-mining-quantity].period", withheld, (view) => {
    cell(view, "cell-mining-quantity").period = "2025";
  });
  refusedAt("chain.cells[cell-smelting-refining-price].statement", revalidation, (view) => {
    cell(view, "cell-smelting-refining-price").statement = cell(available, "cell-smelting-refining-price").statement;
  });
});

test("the table has 25 cells in their places, stage by stage", () => {
  refusedAt("chain.cells", available, (view) => { view.chain.cells.pop(); });
  refusedAt("chain.cells[cell-mining-control]", available, (view) => {  // Named by the cell found in place 1.
    [view.chain.cells[1], view.chain.cells[2]] = [view.chain.cells[2], view.chain.cells[1]];
  });
  refusedAt("chain.cells[cell-mining-price]", available, (view) => { cell(view, "cell-mining-price").stage = "semis"; });
  refusedAt("chain.stages[0].id", available, (view) => { view.chain.stages[0].id = "exploration"; });
  refusedAt("chain.questions", available, (view) => { view.chain.questions.pop(); });
});

test("a cell's coverage decides its shape", () => {
  refusedAt("chain.cells[1]", available, (view) => { cell(view, "cell-mining-price").statement = null; });
  refusedAt("chain.cells[cell-mining-price].reason", available, (view) => { cell(view, "cell-mining-price").reason = ""; });
  refusedAt("chain.cells[cell-mining-quantity]", available, (view) => {
    cell(view, "cell-mining-quantity").reason = "Synthetic.";
  });
  refusedAt("chain.cells[cell-mining-quantity].statement.status", available, (view) => {
    cell(view, "cell-mining-quantity").statement.status = "not_stated";
  });
  refusedAt("chain.cells[cell-mining-quantity].scope", available, (view) => { cell(view, "cell-mining-quantity").scope = ""; });
});

test("a covered cell's state follows from its sources and is counted", () => {
  refusedAt("chain.cells[cell-mining-quantity].state", withheld, (view) => {
    cell(view, "cell-mining-quantity").state = "available";
  });
  refusedAt("counts.elements", available, (view) => { view.counts.elements.available -= 1; });
});

test("two readings, all three kinds of economic logic, and refs that name the thesis's own claims", () => {
  refusedAt("readings.items", available, (view) => { view.readings.items.pop(); });
  refusedAt("readings.items", available, (view) => { view.readings.items[1].logic[0].topic = "scarcity-rent"; });
  refusedAt("readings.items[reading-mine-supply].logic[0].topic", available, (view) => {
    view.readings.items[0].logic[0].topic = "moral-hazard";
  });
  refusedAt("readings.items[reading-mine-supply].weakened_by[0].refs", available, (view) => {
    view.readings.items[0].weakened_by[0].refs = ["absent"];
  });
  refusedAt("readings.items[reading-mine-supply].statement.status", available, (view) => {
    view.readings.items[0].statement.status = "stated";
  });
  refusedAt("readings.together.id", available, (view) => { view.readings.together.id = "together"; });
  refusedAt("readings.topics", available, (view) => { delete view.readings.topics["scarcity-rent"]; });
});

test("observations are dated source statements", () => {
  refusedAt("observations.items[obs-price].as_of", available, (view) => { view.observations.items[0].as_of = ""; });
  refusedAt("observations.items[obs-price].statement.status", available, (view) => {
    view.observations.items[0].statement.status = "interpretation";
  });
  refusedAt("observations.items", available, (view) => { view.observations.items = []; });
});

test("a reference note sits only beside a checked link, and a source not used carries its reason alone", () => {
  refusedAt("references[synthetic-balance-link].note", available, (view) => { view.references[0].checked = null; });
  refusedAt("references[synthetic-unchecked-link].note", available, (view) => {
    view.references[1].note = "Synthetic Miner forecasts a decline.";
  });
  refusedAt("references[synthetic-not-used]", available, (view) => {
    view.references[2].checked = { on: "2026-11-16", what: "Synthetic", sha256: "a".repeat(64) };
  });
  refusedAt("references[synthetic-balance-link].url", available, (view) => { view.references[0].url = "http://x.org"; });
  refusedAt("references[synthetic-balance-link].cells", available, (view) => { view.references[0].cells = ["mining"]; });
  refusedAt("references[synthetic-balance-link].checked.sha256", available, (view) => {
    view.references[0].checked.sha256 = "abc";
  });
  refusedAt("references[synthetic-balance-link].contrast.id", available, (view) => {
    view.references[0].contrast.id = "reference-other";
  });
});

test("thesis-0.2 parts are refused on a thesis-0.1 reply, and a 0.2 reply needs them all", () => {
  refusedAt("reply", first, (view) => { view.chain = structuredClone(available).chain; });
  refusedAt("reply", available, (view) => { delete view.references; });
  refusedAt("view_version", available, (view) => { view.view_version = "thesis-view-0.1"; });
});
