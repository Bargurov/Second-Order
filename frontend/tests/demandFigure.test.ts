// The two-totals figure's geometry (demandFigure.ts, spec 3.3): the upper bar spans 2025 plus the chosen column's rise,
// so the lower bar (the figure's full width) enlarges its end piece by the stated factor in every column.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { rangeBar, rangeStyle, upperBar } from "../src/demandFigure.ts";
import { noRise, partsLine } from "../src/demandCopy.ts";
import { twoTotals } from "../src/metalsDemand.ts";

const near = (actual: number, expected: number, within = 1e-9) =>
  assert.ok(Math.abs(actual - expected) <= within, `${actual} is not ${expected}`);

test("Stated Policies 2030: the solid part and the end piece are twoTotals' widths of the whole bar", () => {
  const g = upperBar("27775", "3595", "794", "969", "2.9", "27.0", false);
  assert.equal(g.solid, 88.54); assert.equal(g.end, 11.46); assert.equal(g.factor, "8.7");
  assert.equal(g.useInSolid, "2.9%"); assert.equal(g.changeInEnd, "27.0%");
  near(g.funnel as number, 885.4);
  near((g.guide as [number, number])[0], (88.54 + 11.46 * 0.27) * 10); near((g.guide as [number, number])[1], 270);
});
test("Current Policies 2030: the solid part widens and the end piece narrows with the rise", () => {
  const g = upperBar("27775", "3017", "794", "829", "2.9", "27.5", false);
  assert.equal(g.solid, 90.2); assert.equal(g.end, 9.8); assert.equal(g.factor, "10.2");
});
test("the drawn enlargement, full width over the end piece, is the stated factor in every column of the sheet", () => {
  const view = JSON.parse(readFileSync(new URL("./fixtures/metals-view.json", import.meta.url), "utf-8"));
  const f = view.demand.copper.figures;
  const ev = f.rows.find((row: { label: string }) => row.label === "Electric vehicles");
  let columns = 0;
  for (const scenario of ["cps", "steps", "hd"]) for (const year of ["2030", "2035", "2040", "2045", "2050"]) {
    const column = f.columns[scenario][year];
    const change = String(Number(ev.columns[scenario][year]) - Number(ev.base));
    const g = upperBar(f.total.base, column.rise, ev.base, change, f.shares["Electric vehicles"],
      column.parts["Electric vehicles"], column.falls.includes("Electric vehicles"));
    assert.equal(g.factor, column.factor, `${scenario} ${year}`);
    // The end piece is shown at two decimals, so the drawn ratio rounds to the stated factor at one.
    assert.equal((100 / g.end).toFixed(1), column.factor, `${scenario} ${year}`);
    near(g.solid + g.end, 100, 1e-9);
    columns += 1;
  }
  assert.equal(columns, 15);
});
test("a total that does not rise: the solid part is the whole bar; no end piece, funnel or factor", () => {
  const g = upperBar("27775", "0", "794", "0", "2.9", null, false);
  assert.equal(g.solid, 100); assert.equal(g.end, 0); assert.equal(g.factor, null);
  assert.equal(g.funnel, null); assert.equal(g.guide, null); assert.equal(g.changeInEnd, null);
});
test("a falling use draws no piece in the end piece and no guide line; under 0.1 is 1 px", () => {
  const g = upperBar("27775", "3595", "794", "-10", "2.9", "-0.3", true);
  assert.equal(g.changeInEnd, null); assert.equal(g.guide, null);
  assert.equal(upperBar("27775", "3595", "0.00585", "0.001", "under 0.1", "under 0.1", false).useInSolid, "1px");
});
test("range bars: 0 to 100%; a fall left of its zero mark to the same scale; over 100% stretches; under 0.1 is 1 px", () => {
  assert.deepEqual(rangeBar("27.0"), { left: 0, width: 27, zero: null, fall: false, empty: false });
  const fall = rangeBar("-3.7");
  near(fall.left, 0); near(fall.width as number, (3.7 / 103.7) * 100); near(fall.zero as number, (3.7 / 103.7) * 100);
  assert.equal(fall.fall, true);
  const over = rangeBar("125.0");
  near(over.width as number, 100); assert.equal(over.zero, null);
  assert.deepEqual(rangeBar("under 0.1"), { left: 0, width: null, zero: null, fall: false, empty: false });
  assert.equal(rangeBar("0.0").empty, true);
});
test("a fall that shows as under 0.1 takes its sign from the stored figures: 1 px left of its zero mark", () => {
  const bar = rangeBar("under 0.1", true);
  assert.deepEqual(bar, { left: 0, width: null, zero: 0, fall: true, empty: false });
  assert.deepEqual(rangeStyle(bar), { left: "0%", width: "1px", zero: "2px" });
  assert.deepEqual(rangeStyle(rangeBar("under 0.1", false)), { left: "0%", width: "1px", zero: null });
  assert.deepEqual(rangeStyle(rangeBar("27.0")), { left: "0%", width: "27%", zero: null });
  const fall = rangeStyle(rangeBar("-3.7", true));
  assert.equal(fall.left, "0%"); assert.equal(fall.zero, `${(3.7 / 103.7) * 100}%`);
});
test("the no-rise column of the captured reply: no factor, no funnel, no part, and the stated line", () => {
  const view = JSON.parse(readFileSync(new URL("./fixtures/metals-demand-no-rise.json", import.meta.url), "utf-8"));
  const f = view.demand.copper.figures;
  const ev = f.rows.find((row: { label: string }) => row.label === "Electric vehicles");
  const column = f.columns.steps["2030"];
  const change = String(Number(ev.columns.steps["2030"]) - Number(ev.base));
  const g = upperBar(f.total.base, column.rise, ev.base, change, f.shares["Electric vehicles"], column.parts, false);
  assert.equal(column.parts, null);
  assert.equal(g.factor, null); assert.equal(g.funnel, null); assert.equal(g.guide, null); assert.equal(g.changeInEnd, null);
  assert.equal(g.solid, 100); assert.equal(g.end, 0);
  assert.equal(twoTotals(f.total.base, column.rise, ev.base, change).factor, null);
  assert.equal(noRise("2030"), "The total does not rise between 2025 and 2030 in this scenario, so no part of a rise is shown.");
  const parts = [["cps", "Current Policies scenario"], ["steps", "Stated Policies scenario"], ["hd", "High Demand scenario"]]
    .map(([key, scenario]) => ({ scenario, part: f.columns[key]["2030"].parts?.["Electric vehicles"] ?? null }));
  assert.match(partsLine("2030", parts), /no part \(Stated Policies: the total does not rise\)/);
  assert.notEqual(f.columns.cps["2030"].factor, null);
});
