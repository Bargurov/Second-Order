import assert from "node:assert/strict";
import { test } from "node:test";
import { SECTIONS, matchRoute, sectionOf } from "../src/routes.ts";

test("Israel has one overview under its own section", () => {
  for (const path of ["/israel", "/israel/"]) {
    const page = matchRoute(path);
    assert.deepEqual(page, { page: "israel" });
    assert.deepEqual(sectionOf(page), { section: "israel", item: "/israel" });
  }
  assert.equal(matchRoute("/israel/private").page, "not-found");
});

test("Israel sits after Library and keeps Data reachable", () => {
  assert.deepEqual(SECTIONS.map(s => s.id), ["events", "sectors", "hypotheses", "library", "israel", "data"]);
  assert.equal(SECTIONS.find(s => s.id === "israel")?.path, "/israel");
  assert.deepEqual(sectionOf(matchRoute("/data")), { section: "data", item: "/data" });
});
