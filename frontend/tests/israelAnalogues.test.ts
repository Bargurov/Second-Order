import assert from "node:assert/strict";
import { test } from "node:test";
import { formatChange, readComparison, replayMonths } from "../src/israelAnalogues.ts";

test("the month selector stops at the held target and begins with two full states", () => {
  assert.deepEqual(replayMonths("2000-07"), ["2000-07", "2000-06", "2000-05"]);
  assert.deepEqual(replayMonths("2001-01").slice(0, 2), ["2001-01", "2000-12"]);
  assert.equal(formatChange(-0.01, "pp", 1), "0.0 pp");
  assert.equal(formatChange(-1.5), "−1.5%");
  assert.equal(formatChange(0.125, "pp", 3), "+0.125 pp");
});

test("the reader protects the historical cutoff, provenance, and minimum for summaries", () => {
  const sample = {
    state: "ready", latest: "2001-01", lane: "reconstruction", bands: { H: 1, M: 0.5 },
    printing: { checked: 0, agree: 0, differences: [] },
    retrieved: "2026-12-14T12:00:00Z", published: null, inputs: "b".repeat(64), method: "a".repeat(64), chain: 1,
    credit: { info: "https://api.cbs.gov.il/index/data/price", licence: "https://www.cbs.gov.il/", date: "2026-12-14", product: "CPI" },
    target: { month: "2001-01", headline: 1, momentum: 0, entering: 0, leaving: 0, rounding: 0,
      path: [...Array(13).fill(1), ...Array(12).fill(null)] },
    sensitivity: null,
    primary: { first: "1999-01", eligible: 0, qualified: 0, pool: 0, blocks: 0, aside: [], episodes: [],
      verdict: "history_too_short", summary: null, references: null,
      checks: { path: null, distance: null, skipped: 0, core: [], wider: [] } },
  };
  assert.deepEqual(readComparison(sample), sample);
  for (const change of [
    { lane: "prospective" }, { credit: { ...sample.credit, info: "javascript:alert(1)" } },
    { target: { ...sample.target, path: Array(25).fill(1) } },
    { primary: { ...sample.primary, summary: { n: 3, median: 1, low: 0, high: 2 } } },
  ]) assert.throws(() => readComparison({ ...sample, ...change }));
  assert.deepEqual(readComparison({ state: "unavailable", message: "No history" }), { state: "unavailable", message: "No history" });
});
