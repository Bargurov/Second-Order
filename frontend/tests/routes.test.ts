// Route parsing: malformed addresses are Not Found pages, valid deep links and ?leg= keep working.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  DRAFT_BASE, analyzeHref, forwardedDraft, forwardedEvents, isAnalyzePath, matchRoute, requestedEntry, requestedLeg, safeDecode, sectionOf, SECTIONS,
  type SectionId,
} from "../src/routes.ts";

const ID = "1499697aff5a1af3abe29c51a9f01e24f3e1481de69b50ba240c334a4d25b551";

test("valid deep links resolve to the dossier ID", () => {
  assert.deepEqual(matchRoute("/"), { page: "home" });
  assert.deepEqual(matchRoute(`/h/${ID}`), { page: "dossier", id: ID });
  assert.deepEqual(matchRoute(`/h/${ID}/`), { page: "dossier", id: ID });
  assert.deepEqual(matchRoute("/h/%31%3499"), { page: "dossier", id: "1499" });
  assert.deepEqual(matchRoute("/h/abc%20def"), { page: "dossier", id: "abc def" });
});

test("invalid percent escapes are a Not Found address, not an exception", () => {
  for (const path of ["/h/%", "/h/%Z1", "/h/abc%", "/h/%%41", "/h/%4"]) {
    assert.doesNotThrow(() => matchRoute(path), path);
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "malformed" }, path);
  }
});

test("invalid UTF-8 sequences are a Not Found address", () => {
  // Bad continuation, truncated sequence, invalid byte, encoded surrogate, overlong encoding.
  for (const path of ["/h/%C3%28", "/h/%E0%A4", "/h/%FF", "/h/%ED%A0%80", "/h/%C0%AF"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "malformed" }, path);
  }
});

test("the Method page has one address, with or without a trailing slash", () => {
  assert.deepEqual(matchRoute("/method"), { page: "method" });
  assert.deepEqual(matchRoute("/method/"), { page: "method" });
});

