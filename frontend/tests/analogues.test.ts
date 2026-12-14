// The analogues page's reader and requests (analogues.ts) against replies captured from the server on SYNTHETIC
// worlds (tests/test_analogues_frontend_fixtures.py). Requests are stubbed; nothing leaves this process.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { afterEach, test } from "node:test";
import { bindAdminAccount } from "../src/admin/adminApi.ts";
import { matchRoute, sectionOf } from "../src/routes.ts";
import {
  absentWeeks, AFTER_CAPTION, ANALOGUES_VIEW_VERSION, analoguesLocation, analoguesRefusal, calendarDomain,
  calendarSegments, envelopeRuns, fetchAnalogues, missingWeeks, PAGE_WORDS, readAnalogues, saveWords, segments,
  storeReport, WINDOW_NOTE, WORDS, type PathRow,
} from "../src/analogues.ts";

const fixture = (name: string) => JSON.parse(readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf-8"));
const VIEWS = ["ready", "gap", "stored", "stored-problem", "no-match", "short", "not-computable", "draft", "missing"]
  .map((name) => `analogues-view-${name}.json`);
const refusedAt = (body: unknown, place: string) => {
  const found = analoguesRefusal(body);
  assert.notEqual(found, null, `expected a refusal at ${place}`);
  assert.ok((found as string).includes(place), `${found} should name ${place}`);
};
const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });
const stub = (status: number, body: unknown, seen: { url?: string; init?: RequestInit }[] = []) => {
  globalThis.fetch = (async (url: string, init?: RequestInit) => {
    seen.push({ url, init });
    return new Response(typeof body === "string" ? body : JSON.stringify(body),
      { status, headers: { "content-type": "application/json" } });
  }) as typeof fetch;
  return seen;
};

test("the routed page preserves the week and stays in Fuels without an extra menu entry", () => {
  const route = matchRoute("/fuels/analogues/", "?week=0055-11-26");
  assert.deepEqual(route, { page: "fuels-analogues", week: "0055-11-26" });
  assert.deepEqual(sectionOf(route), { section: "sectors", item: "/fuels" });
  assert.deepEqual(matchRoute("/fuels/analogues"), { page: "fuels-analogues", week: null });
  for (const search of ["?week=2026-02-30", "?week=", "?week=0055-11-26&week=0055-11-19"]) {
    assert.equal(matchRoute("/fuels/analogues", search).page, "not-found");
  }
  assert.equal(matchRoute("/fuels", "?week=bad").page, "fuels");
});

test("both requests carry the administrator's account and a refused save is final", async () => {
  bindAdminAccount("synthetic-admin");
  try {
    const read = stub(200, fixture("analogues-view-ready.json"));
    await fetchAnalogues("0055-11-26");
    assert.equal(new Headers(read[0].init?.headers).get("X-Second-Order-Account"), "synthetic-admin");
    for (const status of [401, 428]) {
      const sent = stub(status, { detail: "Sign in again." });
      assert.equal((await storeReport("0055-11-26")).state, "refused");
      assert.equal(sent.length, 1);
      assert.equal(new Headers(sent[0].init?.headers).get("X-Second-Order-Account"), "synthetic-admin");
    }
  } finally {
    bindAdminAccount(null);
  }
});

test("every captured view is accepted", () => {
  for (const name of VIEWS) assert.equal(analoguesRefusal(fixture(name)), null, name);
  assert.equal(ANALOGUES_VIEW_VERSION, "analogues-view-0.1");
});

test("a view of another version is refused", () => {
  refusedAt({ ...fixture("analogues-view-ready.json"), view_version: "analogues-view-0.2" }, "view_version");
  refusedAt(null, "view");
});

