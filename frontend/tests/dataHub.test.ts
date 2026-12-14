// The Data Hub's reader and words (src/dataHub.ts, src/dataHubText.ts), read against the six SYNTHETIC fixtures of the
// Hub's two GET routes (tests/test_data_hub_view.py writes them).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  DATA_HUB_VIEW_VERSION, readOverview, readSeries, seriesPath, type Overview, type SeriesPage,
} from "../src/dataHub.ts";
import {
  commandFor, compareOptions, defaultAgainst, kindLabel, plural, retrievalCounts, retrievedCell, retrievedMeta, windowLine,
} from "../src/dataHubShow.ts";
import {
  CONDITION_TEXT, EARLIER_TERMS, TERMS_NOTE, citationText, emptyTimelineNote, headerLines, heldEarlier, isSourceState,
  noChartNote, overviewWords, revisionsNote, revisionsTermsNote, stateLabel, termsMark, timeLabel, timelineStateLine,
  useClassStamp,
} from "../src/dataHubText.ts";

const load = (name: string) => JSON.parse(readFileSync(new URL(`./fixtures/data-hub-${name}.json`, import.meta.url), "utf8"));
const clone = <T>(x: T): T => JSON.parse(JSON.stringify(x));
const SERIES = ["series-weekly", "series-refused", "series-h15", "series-fred", "series-cbs"];
const CONDITIONS = ["unverifiable", "never_requested", "refused", "outside_window", "missing_in_comparable", "not_listed",
  "provider_null", "null_to_value", "value_to_null", "revised", "held"];

function refusedAt(result: unknown): string {
  assert.ok(result && typeof result === "object" && (result as { refused?: unknown }).refused === true, "expected a refusal");
  const where = (result as { where: string }).where;
  assert.equal(typeof where, "string");
  return where;
}

test("the three CPI series use the planned release and malformed dates are refused", () => {
  const raw = load("series-cbs");
  const plan = (readSeries(raw) as SeriesPage).next_release;
  assert.equal(plan?.date, "2026-12-15");
  assert.equal(plan?.time_israel, "18:30");
  assert.equal(plan?.source.release, "362/2026");
  raw.next_release.date = "tomorrow";
  assert.match(refusedAt(readSeries(raw)), /next_release/);
  raw.next_release = null;
  assert.equal((readSeries(raw) as SeriesPage).next_release, null);
  const held = (readOverview(load("overview")) as Overview).families.find((f) => f.id === "cbs");
  assert.deepEqual(held?.series.map((r) => r.hub_id), ["cbs:120010", "cbs:140690", "cbs:110045"]);
});

test("overview checks survive parsing and reject malformed counts and restricted results", () => {
  const raw = load("overview");
  const quality = { missing: 2, latest_missing: "2026-10-06", revised: 1, latest_revised: "2026-10-01",
    stale: true, last_value: "2026-10-20", limit_days: 10 };
  const row = raw.families[0].series[0];
  row.quality = quality;
  assert.deepEqual((readOverview(raw) as Overview).families[0].series[0].quality, quality);
  row.quality = { ...quality, missing: -1 };
  assert.match(refusedAt(readOverview(raw)), /quality.missing/);
  row.quality = { ...quality, revised: 0 };
  assert.match(refusedAt(readOverview(raw)), /quality/);
  row.quality = quality;
  raw.families.find((f: {id: string}) => f.id === "fred").series[0].quality = quality;
  assert.match(refusedAt(readOverview(raw)), /quality/);
});

test("the overview fixture reads", () => {
  const result = readOverview(load("overview")) as Overview;
  assert.equal((result as { refused?: boolean }).refused, undefined);
  assert.equal(result.view_version, DATA_HUB_VIEW_VERSION);
  assert.equal(result.families.length, 5);
  assert.equal(result.families[3].restriction !== null, true);
});

for (const name of SERIES) {
  test(`${name} reads`, () => {
    const result = readSeries(load(name)) as SeriesPage;
    assert.equal((result as { refused?: boolean }).refused, undefined, JSON.stringify(result));
    assert.equal(result.view_version, "data-hub-view-0.1");
  });
}

