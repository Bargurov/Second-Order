// The company registry: the one list the index, the library card and the routes read.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { COMPANIES, libraryMeta } from "../src/companies.ts";
import { matchRoute } from "../src/routes.ts";

test("the registry holds FCX and Valero, each with its address and its question", () => {
  assert.deepEqual(COMPANIES.map((company) => [company.id, company.short, company.path]),
    [["fcx", "FCX", "/companies/fcx"], ["valero", "VLO", "/companies/valero"]]);
  for (const company of COMPANIES) {
    assert.ok(company.name && company.question, company.id);
    assert.deepEqual(matchRoute(company.path), { page: "company", id: company.id }, company.id);
  }
});

test("each library card has its own words: FCX's as before, Valero's in the same style (ruling R13)", () => {
  const [fcx, valero] = COMPANIES;
  assert.equal(libraryMeta(fcx), "Copper producer · figures to 30 Sep 2026");
  assert.equal(fcx.librarySummary,
    "How the copper price reaches Freeport-McMoRan's cash flow, and what held its volumes back in 2026.");
  assert.equal(libraryMeta(valero), "Petroleum refiner · figures to 30 Sep 2026");
  assert.equal(valero.librarySummary, "What changed in Valero's refining margin, operating income and cash flow in "
    + "2026, and what the company said were the drivers of those changes.");
});

test("Valero's index card asks the question its page states, the owner's wording of 2026-11-21", () => {
  // The page's question as the server sends it (the reply captured by tests/test_company_valero_api.py from
  // research/valero/page.json, whose texts pass the company pages' phrase rule).
  const reply = JSON.parse(readFileSync(new URL("./fixtures/company-valero-view.json", import.meta.url), "utf-8"));
  const valero = COMPANIES.find((company) => company.id === "valero");
  assert.equal(valero?.question, reply.page.question);
  assert.equal(valero?.question, "What changed in Valero's refining margin, operating income and cash flow in 2026, "
    + "and what did the company say were the drivers of those changes?");
});
