import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { companyRefusal } from "../src/companyResearch.ts";
import { companyComparison, quarterCandidates } from "../src/companyComparison.ts";

const json = (file: string) => JSON.parse(readFileSync(new URL(file, import.meta.url), "utf8"));
const view = (name = "valero-view") => json("./fixtures/company-" + name + ".json");
const margin = "r3-refining-margin-per-bbl-q3-2026";
const volume = "r3-throughput-total-q3-2025";
const sales = "r3-cu-sales-q3-2026";

test("the release and filing compare each quarter within its own table, with a separate rounded-input bridge", () => {
  const body = view();
  assert.equal(companyRefusal(body), null);
  const c = companyComparison(body)!;
  assert.deepEqual(c.release.rows.map(r => r.change), ["+26.10", "−115", "+6,999", "+7,172"]);
  assert.deepEqual(c.filing.rows.map(r => r.change), ["+6,999", "+7,172"]);
  assert.ok(c.filing.rows.every(r => r.agreement === "Both quarters match"));
  assert.deepEqual(c.bridge, { days: 92, rate: "+7,274.44", volume: "−277.09", combined: "+6,997.35",
    residual: "+1.65", requiredVolume: "1,033.72", requiredRate: "13.65" });
  assert.equal(c.gap, null);
});

test("copper production and sales excluding purchases stay distinct from consolidated earnings and guidance", () => {
  const body = view("fcx-view");
  assert.equal(companyRefusal(body), null);
  const c = companyComparison(body)!;
  assert.deepEqual(c.release.rows.map(r => r.change), ["−80", "−228", "+381", "+574"]);
  assert.deepEqual(c.gap, { prior: "−65", current: "+83", change: "+148" });
  assert.equal(c.bridge, null);
  assert.equal(c.filing.rows[0].agreement, "Both quarters match");
  assert.equal(c.reasons.length, 2);
  body.records[sales].period.kind = "outlook";
  assert.equal(companyComparison(body)!.gap, null);
});

test("missing release never falls back to a later filing, missing filing leaves the release intact", () => {
  const noRelease = companyComparison(view("valero-release-missing"))!;
  assert.equal(noRelease.bridge, null);
  assert.ok(noRelease.release.rows.every(row => row.change === null && row.reason));
  assert.equal(noRelease.filing.rows[1].change, "+7,172");
  assert.equal(noRelease.filing.rows[1].agreement, null);
  const noFiling = companyComparison(view("valero-10q-missing"))!;
  assert.ok(noFiling.bridge);
  assert.ok(noFiling.filing.rows.every(row => row.change === null && row.reason));
  const missing = companyComparison(view("fcx-unavailable"))!;
  assert.equal(missing.gap, null);
  assert.equal(missing.reasons.length, 0);
});

test("different versions stay visible, and a discrepancy is not labelled a correction", () => {
  const body = view("fcx-view");
  Object.assign(body.records["q3-revenues-q3-2026"], { value: "7500", display: "7,500" });
  const c = companyComparison(body)!;
  assert.equal(c.filing.rows[0].agreement, "Q3 2026 differs");
  assert.equal(c.filing.rows[0].change, "+528");
  assert.equal(c.release.rows[3].change, "+574");
});

test("all 26 ambiguous keys in Valero's full release have multiple candidates, including across tables", () => {
  const records = json("../../research/valero/facts.json").records;
  const current = records.filter((r: any) => r.kind === "published" && r.source === "release-2026q3"
    && r.period.label === "Q3 2026" && r.period.kind === "quarter");
  const ambiguous = current.map((r: any) => quarterCandidates(records, r, 2026)).filter((rs: any[]) => rs.length > 1);
  assert.equal(current.length, 262);
  assert.equal(ambiguous.length, 52);
  assert.equal(new Set(ambiguous.map((rs: any[]) => rs.map(r => r.id).sort().join("|"))).size, 26);
});