test("a restricted series reads with empty observations and null revisions", () => {
  const page = readSeries(load("series-fred")) as SeriesPage;
  assert.deepEqual(page.observations, []);
  assert.equal(page.revisions, null);
  assert.equal(page.periods, null);
  assert.deepEqual(page.refresh, []);
});

test("a restricted reply that carries a value is refused", () => {
  const raw = load("series-fred");
  raw.observations = [{ period: "2026-09-01", value: "1.00" }];
  assert.match(refusedAt(readSeries(raw)), /observations/);
});

test("a restricted reply that carries a revision or a command is refused", () => {
  const a = load("series-fred");
  a.refresh = clone(load("series-h15").refresh);
  assert.match(refusedAt(readSeries(a)), /refresh/);
  const b = load("series-fred");
  b.revisions = clone(load("series-h15").revisions);
  assert.match(refusedAt(readSeries(b)), /revisions/);
});

test("a restricted reply that carries compared observations is refused", () => {
  const raw = load("series-fred");
  raw.compared_observations = [{ period: "2026-09-01", value: "1.00" }];
  assert.match(refusedAt(readSeries(raw)), /compared_observations/);
});

test("the observations basis is required and known; compared observations read as given", () => {
  const raw = load("series-weekly");
  const page = readSeries(raw) as SeriesPage;
  assert.equal(page.observations_basis, "selected_vintage");
  assert.deepEqual(page.compared_observations, raw.compared_observations);
  assert.equal((readSeries(load("series-cbs")) as SeriesPage).observations_basis, "newest_version_per_period");
  const missing = clone(raw); delete missing.observations_basis;
  assert.match(refusedAt(readSeries(missing)), /observations_basis/);
  const odd = clone(raw); odd.observations_basis = "other";
  assert.match(refusedAt(readSeries(odd)), /observations_basis/);
  const gone = clone(raw); delete gone.compared_observations;
  assert.match(refusedAt(readSeries(gone)), /compared_observations/);
});

test("a wrong version is refused, naming view_version", () => {
  const o = load("overview"); o.view_version = "data-hub-view-0.2";
  assert.match(refusedAt(readOverview(o)), /view_version/);
  const s = load("series-h15"); s.view_version = "x";
  assert.match(refusedAt(readSeries(s)), /view_version/);
});

test("a non-object is refused", () => {
  assert.ok(refusedAt(readOverview(null)).length > 0);
  assert.ok(refusedAt(readSeries([])).length > 0);
  assert.ok(refusedAt(readSeries("x")).length > 0);
});

test("a missing key in the overview names its place", () => {
  const o = load("overview"); delete o.families[1].series[0].state;
  assert.match(refusedAt(readOverview(o)), /families\[1\]\.series\[0\]\.state/);
  const p = load("overview"); delete p.problems;
  assert.match(refusedAt(readOverview(p)), /problems/);
});

test("a wrong type in the overview names its place", () => {
  const o = load("overview"); o.families[0].series[2].vintages = "2";
  assert.match(refusedAt(readOverview(o)), /families\[0\]\.series\[2\]\.vintages/);
  const p = load("overview"); p.catalog.sha256 = 5;
  assert.match(refusedAt(readOverview(p)), /catalog\.sha256/);
});

test("series: a missing key, a wrong type, an unknown condition each name their place", () => {
  const a = load("series-h15"); delete a.header.sentence;
  assert.match(refusedAt(readSeries(a)), /header\.sentence/);
  const b = load("series-h15"); b.observations[3].value = 3.1;
  assert.match(refusedAt(readSeries(b)), /observations\[3\]\.value/);
  const c = load("series-h15"); c.periods.items[0].condition = "deleted";
  assert.match(refusedAt(readSeries(c)), /periods\.items\[0\]\.condition/);
  const d = load("series-h15"); delete d.periods.counts.revised;
  assert.match(refusedAt(readSeries(d)), /periods\.counts\.revised/);
  const e = load("series-h15"); e.citations[0].kind = "novel";
  assert.match(refusedAt(readSeries(e)), /citations\[0\]\.kind/);
  const f = load("series-h15"); f.timeline = "x"; f.use_classes[0].class = "public";
  assert.match(refusedAt(readSeries(f)), /use_classes\[0\]\.class/);
  const g = load("series-weekly"); g.first_held = { "2020-01-01": 4 };
  assert.match(refusedAt(readSeries(g)), /first_held/);
});