test("a missing long history and a method not frozen yield their commands and no report", () => {
  const missing = readAnalogues(fixture("analogues-view-missing.json"));
  assert.equal(missing.state, "long_history_missing");
  assert.equal(missing.command, "python -m second_order fuels long-history --series WDISTUS1");
  assert.equal(missing.report, null);
  const draft = readAnalogues(fixture("analogues-view-draft.json"));
  assert.equal(draft.state, "method_not_frozen");
  assert.equal(draft.command, "python -m second_order analogues calibrate --series WDISTUS1");
  refusedAt({ ...fixture("analogues-view-missing.json"), command: null }, "command");
  refusedAt({ ...fixture("analogues-view-missing.json"), report: fixture("analogues-view-ready.json").report },
    "report");
});

test("the episodes keep date order", () => {
  const view = readAnalogues(fixture("analogues-view-ready.json"));
  const weeks = view.report!.result.episodes.map((episode) => episode.week);
  assert.ok(weeks.length >= 5);
  assert.deepEqual(weeks, [...weeks].sort());
  const body = fixture("analogues-view-ready.json");
  body.report.result.episodes.reverse();
  refusedAt(body, "result.episodes");
});

test("the target path runs from -13 to week 0 and ends there", () => {
  const path = readAnalogues(fixture("analogues-view-ready.json")).report!.target.path!;
  assert.deepEqual(path.map(([k]) => k), Array.from({ length: 14 }, (_, i) => i - 13));
  const body = fixture("analogues-view-ready.json");
  body.report.target.path.push([1, "+0.10"]);
  refusedAt(body, "target.path");
  assert.match(WINDOW_NOTE, /14 weeks/);
  assert.match(WINDOW_NOTE, /week 0/);
});

test("the route reads /fuels/analogues and its week; a bad week is Not Found", () => {
  assert.deepEqual(analoguesLocation("/fuels/analogues", ""), { page: "fuels-analogues", week: null });
  assert.deepEqual(analoguesLocation("/fuels/analogues", "?week=2026-11-27"),
    { page: "fuels-analogues", week: "2026-11-27" });
  assert.deepEqual(analoguesLocation("/fuels/analogues/", "?week=0055-11-26"),
    { page: "fuels-analogues", week: "0055-11-26" });
  for (const bad of ["?week=27-11-2026", "?week=2026-02-30", "?week=", "?week=2026-11-27&week=2026-11-20"]) {
    assert.equal(analoguesLocation("/fuels/analogues", bad), "not-found", bad);
  }
  assert.equal(analoguesLocation("/fuels", ""), null);
  assert.equal(analoguesLocation("/fuels/analogues-old", ""), null);
});

test("a missing path week is a gap, never drawn through", () => {
  const view = readAnalogues(fixture("analogues-view-gap.json"));
  const path = view.report!.target.path!;
  assert.deepEqual(missingWeeks(path), [-5]);
  const pieces = segments(path);
  assert.equal(pieces.length, 2);
  assert.ok(pieces.every((piece) => piece.every(([k]) => k !== -5)));
  assert.deepEqual([pieces[0].at(-1)![0], pieces[1][0][0]], [-6, -4]);
  assert.equal(view.report!.cross_check!.path.available, false);
  assert.match(view.report!.cross_check!.path.reason!, /lacks the week ending/);
  const lines = view.report!.result.episodes.map((episode) => episode.differences.at(-1)!);
  assert.ok(lines.every((line) => line.includes("Weeks not compared: week -5")));
});

test("a cross-check states its availability and its reason, and nothing else", () => {
  const body = fixture("analogues-view-gap.json");
  body.report.cross_check.path.reason = null;
  refusedAt(body, "cross_check.path");
  const other = fixture("analogues-view-ready.json");
  other.report.cross_check.distance.reason = "a reason while available";
  refusedAt(other, "cross_check.distance");
});

test("past states are reconstruction; the target's first-held value is its own lane", () => {
  const view = readAnalogues(fixture("analogues-view-ready.json"));
  assert.ok(view.report!.result.episodes.every((episode) => episode.lane === "reconstruction"));
  const held = view.report!.lanes.held_at_time!;
  assert.equal(held.revised, true);
  assert.notEqual(held.first_value_kb, held.value_now_kb);
  const body = fixture("analogues-view-ready.json");
  body.report.result.episodes[0].lane = "held_at_time";
  refusedAt(body, "lane");
});

