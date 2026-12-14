import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { readSeries, type SeriesPage } from "../src/dataHub.ts";
import { observationAt, casePath, eventSourcePath, matchesSource, requestedSnapshot } from "../src/hubLinks.ts";

const weekly = () => JSON.parse(readFileSync(new URL("./fixtures/data-hub-series-weekly.json", import.meta.url), "utf8"));
const sha = "cf2fd0802355ddcef9dd56e7bb59e42ee35fb84bb7992958e6a4c0f523e7bbf1";
const event = { kind: "manual_event", record: "refinery-runs-and-distillate", version: 3, vintage_id: sha,
  note: "measured, observed 2026-11-20" };

test("manual event citations from the server carry an integer version, other records still expect text", () => {
  const raw = weekly();
  raw.citations = [event];
  const page = readSeries(raw);
  assert.ok(!("refused" in page), JSON.stringify("refused" in page ? page : null));
  assert.equal(page.citations[0].version, "3");
  for (const bad of [{ ...event, kind: "evaluation" }, ...[0, -1, 2.5, 10000].map(version => ({ ...event, version }))]) {
    raw.citations = [bad];
    assert.ok("refused" in readSeries(raw));
  }
});

test("a verified line opens the exact EIA snapshot, never the default series when the pin is malformed", () => {
  assert.equal(eventSourcePath("WDISTUS1", sha), `/data/series/eia%3AWDISTUS1?vintage=${sha}`);
  assert.equal(eventSourcePath("EER_EPMRU_PF4_Y35NY_DPG", sha), `/data/series/eia%3AEER_EPMRU_PF4_Y35NY_DPG?vintage=${sha}`);
  assert.equal(eventSourcePath("../other", sha), null);
  assert.equal(eventSourcePath("WDISTUS1", sha.slice(1)), null);
  assert.equal(requestedSnapshot("eia:WDISTUS1", `?vintage=${sha}`), sha);
  assert.equal(requestedSnapshot("eia:WDISTUS1", ""), undefined);
  for (const query of ["?vintage=", "?vintage=latest", `?vintage=${sha}&vintage=${sha}`, `?vintage=${sha}&against=x`]) {
    assert.equal(requestedSnapshot("eia:WDISTUS1", query), null);
  }
  assert.equal(requestedSnapshot("fred:USD", `?vintage=${sha}`), null);
});

test("the reply must bind the exact stored vintage and series before displaying any values", () => {
  const page = readSeries(weekly()) as SeriesPage;
  assert.equal(matchesSource(page, "eia:WDISTUS1", sha), true);
  assert.equal(matchesSource(page, "eia:RBRTE", sha), false);
  assert.equal(matchesSource(page, "eia:WDISTUS1", "b".repeat(64)), false);
  for (const changed of [{ selected: null }, { vintages: [] }, { restriction: "limited" },
    { selected: { ...page.selected!, state: "refused" } }, { selected: { ...page.selected!, terms_changed: true } }]) {
    assert.equal(matchesSource({ ...page, ...changed }, "eia:WDISTUS1", sha), false);
  }
});

test("only a manual event with a valid local id and version receives a case link", () => {
  const raw = weekly();
  raw.citations = [event];
  const [citation] = (readSeries(raw) as SeriesPage).citations;
  assert.equal(casePath(citation), "/events/event/refinery-runs-and-distillate?case=1&version=3");
  for (const record of ["../other", "bad?version=1", "a--b", ""]) assert.equal(casePath({ ...citation, record }), null);
  for (const version of [null, "0", "01", "10000", "2&case=0"]) assert.equal(casePath({ ...citation, version }), null);
  assert.equal(casePath({ ...citation, kind: "evaluation" }), null);
});

test("a pinned day must name one actual number in the selected file", () => {
  const day = "2026-11-06";
  assert.equal(eventSourcePath("WDISTUS1", sha, day), `/data/series/eia%3AWDISTUS1?vintage=${sha}&observed=${day}`);
  assert.equal(requestedSnapshot("eia:WDISTUS1", `?vintage=${sha}&observed=${day}`), sha);
  for (const suffix of ["", "2026-02-30", "2026-11-06&observed=2026-11-06"]) {
    assert.equal(requestedSnapshot("eia:WDISTUS1", `?vintage=${sha}&observed=${suffix}`), null);
  }
  const rows = [{ period: day, value: "0" }];
  assert.equal(observationAt(rows, day), "0");
  assert.equal(observationAt(rows, "2026-11-05"), null);
  assert.equal(observationAt([...rows, ...rows], day), null);
  assert.equal(observationAt([{period: day, value: null}], day), null);
});
