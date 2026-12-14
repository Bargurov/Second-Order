// The Valero page's own decisions (src/companyValeroPage.ts), against Valero's replies captured from the server
// (tests/fixtures/company-valero-*.json): its tabs and views, the authorship stamp, the words for bases and sources,
// which tables a Numbers view shows, the bridges, their check rows and why a withheld cell is withheld (Review focus 3),
// the differences recorded, the Houston card's dates, the figure detail's cross-check lines, the spec's fixed wording,
// and that the Valero page imports no fuels module. The components only lay these out.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fetchCompany, figureKind } from "../src/companyResearch.ts";
import { REFERENCE_CAPTION } from "../src/companySections.ts";
import {
  ROUNDING_WORDS, VALERO_SUBS, VALERO_TABS, answerSource, barLayout, barsReasons, basisWords03, checkLines, columnUnits,
  decisionSource, differenceOf, differencesUsing, estimateGroups, isBridge, isCheckRow, pageWords, periodShort,
  signedByDirection, sourceShort, tablesFor, whyWithheld,
} from "../src/companyValeroPage.ts";

const VIEW = "company-valero-view.json";
const MISSING = "company-valero-release-missing.json";
const CHANGED = "company-valero-news-changed.json";
const TENQ = "company-valero-10q-missing.json";
const texts = new Map<string, string>();
const fixture = (name = VIEW): any => {
  if (!texts.has(name)) texts.set(name, readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
  return JSON.parse(texts.get(name)!);
};
const words = (block: any) => block.segments.map((part: any) => part.text ?? "").join("");
const view = (body: any, id: string) => body.page.numbers.views.find((item: any) => item.id === id);

// The spec's fixed wording (2026-11-16 design, section 7.4).
const CRACK_NOTE = "This project's crack is a benchmark on the fuels page: New York Harbor gasoline and diesel, two to one, "
  + "against EIA's Brent spot, before every cost. It is not shown here, and it is not Valero's margin.";
const REGION_NOTE = "North Atlantic: Pembroke (United Kingdom) and Quebec City (Canada).";

test("six tabs as the spec names them, and the Numbers views of the reply in the hash", () => {
  assert.deepEqual(VALERO_TABS.map((tab) => [tab.id, tab.label]), [["overview", "Overview"], ["business", "Business"],
    ["numbers", "Numbers"], ["mechanisms", "From prices to cash"], ["questions", "Open questions"],
    ["method", "Method & sources"]]);
  assert.deepEqual(VALERO_SUBS, ["numbers"]);
  assert.deepEqual(fixture().page.numbers.views.map((item: any) => item.id), ["q", "9m", "year"]);
});

test("display approval requires the server date, even if the packet claims approval", async (t) => {
  const body = fixture();
  body.displayApprovedOn = "2026-12-14";
  body.page.review.state = "reviewed";
  const headers = new Headers();
  t.mock.method(globalThis, "fetch", async () => Response.json(body, { headers }));
  for (const date of [null, "bad", "2026-02-30", "2026-12-14"]) {
    if (date) headers.set("X-Company-Display-Approved-On", date);
    const loaded = await fetchCompany("valero", new AbortController().signal);
    assert.equal(loaded.state, "ready");
    assert.equal(loaded.data.displayApprovedOn, date === "2026-12-14" ? date : null);
  }
});

test("every basis in the reply reads in words, never as a key", () => {
  const bases = new Set(Object.values<any>(fixture().records).filter((r) => r.kind !== "assumption").map((r) => r.basis));
  for (const basis of bases) assert.doesNotMatch(basisWords03(String(basis)), /[_:]\S|^[a-z_]+:[a-z_]+$/, String(basis));
  assert.equal(basisWords03("segment:refining"), "segment: Refining");
  assert.equal(basisWords03("region:gulf_coast"), "region: U.S. Gulf Coast");
  assert.equal(basisWords03("market_reference"), "company market reference");
  assert.equal(basisWords03("company_definition"), "company definition");
  assert.equal(basisWords03("refinery:st_charles"), "refinery: St. Charles");
  assert.equal(basisWords03("joint_venture:dgd"), "joint venture: DGD");
});

test("each source has a short name from its own form and date, and the five differ", () => {
  const names = fixture().sources.map(sourceShort);
  assert.deepEqual(names, ["Form 10-K, 25 Feb 2026", "Form 10-Q, 28 Oct 2026", "News release, 22 Oct 2026",
    "News release, 30 Oct 2026", "News release, 29 Jan 2026"]);
});

test("a Numbers view shows only its own regions and references tables, one period length each", () => {
  const body = fixture();
  for (const id of ["q", "9m", "year"]) {
    const regions = tablesFor(body.page.sections.regions.tables, id);
    const references = tablesFor(body.page.sections.references.tables, id);
    assert.equal(regions.length, 2, id);
    assert.equal(references.length, 2, id);
    const kinds = new Set([...regions, ...references].flatMap((table: any) => table.rows.flatMap((row: any) =>
      row.ids.filter(Boolean).map((rid: string) => body.records[rid].period.kind))));
    assert.deepEqual([...kinds], [{ q: "quarter", "9m": "nine_months", year: "year" }[id]], id);
  }
});

test("a region table's columns carry their own units, since each row crosses four measures", () => {
  const body = fixture();
  assert.deepEqual(columnUnits(body.page.sections.regions.tables[0], body.records),
    ["thousand barrels per day", "US$ million", "US$ per barrel", "US$ million"]);
});

test("the bridges are the tables holding c-bridge records: A and B in each view, C in nine months only", () => {
  const body = fixture();
  const bridges = (id: string) => view(body, id).more.filter(isBridge).map((table: any) => table.title.slice(0, 8));
  assert.deepEqual(bridges("q"), ["Bridge A", "Bridge B"]);
  assert.deepEqual(bridges("9m"), ["Bridge A", "Bridge B", "Bridge C"]);
  assert.deepEqual(bridges("year"), ["Bridge A", "Bridge B"]);
  assert.equal(isBridge(view(body, "q").main), false);
  const c = view(body, "9m").more.filter(isBridge)[2];
  const first = body.records[c.rows[0].ids[0]];
  assert.equal(first.basis, "consolidated");
  assert.match(first.metric, /net income/i);
});

test("a check row is a row of computed records only: the bridges' c-bridge rows and the regions' sum", () => {
  const body = fixture();
  for (const table of view(body, "9m").more.filter(isBridge)) {
    const checks = table.rows.filter((row: any) => isCheckRow(row, body.records));
    assert.ok(checks.length > 0, table.title);
    for (const row of table.rows) {
      const bridged = row.ids.some((rid: string | null) => rid?.startsWith("c-bridge-"));
      assert.equal(isCheckRow(row, body.records), bridged, `${table.title} / ${row.label}`);
    }
  }
  const region = body.page.sections.regions.tables[0];
  assert.deepEqual(region.rows.filter((row: any) => isCheckRow(row, body.records)).map((row: any) => row.label),
    ["The four regions added (computed)"]);
});

test("Review focus 3: a withheld bridge cell says why, and the check row is withheld too, never recomputed", () => {
  const body = fixture(MISSING);
  const bridgeA = view(body, "q").more.find(isBridge);
  for (const row of bridgeA.rows) {
    for (const rid of row.ids.filter(Boolean)) {
      assert.equal(body.records[rid].state, "withheld", rid);
      assert.match(whyWithheld(rid, body.records) ?? "", /^Not shown: it rests on the results release of /, rid);
    }
  }
  // In every bridge of every view, a check row is withheld whenever any line of the same column is.
  for (const item of body.page.numbers.views) {
    for (const table of item.more.filter(isBridge)) {
      table.columns.forEach((_: string, at: number) => {
        const lines = table.rows.filter((row: any) => !isCheckRow(row, body.records)).map((row: any) => row.ids[at]);
        const checks = table.rows.filter((row: any) => isCheckRow(row, body.records)).map((row: any) => row.ids[at]);
        if (lines.some((rid: string) => body.records[rid].state === "withheld")) {
          for (const rid of checks) assert.ok(whyWithheld(rid, body.records), `${item.id} ${table.title} ${rid}`);
        }
      });
    }
  }
  assert.equal(whyWithheld("q3-cf-net-income-9m-2026", body.records), null);  // shown: no reason
  assert.equal(whyWithheld("r3-adj-opex-q3-2026", fixture().records), null);
});

test("each difference recorded names its record last, with a stated note, and none is a reading", () => {
  const body = fixture();
  const group = body.page.questions.find((item: any) => item.id === "differences");
  assert.equal(group.title, "Differences recorded");
  assert.deepEqual(group.items.map(differenceOf), ["c-difference-da-per-bbl-9m-2025",
    "c-margin-drivers-unexplained-q3-2026", "c-margin-drivers-unexplained-9m-2026",
    "c-margin-drivers-unexplained-fy2025"]);
  for (const block of group.items) {
    assert.equal(block.kind, "note");
    assert.ok(body.records[differenceOf(block)!].note, differenceOf(block)!);
  }
  assert.match(body.records["c-margin-drivers-unexplained-q3-2026"].note, /approximately/);
  const missing = fixture(MISSING).page.questions.find((item: any) => item.id === "differences");
  assert.equal(differenceOf(missing.items[0]), "c-difference-da-per-bbl-9m-2025");  // a withheld block keeps its refs
});

test("a published figure in a difference recorded links to it from its detail, from the difference's inputs (M4)", () => {
  const body = fixture();
  assert.deepEqual(differencesUsing(body, "r3-da-per-bbl-9m-2025"), ["c-difference-da-per-bbl-9m-2025"]);
  assert.deepEqual(differencesUsing(body, "c-da-per-bbl-9m-2025"), []);  // a computed figure: the detail shows its inputs
  assert.deepEqual(differencesUsing(body, "r3-refining-margin-q3-2026"), []);  // in no difference's own inputs
  const renamed = fixture();  // read from the data, not from an id: the same difference under another id is found
  const group = renamed.page.questions.find((item: any) => item.id === "differences");
  renamed.records["c-difference-test"] = { ...renamed.records["c-difference-da-per-bbl-9m-2025"], id: "c-difference-test" };
  group.items[0].refs = group.items[0].refs.map((id: string) =>
    id === "c-difference-da-per-bbl-9m-2025" ? "c-difference-test" : id);
  assert.deepEqual(differencesUsing(renamed, "r3-da-per-bbl-9m-2025"), ["c-difference-test"]);
  group.items = group.items.slice(1);  // a difference no line names is not linked
  assert.deepEqual(differencesUsing(renamed, "r3-da-per-bbl-9m-2025"), []);
});

test("the Houston card: the decision's date from its own source, every plan figure under its stated date", () => {
  const body = fixture();
  const deal = body.page.sections.deal;
  assert.equal(decisionSource(deal.decided, body.passages), "news-2026-10-30");
  const groups = estimateGroups(deal.estimates);
  assert.deepEqual(groups.map((group) => [group.stated, group.items.map((item) => item.record)]),
    [["2026-10-30", ["nr-restart-capacity", "nr-restart-year", "nr-closing-year"]]]);
  for (const item of deal.estimates) assert.equal(figureKind(body.records[item.record]), "estimate", item.record);
  assert.deepEqual(deal.computed, []);
  const changed = fixture(CHANGED);
  assert.equal(decisionSource(changed.page.sections.deal.decided, changed.passages), "news-2026-10-30");
  for (const item of changed.page.sections.deal.estimates) assert.equal(changed.records[item.record].state, "withheld");
});

test("the figure detail's checks: the pair, the rounding words on the published figure only, or why it is withheld", () => {
  const body = fixture();
  const margin = checkLines(body, "r3-refining-margin-per-bbl-q3-2026");
  const rounding = margin.find((line) => line.kind === "rounding");
  assert.ok(rounding && rounding.kind === "rounding");
  assert.equal(rounding.words, ROUNDING_WORDS);
  assert.equal(ROUNDING_WORDS, "Consistent with the printed rounding of its inputs");
  assert.equal(rounding.days, 92);
  assert.equal(checkLines(body, "r3-refining-margin-q3-2026").some((line) => line.kind === "rounding"), false);
  assert.deepEqual(checkLines(body, "c-bridge-b-att-q3-2026"), [{ kind: "pair", other: "r3-net-income-att-q3-2026" }]);
  const missing = checkLines(fixture(MISSING), "r3-refining-margin-per-bbl-q3-2026");
  assert.ok(missing.length > 0 && missing.every((line) => line.kind === "withheld"));
  for (const line of missing) {
    assert.ok(line.kind === "withheld" && line.reasons.every((reason) => reason.startsWith("Not shown: ")));
    assert.ok(!JSON.stringify(line).includes(ROUNDING_WORDS));
  }
  assert.deepEqual(checkLines(fixture(MISSING), "r3-refining-margin-q3-2026").filter((line) => line.kind !== "withheld"), []);
});

test("the spec's fixed wording: the crack note, the region note and the reference caption, as the reply gives them", () => {
  const body = fixture();
  const crack = body.page.sections.measures.items.find((item: any) => item.id === "crack");
  assert.equal(words(crack.blocks[0]), CRACK_NOTE);
  assert.equal(words(body.page.sections.regions.note), REGION_NOTE);
  assert.ok(body.page.business.find((section: any) => section.refineries).blocks.some((block: any) =>
    words(block) === REGION_NOTE));
  assert.equal(body.page.sections.references.caption, REFERENCE_CAPTION);
  assert.equal(body.page.sections.measures.link, "/fuels");
});

test("the pointer to the market references names no record and carries the reference caption", () => {
  const pointer = fixture().page.answers.pointer;
  assert.deepEqual([pointer.id, pointer.refs.length, pointer.caption], ["market", 0, REFERENCE_CAPTION]);
});

// ---------------------------------------------------------------- What changed: the answers (spec 2026-12-03)

const answer = (body: any, id: string) => body.page.answers.items.find((item: any) => item.id === id);
const barsOf = (body: any, id: string) => answer(body, id).detail.parts.find((part: any) => "bars" in part).bars;
const look = (row: any) => ({ left: row.left, width: row.width });

test("a row's head is its period label without the year, then its months", () => {
  const records = fixture().records;
  assert.equal(periodShort(records["q3-mda-ref-margin-q3-2026"].period), "Q3 · Jul–Sep");
  assert.equal(periodShort(records["q3-mda-ref-margin-9m-2026"].period), "9M · Jan–Sep");
});

test("a page reads as a page, a release's table page as a table page", () => {
  assert.equal(pageWords("47", 47), "page 47");
  assert.equal(pageWords("Table Page 15", 20), "table page 15");
  assert.equal(pageWords(undefined, 8), "page 8");
});

test("an answer's source line: its basis, GAAP or the Non-GAAP badge, and each row's period, source and page", () => {
  const body = fixture();
  assert.deepEqual(answerSource(answer(body, "cash").table, body), { basis: "consolidated", nonGaap: false, rows: [
    { period: "Q3", source: "News release, 22 Oct 2026", page: "table page 15" },
    { period: "9M", source: "Form 10-Q, 28 Oct 2026", page: "page 6" }] });
  const margin = answerSource(answer(body, "margin").table, body);
  assert.deepEqual([margin.basis, margin.nonGaap], ["segment: Refining", true]);
  assert.deepEqual(margin.rows.map((row) => row.page), ["page 47", "page 54"]);
  assert.equal(answerSource(answer(body, "income").table, body).nonGaap, false);
});

test("a driver's sign is its company word; any other figure's is its own", () => {
  const records = fixture().records;
  assert.equal(signedByDirection(records["q3-driver-ref-throughput-impact-chg-q3-2026"]), "−");
  assert.equal(signedByDirection(records["q3-driver-ref-distillate-margin-chg-q3-2026"]), "+");
  assert.equal(signedByDirection(records["c-margin-drivers-unexplained-q3-2026"]), "−");
  assert.equal(signedByDirection(records["c-ocf-change-9m-2026"]), "+");
});

test("the margin bars: both periods on one scale, each row from the running sum, the total from zero", () => {
  const body = fixture();
  const [quarter, nine] = barLayout(barsOf(body, "margin"), body.records)!;
  assert.deepEqual(look(quarter[0]), { left: 0, width: 45.83 });  // distillate, about +5.5 billion of 12,000
  assert.deepEqual({ ...look(quarter[3]), adds: quarter[3].adds, role: quarter[3].role },
    { left: 58.33, width: 3.18, adds: false, role: "open" });  // the −381, exact: 381/12,000 rounds to 3.18
  assert.deepEqual({ ...look(quarter[4]), role: quarter[4].role }, { left: 0, width: 58.33, role: "total" });
  assert.equal(nine[0].width, 76.67);
  assert.deepEqual({ ...look(nine[2]), adds: nine[2].adds }, { left: 95.75, width: 4.25, adds: false });
  assert.deepEqual(nine.map((row) => row.record), ["q3-driver-ref-distillate-margin-chg-9m-2026",
    "q3-driver-ref-gasoline-margin-chg-9m-2026", "q3-driver-ref-other-products-margin-chg-9m-2026",
    "c-margin-drivers-unexplained-9m-2026", "q3-mda-ref-margin-chg-9m-2026"]);
});

test("the cash bars: net income spans the scale and the rise in operating cash is the total", () => {
  const body = fixture();
  const [panel] = barLayout(barsOf(body, "cash"), body.records)!;
  assert.deepEqual(look(panel[0]), { left: 0, width: 100 });
  assert.deepEqual({ ...look(panel[2]), adds: panel[2].adds }, { left: 89.62, width: 2.48, adds: false });
  assert.deepEqual(look(panel[3]), { left: 0, width: 89.62 });
});

test("spec §4.8: a missing release leaves the Bridge C bars drawn; a missing 10-Q withholds them; neither draws the "
  + "margin bars", () => {
  const missing = fixture(MISSING);
  assert.notEqual(barLayout(barsOf(missing, "cash"), missing.records), null);
  assert.equal(barLayout(barsOf(missing, "margin"), missing.records), null);
  const tenq = fixture(TENQ);
  assert.equal(barLayout(barsOf(tenq, "cash"), tenq.records), null);
  assert.equal(barLayout(barsOf(tenq, "margin"), tenq.records), null);
  const [quarter, nine] = answer(missing, "cash").table.rows;
  assert.deepEqual([quarter, nine].map((row: any) => row.ids.map((id: string) => missing.records[id].state)),
    [["withheld", "withheld", "withheld"], ["available", "available", "available"]]);
  const reverse = answer(tenq, "cash").table.rows;
  assert.deepEqual(reverse.map((row: any) => row.ids.map((id: string) => tenq.records[id].state)),
    [["available", "available", "available"], ["withheld", "withheld", "withheld"]]);
});

test("the Valero page imports no fuels module, directly or through the shared parts", () => {
  const seen = new Set<string>();
  const visit = (url: URL) => {
    if (seen.has(url.href)) return;
    seen.add(url.href);
    const source = readFileSync(url, "utf-8");
    for (const match of source.matchAll(/^\s*(?:import|export)\b[^;]*?from\s+"(\.[^"]+)"/gms)) {
      const target = match[1];
      if (target.endsWith(".css")) continue;
      const base = new URL(target, url);
      const found = ["", ".ts", ".tsx"].map((end) => new URL(base.href + end)).find((candidate) => {
        try { return readFileSync(candidate) !== null; } catch { return false; }
      });
      assert.ok(found, `${url.pathname} imports ${target}, not found`);
      visit(found);
    }
  };
  visit(new URL("../src/components/CompanyValero.tsx", import.meta.url));
  const files = [...seen].map((href) => href.replace(/^.*\/src\//, ""));
  assert.ok(files.includes("components/CompanySkeleton.tsx") && files.includes("companyValeroPage.ts"));
  assert.deepEqual(files.filter((file) => /fuels/i.test(file)), []);
});

test("spec §4.7: a bars part that is not drawn says every distinct reason its withheld rows carry, in row order", () => {
  const view = fixture();
  assert.deepEqual(barsReasons(barsOf(view, "margin"), view.records), []);
  const missing = fixture(MISSING);
  const release = missing.records["c-margin-drivers-unexplained-q3-2026"].problem;
  assert.deepEqual(barsReasons(barsOf(missing, "margin"), missing.records), [release]);
  // Rows resting on different documents: each reason once, as the rows give them.
  missing.records["q3-driver-ref-distillate-margin-chg-q3-2026"] = { ...missing.records["q3-driver-ref-distillate-margin-chg-q3-2026"],
    state: "withheld", value: null, display: null, quote: null, problem: "Not shown: the 10-Q is missing." };
  assert.deepEqual(barsReasons(barsOf(missing, "margin"), missing.records), ["Not shown: the 10-Q is missing.", release]);
});
