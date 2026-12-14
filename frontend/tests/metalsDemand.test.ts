// The demand reader (metalsDemand.ts) against the captured metals replies and the two totals' arithmetic.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { metalsRefusal } from "../src/metals.ts";
import { changeOf, demandRefusal, excessSign, twoTotals } from "../src/metalsDemand.ts";

const load = (name: string) => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
const fixture = load("metals-view.json");
const withheldFixture = load("metals-demand-withheld.json");
const noRiseFixture = load("metals-demand-no-rise.json");
const changed = (edit: (part: any) => void) => {
  const part = structuredClone(fixture.demand);
  edit(part);
  return demandRefusal(part);
};

test("two totals, Stated Policies 2030", () => {
  assert.deepEqual(twoTotals("27775", "3595", "794", "969"),
    { solid: "88.54", end: "11.46", useOfBase: "2.9", changeOfRise: "27.0", factor: "8.7" });
});
test("the factor follows the column", () => assert.equal(twoTotals("27775", "3017", "794", "829").factor, "10.2"));
test("no rise, no factor", () => {
  const t = twoTotals("27775", "0", "794", "0");
  assert.equal(t.factor, null); assert.equal(t.changeOfRise, null);
  assert.equal(t.solid, "100.00"); assert.equal(t.end, "0.00");
});
test("a row's change in kt, exact, as the server writes a rise", () => {
  assert.equal(changeOf("794", "1763"), "969");
  assert.equal(changeOf("1970", "1732.5"), "-237.5");
  assert.equal(changeOf("0.00585", "0.1"), "0.09415");
  assert.equal(changeOf("27775", "27775"), "0");
});
test("a tampered share is refused", () => {
  const part = structuredClone(fixture.demand); part.copper.figures.shares["Electric vehicles"] = "3.0";
  assert.match(demandRefusal(part) ?? "", /^demand\.copper\.figures\.shares\.Electric vehicles: /);
});
test("a withheld part is read", () => assert.equal(demandRefusal(withheldFixture.demand), null));

test("the captured demand part is read, alone and inside the reply", () => {
  assert.equal(demandRefusal(fixture.demand), null);
  assert.equal(metalsRefusal(fixture), null);
  assert.equal(metalsRefusal(withheldFixture), null);
});
test("a tampered part, factor and excess are each refused, naming their place", () => {
  assert.match(changed((p) => { p.copper.figures.columns.steps["2030"].parts["Wind"] = "7.0"; }) ?? "",
    /^demand\.copper\.figures\.columns\.steps\.2030\.parts\.Wind: /);
  assert.match(changed((p) => { p.copper.figures.columns.cps["2040"].factor = "5.0"; }) ?? "",
    /^demand\.copper\.figures\.columns\.cps\.2040\.factor: /);
  assert.match(changed((p) => { p.copper.figures.columns.hd["2050"].excess = "1.0"; }) ?? "",
    /^demand\.copper\.figures\.columns\.hd\.2050\.excess: /);
});
test("a tampered stored figure makes the recomputed figures disagree", () => {
  assert.notEqual(changed((p) => { p.copper.figures.total.columns.steps["2030"] = "99999"; }), null);
});
test("a bad rise, range, arrow, order and base excess are refused", () => {
  assert.match(changed((p) => { p.copper.figures.columns.steps["2030"].rise = "3594"; }) ?? "", /\.rise: /);
  assert.match(changed((p) => { p.copper.figures.range["Solar PV"]["2030"].low = ["hd", "1"]; }) ?? "", /\.range\.Solar PV\.2030/);
  assert.match(changed((p) => { p.copper.figures.arrows["Wind"] = "up"; }) ?? "", /\.arrows\.Wind: /);
  assert.match(changed((p) => { p.copper.figures.order.reverse(); }) ?? "", /\.order: /);
  assert.match(changed((p) => { p.copper.figures.base_excess = "0.0"; }) ?? "", /\.base_excess: /);
  assert.match(changed((p) => { p.copper.figures.checks.adds_up = false; }) ?? "", /\.checks\.adds_up: /);
});
test("an unknown key, a wrong engine and a wrong state are refused", () => {
  assert.match(changed((p) => { p.extra = 1; }) ?? "", /^demand: /);
  assert.match(changed((p) => { p.engine = "metals-demand-0.2"; }) ?? "", /^demand\.engine: /);
  assert.match(changed((p) => { p.state = "ready"; }) ?? "", /^demand\.state: /);
  assert.match(changed((p) => { p.copper.figures.extra = 1; }) ?? "", /^demand\.copper\.figures: /);
});
test("a withheld part carrying figures, or without a problem, is refused", () => {
  const bad = structuredClone(withheldFixture.demand);
  bad.copper = structuredClone(fixture.demand.copper);
  assert.match(demandRefusal(bad) ?? "", /^demand\.copper: /);
  const quiet = structuredClone(withheldFixture.demand); quiet.problem = null;
  assert.match(demandRefusal(quiet) ?? "", /^demand\.problem: /);
  assert.match(changed((p) => { p.problem = "x"; }) ?? "", /^demand\.problem: /);
});
test("passages and text are checked", () => {
  assert.match(changed((p) => { p.copper.passages["tsla-motors"].quote = "a quote"; }) ?? "", /passages\.tsla-motors\.quote: /);
  assert.match(changed((p) => { p.copper.passages["tsla-motors"].state = "ok"; }) ?? "", /passages\.tsla-motors\.state: /);
  assert.match(changed((p) => { delete p.copper.text.Wind; }) ?? "", /\.text/);
});
test("a tampered demand part refuses the whole reply", () => {
  const body = structuredClone(fixture); body.demand.copper.figures.shares["Wind"] = "9.9";
  assert.match(metalsRefusal(body) ?? "", /^demand\.copper\.figures\.shares\.Wind: /);
});