test("the refused series keeps its refusal and no observations", () => {
  const page = readSeries(load("series-refused")) as SeriesPage;
  assert.equal(page.header.state, "never_stored");
  assert.equal(page.header.refusal?.record_changed, false);
  assert.deepEqual(page.observations, []);
});

test("seriesPath encodes the id", () => {
  assert.equal(seriesPath("h15:RIFLGFCY02_N.B"), "/data/series/h15%3ARIFLGFCY02_N.B");
});

test("CONDITION_TEXT has the eleven keys in order", () => {
  assert.deepEqual(Object.keys(CONDITION_TEXT), CONDITIONS);
});

test("a null transition is never called a revision, and revised is numbers only", () => {
  assert.doesNotMatch(CONDITION_TEXT.null_to_value, /revis/i);
  assert.doesNotMatch(CONDITION_TEXT.value_to_null, /revis/i);
  assert.match(CONDITION_TEXT.null_to_value, /without a value, then with one/);
  assert.match(CONDITION_TEXT.value_to_null, /with a value, then without one/);
  assert.match(CONDITION_TEXT.revised, /number/i);
  assert.match(CONDITION_TEXT.outside_window, /not requested/i);
});

test("timeLabel", () => {
  assert.match(timeLabel("server_last_modified", "x"), /server metadata/);
  assert.equal(timeLabel("server_last_modified", "x"),
    "Last-Modified from the provider's server (server metadata, not a verified publication time): x");
  assert.equal(timeLabel("provider_prepared", "2026-10-15T15:41:10"),
    "Prepared stamp in the package, as printed: 2026-10-15T15:41:10");
  assert.equal(timeLabel("published", null), "Publication date not stated by the provider");
  for (const kind of ["period", "published", "retrieved", "first_held"] as const) {
    assert.ok(timeLabel(kind, "2026-01-02").includes("2026-01-02"));
  }
});

test("use-class stamps", () => {
  for (const c of ["context", "showcase", "research", "neither"] as const) assert.ok(useClassStamp(c).length > 0);
  assert.equal(useClassStamp("Restricted"), "Restricted");
});

test("states", () => {
  assert.equal(stateLabel("not_offered"),
    "Not offered: held against the provider's terms as this project reads them");
  assert.ok(stateLabel("never_stored")?.length);
  assert.equal(stateLabel("current"), null);
});

const H15_STATES = ["no_evidence", "request_recorded", "package_unvalidated", "package_refused",
  "snapshot_without_package", "package_does_not_verify", "snapshot_does_not_verify", "store_unreadable"];
/** The reasons a reader gives for holding no usable value outside H.15, and the Hub's newer-refusal state. */
const NEW_STATES = ["last_request_failed", "terms_changed", "held_not_charted"];

test("the reader accepts each H.15 source state, and each has a label that does not say a request never happened", () => {
  for (const state of H15_STATES) {
    const o = load("overview");
    o.families[2].series[0].state = state;
    o.families[2].series[0].sentence = `A sentence for ${state}.`;
    const result = readOverview(o) as Overview;
    assert.equal((result as { refused?: boolean }).refused, undefined, state);
    assert.equal(result.families[2].series[0].state, state);
    const label = stateLabel(state);
    assert.ok(label && label.length > 0, state);
    assert.doesNotMatch(label!, /never requested|never been requested/i, state);
  }
});