test("the fuels page has one address, with or without a trailing slash", () => {
  assert.deepEqual(matchRoute("/fuels"), { page: "fuels" });
  assert.deepEqual(matchRoute("/fuels/"), { page: "fuels" });
  for (const path of ["/fuels/x", "/Fuels", "/fuel"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("unknown paths stay Not Found", () => {
  for (const path of ["/x", "/h", "/h/", `/h/${ID}/extra`, "/methods", "/method/x", "/Method"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("only URIError is treated as a malformed address", () => {
  assert.equal(safeDecode("%E2%82%AC"), "€");
  assert.equal(safeDecode("%E2%82"), null);
});

test("the ?leg= selection survives refresh and tolerates malformed escapes", () => {
  assert.equal(requestedLeg("?leg=secondary"), "secondary");
  assert.equal(requestedLeg("?leg=primary&x=1"), "primary");
  assert.equal(requestedLeg(""), null);
  assert.doesNotThrow(() => requestedLeg("?leg=%"));
  assert.doesNotThrow(() => requestedLeg("?leg=%C3%28"));
});

test("market context has a list address and one address per saved event or Inbox entry", () => {
  assert.deepEqual(matchRoute("/market-context"), { page: "market-context" });
  assert.deepEqual(matchRoute("/market-context/"), { page: "market-context" });
  assert.deepEqual(matchRoute("/market-context/inbox/fed-monetary%3A0123456789abcdef0123"),
                   { page: "market-context-event", kind: "inbox", id: "fed-monetary:0123456789abcdef0123" });
  assert.deepEqual(matchRoute("/market-context/capture/20261005T080159226239Z-fcf7bcfead4c/"),
                   { page: "market-context-event", kind: "capture", id: "20261005T080159226239Z-fcf7bcfead4c" });
  assert.deepEqual(matchRoute("/market-context/inbox/%E0%A4"), { page: "not-found", reason: "malformed" });
  for (const path of ["/market-context/other/x", "/market-context/inbox", "/market-context/inbox/a/b", "/Market-context"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("the case library has a list address and one address per case", () => {
  assert.deepEqual(matchRoute("/library"), { page: "library" });
  assert.deepEqual(matchRoute("/library/"), { page: "library" });
  assert.deepEqual(matchRoute("/library/fomc-2025-03-19"), { page: "library-case", id: "fomc-2025-03-19" });
  assert.deepEqual(matchRoute("/library/cpi-2025-07-15/"), { page: "library-case", id: "cpi-2025-07-15" });
  assert.deepEqual(matchRoute("/library/%E0%A4"), { page: "not-found", reason: "malformed" });
  for (const path of ["/library/a/b", "/libraries", "/Library"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("historical cases have their own address under the case library", () => {
  assert.deepEqual(matchRoute("/library/historical/bis-2022-10-07"), { page: "historical-case", id: "bis-2022-10-07" });
  assert.deepEqual(matchRoute("/library/historical/bis-2022-10-07/"), { page: "historical-case", id: "bis-2022-10-07" });
  assert.deepEqual(matchRoute("/library/historical/%E0%A4"), { page: "not-found", reason: "malformed" });
  assert.deepEqual(matchRoute("/library/fomc-2025-01-29"), { page: "library-case", id: "fomc-2025-01-29" });
  assert.deepEqual(matchRoute("/library/historical/a/b"), { page: "not-found", reason: "unknown" });
});

test("the metals comparison has one address, with or without a trailing slash", () => {
  assert.deepEqual(matchRoute("/metals"), { page: "metals" });
  assert.deepEqual(matchRoute("/metals/"), { page: "metals" });
  for (const path of ["/metals/x", "/metals/copper/", "/Metals", "/metal"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("/metals/aluminum and its trailing slash open the aluminium page", () => {
  assert.deepEqual(matchRoute("/metals/aluminum"), { page: "metals-aluminum" });
  assert.deepEqual(matchRoute("/metals/aluminum/"), { page: "metals-aluminum" });
  for (const path of ["/metals/aluminium", "/metals/Aluminum", "/metals/aluminum/x", "/metals/aluminum//"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("the aluminium page keeps Sectors and Metals current", () => {
  for (const path of ["/metals/aluminum", "/metals/aluminum/"]) {
    assert.deepEqual(sectionOf(matchRoute(path)), { section: "sectors", item: "/metals" }, path);
  }
  const sectors = SECTIONS.find((section) => section.id === "sectors")!;
  assert.ok(sectors.items.every((item) => !/alumin/i.test(item.label) && !item.path.includes("aluminum")));
});

test("/metals still opens the comparison and /metals/other is not found", () => {
  assert.deepEqual(matchRoute("/metals"), { page: "metals" });
  assert.deepEqual(matchRoute("/metals/"), { page: "metals" });
  for (const path of ["/metals/other", "/metals/copper", "/metals/%E0%A4"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("the company index and each company page have one address, with or without a trailing slash", () => {
  assert.deepEqual(matchRoute("/companies"), { page: "companies" });
  assert.deepEqual(matchRoute("/companies/"), { page: "companies" });
  for (const id of ["fcx", "valero"]) {
    assert.deepEqual(matchRoute(`/companies/${id}`), { page: "company", id });
    assert.deepEqual(matchRoute(`/companies/${id}/`), { page: "company", id });
  }
  for (const path of ["/companies/FCX", "/companies/fcx/x", "/companies/scco", "/companies/xom", "/companies/valero/x"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("the Companies item opens the index and is current on the index and on both company pages", () => {
  const row = SECTIONS.find((section) => section.id === "sectors")!.items;
  assert.deepEqual(row.map((item) => [item.label, item.path]),
    [["Metals", "/metals"], ["Fuels", "/fuels"], ["Companies", "/companies"]]);
  for (const path of ["/companies", "/companies/fcx", "/companies/valero"]) {
    assert.deepEqual(sectionOf(matchRoute(path)), { section: "sectors", item: "/companies" }, path);
  }
});

test("the copper event chains page has one address, with or without a trailing slash", () => {
  assert.deepEqual(matchRoute("/theses/copper/events"), { page: "copper-events" });
  assert.deepEqual(matchRoute("/theses/copper/events/"), { page: "copper-events" });
  for (const path of ["/theses/copper/events/x", "/theses/copper/event", "/theses/Copper/events"]) {
    assert.notDeepEqual(matchRoute(path), { page: "copper-events" }, path);
  }
  assert.deepEqual(matchRoute("/theses/copper/events/x"), { page: "not-found", reason: "unknown" });
});

test("the copper desk has one address, and each comparison one address under it", () => {
  assert.deepEqual(matchRoute("/copper"), { page: "copper-desk" });
  assert.deepEqual(matchRoute("/copper/"), { page: "copper-desk" });
  assert.deepEqual(matchRoute("/copper/comparisons/synthetic-annual-to-quarter"),
                   { page: "copper-comparison", id: "synthetic-annual-to-quarter" });
  assert.deepEqual(matchRoute("/copper/comparisons/fcx-10k-2025-to-10q-2026q3/"),
                   { page: "copper-comparison", id: "fcx-10k-2025-to-10q-2026q3" });
  assert.deepEqual(matchRoute("/copper/comparisons/%61bc"), { page: "copper-comparison", id: "abc" });
  for (const path of ["/Copper", "/copper/x", "/copper/comparisons", "/copper/comparisons/", "/copper/comparisons/a/b",
    "/copper/notes"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
});

test("a malformed comparison id is a Not Found address, never a comparison page", () => {
  // An id is lower-case letters and digits in words joined by single hyphens; anything else is not served.
  for (const path of ["/copper/comparisons/Annual-to-quarter", "/copper/comparisons/a--b", "/copper/comparisons/-a",
    "/copper/comparisons/a-", "/copper/comparisons/a_b", "/copper/comparisons/a.b", "/copper/comparisons/a%20b",
    "/copper/comparisons/..%2Fnotes", "/copper/comparisons/%D7%90"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "unknown" }, path);
  }
  for (const path of ["/copper/comparisons/%", "/copper/comparisons/%E0%A4", "/copper/comparisons/a%ZZ"]) {
    assert.deepEqual(matchRoute(path), { page: "not-found", reason: "malformed" }, path);
  }
});

test("every address of the design resolves to its page and its section", () => {
  const table: [string, string, SectionId, string | null][] = [
    ["/", "home", "events", "/"], ["/events", "events", "events", "/"],
    ["/events/analyze", "events-analyze", "events", "/events/analyze"], ["/events/analyze/", "events-analyze", "events", "/events/analyze"],
    ["/inbox/bis-snapshot", "bis-snapshot", "events", "/"],
    ["/events/inbox/fed-monetary:0123456789abcdef0123", "event-overview", "events", "/"],
    ["/events/capture/c1", "event-overview", "events", "/"],
    ["/analyses", "analyses", "events", "/analyses"], ["/events/capture/c1/research", "research-analysis", "events", "/analyses"],
    ["/market-context", "market-context", "events", "/market-context"],
    ["/market-context/inbox/x", "market-context-event", "events", "/market-context"],
    ["/sectors", "sectors", "sectors", null], ["/metals", "metals", "sectors", "/metals"],
    ["/metals/aluminum", "metals-aluminum", "sectors", "/metals"],
    ["/copper", "copper-desk", "sectors", "/metals"], ["/copper/comparisons/a-b", "copper-comparison", "sectors", "/metals"],
    ["/theses/copper", "thesis", "sectors", "/metals"], ["/theses/copper/versions/1", "thesis", "sectors", "/metals"],
    ["/theses/copper/tools", "copper-tools", "sectors", "/metals"], ["/theses/copper/events", "copper-events", "sectors", "/metals"],
    ["/theses/other", "thesis", "sectors", null], ["/fuels", "fuels", "sectors", "/fuels"],
    ["/companies/fcx", "company", "sectors", "/companies"],
    ["/companies/valero", "company", "sectors", "/companies"], ["/companies", "companies", "sectors", "/companies"],
    ["/tracker", "tracker", "hypotheses", "/tracker"], ["/h/abc", "dossier", "hypotheses", "/tracker"],
    ["/hypotheses", "hypotheses", "hypotheses", "/hypotheses"], ["/hypotheses/abc", "hypothesis", "hypotheses", "/hypotheses"],
    ["/hypotheses/abc/assessments/e", "hypothesis-assessment", "hypotheses", "/hypotheses"],
    ["/hypotheses/abc/dossiers/e", "hypothesis-dossier", "hypotheses", "/hypotheses"],
    ["/findings", "findings", "hypotheses", "/findings"], ["/findings/2026-10-01", "findings-occasion", "hypotheses", "/findings"],
    ["/findings/g17", "findings-g17", "hypotheses", "/findings"], ["/method", "method", "hypotheses", "/method"],
    ["/library", "library", "library", "/library"], ["/library/x", "library-case", "library", "/library"],
    ["/library/historical/x", "historical-case", "library", "/library"], ["/library/research/x", "research", "library", "/library"],
  ];
  for (const [path, page, section, item] of table) {
    const route = matchRoute(path);
    assert.equal(route.page, page, path);
    assert.deepEqual(sectionOf(route), { section, item }, path);
  }
  assert.deepEqual(sectionOf(matchRoute("/nothing-here")), { section: null, item: null });
});

test("/tracker is the Tracker and never a hypothesis or a Dossier", () => {
  assert.equal(matchRoute("/tracker").page, "tracker");
  assert.equal(matchRoute("/tracker/").page, "tracker");
});

test("drafts open on the Analyze an event page", () => {
  assert.equal(DRAFT_BASE, "/events/analyze");
});

test("an old draft address, on the old home or the Events page, is forwarded with its whole query", () => {
  assert.equal(forwardedDraft("?draft=abc&from=%2Fanalyses"), "/events/analyze?draft=abc&from=%2Fanalyses");
  assert.equal(forwardedDraft("?draft=abc"), "/events/analyze?draft=abc");
  assert.equal(forwardedDraft(""), null);
  assert.equal(forwardedDraft("?leg=1"), null);
});

test("the Analyze an event page is recognised with or without a trailing slash, and no other page is", () => {
  assert.equal(isAnalyzePath("/events/analyze"), true);
  assert.equal(isAnalyzePath("/events/analyze/"), true);
  for (const path of ["/", "/events", "/analyses", "/events/capture/c1", "/events/inbox/analyze", "/tracker"]) {
    assert.equal(isAnalyzePath(path), false, path);
  }
});

test("analyzeHref opens the form empty or with one entry, which requestedEntry reads back", () => {
  assert.equal(analyzeHref(), "/events/analyze");
  const id = "fed-monetary:0123456789abcdef0123";
  assert.equal(analyzeHref(id), "/events/analyze?inbox=fed-monetary%3A0123456789abcdef0123");
  assert.equal(requestedEntry(new URL(analyzeHref(id), "http://x").search), id);
  assert.equal(requestedEntry("?inbox=bis-snapshot%3A2026-10-01_press-release"), "bis-snapshot:2026-10-01_press-release");
  for (const search of ["", "?draft=abc", "?inbox=", "?inbox=no-colon", "?inbox=a%3Ab%2Fc", "?inbox=%3Aabc",
                        `?inbox=a%3A${"b".repeat(200)}`]) {
    assert.equal(requestedEntry(search), null, search);
  }
});

test("matches /events/chains", () => {
  assert.deepEqual(matchRoute("/events/chains"), { page: "chains" });
  assert.deepEqual(matchRoute("/events/chains/"), { page: "chains" });
});

test("matches /events/chains/<id> before the overview pattern", () => {
  assert.deepEqual(matchRoute("/events/chains/refinery-runs-and-the-crack"),
    { page: "chain", id: "refinery-runs-and-the-crack" });
  assert.deepEqual(matchRoute("/events/chains/refinery-runs/"), { page: "chain", id: "refinery-runs" });
  assert.deepEqual(matchRoute("/events/inbox/x"), { page: "event-overview", kind: "inbox", id: "x" });
  assert.deepEqual(matchRoute("/events/chains/%"), { page: "not-found", reason: "malformed" });
  assert.deepEqual(matchRoute("/events/chains/Bad_Id"), { page: "not-found", reason: "unknown" });
  assert.deepEqual(matchRoute("/events/chains/a/b"), { page: "not-found", reason: "unknown" });
});

test("the Events row lists Chains fourth", () => {
  const events = SECTIONS.find((section) => section.id === "events")!;
  assert.deepEqual(events.items.map((item) => item.label),
    ["Feed", "Analyze an event", "My analyses", "Chains", "Market context"]);
  assert.equal(events.items[3].path, "/events/chains");
});

test("both chain pages belong to Events › Chains", () => {
  for (const path of ["/events/chains", "/events/chains/some-chain"]) {
    assert.deepEqual(sectionOf(matchRoute(path)), { section: "events", item: "/events/chains" }, path);
  }
});

test("the Sectors row has one Metals entry: copper is reached from the Metals page, not from the row", () => {
  const sectors = SECTIONS.find((section) => section.id === "sectors")!;
  assert.deepEqual(sectors.items.map((item) => item.label), ["Metals", "Fuels", "Companies"]);
  assert.equal(sectors.items[0].path, "/metals");
  assert.equal(sectors.items[1].path, "/fuels");
  assert.ok(sectors.items.every((item) => !/copper/i.test(item.label) && item.path !== "/copper"));
});

test("every copper address keeps its page and marks Metals in the Sectors row", () => {
  const pages: [string, string][] = [["/copper", "copper-desk"], ["/copper/", "copper-desk"],
    ["/copper/comparisons/a-b", "copper-comparison"], ["/theses/copper", "thesis"], ["/theses/copper/", "thesis"],
    ["/theses/copper/versions/2", "thesis"], ["/theses/copper/tools", "copper-tools"],
    ["/theses/copper/events", "copper-events"]];
  for (const [path, page] of pages) {
    const route = matchRoute(path);
    assert.equal(route.page, page, path);
    assert.deepEqual(sectionOf(route), { section: "sectors", item: "/metals" }, path);
  }
  // Another thesis is no metal's page: Sectors is marked, and no item of its row.
  assert.deepEqual(sectionOf(matchRoute("/theses/other")), { section: "sectors", item: null });
});

test("/ is the Events home, the Desk leaves the bar, and the Events row starts with Feed at /", () => {
  assert.deepEqual(matchRoute("/"), { page: "home" });
  assert.deepEqual(SECTIONS.map((section) => section.id), ["events", "sectors", "hypotheses", "library", "israel", "data"]);
  const events = SECTIONS[0];
  assert.equal(events.path, "/");
  assert.deepEqual(events.items, [{ label: "Feed", path: "/" }, { label: "Analyze an event", path: "/events/analyze" },
    { label: "My analyses", path: "/analyses" }, { label: "Chains", path: "/events/chains" },
    { label: "Market context", path: "/market-context" }]);
  assert.deepEqual(sectionOf(matchRoute("/")), { section: "events", item: "/" });
  assert.deepEqual(sectionOf(matchRoute("/events/inbox/fed-monetary:0123456789abcdef0123")), { section: "events", item: "/" });
  assert.deepEqual(sectionOf(matchRoute("/inbox/bis-snapshot")), { section: "events", item: "/" });
  assert.deepEqual(sectionOf(matchRoute("/events/analyze")), { section: "events", item: "/events/analyze" });
});

test("/events forwards to the home keeping its query and hash, and an old ?draft= still goes to Analyze", () => {
  assert.equal(forwardedEvents("/events", "?type=news", "#x"), "/?type=news#x");
  assert.equal(forwardedEvents("/events/", "", ""), "/");
  assert.equal(forwardedEvents("/events", "?draft=1", ""), null);
  assert.equal(forwardedDraft("?draft=1"), "/events/analyze?draft=1");
  assert.equal(forwardedEvents("/events/chains", "", ""), null);
  assert.equal(forwardedEvents("/", "?type=news", ""), null);
});

test("/events/record is the Call record page, with or without a trailing slash, in the Events section", () => {
  assert.deepEqual(matchRoute("/events/record"), { page: "record" });
  assert.deepEqual(matchRoute("/events/record/"), { page: "record" });
  assert.equal(matchRoute("/events/record/x").page, "not-found");
  assert.deepEqual(sectionOf({ page: "record" }), { section: "events", item: "/" });
});

test("/data is the Data Hub overview and /data/series/<id> one series, in the Data section", () => {
  assert.deepEqual(matchRoute("/data"), { page: "data" });
  assert.deepEqual(matchRoute("/data/"), { page: "data" });
  assert.deepEqual(matchRoute("/data/series/eia%3ARBRTE"), { page: "data-series", hubId: "eia:RBRTE" });
  assert.deepEqual(matchRoute("/data/series/h15%3ARIFLGFCY02_N.B"), { page: "data-series", hubId: "h15:RIFLGFCY02_N.B" });
  assert.deepEqual(matchRoute("/data/series/%E0%A4%A"), { page: "not-found", reason: "malformed" });
  for (const path of ["/data/series", "/data/series/", "/data/other", "/data/series/a/b"]) {
    assert.equal(matchRoute(path).page, "not-found", path);
  }
  const data = SECTIONS.find((section) => section.id === "data")!;
  assert.deepEqual({ label: data.label, path: data.path, items: data.items },
    { label: "Data", path: "/data", items: [{ label: "Overview", path: "/data" }] });
  assert.deepEqual(sectionOf({ page: "data" }), { section: "data", item: "/data" });
  assert.deepEqual(sectionOf({ page: "data-series", hubId: "eia:RBRTE" }), { section: "data", item: "/data" });
});
