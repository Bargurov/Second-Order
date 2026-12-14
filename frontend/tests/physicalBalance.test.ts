// All observations in this file are synthetic.
import test from "node:test";
import assert from "node:assert/strict";
import { checkBalance, readBalance, waterfall, windowNotice } from "../src/physicalBalance.ts";

const balance = {
  state: "computed", problem: null, previous: "2041-11-29", stock: { level: 993, previous_level: 1000, change: -7 },
  terms: [
    { role: "production", class: "measured", rate: 20, sign: 1, contribution: 140 },
    { role: "imports", class: "smoothed", rate: 1, sign: 1, contribution: 7 },
    { role: "exports", class: "estimated", rate: 3, sign: -1, contribution: -21 },
    { role: "supplied", class: "residual", rate: 19, sign: -1, contribution: -133 },
  ],
  closure_residual: 0, bound: 15, closes: true, implied_change: -7,
};

test("refuse a missing residual, a wrong sign or an invented closure", () => {
  assert.ok(checkBalance(balance));
  assert.ok(!checkBalance({ ...balance, terms: balance.terms.slice(0, 3) }));
  assert.ok(!checkBalance({ ...balance, terms: balance.terms.map(t => ({ ...t, sign: 1 })) }));
  assert.ok(!checkBalance({ ...balance, closes: false }));
  assert.ok(!checkBalance({ ...balance, closure_residual: undefined }));
  assert.ok(!readBalance({ provider_called: true, state: "selected" }));
});

test("waterfall includes the low point, a negative finish and a zero difference", () => {
  const chart = waterfall([140, 7, -21, -133, 0]);
  assert.equal(chart.bars.length, 6);
  assert.equal(chart.bars[3].start, 0);
  assert.equal(chart.bars[5].start, 0);
  assert.ok(chart.zero > 0);
  assert.deepEqual(waterfall([0, 0]).bars.map(b => b.width), [0, 0, 0]);
});

test("calendar notices give the exact repeated and skipped matches", () => {
  assert.match(windowNotice({ code: "repeated_week", week: "2041-03-01", year: 2041 }), /2041-03-01.*twice/);
  assert.match(windowNotice({ code: "skipped_week", week: "2041-03-01", year: 2041 }), /2041-03-01.*skipped/);
});

function synthetic() {
  const week = "2041-12-06";
  const digest = "f".repeat(64);
  const series = Object.fromEntries(["stocks", ...balance.terms.map(t => t.role)].map(role => [role, digest]));
  const window = {
    years: [2040, 2039, 2038, 2037], excluded: [{ year: 2036, reason: "Synthetic gap." }],
    calendar_flags: [], problem: null, matches: [["2040-12-07"], ["2039-12-09"], ["2038-12-03"], ["2037-12-04"]],
  };
  const wider = { ...window, problem: "Synthetic gap.", matches: window.matches.map(m => Array(4).fill(m[0])) };
  const season = {
    week: {
      ...window, terms: balance.terms.map((t, i) => ({
        role: t.role, average: i ? t.rate : 25, low: i ? t.rate : 25, high: i ? t.rate : 25,
        position: i ? "within" : "below", deviation: i ? 0 : -35,
        standing: i ? "no_difference" : "share", share_of_difference: i ? 0 : 1,
      })),
      stock_change: { value: -7, deviation: -35, average: 28, low: 28, high: 28, position: "below", values: Array(4).fill(28) },
      closure_residual: { deviation: 0, years_not_closing: [] }, shares: { state: "defined", withheld: null },
    },
    four_week: { ...wider, terms: [] }, later: wider, stock_level_range: null,
  };
  const checks = {
    author: "SYNTHETIC", review: "unreviewed", prepared_on: "2041-01-01", readings_sha256: digest,
    engine_version: "Synthetic", season_version: "Synthetic", direction: "draw", reason: null, mode: null,
    scheduled: null, readings: [{
      id: "test", title: "Synthetic", logic: "If synthetic", signature: "Synthetic", outside: "Synthetic",
      cannot_tell: "Synthetic", state: "applicable", checks: [{ kind: "share", role: "production",
        state: "does_not_weaken", value: 1, threshold: "1/3" }],
    }],
  };
  const v = { vintage: digest, retrieved_at: "2041-12-11T12:00:00Z", published: null, release_date: null,
    attribution: series, sources: series, balance, season, checks };
  return { view_version: "physical-balance-view-0.1", provider_called: false, synthetic: true, state: "selected",
    definition_sha256: digest, sources_sha256: digest, series, week, weeks: [week], first_held: v,
    later: structuredClone(v), skipped: [], revisions: [], missing: [], problem: null };
}

test("both vintages must verify, including exclusions, share arithmetic and check states", () => {
  const page = synthetic();
  assert.ok(readBalance(page));
  for (const change of [
    (p: typeof page) => { p.first_held.checks.readings[0].checks[0].kind = "guess"; },
    (p: typeof page) => { p.later.checks.readings[0].checks[0].state = "confirmed"; },
    (p: typeof page) => { p.later.season.week.excluded = []; },
    (p: typeof page) => { p.later.season.week.terms[0].share_of_difference = 0.6; },
    (p: typeof page) => { p.later.season.week.stock_change.values[0] = 21; },
    (p: typeof page) => { p.later.balance.previous = "2041-11-22"; },
  ]) {
    const changed = structuredClone(page);
    change(changed);
    assert.equal(readBalance(changed) === null, true, change.toString());
  }
});