test("citations: unreadable is not a use; an evaluation shows id, rules version and verdict", () => {
  const unreadable = citationText({ kind: "unreadable", record: "r1", note: "bad json", version: null, vintage_id: null });
  assert.equal(unreadable, "A source could not be read: r1 — bad json");
  const page = readSeries(load("series-h15")) as SeriesPage;
  const evaluation = page.citations.find((c) => c.kind === "evaluation")!;
  const text = citationText(evaluation);
  assert.ok(text.includes(evaluation.record) && text.includes(evaluation.version!) && text.includes("supported"));
  for (const kind of ["manual_event", "round", "round_note", "freeze_binding"] as const) {
    assert.ok(citationText({ kind, record: "rec", note: "n", version: null, vintage_id: null }).includes("rec"));
  }
});

test("no text says deleted or removed", () => {
  const all: string[] = [...Object.values(CONDITION_TEXT)];
  for (const kind of ["period", "published", "retrieved", "first_held", "server_last_modified", "provider_prepared"] as const) {
    all.push(timeLabel(kind, "v"), timeLabel(kind, null));
  }
  for (const c of ["context", "showcase", "research", "neither", "Restricted"] as const) all.push(useClassStamp(c));
  for (const s of ["not_offered", "never_stored", "current", ...H15_STATES, ...NEW_STATES]) all.push(stateLabel(s) ?? "");
  for (const kind of ["manual_event", "round", "round_note", "freeze_binding", "evaluation", "unreadable"] as const) {
    all.push(citationText({ kind, record: "r", note: "n", version: "v", vintage_id: null }));
  }
  for (const text of all) assert.doesNotMatch(text, /delet|remov/i, text);
});

test("a command's <id> becomes the series' own id; every other placeholder stays", () => {
  assert.equal(commandFor("python -m x refresh --series <id>", "WPULEUS3"), "python -m x refresh --series WPULEUS3");
  assert.equal(commandFor("x --series <id> --expect WEEK=VALUE <sha> <date>", "WDISTUS1"),
    "x --series WDISTUS1 --expect WEEK=VALUE <sha> <date>");
});

test("the Hub's words for a vintage's kind and for one and many", () => {
  assert.equal(kindLabel("snapshot", "eia-weekly"), "API file");
  assert.equal(kindLabel("snapshot", "eia-prices"), "price snapshot");
  assert.equal(kindLabel("snapshot", "fred"), "store snapshot");
  assert.equal(kindLabel("history_file", "eia-weekly"), "history file");
  assert.equal(kindLabel("cbs_version", "cbs"), "month version");
  assert.equal(plural(1, "period"), "1 period");
  assert.equal(plural(2, "retrieval"), "2 retrievals");
});

test("source states never say never or nothing held, in the retrieved cell, the meta, the chart note or the revisions note", () => {
  for (const state of H15_STATES) {
    assert.ok(isSourceState(state), state);
    assert.equal(retrievedCell(state, null), "—", state);
    assert.equal(retrievedMeta(state, null), "no usable vintage", state);
    assert.match(noChartNote(state), /No usable vintage is held, so there is no chart/, state);
    for (const text of [retrievedCell(state, null), retrievedMeta(state, null), noChartNote(state), revisionsNote(0)]) {
      assert.doesNotMatch(text, /never|nothing is held|only one/i, `${state}: ${text}`);
    }
  }
  assert.equal(retrievedCell("never_requested", null), "never");
  assert.equal(retrievedMeta("never_requested", null), "never retrieved");
  assert.equal(noChartNote("never_requested"), "Nothing is held for this series, so there is no chart.");
  assert.equal(retrievedMeta("current", "5 Nov"), "retrieved 5 Nov");
  assert.match(retrievedCell("current", "2026-11-05T10:00:00Z"), /2026/);
  assert.equal(isSourceState("current"), false);
  // files held, no time known: a dash, never "never"
  for (const state of ["unverifiable", "never_stored", "not_offered", ...NEW_STATES]) {
    assert.equal(retrievedCell(state, null), "—", state);
    assert.doesNotMatch(retrievedMeta(state, null), /never/i, state);
  }
  // the chart note follows the state, and a selected refused retrieval
  assert.match(noChartNote("unverifiable"), /cannot be verified/);
  assert.match(noChartNote("never_stored"), /Only refused retrievals are held/);
  assert.match(noChartNote("current", "refused"), /was refused, so it holds no value/);
  assert.match(noChartNote("last_request_failed", "refused"), /was refused, so it holds no value/);
  for (const [state, selected] of [["unverifiable", null], ["never_stored", null], ["current", "refused"],
    ["held_not_charted", null], ["terms_changed", null], ["last_request_failed", null]] as const) {
    assert.doesNotMatch(noChartNote(state, selected), /nothing is held/i, `${state}/${selected}`);
  }
  // the empty timeline: "No retrieval of this series is held" only when none is recorded
  assert.equal(emptyTimelineNote("never_requested"), "No retrieval of this series is held.");
  assert.equal(emptyTimelineNote("no_evidence"), "No retrieval of this series is held.");
  for (const state of ["unverifiable", "last_request_failed", "terms_changed", ...H15_STATES.slice(1)]) {
    assert.doesNotMatch(emptyTimelineNote(state), /No retrieval of this series is held/, state);
  }
});


