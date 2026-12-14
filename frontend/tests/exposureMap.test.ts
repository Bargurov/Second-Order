import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { parseChain } from "../src/chains.ts";
import { mapExposures, sharedSupply } from "../src/exposureMap.ts";

const load = () => parseChain(JSON.parse(readFileSync(new URL("./fixtures/chain-available.json", import.meta.url), "utf8")));

test("one refining reference reaches both parties, one offset reaches only one", () => {
  const v = load();
  const original = JSON.stringify(v);
  const result = mapExposures(v);
  assert.ok(result);
  assert.equal(result.groups.length, 2);
  assert.deepEqual(result.parties.map(p => [p.main.length, p.offsets.length]), [[1, 1], [1, 0]]);
  const scenario = mapExposures(v, "drivers:refining");
  assert.deepEqual(scenario?.parties.map(p => [p.main.length, p.offsets.length, p.removed]), [[0, 1, [4]], [0, 0, [4]]]);
  assert.deepEqual(mapExposures(v, "transmission:refiners_energy")?.parties.map(p => p.removed), [[5], []]);
  assert.equal(JSON.stringify(v), original);
});
test("two steps on a single underlying reference move together", () => {
  const v = load();
  const offset = v.links[4];
  assert.ok(offset.kind === "mechanism");
  offset.ref = "drivers:refining";
  const m = mapExposures(v, offset.ref);
  assert.deepEqual(m?.groups.map(g => g.steps), [[4, 5]]);
  assert.deepEqual(m?.parties.map(p => p.removed), [[4, 5], [4]]);
});
test("refuse an unverified chain, contradictory assignments and duplicate parties", () => {
  const v = load();
  v.chain.state = "cannot_verify";
  assert.equal(mapExposures(v), null);
  const x = load();
  x.exposures[0].main = ["capacity"];
  assert.equal(mapExposures(x), null);
  const repeated = load();
  repeated.exposures[1] = repeated.exposures[0];
  assert.equal(mapExposures(repeated), null);
});
test("common supply is never allocated twice", () => {
  assert.deepEqual(sharedSupply(80, 80, 100), { total: 60, first: [0,60], second: [0,60] });
  assert.deepEqual(sharedSupply(130, 60, 40), { total: 150, first: [90,130], second: [20,60] });
  assert.deepEqual(sharedSupply(70, 60, 200), { total: 0, first: [0,0], second: [0,0] });
  for (const bad of [NaN, Infinity, -1, 0.5, Number.MAX_SAFE_INTEGER]) assert.equal(sharedSupply(80, bad, 0), null);
  for (let c = 0; c < 201; c++) {
    const r = sharedSupply(120, 70, c)!;
    assert.equal(r.first[0] + r.second[1], r.total);
    assert.equal(r.first[1] + r.second[0], r.total);
    assert.equal(r.total, Math.max(0,190 - c));
  }
});
