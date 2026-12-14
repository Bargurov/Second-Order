import assert from "node:assert/strict";
import { test } from "node:test";
import { matchRoute, sectionOf } from "../src/routes.ts";

for (const [path, name, item] of [
  ["/events/mechanisms/distillate", "mechanism", "/events/chains"],
  ["/events/mechanisms/unctad-hormuz-2026-03-10", "mechanism", "/events/chains"],
  ["/companies/exposure", "issuer-engine", "/companies"],
  ["/fuels/balance", "physical-balance", "/fuels"],
  ["/israel/analogues", "israel-analogues", "/israel"],
]) test(path + " has a reachable parent and accepts a trailing slash", () => {
  for (const suffix of ["", "/"]) {
    const route = matchRoute(path + suffix);
    assert.equal(route.page, name);
    assert.equal(sectionOf(route).item, item);
  }
  assert.equal(matchRoute(path + "/extra").page, "not-found");
});