test("each reason a reader gives has a label, shown with the server's sentence; never 'never requested'", () => {
  for (const state of NEW_STATES) {
    const label = stateLabel(state);
    assert.ok(label && label.length > 0, state);
    assert.doesNotMatch(label!, /never/i, state);
    assert.deepEqual(headerLines(state, `A sentence for ${state}.`, "a detail"), [label, `A sentence for ${state}.`]);
    assert.equal(overviewWords(state, `A sentence for ${state}.`), `A sentence for ${state}.`);
    const o = load("overview");
    o.families[4].series[0].state = state;
    assert.equal((readOverview(o) as Overview).families[4].series[0].state, state);
  }
  // the never_stored row keeps the server's sentence, which names the refusal and its day
  assert.equal(overviewWords("never_stored", "Never stored: the newest request, on 2026-11-23, was refused: x"),
    "Never stored: the newest request, on 2026-11-23, was refused: x");
  assert.equal(overviewWords("snapshot_without_package", "long"), stateLabel("snapshot_without_package"));
  assert.equal(overviewWords("not_offered", "x"), stateLabel("not_offered"));
});

test("the header counts stored retrievals and refused ones, and CBS requests apart from month versions", () => {
  const refused = readSeries(load("series-refused")) as SeriesPage;
  assert.equal(retrievalCounts(refused.header, refused.vintages), "0 stored retrievals, 1 refused");
  const h15 = readSeries(load("series-h15")) as SeriesPage;
  assert.equal(retrievalCounts(h15.header, h15.vintages), "2 stored retrievals");
  const cbs = readSeries(load("series-cbs")) as SeriesPage;
  assert.equal(cbs.header.requests, 2);
  assert.equal(retrievalCounts(cbs.header, cbs.vintages), "2 requests · 4 month versions");
});

test("a CBS row is a month held, never a window requested; a flagged vintage names the earlier terms", () => {
  const cbs = readSeries(load("series-cbs")) as SeriesPage;
  for (const entry of cbs.timeline) {
    assert.equal(windowLine(entry.kind, entry.window), `Month held: ${entry.window![0]}`);
  }
  const weekly = readSeries(load("series-weekly")) as SeriesPage;
  assert.match(windowLine(weekly.timeline[0].kind, weekly.timeline[0].window)!, /^Window requested: /);
  assert.equal(windowLine("snapshot", null), null);
  assert.match(TERMS_NOTE, /held under an earlier source-terms record/);
  assert.ok(weekly.vintages.every((v) => v.terms_changed === false));
});

test("the reader requires each vintage's terms flag and the header's request count", () => {
  const a = load("series-weekly"); delete a.vintages[0].terms_changed;
  assert.match(refusedAt(readSeries(a)), /vintages\[0\]\.terms_changed/);
  const b = load("series-weekly"); b.timeline[0].terms_changed = "yes";
  assert.match(refusedAt(readSeries(b)), /timeline\[0\]\.terms_changed/);
  const c = load("series-cbs"); c.header.requests = "2";
  assert.match(refusedAt(readSeries(c)), /header\.requests/);
});

