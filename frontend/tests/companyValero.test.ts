// The company reader for company-research-0.3 (companyResearch.ts with companySections.ts, companyChecks.ts and
// companyUnits.ts) against Valero's replies captured from the server (tests/fixtures/company-valero-*.json, written by
// tests/test_company_valero_api.py), and FCX's company-research-0.2 replies, still read as before. Each variant is a
// deep copy of a fixture, edited.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { crossChecks } from "../src/companyChecks.ts";
import { evaluate, periodDays } from "../src/companyNumbers.ts";
import { COMPANY_VIEW_VERSIONS, companyRefusal, fetchCompany } from "../src/companyResearch.ts";
import { NON_GAAP_BADGE, directionText, nonGaapText } from "../src/companySections.ts";
import { UNITS_03, cellText03, figureText03, unitWords03 } from "../src/companyUnits.ts";
import { halfEven, ofPlain } from "../src/copperNumbers.ts";

const VIEW = "company-valero-view.json";
const MISSING = "company-valero-release-missing.json";
const CHANGED = "company-valero-news-changed.json";
const TENQ = "company-valero-10q-missing.json";
const texts = new Map<string, string>();
const fixture = (name = VIEW): any => {
  if (!texts.has(name)) texts.set(name, readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
  return JSON.parse(texts.get(name)!);
};
const refusal = (change: (body: any) => void, name = VIEW) => {
  const body = fixture(name);
  change(body);
  return companyRefusal(body) ?? "";
};
const FACTS = JSON.parse(readFileSync(new URL("../../research/valero/facts.json", import.meta.url), "utf-8"));
const REFERENCE = "r3-ref-brent-q3-2026";
/** Name a record in a text block, as the server writes it: a segment and the same id in its refs. */
const nameIn = (block: any, id: string) => { block.segments.push({ ref: id, mode: null }); block.refs.push(id); };
const PAIR = ["c-bridge-b-att-q3-2026", "r3-net-income-att-q3-2026"];
const PER_BARREL = "r3-refining-margin-per-bbl-q3-2026";
/** A shown published figure that no formula and no check uses, so its unit can change alone. */
function standalone(body: any): string {
  const used = new Set<string>();
  for (const record of Object.values<any>(body.records)) {
    if (record.kind === "computed") Object.values<string>(record.inputs).forEach((id) => used.add(id));
  }
  for (const id of JSON.stringify(body.checks ?? {}).match(/[a-z0-9]+(?:-[a-z0-9]+)+/g) ?? []) used.add(id);
  return Object.keys(body.records).find((key) => body.records[key].kind === "published"
    && body.records[key].state === "available" && !used.has(key))!;
}

test("the four Valero replies are accepted, and both versions are read", () => {
  assert.deepEqual(COMPANY_VIEW_VERSIONS, ["company-research-0.2", "company-research-0.4"]);
  for (const name of [VIEW, MISSING, CHANGED, TENQ]) assert.equal(companyRefusal(fixture(name)), null, name);
});

test("the FCX replies are still accepted, and their 0.2 rules are neither stricter nor looser", () => {
  for (const name of ["company-fcx-view.json", "company-fcx-news-changed.json", "company-fcx-unavailable.json"]) {
    assert.equal(companyRefusal(fixture(name)), null, name);
  }
  // A 0.2 withheld figure still carries nothing beyond FCX's identifying fields; an unknown 0.2 unit still reads raw.
  assert.match(refusal((body) => { body.records["r3-ocf-9m-2026"].non_gaap = true; }, "company-fcx-unavailable.json"),
    /records\.r3-ocf-9m-2026: withheld but carries non_gaap/);
  const fcx = fixture("company-fcx-view.json");
  const id = standalone(fcx);
  assert.equal(refusal((body) => { body.records[id].unit = "barrels per fortnight"; }, "company-fcx-view.json"), "");
});

test("Review focus 1: a reference id in a tile refuses, naming the tile and the record", () => {
  assert.match(refusal((body) => { body.page.tiles[0].value = REFERENCE; }),
    /^page\.tiles\[0\]\.value: names the company market reference r3-ref-brent-q3-2026; a reference appears only/);
  assert.match(refusal((body) => { body.page.tiles[0].compare = REFERENCE; }), /^page\.tiles\[0\]\.compare: names the company/);
});

test("a reference in the summary, the answers, a Numbers table or the three-measures card refuses", () => {
  assert.match(refusal((body) => nameIn(body.page.summary[0], REFERENCE)), /^page\.summary\[0\]: names the company market/);
  assert.match(refusal((body) => nameIn(body.page.answers.items[0].lines[0], REFERENCE)),
    /^page\.answers\.items\[0\]\.lines\[0\]: names the company market reference r3-ref-brent-q3-2026; .*the answers/);
  assert.match(refusal((body) => { body.page.numbers.views[0].main.rows[0].ids = [REFERENCE, "r3-ref-brent-q3-2025"]; }),
    /^page\.numbers\.views\[0\]\.main\.rows\[0\]: names the company market reference r3-ref-brent-q3-2026/);
  const card = (body: any) => body.page.sections.measures.items[0].blocks[0];
  assert.match(refusal((body) => nameIn(card(body), REFERENCE)),
    /measures.*: names r3-ref-brent-q3-2026; the three-measures card holds words only/);
  assert.match(refusal((body) => nameIn(card(body), "r3-refining-margin-q3-2026")),
    /the three-measures card holds words only/);
  assert.match(refusal((body) => { body.page.sections.measures.link = "/companies"; }),
    /^page\.sections\.measures\.link: expected the fuels page/);
});

test("a references row without its caption refuses, in the references table and in Mechanisms", () => {
  assert.match(refusal((body) => { delete body.page.sections.references.caption; }),
    /^page\.sections\.references\.caption: not the fixed reference caption/);
  assert.match(refusal((body) => { delete body.page.mechanisms.steps[0].blocks[2].caption; }),
    /^page\.mechanisms\.steps\[0\]\.blocks\[2\]: names the company market reference \S+ without its caption/);
});

test("a references row that is not a reference refuses", () => {
  assert.match(refusal((body) => {
    body.page.sections.references.tables[0].rows[0].ids = ["r3-revenues-q3-2026", "r3-revenues-q3-2025"];
  }), /^page\.sections\.references\.tables\[0\]\.rows\[0\]: r3-revenues-q3-2026 is not a company market reference/);
});

test("a 0.3 table row that mixes bases refuses, as for FCX (ruling R9)", () => {
  assert.match(refusal((body) => { body.records["r25-debt-to-cap-net-of-cash-2025-12-31"].basis = "consolidated"; }),
    /^page\.numbers\.dated\[0\]\.rows\[5\]: a row mixes bases$/);
});

test("the page's links, views, stated dates, texts and tile comparisons follow the server's rules", () => {
  assert.match(refusal((body) => { body.page.mechanisms.steps[0].link = "/fuels"; }),
    /^page\.mechanisms\.steps\[0\]\.link: expected one of stated, conditional, not_measured; only the three-measures/);
  assert.match(refusal((body) => { body.page.sections.regions.tables[0].view = "half"; }),
    /^page\.sections\.regions\.tables\[0\]\.view: not one of the Numbers views/);
  assert.match(refusal((body) => { body.page.sections.deal.estimates[0].stated = "2026-13-30"; }),
    /^page\.sections\.deal\.estimates\[0\]\.stated: expected the date the company stated it/);
  assert.match(refusal((body) => { body.page.tiles[0].label = "Throughput at 3 regions"; }),
    /^page\.tiles\[0\]\.label: a number is typed in the text/);
  assert.match(refusal((body) => { body.page.business[1].refineries[0].state = "Idled for 6 months"; }),
    /^page\.business\[1\]\.refineries\[0\]\.state: a number is typed in the text/);
  assert.equal(fixture().page.tiles[2].compare, undefined);  // the capital-investments tile: no comparison, omitted
  assert.match(refusal((body) => { delete body.page.tiles[0].compare_label; }),
    /^page\.tiles\[0\]: a comparison and its label come together, or neither/);
  assert.match(refusal((body) => { body.page.tiles[2].compare = null; body.page.tiles[2].compare_label = "None"; }),
    /^page\.tiles\[2\]: a comparison and its label come together, or neither/);
});

test("an unknown section key refuses, and so does an unknown page part", () => {
  assert.match(refusal((body) => { body.page.sections.scenarios = {}; }), /^page\.sections\.scenarios: an unknown section/);
  assert.match(refusal((body) => { body.page.scenarios = {}; }),
    /^page\.scenarios: not exactly the parts of a company-page-0\.4/);
});

test("a withheld record with a value or a note refuses; its classification may stay", () => {
  const id = "r3-refining-margin-q3-2026";
  assert.equal(fixture(MISSING).records[id].non_gaap, true);
  assert.match(refusal((body) => { body.records[id].value = "10730"; }, MISSING),
    /records\.r3-refining-margin-q3-2026: withheld but carries a value/);
  const message = refusal((body) => { body.records[id].note = "the margin rose with distillate cracks"; }, MISSING);
  assert.match(message, /records\.r3-refining-margin-q3-2026: withheld but carries note/);
  assert.ok(!message.includes("distillate"));
  assert.match(refusal((body) => { body.records[id].row = "Refining margin"; }, MISSING), /withheld but carries row/);
});

const SHOWN: Record<string, string> = {
  "USD millions": "$1,234 million", "USD billions": "$1,234 billion", "USD per share": "$1,234 per share",
  "USD per barrel": "$1,234/bbl", "USD per MMBtu": "$1,234/MMBtu", "USD per gallon": "$1,234/gal",
  "USD per RIN": "$1,234/RIN", "USD per metric ton": "$1,234/metric ton", "USD per pound": "$1,234/lb",
  "USD per bushel": "$1,234/bu", "percent": "1,234%", "count": "1,234", "shares": "1,234 shares",
  "millions of shares": "1,234 million shares", "thousand barrels per day": "1,234 kbpd",
  "million barrels per day": "1,234 million barrels per day", "barrels per day": "1,234 barrels per day",
  "thousand barrels": "1,234 thousand barrels", "billion gallons per year": "1,234 billion gallons per year",
  "million gallons per year": "1,234 million gallons per year", "million gallons per day": "1,234 million gallons per day",
  "thousand gallons per day": "1,234 thousand gallons per day", "million bushels per year": "1,234 million bushels per year",
  "thousand bushels": "1,234 thousand bushels", "tons per year": "1,234 tons per year", "acres": "1,234 acres",
  "year": "2026",
};

test("every unit in research/valero/facts.json is accepted and formatted; an unknown unit refuses", () => {
  const units = [...new Set<string>(FACTS.records.filter((r: any) => r.kind !== "assumption").map((r: any) => r.unit))].sort();
  assert.equal(units.length, 27);
  assert.deepEqual(units, Object.keys(SHOWN).sort());
  assert.deepEqual(Object.keys(UNITS_03).sort(), units);
  const base = fixture();
  const id = standalone(base);
  for (const unit of units) {
    assert.equal(refusal((body) => { body.records[id].unit = unit; }), "", unit);
    const year = unit === "year";
    const sample = { ...base.records[id], unit, display: year ? "2026" : "1,234", value: year ? "2026" : "1234" };
    assert.equal(figureText03(sample), SHOWN[unit], unit);
    assert.ok(unitWords03(unit) !== "", unit);
  }
  const message = refusal((body) => { body.records[id].unit = "barrels per fortnight"; });
  assert.equal(message, `records.${id}: an unknown unit`);
  const records = base.records;
  assert.equal(figureText03(records["r3-throughput-total-q3-2026"]), "2,972 kbpd");
  assert.equal(figureText03(records[PER_BARREL]), "$39.24/bbl");
  assert.equal(cellText03(records[PER_BARREL]), "$39.24");
  assert.equal(unitWords03("thousand barrels per day"), "thousand barrels per day");
  assert.equal(unitWords03("USD per barrel"), "US$ per barrel");
});

/** A computed sum added to a reply, recomputing exactly, with every mix stated so only the reference rule can refuse. */
function addSum(body: any, id: string, inputs: Record<string, string>, extra: Record<string, unknown> = {}) {
  const values = Object.fromEntries(Object.entries(inputs).map(([name, ref]) => [name, ofPlain(body.records[ref].value)!]));
  const formula = Object.keys(inputs).join(" + ");
  body.records[id] = { id, kind: "computed", metric: "A test sum", unit: "USD millions",
    period: structuredClone(body.records["r3-refining-margin-q3-2026"].period), basis: "segment:refining", formula,
    inputs, decimals: 4, basis_mix: "test", period_mix: "test", unit_mix: "test", rests_on: ["release-2026q3"],
    state: "available", problem: null, value: halfEven(evaluate(formula, values)!, 4).replace(/,/g, ""), ...extra };
}

test("a computed record taking a reference and a company result refuses, directly and through a computed input", () => {
  const company = "r3-refining-margin-q3-2026", other = "r3-rec-refining-oi-q3-2026";
  assert.equal(refusal((body) => {
    addSum(body, "c-test-company", { a: company, b: other });
    addSum(body, "c-test-references", { a: REFERENCE, b: "r3-ref-brent-q3-2025" }, { reference: true });
  }), "");
  assert.match(refusal((body) => addSum(body, "c-test-mix", { a: REFERENCE, b: company })),
    /^records\.c-test-mix\.inputs: a formula never combines a company market reference with a company result/);
  assert.match(refusal((body) => {
    addSum(body, "c-test-company", { a: company, b: other });
    addSum(body, "c-test-mix", { a: REFERENCE, c: "c-test-company" });
  }), /^records\.c-test-mix\.inputs: a formula never combines .*c-test-company \(company result\)/);
  assert.match(refusal((body) => addSum(body, "c-test-flagged", { a: company, b: other }, { reference: true })),
    /^records\.c-test-flagged\.reference: a figure computed from company market references is one itself/);
});

test("a pair is shown only when both records are available and agree; a pair with a withheld record shows its reason", () => {
  const view = fixture();
  assert.deepEqual(crossChecks(view, PAIR[1]), [{ kind: "pair", other: PAIR[0] }]);
  assert.deepEqual(crossChecks(view, PAIR[0]), [{ kind: "pair", other: PAIR[1] }]);
  view.records[PAIR[1]].unit = "USD billions";  // not through the reader: crossChecks still shows nothing that differs
  assert.deepEqual(crossChecks(view, PAIR[1]), []);
  const missing = fixture(MISSING);
  const [found, ...rest] = crossChecks(missing, PAIR[1]);
  assert.deepEqual(rest, []);
  assert.equal(found.kind, "withheld");
  if (found.kind !== "withheld") return;
  assert.deepEqual([found.check, found.ids], ["pair", PAIR]);
  assert.ok(found.withheld.length > 0);
  for (const item of found.withheld) {
    assert.equal(missing.records[item.id].state, "withheld");
    assert.equal(item.problem, missing.records[item.id].problem);
    assert.match(item.problem,
      /^Not shown: it rests on the results release of 22 October 2026, which is (missing|not verified) on/);
  }
});

const differs = (field: string, change: (record: any) => void) => {
  const message = refusal((body) => change(body.records[PAIR[1]]));
  const place = `^checks\\.pairs\\[\\d+\\]: ${PAIR[0]} and ${PAIR[1]}`;
  assert.match(message, new RegExp(`${place} state the same figure but differ in ${field};`));
};
test("an available pair differing in value refuses", () => differs("value", (r) => { r.value = "6829"; r.display = "6,829"; }));
test("an available pair differing in unit refuses", () => differs("unit", (r) => { r.unit = "USD billions"; }));
test("an available pair differing in non_gaap refuses", () => differs("non_gaap", (r) => { r.non_gaap = true; }));
test("an available pair differing in reference refuses", () => differs("reference", (r) => { r.reference = true; }));

test("a check naming a record absent from the reply, or sent as holding with a withheld record, refuses", () => {
  assert.match(refusal((body) => body.checks.pairs.push([PAIR[0], "r3-no-such-record"])),
    /^checks\.pairs\[\d+\]: names a record that is not in the reply/);
  assert.match(refusal((body) => { body.checks.within_rounding[0].inputs.t = "r3-no-such-record"; }),
    /^checks\.within_rounding\[0\]: names a record that is not in the reply/);
  const view = fixture();
  const at = (body: any) => body.checks.pairs.findIndex((item: any) => !Array.isArray(item));
  assert.match(refusal((body) => { body.checks.pairs[at(body)] = body.checks.pairs[at(body)].ids; }, MISSING),
    /^checks\.pairs\[\d+\]: sent as holding though it names a withheld record/);
  assert.match(refusal((body) => { body.checks.within_rounding[0] = view.checks.within_rounding[0]; }, MISSING),
    /^checks\.within_rounding\[0\]: sent as holding though it names a withheld record/);
  assert.match(refusal((body) => { body.checks.pairs[0] = { state: "withheld", ids: body.checks.pairs[0] }; }),
    /^checks\.pairs\[0\]: sent as withheld though every record it names is shown/);
});

test("each within_rounding item is re-run as the checker runs it: every corner, days from the published period", () => {
  const view = fixture();
  const item = view.checks.within_rounding[0];
  assert.equal(item.published, PER_BARREL);
  assert.deepEqual(item.half_step, { m: "0.5", t: "0.5" });
  assert.deepEqual(crossChecks(view, PER_BARREL), [{ kind: "rounding", item, days: 92 }]);
  // The published record's own period gives the days: one day fewer moves the formula's range off the printed figure.
  assert.match(refusal((body) => { body.records[PER_BARREL].period.start = "2026-07-02"; }),
    /^checks\.within_rounding\[0\]: r3-refining-margin-per-bbl-q3-2026 lies outside the range its inputs' printed/);
  assert.match(refusal((body) => { body.checks.within_rounding[0].inputs.t = "r3-throughput-total-q3-2025"; }),
    /^checks\.within_rounding\[0\]: r3-refining-margin-per-bbl-q3-2026 lies outside/);
  // The corners count: the Gulf Coast's printed figure holds only within its inputs' half steps, not at their print.
  const gulf = view.checks.within_rounding[4];
  assert.equal(gulf.published, "r3-refining-margin-per-bbl-gc-q3-2026");
  assert.match(refusal((body) => { body.checks.within_rounding[4].half_step = { m: "0", t: "0" }; }),
    /^checks\.within_rounding\[4\]: r3-refining-margin-per-bbl-gc-q3-2026 lies outside/);
  const missing = fixture(MISSING);
  const [withheld] = crossChecks(missing, PER_BARREL);
  assert.equal(withheld.kind, "withheld");
  assert.ok(withheld.kind === "withheld" && withheld.check === "rounding" && withheld.ids[0] === PER_BARREL);
});

test("a computed per-barrel record recomputes with days from its own period (Q3 2026: 92)", () => {
  const body = fixture();
  const margin = body.records["r3-refining-margin-q3-2026"];
  assert.equal(periodDays(margin.period), 92);
  const record: any = { id: "c-test-margin-per-bbl-q3-2026", kind: "computed", metric: "Refining margin per barrel",
    unit: "USD per barrel", period: structuredClone(margin.period), basis: "segment:refining",
    formula: "1000 * m / (t * days)", inputs: { m: margin.id, t: "r3-throughput-total-q3-2026" }, decimals: 2,
    unit_mix: "USD millions over thousand barrels per day times the days of the period", rests_on: ["release-2026q3"],
    state: "available", problem: null, value: "39.24" };
  body.records[record.id] = record;
  assert.equal(companyRefusal(body), null);
  record.value = "39.67";  // what 91 days would give
  assert.match(companyRefusal(body) ?? "", /^records\.c-test-margin-per-bbl-q3-2026: it does not recompute from its inputs/);
  record.value = "39.24";
  delete record.period.start;
  assert.match(companyRefusal(body) ?? "", /^records\.c-test-margin-per-bbl-q3-2026: it names days but its period has no/);
  assert.equal(periodDays(body.records["c-da-per-bbl-9m-2025"].period), 273);  // the package's own, accepted above
});

test("Review focus 5: a favorable driver printed (420) shows favorable and (420), and no derived word", () => {
  const body = fixture();
  const unfavorable = body.records["q3-driver-ref-throughput-impact-chg-q3-2026"];
  const driver = { ...structuredClone(unfavorable), id: "q3-driver-test-favorable", direction: "favorable",
    display: "(420)", value: "-420" };
  body.records[driver.id] = driver;
  assert.equal(companyRefusal(body), null);  // the reader never checks a direction against a sign
  assert.equal(directionText(driver), "favorable");
  assert.equal(cellText03(driver), "(420)");
  for (const shown of [cellText03(driver), figureText03(driver), figureText03(driver, "signed")]) {
    assert.doesNotMatch(shown, /favorable|increase|decrease/);
  }
  const { direction: _, ...unmarked } = driver;
  assert.equal(directionText(unmarked), null);  // a negative figure without its own word gets none
  assert.equal(directionText(unfavorable), "unfavorable");
  assert.match(refusal((b) => { b.records[unfavorable.id].direction = "worse"; }),
    /^records\.q3-driver-ref-throughput-impact-chg-q3-2026: an unknown direction/);
});

test("non_gaap is shown as the \"Non-GAAP (company definition)\" badge text", () => {
  const records = fixture().records;
  assert.equal(NON_GAAP_BADGE, "Non-GAAP (company definition)");
  assert.equal(nonGaapText(records["r3-refining-margin-q3-2026"]), "Non-GAAP (company definition)");
  assert.equal(nonGaapText(records["r3-rec-refining-oi-q3-2026"]), null);
  assert.match(refusal((body) => { body.records["r3-rec-refining-oi-q3-2026"].non_gaap = false; }),
    /^records\.r3-rec-refining-oi-q3-2026: non_gaap is neither true nor left out/);
});

test("an available 0.3 computed figure carries exactly its stated places; FCX's 0.2 figures keep their own digits", () => {
  const body = fixture();
  const computed = Object.values<any>(body.records).filter((r) => r.kind === "computed" && r.state === "available");
  assert.ok(computed.length > 80);  // the fixture's subset: 84 of the package's 228
  for (const record of computed) assert.equal((record.value.split(".")[1] ?? "").length, record.decimals, record.id);
  assert.equal(body.records["c-margin-drivers-unexplained-q3-2026"].value, "-381");
  assert.equal(body.records["c-heavy-sour-share-9m-2026"].value, "19.0");  // at one place, the zero kept
  assert.match(refusal((b) => { b.records["c-margin-drivers-unexplained-q3-2026"].value = "-381.0"; }),
    /^records\.c-margin-drivers-unexplained-q3-2026: its value is not at its stated places$/);
  assert.match(refusal((b) => { b.records["c-heavy-sour-share-9m-2026"].value = "19"; }),
    /^records\.c-heavy-sour-share-9m-2026: its value is not at its stated places$/);
  const fcx = fixture("company-fcx-view.json");
  const short = Object.values<any>(fcx.records).filter((r) => r.kind === "computed" && r.state === "available"
    && (r.value.split(".")[1] ?? "").length !== r.decimals).map((r) => r.id);
  assert.deepEqual(short, ["c-bagdad-funding-2027", "c-bagdad-funding-2028-low", "c-bagdad-funding-2029-2030-high"]);
  assert.equal(companyRefusal(fcx), null);
});

test("each company's address pins its version: Valero reads 0.3 naming Valero, FCX reads 0.2 as before", async () => {
  const original = globalThis.fetch;
  const load = (id: string, body: unknown) => {
    globalThis.fetch = (async () => new Response(JSON.stringify(body), { status: 200,
      headers: { "content-type": "application/json" } })) as typeof fetch;
    return fetchCompany(id, new AbortController().signal);
  };
  const refused = (why: string) => ({ state: "error", message: `The reply was refused: ${why}.` });
  try {
    assert.equal((await load("valero", fixture())).state, "ready");
    assert.equal((await load("fcx", fixture("company-fcx-view.json"))).state, "ready");
    assert.deepEqual(await load("valero", fixture("company-fcx-view.json")),
      refused("view_version is not the version this page reads"));
    const other = fixture();
    other.company = "xom";
    assert.equal(companyRefusal(other), null);  // a 0.3 reply for another company reads; Valero's address refuses it
    assert.deepEqual(await load("valero", other), refused("company is not the company this page reads"));
    assert.deepEqual(await load("fcx", fixture()), refused("view_version is not the version this page reads"));
  } finally {
    globalThis.fetch = original;
  }
});

// ---------------------------------------------------------------- What changed: the answers (spec 2026-12-03 §8-9)

const MARGIN_BARS = "page.answers.items[2].detail.parts[1].bars";
const marginRows = (body: any) => body.page.answers.items[2].detail.parts[1].bars.panels[0].rows;

test("Review focus 3: margin bars that do not add up to their total refuse, naming the panel", () => {
  const flipped = refusal((body) => { body.records["q3-driver-ref-throughput-impact-chg-q3-2026"].direction = "favorable"; });
  assert.equal(flipped, `${MARGIN_BARS}.panels[0]: the bars do not add up to the total`);
  assert.equal(refusal((body) => { marginRows(body)[1].record = "q3-driver-ref-distillate-margin-chg-q3-2026"; }),
    `${MARGIN_BARS}.panels[0]: the bars do not add up to the total`);
  assert.notEqual(refusal((body) => { body.records["q3-driver-ref-distillate-margin-chg-q3-2026"].value = "5.6"; }), "");
});

test("Review focus 3: a driver without the company's word, or a bars row in USD per barrel, refuses", () => {
  assert.equal(refusal((body) => { delete body.records["q3-driver-ref-distillate-margin-chg-q3-2026"].direction; }),
    `${MARGIN_BARS}.panels[0].rows[0]: a driver needs the company's direction word`);
  assert.equal(refusal((body) => { marginRows(body)[0].record = "r3-refining-margin-per-bbl-q3-2026"; }),
    `${MARGIN_BARS}.panels[0].rows[0]: bars take USD millions or USD billions`);
});

test("Review focus 4: a company market reference in an answer refuses; the pointer holds words only", () => {
  assert.match(refusal((body) => { body.page.answers.items[0].table.rows[0].ids = [REFERENCE, "r3-ref-brent-q3-2025", null]; }),
    /^page\.answers\.items\[0\]\.table\.rows\[0\]: names the company market reference r3-ref-brent-q3-2026; /);
  assert.match(refusal((body) => { marginRows(body)[0].record = REFERENCE; }),
    /^page\.answers\.items\[2\]\.detail\.parts\[1\]\.bars\.panels\[0\]\.rows\[0\]\.record: names the company market reference/);
  assert.equal(refusal((body) => nameIn(body.page.answers.pointer, "r3-ocf-q3-2026")),
    "page.answers.pointer: names a record; the pointer holds words only");
  assert.equal(refusal((body) => { delete body.page.answers.pointer.caption; }),
    "page.answers.pointer.caption: not the fixed reference caption");
});

test("the answers' shape: known parts, roles in their lists, go to Open questions only, boxes not nested", () => {
  assert.match(refusal((body) => { body.page.answers.items[0].detail.parts.push({ chart: "x" }); }),
    /^page\.answers\.items\[0\]\.detail\.parts\[12\]: expected a text block or exactly one of heading, table, bars/);
  assert.equal(refusal((body) => { body.page.answers.items[0].detail.parts[3].table.rows[0].role = "total"; }),
    "page.answers.items[0].detail.parts[3].table.rows[0].role: expected one of line, subtotal, group");
  assert.equal(refusal((body) => { marginRows(body)[0].role = "line"; }),
    `${MARGIN_BARS}.panels[0].rows[0].role: expected one of driver, part, open, rounding, total`);
  assert.equal(refusal((body) => { body.page.answers.items[2].lines[1].go = "numbers"; }),
    "page.answers.items[2].lines[1].go: expected questions");
  assert.equal(refusal((body) => { marginRows(body).push(marginRows(body)[0]); }),
    `${MARGIN_BARS}.panels[0]: expected exactly one total, as its last row`);
  assert.equal(refusal((body) => {
    body.page.answers.items[1].detail.parts[6].boxes[0].parts.push({ boxes: [] });
  }), "page.answers.items[1].detail.parts[6].boxes[0].parts[3]: boxes do not nest");
  assert.equal(refusal((body) => { delete body.page.answers.items[1].more; }),
    "page.answers.items[1]: expected exactly id, title, answer, table, lines, more and detail");
  assert.match(refusal((body) => { body.page.answers.items[1].more = "Bridge 9"; }),
    /^page\.answers\.items\[1\]\.more: a number is typed in the text/);
});
