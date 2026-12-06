// The Hormuz link-card review page's address (/link-cards/<anchor id>): an anchor id is lower-case words joined by
// single hyphens; anything else is Not Found, and an invalid percent escape is a malformed address.
import assert from "node:assert/strict";
import { test } from "node:test";
import { matchRoute } from "../src/routes.ts";

test("matches one report's link cards by its anchor id", () => {
  assert.deepEqual(matchRoute("/link-cards/unctad-hormuz-2026-03-10"),
    { page: "link-cards", anchor: "unctad-hormuz-2026-03-10" });
  assert.deepEqual(matchRoute("/link-cards/unctad-hormuz-2026-03-10/"),
    { page: "link-cards", anchor: "unctad-hormuz-2026-03-10" });
});

test("refuses any other anchor and the bare folder", () => {
  for (const path of ["/link-cards/Unctad", "/link-cards/a--b", "/link-cards/a%2Fb", "/link-cards/-a", "/link-cards",
    "/link-cards/a/b"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
  assert.deepEqual(matchRoute("/link-cards/%E0%A4%A"), { page: "not-found", reason: "malformed" });
});