test("Compare with offers stored retrievals only; 'compared' is only the pair's other vintage", () => {
  const v = (vintage_id: string, state: string) => ({ ...(readSeries(load("series-weekly")) as SeriesPage).vintages[0], vintage_id, state });
  const vintages = [v("a", "stored"), v("b", "refused"), v("c", "stored"), v("d", "unverifiable")];
  assert.deepEqual(compareOptions(vintages, "a").map((x) => x.vintage_id), ["c"]);
  assert.deepEqual(compareOptions(vintages, "b").map((x) => x.vintage_id), ["a", "c"]);
  const pair = { ...(readSeries(load("series-h15")) as SeriesPage).revisions!, older: "a", newer: "c" };
  assert.equal(defaultAgainst(pair, "c"), "a");
  assert.equal(defaultAgainst(pair, "a"), "c");
  assert.equal(defaultAgainst(pair, "b"), "");  // a selected refused vintage is in no pair
  assert.equal(defaultAgainst(null, "a"), "");
});

test("the revisions note counts stored retrievals honestly, and CBS month versions apart", () => {
  assert.equal(revisionsNote(0), "No usable vintage is held, so nothing is compared.");
  assert.equal(revisionsNote(1), "Only one stored retrieval holds this series, so nothing is compared.");
  assert.match(revisionsNote(3), /These 3 stored retrievals hold no period in common/);
  // CBS: no month with two versions is not "no period in common"
  for (const n of [0, 1, 4]) {
    assert.equal(revisionsNote(n, "composite"), "No month has more than one version, so nothing is compared.");
    assert.doesNotMatch(revisionsNote(n, "version"), /no period in common|only one retrieval/i);
  }
  // the refused series holds no stored retrieval: never "only one retrieval holds this series"
  const refused = readSeries(load("series-refused")) as SeriesPage;
  const stored = refused.vintages.filter((v) => v.state === "stored").length;
  assert.equal(stored, 0);
  assert.doesNotMatch(revisionsNote(stored), /only one/i);
});

test("the header shows the label and the reader's own sentence, verbatim, for every source state", () => {
  const message = "Package p20261009T220000Z-abc does not verify: its SHA-256 differs.";
  for (const state of H15_STATES) {
    const lines = headerLines(state, `Cannot be verified: ${message}`, message);
    assert.equal(lines[0], stateLabel(state), state);
    assert.ok(lines.includes(message), state);
    assert.deepEqual(headerLines(state, message, null), [stateLabel(state), message], state);
  }
  assert.deepEqual(headerLines("current", "Current through 5 Nov.", null), ["Current through 5 Nov."]);
  assert.deepEqual(headerLines("never_stored", "x", "y"), [stateLabel("never_stored")]);
});

/** Two vintages of a pair, the older and the newer, each flagged or not by its own terms_changed. */
const pair = (older: boolean, newer: boolean) => [{ vintage_id: "old-id", terms_changed: older },
  { vintage_id: "new-id", terms_changed: newer }];

test("each flagged side of a revisions pair is named, and a difference across it may be the record's; neither: no mark", () => {
  const older = revisionsTermsNote(pair(true, false), "old-id", "new-id");
  const newer = revisionsTermsNote(pair(false, true), "old-id", "new-id");
  const both = revisionsTermsNote(pair(true, true), "old-id", "new-id");
  assert.match(older!, /^The older retrieval was held under an earlier source-terms record/);
  assert.match(newer!, /^The newer retrieval was held under an earlier source-terms record/);
  assert.match(both!, /^Both retrievals were held under an earlier source-terms record/);
  for (const text of [older!, newer!, both!]) {
    assert.match(text, /may reflect the change of record and not a revision by the provider/);
    assert.match(text, /compared as held/);
  }
  assert.doesNotMatch(older!, /newer retrieval was/);
  assert.doesNotMatch(newer!, /older retrieval was/);
  assert.equal(revisionsTermsNote(pair(false, false), "old-id", "new-id"), null);
  assert.equal(revisionsTermsNote(pair(true, true), "other", "another"), null);  // an id the reply does not list
});

