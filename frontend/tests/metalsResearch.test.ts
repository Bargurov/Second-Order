// The Metals page's deep research entries: copper and aluminum, and every link it holds opens a copper page under Metals.
import assert from "node:assert/strict";
import { test } from "node:test";
import { ALUMINUM_RESEARCH, COPPER_RESEARCH } from "../src/metalsResearch.ts";
import { matchRoute, sectionOf } from "../src/routes.ts";

const COPPER_PAGES = ["copper-desk", "thesis", "copper-tools", "copper-events"];

test("the entry opens the copper desk, and each page it lists is a copper page marked Metals", () => {
  assert.equal(COPPER_RESEARCH.name, "Copper");
  assert.equal(COPPER_RESEARCH.path, "/copper");
  assert.deepEqual(COPPER_RESEARCH.pages.map((page) => page.path),
    ["/copper", "/theses/copper", "/theses/copper/tools", "/theses/copper/events"]);
  for (const path of [COPPER_RESEARCH.path, ...COPPER_RESEARCH.pages.map((page) => page.path)]) {
    const route = matchRoute(path);
    assert.ok(COPPER_PAGES.includes(route.page), path);
    assert.ok(route.page !== "thesis" || route.id === "copper", path);
    assert.deepEqual(sectionOf(route), { section: "sectors", item: "/metals" }, path);
  }
});

test("the strip's second entry is the aluminum page, and the sentence names both metals", () => {
  assert.equal(ALUMINUM_RESEARCH.name, "Aluminum");
  assert.equal(ALUMINUM_RESEARCH.path, "/metals/aluminum");
  assert.equal(ALUMINUM_RESEARCH.line,
    "From bauxite to metal: the three stages, electricity at the smelter and one documented case.");
  assert.equal(COPPER_RESEARCH.only,
    "Copper and aluminum have deep research. The comparison on this page covers every metal in the picker.");
});

test("By metal's link to \"What drives demand\" opens the aluminum page at the block", () => {
  const address = new URL(ALUMINUM_RESEARCH.demand, "http://localhost");
  assert.equal(ALUMINUM_RESEARCH.demand, "/metals/aluminum#demand");
  assert.equal(address.pathname, ALUMINUM_RESEARCH.path);
  assert.equal(address.hash, "#demand");
  assert.deepEqual(matchRoute(address.pathname), { page: "metals-aluminum" });
});

test("each listed page has a label and one short line, and no metal but copper and aluminum is offered", () => {
  for (const page of COPPER_RESEARCH.pages) {
    assert.ok(page.label.length > 0 && page.line.length > 0 && page.line.length <= 120, page.path);
    assert.ok(page.line.endsWith("."), page.path);
  }
  assert.ok(COPPER_RESEARCH.line.length > 0 && COPPER_RESEARCH.line.length <= 120);
  const words = [COPPER_RESEARCH.line, ...COPPER_RESEARCH.pages.flatMap((page) => [page.label, page.line])]
    .join(" ").toLowerCase();
  for (const metal of ["lithium", "cobalt", "nickel", "rare earth", "silver", "gold", "zinc"]) {
    assert.ok(!words.includes(metal), metal);
  }
});