// Review Focus 1: a column whose total does not rise (Stated Policies 2030 printed as 27,775, captured by
// tests/test_metals_api.py Fixtures.test_frontend_fixtures).
test("a column whose total does not rise is read: no factor, no parts", () => {
  assert.equal(demandRefusal(noRiseFixture.demand), null);
  assert.equal(metalsRefusal(noRiseFixture), null);
  const column = noRiseFixture.demand.copper.figures.columns.steps["2030"];
  assert.equal(column.rise, "0"); assert.equal(column.factor, null); assert.equal(column.parts, null);
});
test("a factor or parts in a column whose total does not rise are refused", () => {
  const flat = (edit: (part: any) => void) => {
    const part = structuredClone(noRiseFixture.demand);
    edit(part);
    return demandRefusal(part);
  };
  assert.match(flat((p) => { p.copper.figures.columns.steps["2030"].factor = "8.7"; }) ?? "",
    /^demand\.copper\.figures\.columns\.steps\.2030\.factor: /);
  assert.match(flat((p) => { p.copper.figures.columns.steps["2030"].parts = p.copper.figures.columns.cps["2030"].parts; }) ?? "",
    /^demand\.copper\.figures\.columns\.steps\.2030\.parts: /);
});

test("a row whose change from 2025 is not an exact decimal of 12 places is refused at its place, not at render", () => {
  // Steps 2030 is the middle of the three scenarios for electric vehicles, so no range or arrow check sees it, and the
  // part, falls and excess still round as before: only the change check can refuse it.
  const edit = (p: any) => { p.copper.figures.rows[3].columns.steps["2030"] = "1763.0000000000001"; };
  assert.throws(() => changeOf("794", "1763.0000000000001"));
  assert.match(changed(edit) ?? "", /^demand\.copper\.figures\.rows\[3\]\.columns\.steps\.2030: /);
  assert.match(changed((p) => { p.copper.figures.total.columns.hd["2050"] = "38066.0000000000001"; }) ?? "",
    /^demand\.copper\.figures\.total\.columns\.hd\.2050: /);
});

test("the texts hold exactly the content file's uses and keys", () => {
  assert.match(changed((p) => { p.copper.text["Grid battery storage"] = { drawing: "crate" }; }) ?? "",
    /^demand\.copper\.text: /);
  assert.match(changed((p) => { p.copper.text["Solar PV"].extra = "x"; }) ?? "", /^demand\.copper\.text\.Solar PV: /);
  assert.match(changed((p) => { delete p.copper.text["Other uses"].after; }) ?? "", /^demand\.copper\.text\.Other uses: /);
  assert.match(changed((p) => { p.copper.text.Wind.sentence = 7; }) ?? "", /^demand\.copper\.text\.Wind\.sentence: /);
  assert.match(changed((p) => { p.copper.text.Wind.backs = ["nowhere"]; }) ?? "", /^demand\.copper\.text\.Wind\.backs: /);
  assert.match(changed((p) => { p.copper.text["Electric vehicles"].key.pop(); }) ?? "",
    /^demand\.copper\.text\.Electric vehicles\.key: /);
  assert.match(changed((p) => { p.copper.text["Electric vehicles"].steps[1].extra = 1; }) ?? "",
    /^demand\.copper\.text\.Electric vehicles\.steps\[1\]: /);
  assert.match(changed((p) => { p.copper.text["Electric vehicles"].steps.pop(); }) ?? "",
    /^demand\.copper\.text\.Electric vehicles\.steps: /);
});

test("the excess's sign comes from the stored rows and total, even where it shows as under 0.1", () => {
  const f = structuredClone(fixture.demand.copper.figures);
  assert.equal(f.base_excess, "41.8"); assert.equal(excessSign(f), 1);
  assert.equal(f.columns.steps["2030"].excess, "70.0"); assert.equal(excessSign(f, { scenario: "steps", year: "2030" }), 1);
  // The eight rows add to 31,440.0119 kt in Stated Policies 2030: a printed total 0.0381 kt above them.
  f.total.columns.steps["2030"] = "31440.05";
  assert.equal(excessSign(f, { scenario: "steps", year: "2030" }), -1);
  f.total.columns.steps["2030"] = "31440.0119";
  assert.equal(excessSign(f, { scenario: "steps", year: "2030" }), 0);
});