test("one mark, by vintage id, serves the caption, the observations summary and the selected line", () => {
  const vintages = pair(true, false);
  assert.equal(heldEarlier(vintages, "old-id"), true);
  assert.equal(termsMark(vintages, "old-id"), EARLIER_TERMS);
  for (const id of ["new-id", "other", null]) {
    assert.equal(heldEarlier(vintages, id), false, String(id));
    assert.equal(termsMark(vintages, id), null, String(id));
  }
  assert.equal(EARLIER_TERMS, "held under an earlier source-terms record");
  assert.ok(TERMS_NOTE.includes(EARLIER_TERMS));
  for (const name of SERIES) {  // no fixture vintage is flagged, so no mark anywhere
    const page = readSeries(load(name)) as SeriesPage;
    for (const v of page.vintages) assert.equal(termsMark(page.vintages, v.vintage_id), null, name);
    if (page.revisions !== null) {
      assert.equal(revisionsTermsNote(page.vintages, page.revisions.older, page.revisions.newer), null, name);
    }
  }
});

test("a refused timeline row shows its own reason after its state; a stored row and FRED's none", () => {
  const refused = readSeries(load("series-refused")) as SeriesPage;
  const [entry] = refused.timeline;
  assert.equal(entry.state, "refused");
  assert.ok(entry.problem && entry.problem.length > 0);
  assert.equal(entry.problem, refused.vintages[0].problem);
  assert.equal(timelineStateLine(entry.state, entry.problem), `Refused: ${entry.problem}`);
  assert.equal(timelineStateLine("unverifiable", "SYNTHETIC: why"), "Cannot be verified: SYNTHETIC: why");
  for (const name of ["series-weekly", "series-h15", "series-fred"]) {
    const page = readSeries(load(name)) as SeriesPage;
    assert.ok(page.timeline.length > 0 && page.timeline.every((e) => e.problem === null), name);
  }
});

test("the reader requires a timeline entry's problem, and refuses a restricted one that carries a problem", () => {
  const missing = load("series-weekly"); delete missing.timeline[0].problem;
  assert.match(refusedAt(readSeries(missing)), /timeline\[0\]\.problem/);
  const odd = load("series-refused"); odd.timeline[0].problem = 3;
  assert.match(refusedAt(readSeries(odd)), /timeline\[0\]\.problem/);
  const fred = load("series-fred"); fred.timeline[0].problem = "SYNTHETIC: a stored problem";
  assert.match(refusedAt(readSeries(fred)), /timeline\[0\]\.problem/);
});

test("a restricted reply is refused for a vintage reason or a terms flag, even with clean top-level fields", () => {
  assert.ok(Array.isArray(load("series-fred").vintages) && load("series-fred").vintages.length >= 1);
  assert.ok(Array.isArray(load("series-fred").timeline) && load("series-fred").timeline.length >= 1);
  const plain = readSeries(load("series-fred")) as SeriesPage;
  assert.ok(!("refused" in plain), "the unmodified coverage-only FRED reply is accepted");
  const cases: Array<[string, (r: any) => void, RegExp]> = [
    ["a vintage problem", (r) => { r.vintages[0].problem = "SYNTHETIC: a stored problem"; }, /vintages\[0\]\.problem/],
    ["a vintage terms flag", (r) => { r.vintages[0].terms_changed = true; }, /vintages\[0\]\.terms_changed/],
    ["a timeline terms flag", (r) => { r.timeline[0].terms_changed = true; }, /timeline\[0\]\.terms_changed/],
  ];
  for (const [name, spoil, where] of cases) {
    const raw = load("series-fred");
    assert.equal(raw.observations.length + raw.compared_observations.length + raw.refresh.length, 0, name);
    assert.ok(raw.revisions === null && raw.periods === null && Object.keys(raw.first_held).length === 0, name);
    spoil(raw);
    assert.match(refusedAt(readSeries(raw)), where, name);
  }
});