test("core and edge, no match and a short history keep their own shape", () => {
  const ready = readAnalogues(fixture("analogues-view-ready.json")).report!;
  const marks = new Set(ready.result.episodes.map((episode) => episode.core));
  assert.deepEqual([...marks].sort(), [false, true]);
  const none = readAnalogues(fixture("analogues-view-no-match.json")).report!;
  assert.equal(none.result.verdict, "no_match");
  assert.equal(none.result.episodes.length, 0);
  assert.ok(none.result.nearest && none.result.nearest.path.length === 40);
  const short = readAnalogues(fixture("analogues-view-short.json")).report!;
  assert.equal(short.result.verdict, "history_too_short");
  assert.equal(short.result.summary, null);
});

test("stored reports keep their labels; a record that does not verify leaves the live report", () => {
  const stored = readAnalogues(fixture("analogues-view-stored.json"));
  assert.deepEqual(stored.stored!.map((item) => [item.standing, item.differs]),
    [["earlier", ["long_history", "report"]], ["current", []]]);
  const problem = readAnalogues(fixture("analogues-view-stored-problem.json"));
  assert.equal(problem.state, "ready");
  assert.equal(problem.stored, null);
  assert.match(problem.stored_problem!, /kept and not overwritten/);
  assert.notEqual(problem.report, null);
  const body = fixture("analogues-view-stored.json");
  body.stored[0].standing = "earlier";
  body.stored[0].differs = [];
  refusedAt(body, "stored[0]");
});

test("the page's fixed words name no future and say 'not a forecast'", () => {
  assert.match(AFTER_CAPTION, /not a forecast/);
  const refused = /\b(will|expect\w*|forecast\w*|predict\w*|likely|probabilit\w*|signal\w*|bullish|bearish|buy|sell)\b/i;
  for (const words of PAGE_WORDS) assert.equal(refused.test(words.replaceAll("not a forecast", "")), false, words);
});

test("the view is fetched from this server; a 409 view still reads; 404 and failures give words", async () => {
  const seen = stub(200, fixture("analogues-view-ready.json"));
  const ready = await fetchAnalogues("0055-11-26");
  assert.equal(ready.state, "ready");
  assert.equal(seen[0].url, "/api/analogues/WDISTUS1?week=0055-11-26");
  stub(200, fixture("analogues-view-ready.json"), seen);
  await fetchAnalogues(null);
  assert.equal(seen[1].url, "/api/analogues/WDISTUS1");
  stub(409, fixture("analogues-view-draft.json"));
  const draft = await fetchAnalogues(null);
  assert.ok(draft.state === "ready" && draft.data.state === "method_not_frozen");
  stub(404, { detail: "the long history holds no week ending 3 Dec 55: it runs from 30 Sep 11 to 26 Nov 55" });
  const notHeld = await fetchAnalogues("0055-12-03");
  assert.ok(notHeld.state === "missing" && notHeld.message.includes("holds no week ending 3 Dec 55"));
  stub(200, { ...fixture("analogues-view-ready.json"), view_version: "x" });
  const odd = await fetchAnalogues(null);
  assert.ok(odd.state === "error" && odd.message.includes("view_version"));
  globalThis.fetch = (async () => { throw new TypeError("offline"); }) as typeof fetch;
  const down = await fetchAnalogues(null);
  assert.ok(down.state === "error" && down.message.includes("python -m second_order serve"));
});