test("an extra candidate in either period blocks selection even when the pinned id exists", () => {
  for (const id of [margin, volume]) {
    const body = view();
    body.records.extra = { ...body.records[id], id: "extra", location: "Another table" };
    const result = companyComparison(body)!;
    assert.equal(result.bridge, null);
    const row = result.release.rows.find(r => r.reason)!;
    assert.match(row.reason!, /multiple/i);
    assert.match(row.reason!, /extra/);
    assert.equal(row.change, null);
  }
});

test("full Valero replies repeat Table Page 5 and note (d), only identical verified copies can be reconciled", () => {
  const body = view();
  const records = json("../../research/valero/facts.json").records;
  for (const r of records.filter((r: any) => /^(r3-stat-refining-margin|q3-recon-refining-margin)-q3-/.test(r.id))) {
    body.records[r.id] = { ...r, value: String(r.value), state: "available", problem: null };
  }
  const c = companyComparison(body)!;
  assert.ok(c.bridge);
  assert.equal(c.filing.rows[0].agreement, "Both quarters match");
  const copy = body.records["r3-stat-refining-margin-q3-2025"];
  const filingCopy = body.records["q3-recon-refining-margin-q3-2026"];
  Object.assign(copy, { value: "1", display: "1" });
  filingCopy.location = "Other";
  assert.equal(companyComparison(body)!.bridge, null);
  assert.equal(companyComparison(body)!.filing.rows[0].change, null);
});

test("a changed scope, table, period, cell, classification or direction never enters arithmetic", () => {
  for (const change of [{ basis: "region:gulf_coast" }, { unit: "USD millions" }, { non_gaap: undefined },
    { metric: "Adjusted margin" }, { source: "10q-2026q3" }, { kind: "computed" }, { reference: true },
    { direction: "unfavorable" }, { assumptions: ["changed"] }, { page: 10 }, { location: "Elsewhere" }, { column: "Change" },
    { row: "Other" }, { state: "withheld" }, { period: { kind: "quarter", label: "Q3 2026",
      start: "2026-07-02", end: "2026-09-30" } }]) {
    const body = view();
    Object.assign(body.records[margin], change);
    const c = companyComparison(body)!;
    assert.equal(c.bridge, null, JSON.stringify(change));
    assert.equal(c.release.rows[0].change, null);
    assert.ok(c.release.rows[0].reason);
  }
});

test("unknown issuer, changed document and zero denominator fail closed", () => {
  const body = view();
  body.company = "other";
  assert.equal(companyComparison(body), null);
  body.company = "valero";
  body.sources[2].state = "changed";
  assert.equal(companyComparison(body)!.bridge, null);
  body.sources[2].state = "verified";
  Object.assign(body.records[margin], { value: "0", display: "0" });
  assert.equal(companyComparison(body)!.bridge, null);
  assert.equal(companyComparison(body)!.release.rows[0].change, "−13.14");
});

test("a different filing, issuer or unverifiable document cannot supply the baseline", () => {
  for (const name of ["valero", "fcx"]) {
    const body = view(name + "-view");
    const source = body.sources.find((s: any) => s.id === "release-2026q3");
    const retained = json("../../research/" + name + "/sources.json").sources.find((s: any) => s.id === source.id);
    Object.assign(source, retained);
    assert.ok(companyComparison(body)!.release.rows.every(r => r.change !== null));
    for (const change of [{ url: source.url + "x" }, { date: "2026-10-29" }, { sha256: "" },
      { issuer: "Another company" }, { form: "10-Q" }, { period_end: "2026-06-30" }]) {
      Object.assign(source, retained, change);
      assert.ok(companyComparison(body)!.release.rows.every(r => r.change === null), JSON.stringify(change));
    }
  }
});

test("a lower per-barrel margin raises required throughput without changing reported income", () => {
  const body = view();
  Object.assign(body.records[margin], { value: "10", display: "10.00" });
  const c = companyComparison(body)!;
  assert.equal(c.bridge?.requiredVolume, "4,056.32");
  assert.equal(c.release.rows[0].change, "−3.14");
  assert.equal(c.release.rows[3].change, "+7,172");
});
