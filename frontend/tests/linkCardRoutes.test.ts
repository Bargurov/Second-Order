// The link-card review page's address (/link-cards/<anchor id>): an anchor id is lower-case words joined by single
// hyphens; anything else is Not Found, and an invalid percent escape is a malformed address. The page belongs to the
// Events section without an item of its own in the bar.
import assert from "node:assert/strict";
import { test } from "node:test";
import { SECTIONS, matchRoute, sectionOf } from "../src/routes.ts";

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

test("belongs to the Events section with no item of its own in the bar", () => {
  assert.deepEqual(sectionOf(matchRoute("/link-cards/unctad-hormuz-2026-03-10")), { section: "events", item: null });
  const paths = SECTIONS.flatMap((section) => [section.path, ...section.items.map((item) => item.path)]);
  assert.ok(!paths.some((path) => path.startsWith("/link-cards")), paths.join(", "));
});