test("saving sends the exact request once and reads 201, 200, 409 and failures", async () => {
  const seen = stub(201, fixture("analogues-post-created.json"));
  const created = await storeReport("0055-11-26");
  assert.equal(seen.length, 1);
  assert.equal(seen[0].url, "/api/analogues/WDISTUS1/reports");
  const init = seen[0].init!;
  assert.equal(init.method, "POST");
  const headers = new Headers(init.headers);
  assert.equal(headers.get("x-second-order-analogues"), "1");
  assert.equal(headers.get("content-type"), "application/json");
  assert.deepEqual(JSON.parse(init.body as string), { store_report: true, week: "0055-11-26" });
  assert.ok(created.state === "created" && created.record_id === fixture("analogues-post-created.json").record_id);
  stub(200, fixture("analogues-post-reused.json"));
  const reused = await storeReport("0055-11-26");
  assert.ok(reused.state === "reused"
    && reused.computed_at === fixture("analogues-post-created.json").computed_at);  // the first time stands
  stub(201, fixture("analogues-post-reused.json"));
  assert.equal((await storeReport("0055-11-26")).state, "unconfirmed");  // 201 must say created
  stub(409, fixture("analogues-post-conflict.json"));
  const conflict = await storeReport("0055-11-26");
  assert.ok(conflict.state === "conflict" && conflict.message.includes("kept and not overwritten"));
  stub(403, { detail: "The analogue reports action header is missing" });
  assert.equal((await storeReport("0055-11-26")).state, "refused");
  stub(422, { detail: "store_report must be true" });
  assert.equal((await storeReport("0055-11-26")).state, "invalid");
  stub(500, "not json");
  assert.equal((await storeReport("0055-11-26")).state, "unconfirmed");
  globalThis.fetch = (async () => { throw new TypeError("offline"); }) as typeof fetch;
  assert.equal((await storeReport("0055-11-26")).state, "unconfirmed");
});

test("a target that cannot be computed reads with no state, no path and nothing compared", () => {
  const report = readAnalogues(fixture("analogues-view-not-computable.json")).report!;
  assert.equal(report.result.verdict, "target_not_computable");
  assert.equal(report.target.state, undefined);
  assert.equal(report.target.path, undefined);
  assert.equal(report.cross_check, null);
  assert.equal(report.references, null);
});

test("the stability check names every factor of the method's sensitivity", () => {
  const body = fixture("analogues-view-ready.json");
  delete body.report.result.stability["x1.25"];
  refusedAt(body, "result.stability");
});

test("the calendar breaks at a week without a gap and at a Friday the file does not list", () => {
  const gaps: [string, string | null][] = [["2026-01-02", "+1.00"], ["2026-01-09", "+2.00"], ["2026-01-23", "+1.50"],
    ["2026-01-30", null], ["2026-02-06", "+0.50"]];
  assert.deepEqual(calendarSegments(gaps).map((piece) => piece.length), [2, 1, 1]);
  assert.deepEqual(absentWeeks(gaps), ["2026-01-16"]);
  const view = readAnalogues(fixture("analogues-view-gap.json"));
  assert.equal(absentWeeks(view.gaps).length, 1);
  assert.ok(calendarSegments(view.gaps).length >= 2);
  assert.equal(calendarDomain([["2026-01-02", null], ["2026-01-09", null]]), null);  // nothing to draw: no NaN
  assert.equal(calendarDomain([["2026-01-02", "+1.00"]]), null);
  assert.deepEqual(calendarDomain(gaps.slice(0, 2)), { first: "2026-01-02", last: "2026-01-09", low: 0, high: 2 });
});

test("the season band is drawn per run of weeks some year holds, never bridged", () => {
  const paths: PathRow[][] = [[[-1, "+1.00"], [0, null], [1, "+2.00"]], [[-1, "+3.00"], [0, null], [1, "+4.00"]]];
  assert.deepEqual(envelopeRuns(paths).map((run) => run.map(([k]) => k)), [[-1], [1]]);
});

test("a save not confirmed never says it was not stored", () => {
  const words = saveWords({ state: "unconfirmed", message: "No reply arrived from the local server." });
  assert.match(words, /^Whether a record was written is not confirmed/);
  assert.doesNotMatch(words, /Not stored/);
  assert.match(saveWords({ state: "conflict", message: "x" }), /The live report above stands/);
  assert.match(saveWords({ state: "reused", record_id: "a".repeat(64), computed_at: "2026-12-13T12:00:00+00:00" }),
    /first computed 2026-12-13T12:00:00\+00:00/);
  assert.ok(PAGE_WORDS.includes(WORDS.history));
});
