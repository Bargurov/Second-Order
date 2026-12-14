import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { readSeries, type SeriesPage } from "../src/dataHub.ts";
import { receiptTime, replayAt } from "../src/dataHubReplay.ts";
import { observationUnit, receiptLabel } from "../src/dataHubShow.ts";

function fixture(name: string): SeriesPage {
  const file = new URL(`./fixtures/data-hub-series-${name}.json`, import.meta.url);
  const page = readSeries(JSON.parse(readFileSync(file, "utf8")));
  if ("refused" in page) throw new Error(page.where);
  return page;
}

const early = "2026-11-19T15:00:00Z", late = "2026-11-23T15:00:00Z";

test("CBS returns annual percent changes on each month version, never the level on the catalogue", () => {
  const page = fixture("cbs");
  assert.equal(page.observations[1].value, "2.3");
  assert.match(observationUnit(page.header), /change from a year earlier \(%\)/);
  assert.match(receiptLabel(page.header), /first received/i);
  const weekly = fixture("weekly");
  assert.equal(observationUnit(weekly.header), weekly.header.unit);
  assert.equal(receiptLabel(weekly.header), "Received");
});

test("the cutoff includes the exact receipt, never the revised value at the period's first listing", () => {
  const page = fixture("weekly");
  assert.equal(replayAt(page, "2026-11-19T14:59:59.999999Z").status, "before");
  const first = replayAt(page, early);
  assert.equal(first.status, "ready");
  assert.equal(first.rows[0].period, "2026-11-06");
  assert.equal(first.rows[0].value, "114444");
  assert.equal(first.rows[0].previous, undefined);
  assert.equal(first.previous, undefined);
  assert.deepEqual(replayAt(page, "2026-11-23T14:59:59.999999Z"), first);
  const next = replayAt(page, late);
  assert.deepEqual(next.rows.slice(0, 3).map(r => [r.period, r.value, r.previous, r.change]), [
    ["2026-11-20", null, undefined, "New period"],
    ["2026-11-13", "6", undefined, "Now listed"],
    ["2026-11-06", "5", "114444", "Revised"],
  ]);
  assert.equal(next.rows[3].value, undefined);
  assert.equal(next.rows[3].change, "No longer listed");
  assert.equal(next.rows[2].firstHeld, receiptTime(early));
});

test("null, missing and zero stay distinct in either direction, even with the older vintage selected", () => {
  const page = fixture("h15");
  page.selected = page.vintages[0];
  [page.observations, page.compared_observations] = [page.compared_observations, page.observations];
  page.observations[0].value = "0";
  page.compared_observations[0].value = null;
  const earlier = replayAt(page, page.vintages[0].retrieved_at);
  assert.equal(earlier.rows.find(r => r.period === "2026-09-15")?.value, null);
  const later = replayAt(page, page.vintages[1].retrieved_at);
  const filled = later.rows.find(r => r.period === "2026-09-15")!;
  assert.deepEqual([filled.previous, filled.value, filled.change], [null, "3.24", "Null to value"]);
  assert.equal(later.rows.at(-1)?.change, "Value to null");
  assert.equal(later.rows.at(-1)?.previous, "0");
});

test("the reply may name receipts whose rows are not loaded, including an intervening vintage", () => {
  const page = fixture("weekly");
  const extra = { ...page.vintages[0], vintage_id: "another", retrieved_at: "2026-11-20T12:00:00Z" };
  page.vintages.splice(1, 0, extra);
  page.timeline.splice(1, 0, extra);
  const gap = replayAt(page, "2026-11-21T00:00:00Z");
  assert.equal(gap.status, "not-loaded");
  assert.deepEqual(gap.rows, []);
  assert.equal(replayAt(page, late).previous, undefined);
});

test("receipt times require an explicit zone, valid dates and microsecond precision", () => {
  for (const t of ["", "2026-11-19", "2026-11-19T15:00:00", "2026-02-30T12:00:00Z", "2026-11-19T24:00:00Z"]) {
    assert.equal(receiptTime(t), null);
    assert.deepEqual(replayAt(fixture("weekly"), t).rows, []);
  }
  assert.equal(receiptTime("2026-11-19T17:00:00+02:00"), receiptTime(early));
  assert.notEqual(receiptTime("2026-11-19T15:00:00.000001Z"), receiptTime(early));
});

test("without a verified listing time no later figure or revision is exposed", () => {
  for (const time of [undefined, "n/a", "2026-12-01T00:00:00Z"]) {
    const page = fixture("weekly");
    if (time === undefined) delete page.first_held["2026-11-06"];
    else page.first_held["2026-11-06"] = time;
    const replay = replayAt(page, late);
    assert.ok(!replay.rows.some(r => r.period === "2026-11-06"));
    assert.equal(replay.withheld, 1);
  }
});

test("unknown or inconsistent provenance, refused files, restricted series and composite months fail closed", () => {
  for (const name of ["refused", "fred", "cbs"]) assert.deepEqual(replayAt(fixture(name), late).rows, []);
  const page = fixture("weekly");
  page.vintages[1].retrieved_at = "bad time";
  assert.deepEqual(replayAt(page, late).rows, []);
  const swapped = fixture("weekly");
  swapped.selected!.retrieved_at = early;
  assert.deepEqual(replayAt(swapped, early).rows, []);
  const refused = fixture("weekly");
  refused.selected!.state = "refused";
  assert.deepEqual(replayAt(refused, late).rows, []);
});

test("a selected CBS month replays the older version without treating another month's receipt as its own", () => {
  const page = fixture("cbs");
  page.observations_basis = "selected_vintage";
  page.selected = page.vintages[2];
  page.observations = [{ period: "2026-09", value: "2.3" }];
  page.compared_observations = [{ period: "2026-09", value: "2.1" }];
  assert.equal(replayAt(page, "2026-10-31T23:59:59Z").rows[0].value, "2.1");
  const latest = replayAt(page, late);
  assert.equal(latest.rows.length, 1);
  assert.equal(latest.rows[0].value, "2.3");
  assert.equal(latest.rows[0].change, "Revised");
});

test("a rolled window, same number written differently, and earlier source terms stay distinct", () => {
  const page = fixture("weekly");
  page.vintages[0].terms_changed = true;
  page.observations[0].value = "114444.000";
  page.revisions!.changed = [];
  const result = replayAt(page, late);
  assert.equal(result.rows[2].change, "Unchanged");
  assert.ok(!result.rows.some(row => row.period === "2020-11-20"));
  assert.equal(result.previous?.earlierTerms, true);
});

test("ambiguous receipt metadata and records dated ahead of their own receipt cannot surface a value", () => {
  const duplicated = fixture("weekly");
  duplicated.timeline.push(duplicated.timeline[0]);
  assert.deepEqual(replayAt(duplicated, early).rows, []);
  const future = fixture("weekly");
  future.observations[0].period = "2026-12-11";
  future.first_held["2026-12-11"] = late;
  assert.ok(!replayAt(future, late).rows.some(row => row.period === "2026-12-11"));
  const conflicted = fixture("weekly");
  conflicted.first_held["2026-11-13"] = early;
  assert.ok(!replayAt(conflicted, late).rows.some(row => row.period === "2026-11-13"));
});
