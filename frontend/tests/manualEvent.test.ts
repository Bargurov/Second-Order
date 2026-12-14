// The manual event page (manualEvent.ts, manualEventWords.ts, manualEventReturn.ts) on a SYNTHETIC view of
// manual-event-view-0.1: the strict reader, the order of the blocks, each measurement row's words (each figure as Fuels
// shows it), each finding of what changed, the one address of Fuels, the request for a version, the times by the feed
// row's own rule, and the way back from Analyze. Nothing here is a real event or a real figure.
import assert from "node:assert/strict";
import { test } from "node:test";
import { eventTimes, inFuelsHref, HOME_RETURN_KEY, leaveHomeReturn, type HomeReturn } from "../src/homeFeed.ts";
import {
  EVENT_VIEW_VERSION, fetchManualEvent, leaveEventReturn, manualEventRefusal, type ManualEventView,
} from "../src/manualEvent.ts";
import {
  anchorWords, chainPath, changeWords, crackLine, findingWords, measurementRow, memberTimes, PAGE_SECTIONS, reportActions,
  requestedVersion, updateWords, versionLine,
} from "../src/manualEventWords.ts";
import { matchRoute, sectionOf } from "../src/routes.ts";
import {
  backFromAnalyze, clearEventReturn, EVENT_RETURN_KEY, fuelsHref, parseEventReturn, readEventReturn,
} from "../src/manualEventReturn.ts";

const SNAP_P = "9278e673".padEnd(64, "a");
const SNAP_W = "e24d4deb".padEnd(64, "b");
const member = (n: number, change: Record<string, unknown> = {}) => ({
  ref: `inbox:eia-todayinenergy:m${n}`, entry_id: `eia-todayinenergy:m${n}`, source: "eia-todayinenergy",
  content_sha256: "c".repeat(64), state: "verified", problem: null, title: `Simulated report ${n}`, link: `https://example.test/${n}`,
  published: null, at: `2026-11-0${n}T14:00:00+00:00`, at_basis: "published", note: null, stated_later: false,
  stated_day: null, first_seen_at: `2026-11-0${n + 1}T09:00:00+00:00`, updated_at: null, version: 1, versions: 1,
  role: n <= 2 ? "core" : "background", ...change });
const price = (series: string, label: string, unit: string, value: string, shown: string, computed: unknown = null) => ({
  kind: "price", series, label, unit, snapshot: SNAP_P, observed: "2026-11-11", value, shown,
  retrieved_at: "2026-11-18T05:56:00+00:00", state: "verified", problem: null, computed });
const weekly = (series: string, label: string, unit: string, value: string, computed: unknown) => ({
  kind: "weekly", series, label, unit, snapshot: SNAP_W, observed: "2026-11-06", value, shown: value,
  retrieved_at: "2026-11-18T05:56:00+00:00", state: "verified", problem: null, computed });
const found = (series: string, label: string, kind: "price" | "weekly", unit: string, observed: string, first_time: boolean,
  old: string | null = null, now: string | null = null) => ({ kind, series, label, unit, observed, first_time, old, new: now });
const WHAT = "New observation: prices through 11 Nov 2026, and the first weekly supply figures, through the week ending 6 Nov 2026.";
const range = { state: "computed", problem: null, weeks: [], low: "106263", high: "124509", position: "below" };

function makeView(): Record<string, any> {
  return {
    view_version: EVENT_VIEW_VERSION, provider_called: false, id: "synthetic-event", version: 2, latest: 2,
    versions: [{ version: 1, published_on: "2026-11-16", reviewed_on: null },
      { version: 2, published_on: "2026-11-18", reviewed_on: null }],
    sha256: "d".repeat(64), published_on: "2026-11-18", reviewed_on: null,
    title: "Simulated event title", domain: "fuels", prepared_by: "an assistant", research_use: "excluded",
    members: [member(1), member(2), member(3), member(4, { state: "cannot_be_verified", problem: "not held",
      title: null, link: null, at: null, at_basis: null, first_seen_at: null, version: null, versions: null })],
    anchor: { member: "inbox:eia-todayinenergy:m1", at: "2026-11-01T14:00:00+00:00", at_basis: "published",
      state: "verified" },
    reported: [{ member: "inbox:eia-todayinenergy:m1", quote: "a quote", period: "a period", state: "verified", problem: null }],
    measured: [
      price("DIESEL", "Simulated diesel spot", "usd_per_gal", "4.204", "4.204",
        { from_value: "4.823", from_shown: "4.823", from_observed: "2026-11-03", change: "-0.619", change_shown: "-0.619" }),
      price("BRENT", "Simulated Brent spot", "usd_per_bbl", "92.1", "92.10", null),
      weekly("DSTOCK", "Simulated distillate stocks", "kb", "103330",
        { week_change: { value: "4071", word: "build" }, week_change_problem: null, range }),
      weekly("GROSS", "Simulated gross inputs", "kb_per_day", "17178",
        { week_change: { value: "124", word: null }, week_change_problem: null, range: null }),
      { ...weekly("UTIL", "Simulated utilization", "percent", "93.5", null), state: "cannot_be_verified",
        value: null, shown: null, retrieved_at: null, problem: "The snapshot holds no stored series UTIL" }],
    not_measured: [{ what: "Yields by product", series: null, why: "No yield series is stored." }],
    explanations: [{ text: "An explanation.", stated_by: [] }],
    links: { fuels: ["#prices", "#weekly", "#barrel"], chain: { id: "simulated-chain", version: 2 },
      before_after: null },
    changes: [{ reason: "new_observation", on: "2026-11-18T05:56:00+00:00", what: WHAT, findings: [
      found("DIESEL", "Simulated diesel spot", "price", "usd_per_gal", "2026-11-11", false),
      found("DSTOCK", "Simulated distillate stocks", "weekly", "kb", "2026-11-06", true)] }],
    update: { reason: "new_observation", on: "2026-11-18T05:56:00+00:00", what: WHAT },
    times: { published: { first: "2026-11-01T14:00:00+00:00", last: "2026-11-02T14:00:00+00:00", count: 2 },
      observed: { price: "2026-11-11", weekly: "2026-11-06" }, retrieved: "2026-11-18T05:56:00+00:00" },
    chain: { id: "simulated-chain", version: 2, path: "/events/chains/simulated-chain" },
    newer_held: [],
  };
}
const refusal = (change: (view: Record<string, any>) => void, expected?: { id: string; version: number | null }) => {
  const view = makeView();
  change(view);
  return manualEventRefusal(view, expected);
};

test("the reader accepts the view and refuses a wrong version, a missing block, or a view for another event", () => {
  assert.equal(manualEventRefusal(makeView()), null);
  assert.equal(manualEventRefusal(makeView(), { id: "synthetic-event", version: 2 }), null);
  assert.notEqual(refusal((view) => { view.view_version = "manual-event-view-0.0"; }), null);
  assert.notEqual(refusal((view) => { view.provider_called = true; }), null);
  for (const block of ["members", "anchor", "reported", "measured", "not_measured", "explanations", "links", "changes",
    "update", "times", "chain", "newer_held", "versions", "title"]) {
    const found = refusal((view) => { delete view[block]; });
    assert.ok(found !== null && found.includes(block), `${block}: ${found}`);
  }
  assert.notEqual(refusal(() => {}, { id: "another-event", version: null }), null);
  assert.notEqual(refusal(() => {}, { id: "synthetic-event", version: 1 }), null);
  assert.equal(manualEventRefusal(null), "reply: is not an object");
});

test("the reader holds each line to its own rules", () => {
  assert.notEqual(refusal((view) => { view.measured[0].value = null; }), null);  // verified without a value
  assert.notEqual(refusal((view) => { view.measured[4].value = "1"; }), null);  // unverified with a value
  assert.notEqual(refusal((view) => { view.members[0].title = null; }), null);  // verified without a title
  assert.notEqual(refusal((view) => { view.members[3].state = "maybe"; }), null);
  assert.notEqual(refusal((view) => { view.anchor.member = "inbox:elsewhere:x"; }), null);
  assert.notEqual(refusal((view) => { view.reported[0].member = "inbox:elsewhere:x"; }), null);
  assert.notEqual(refusal((view) => { view.versions[1].version = 5; }), null);
  assert.notEqual(refusal((view) => { view.version = 3; }), null);
  assert.notEqual(refusal((view) => { view.changes[0].reason = "rewording"; }), null);
  assert.notEqual(refusal((view) => { view.links.before_after = {}; }), null);
  assert.notEqual(refusal((view) => { view.extra = 1; }), null);
  assert.notEqual(refusal((view) => { view.measured[0].crack = "1.00"; }), null);  // never a crack figure
  assert.notEqual(refusal((view) => { view.measured[0].shown = null; }), null);  // verified without its figure as shown
  assert.notEqual(refusal((view) => { view.measured[4].shown = "1"; }), null);  // unverified with one
  assert.notEqual(refusal((view) => { delete view.measured[0].computed.change_shown; }), null);
  assert.notEqual(refusal((view) => { delete view.changes[0].findings; }), null);  // a change without its findings
  assert.notEqual(refusal((view) => { view.changes[0].findings = []; }), null);
  assert.notEqual(refusal((view) => { view.changes[0].findings[0].old = "4.823"; }), null);  // figures for a new observation
  assert.notEqual(refusal((view) => { view.update.findings = []; }), null);  // the update is the sentence only
  assert.notEqual(refusal((view) => { view.times.published.count = 0; }), null);  // a Published with no report giving it
  assert.notEqual(refusal((view) => { view.chain.path = "/events/chains/another-chain"; }), null);
  const corrected = makeView();
  corrected.changes = [{ reason: "corrected_value", on: "2026-11-20T09:00:00+00:00", what: "Corrected value: x.",
    findings: [found("DIESEL", "Simulated diesel spot", "price", "usd_per_gal", "2026-11-03", false, "4.823", "4.810")] }];
  assert.equal(manualEventRefusal(corrected), null);
  corrected.changes[0].findings[0].new = null;
  assert.notEqual(manualEventRefusal(corrected), null);  // a corrected value without its new figure
  const source = makeView();
  source.changes = [{ reason: "new_source", on: "2026-11-16T20:17:00+00:00", what: "New source: Simulated report 1.",
    findings: [{ member: "inbox:eia-todayinenergy:m1", title: "Simulated report 1", quote: "a quote" }] }];
  assert.equal(manualEventRefusal(source), null);
});

test("blocks render in the order sourced claims, measured, not measured, explanations, then the reports", () => {
  assert.deepEqual(PAGE_SECTIONS.map((one) => one.key), ["S", "PC", "M", "E", "R"]);
  assert.deepEqual(PAGE_SECTIONS.map((one) => one.attribute), ["sourced", "measured", "not-measured", "explanations",
    "reports"]);
});

test("every measurement row shows the series id, the snapshot, the observed date, the value and when it was retrieved", () => {
  const view = makeView() as ManualEventView;
  const rows = view.measured.map((line) => measurementRow(line, view.id, 2));
  const diesel = rows[0];
  assert.equal(diesel.name, "Simulated diesel spot");
  assert.equal(diesel.seriesId, "DIESEL");
  assert.equal(diesel.snapshot, "9278e673");
  assert.equal(diesel.observed, "11 Nov 2026");
  assert.equal(diesel.value, "$4.204/gal");
  assert.equal(diesel.change, "−$0.619 from $4.823 on 3 Nov");
  assert.equal(diesel.retrieved, "18 Nov 2026, 05:56 UTC");
  assert.equal(diesel.href, "/fuels?event=synthetic-event&version=2#prices");
  assert.equal(diesel.linkLabel, "Prices ›");
  assert.equal(rows[1].value, "$92.10/bbl");  // Fuels' figure, its trailing zero kept (the exact value is 92.1)
  assert.equal(rows[1].change, null);
  const stocks = rows[2];
  assert.equal(stocks.observed, "Week ending 6 Nov 2026");
  assert.equal(stocks.value, "103,330 kb");
  assert.equal(stocks.change, "+4,071 kb on the week, a build. Below the five-year range for the week, 106,263 to 124,509 kb");
  assert.equal(stocks.href, "/fuels?event=synthetic-event&version=2#weekly");
  assert.equal(stocks.linkLabel, "Weekly ›");
  assert.equal(rows[3].value, "17,178 kb/d");
  assert.equal(rows[3].change, "+124 kb/d on the week");
  for (const row of rows) {
    assert.ok(row.seriesId && row.snapshot.length === 8 && row.observed && row.href.includes("version=2"));
  }
});

test("a measurement that cannot be verified shows the words and no value", () => {
  const view = makeView() as ManualEventView;
  const row = measurementRow(view.measured[4], view.id, 2);
  assert.equal(row.state, "cannot_be_verified");
  assert.equal(row.value, null);
  assert.equal(row.change, null);
  assert.equal(row.retrieved, null);
  assert.equal(row.problem, "The snapshot holds no stored series UTIL");
  assert.equal(row.seriesId, "UTIL");
});

test("the change words follow the weekly view's: a stock's direction, a range position, why there is none", () => {
  const stock = (computed: unknown) => changeWords({ ...(makeView().measured[2]), computed } as never);
  assert.equal(stock({ week_change: { value: "-1250", word: "draw" }, week_change_problem: null,
    range: { ...range, position: "within" } }),
  "−1,250 kb on the week, a draw. Within the five-year range for the week, 106,263 to 124,509 kb");
  assert.equal(stock({ week_change: null, week_change_problem: "The week before is not held.", range: null }),
    "The week before is not held.");
  assert.equal(stock({ week_change: { value: "0", word: null }, week_change_problem: null,
    range: { ...range, state: "unavailable", problem: "Too few weeks are held.", low: null, high: null, position: null } }),
  "0 kb on the week. Too few weeks are held.");
  assert.equal(changeWords({ ...(makeView().measured[0]), computed: null } as never), null);
});

test("a price shows as Fuels shows it, trailing zeros and all, and so does its change", () => {
  const line = (shown: string, computed: unknown) => ({ ...makeView().measured[0], value: "3", shown, computed }) as never;
  const change = { from_value: "2.5", from_shown: "2.500", from_observed: "2026-11-03", change: "0.5", change_shown: "0.500" };
  const row = measurementRow(line("3.000", change), "synthetic-event", 2);
  assert.equal(row.value, "$3.000/gal");
  assert.equal(row.change, "+$0.500 from $2.500 on 3 Nov");
  assert.equal(changeWords(line("3.000", { ...change, change: "0.0004", change_shown: "0.000" })),
    "+<$0.001 from $2.500 on 3 Nov");  // Fuels' rule for a change too small to show
  assert.equal(measurementRow({ ...makeView().measured[1], value: "64.5", shown: "64.50" } as never, "x", 1).value, "$64.50/bbl");
});

test("each finding of what changed: its label, its series id and its date in words", () => {
  const view = makeView() as ManualEventView;
  const change = view.changes[0];
  assert.deepEqual(change.findings.map((one) => findingWords(change, one)), [
    { name: "Simulated diesel spot", seriesId: "DIESEL", text: "11 Nov 2026" },
    { name: "Simulated distillate stocks", seriesId: "DSTOCK", text: "week ending 6 Nov 2026, cited for the first time" }]);
  const corrected = { reason: "corrected_value", on: "2026-11-20T09:00:00+00:00", what: "x", findings: [
    found("DIESEL", "Simulated diesel spot", "price", "usd_per_gal", "2026-11-03", false, "4.820", "4.810"),
    found("DSTOCK", "Simulated distillate stocks", "weekly", "kb", "2026-11-06", false, "103330", "103400")] } as never;
  assert.deepEqual((corrected as ManualEventView["changes"][number]).findings.map((one) => findingWords(corrected, one).text),
    ["3 Nov 2026: $4.820/gal, now $4.810/gal", "week ending 6 Nov 2026: 103,330 kb, now 103,400 kb"]);
  const source = { reason: "new_source", on: "2026-11-16T20:17:00+00:00", what: "x", findings: [] } as never;
  assert.deepEqual(findingWords(source, { member: "inbox:a", title: "Simulated report 1", quote: "a quote" }),
    { name: "Simulated report 1", seriesId: null, text: "“a quote”" });
});

test("the crack has no figure: one line, true whatever the version cites, and a link to the barrel at the version on screen", () => {
  const line = crackLine("synthetic-event", 1);
  assert.equal(line.label, "3-2-1 crack");
  assert.equal(line.text, "Shown on the Fuels page only, where it is computed from three spot prices.");
  assert.equal(line.href, "/fuels?event=synthetic-event&version=1#barrel");
  assert.ok(!/\d/.test(line.text));
});

test("fuelsHref carries the event and the version on screen; the home's In Fuels is the same function", () => {
  assert.equal(fuelsHref("refinery-runs-and-distillate", 1, "prices"),
    "/fuels?event=refinery-runs-and-distillate&version=1#prices");
  assert.equal(fuelsHref("refinery-runs-and-distillate", 2, "barrel"),
    "/fuels?event=refinery-runs-and-distillate&version=2#barrel");
  const row = { id: "event:refinery-runs-and-distillate", version: 2 } as never;
  assert.equal(inFuelsHref(row), fuelsHref("refinery-runs-and-distillate", 2, "prices"));
});

test("a page opened with ?version=1 requests version 1, and the latest without it", async () => {
  const asked: string[] = [];
  const original = globalThis.fetch;
  globalThis.fetch = (async (path: string) => {
    asked.push(path);
    const view = makeView();
    const wanted = path.includes("version=1");
    if (wanted) { view.version = 1; view.versions = view.versions.slice(0, 1); view.latest = 1; view.members = [member(1)];
      view.members[0].role = "core"; view.anchor.member = view.members[0].ref; view.reported = [];
      view.changes = []; view.update = null; view.measured = []; }
    return new Response(JSON.stringify(view), { status: 200, headers: { "Content-Type": "application/json" } });
  }) as typeof fetch;
  try {
    const first = await fetchManualEvent("synthetic-event", 1);
    assert.equal(first.state, "ready");
    assert.equal(asked[0], "/api/events/manual/synthetic-event?version=1");
    const latest = await fetchManualEvent("synthetic-event", null);
    assert.equal(asked[1], "/api/events/manual/synthetic-event");
    assert.equal(latest.state, "ready");
  } catch (error) {
    assert.fail(String(error));
  } finally {
    globalThis.fetch = original;
  }
});

test("a 404 reads as missing with the server's reason; a view for another version is refused", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = (async () => new Response(JSON.stringify({ detail: "This manual event has no version 3" }),
    { status: 404 })) as typeof fetch;
  try {
    assert.deepEqual(await fetchManualEvent("synthetic-event", 3),
      { state: "missing", message: "This manual event has no version 3" });
    globalThis.fetch = (async () => new Response(JSON.stringify(makeView()), { status: 200 })) as typeof fetch;
    const wrong = await fetchManualEvent("synthetic-event", 1);
    assert.equal(wrong.state, "error");
  } finally {
    globalThis.fetch = original;
  }
});

test("member times are the home's: Published with its basis, First seen where it places the report", () => {
  const dated = member(1, { at: "2026-10-22T00:00:00+00:00", at_basis: "dated" });
  assert.deepEqual(memberTimes(dated as never), { published: "Published 22 Oct 2026 (date only)", firstSeen: null });
  assert.deepEqual(memberTimes(member(2) as never),
    { published: "Published 2 Nov 2026, 14:00 UTC", firstSeen: null });
  assert.deepEqual(memberTimes(member(2, { at_basis: "first_seen", at: "2026-11-03T09:00:00+00:00" }) as never),
    { published: "Publication date not stated", firstSeen: "First seen 3 Nov 2026, 09:00 UTC" });
  assert.deepEqual(memberTimes(member(2, { stated_later: true, stated_day: "2026-11-21" }) as never),
    { published: "Published 21 Nov 2026 (stated; later than first seen)", firstSeen: "First seen 3 Nov 2026, 09:00 UTC" });
  assert.deepEqual(memberTimes(member(2, { stated_later: true, stated_day: null }) as never),
    { published: "Publication date unclear", firstSeen: "First seen 3 Nov 2026, 09:00 UTC" });
});

test("the update, the version line and the before-and-after slot say what the view holds, with no figure", () => {
  const view = makeView() as ManualEventView;
  assert.equal(updateWords(view.update!), "Updated 18 Nov 2026 · new observation");
  assert.equal(versionLine(view), "Version 2 of 2");
  const slot = anchorWords(view);
  assert.equal(slot.title, "Simulated report 1");
  assert.equal(slot.published, "Published 1 Nov 2026, 14:00 UTC");
  assert.deepEqual(slot.series, ["Simulated diesel spot", "Simulated Brent spot", "Simulated distillate stocks",
    "Simulated gross inputs", "Simulated utilization"]);
});

function storage(start: Record<string, string> = {}) {
  const held = new Map(Object.entries(start));
  return { getItem: (key: string) => held.get(key) ?? null, setItem: (key: string, value: string) => { held.set(key, value); },
    removeItem: (key: string) => { held.delete(key); }, held };
}

test("backFromAnalyze goes back to the event only for the report the note names: matching, another entry, none", () => {
  const entry = "eia-todayinenergy:m1";
  assert.deepEqual(backFromAnalyze(storage(), entry), { href: "/", label: "← Events" });  // none
  assert.deepEqual(backFromAnalyze(null, entry), { href: "/", label: "← Events" });
  const waiting = storage({ [EVENT_RETURN_KEY]: JSON.stringify({ v: 1, event: "synthetic-event", version: 1, member: entry }) });
  assert.deepEqual(backFromAnalyze(waiting, entry),  // matching
    { href: "/events/event/synthetic-event?version=1", label: "← Back to the event" });
  assert.deepEqual(backFromAnalyze(waiting, "eia-todayinenergy:m2"), { href: "/", label: "← Events" });  // another entry
  assert.deepEqual(backFromAnalyze(waiting, null), { href: "/", label: "← Events" });  // an empty form
  const latest = storage({ [EVENT_RETURN_KEY]: JSON.stringify({ v: 1, event: "synthetic-event", version: null, member: entry }) });
  assert.equal(backFromAnalyze(latest, entry).href, "/events/event/synthetic-event");
  clearEventReturn(waiting);
  assert.deepEqual(backFromAnalyze(waiting, entry), { href: "/", label: "← Events" });
  assert.equal(EVENT_RETURN_KEY, "second-order:manual-event-return");
});

const deskItem = (change: Record<string, unknown> = {}) => ({ internal_path: "/events/inbox/eia-todayinenergy:m1",
  link: "https://publisher.test/1", analyze: true, follow: true, followed: false, ...change }) as never;

test("a report line's actions: the Desk ok, the Desk failed, and a member the Desk does not list", () => {
  const line = member(1) as never;
  assert.deepEqual(reportActions(line, deskItem(), "ready"), { analyze: true,
    open: { internal: "/events/inbox/eia-todayinenergy:m1" }, follow: "/events/inbox/eia-todayinenergy:m1", followWhy: null,
    following: false });
  assert.equal(reportActions(line, deskItem({ followed: true, follow: false }), "ready").following, true);
  assert.equal(reportActions(line, deskItem({ internal_path: null }), "ready").follow, null);
  assert.deepEqual(reportActions(line, deskItem({ internal_path: null }), "ready").open, { external: "https://publisher.test/1" });
  const failed = reportActions(line, null, "failed");  // The Desk could not be read: Analyze stays, Follow says why.
  assert.equal(failed.analyze, true);
  assert.deepEqual(failed.open, { external: "https://example.test/1" });
  assert.equal(failed.follow, null);
  assert.match(failed.followWhy!, /Desk could not be read/);
  const unlisted = reportActions(line, null, "ready");  // Read, but the entry is outside the Desk's feed.
  assert.equal(unlisted.analyze, true);
  assert.match(unlisted.followWhy!, /does not list this report/);
  const cannot = member(4, { state: "cannot_be_verified", problem: "x", title: null, link: null, at: null, at_basis: null,
    first_seen_at: null }) as never;
  assert.deepEqual(reportActions(cannot, null, "ready"), { analyze: false, open: null, follow: null, followWhy: null, following: false });
  assert.equal(reportActions(cannot, deskItem(), "ready").analyze, false);
  assert.equal(reportActions(cannot, deskItem(), "ready").follow, null);
});

test("while the Desk is still read, a report line gives no reason for a missing Follow", () => {
  const loading = reportActions(member(1) as never, null, "loading");
  assert.deepEqual(loading, { analyze: true, open: { external: "https://example.test/1" }, follow: null, following: false,
    followWhy: null });
  const cannot = member(4, { state: "cannot_be_verified", problem: "x", title: null, link: null, at: null, at_basis: null,
    first_seen_at: null }) as never;
  assert.equal(reportActions(cannot, null, "loading").followWhy, null);
});

test("a note of another shape, version or event name is ignored", () => {
  for (const bad of ["", "nonsense", "[]", JSON.stringify({ v: 2, event: "a", version: null, member: null }),
    JSON.stringify({ v: 1, event: "A B", version: null, member: null }),
    JSON.stringify({ v: 1, event: "a", version: 0, member: null }),
    JSON.stringify({ v: 1, event: "a", version: null, member: "" }), JSON.stringify({ v: 1, event: "a" })]) {
    assert.equal(parseEventReturn(bad), null, bad);
  }
  assert.deepEqual(parseEventReturn(JSON.stringify({ v: 1, event: "a-b", version: 2, member: "x:y" })),
    { v: 1, event: "a-b", version: 2, member: "x:y" });
});

test("one note waits at a time: the page's note clears the home's, the home's clears the page's", () => {
  const tab = storage();
  const home: HomeReturn = { v: 2, query: "", undated: false, shown: null, olderOpen: false, olderShown: 0, selected: [],
    anchor: null, member: null, triage: null };
  leaveHomeReturn(tab, home);
  assert.ok(tab.held.has(HOME_RETURN_KEY));
  leaveEventReturn(tab, { v: 1, event: "synthetic-event", version: 1, member: "a:b" });
  assert.ok(!tab.held.has(HOME_RETURN_KEY));
  assert.deepEqual(readEventReturn(tab), { v: 1, event: "synthetic-event", version: 1, member: "a:b" });
  leaveHomeReturn(tab, home);
  assert.ok(!tab.held.has(EVENT_RETURN_KEY));
  assert.deepEqual(backFromAnalyze(tab, "a:b"), { href: "/", label: "← Events" });
  leaveEventReturn(null, { v: 1, event: "x", version: null, member: null });  // A blocked storage leaves none, quietly.
});

test("the event's address names the event and, optionally, one version", () => {
  assert.deepEqual(matchRoute("/events/event/refinery-runs-and-distillate"),
    { page: "manual-event", id: "refinery-runs-and-distillate" });
  assert.deepEqual(sectionOf(matchRoute("/events/event/a-b")), { section: "events", item: "/" });
  assert.deepEqual(matchRoute("/events/event/refinery-runs-and-distillate/"),  // a trailing slash, as its siblings take
    { page: "manual-event", id: "refinery-runs-and-distillate" });
  assert.equal(matchRoute("/events/event/a-b//").page, "not-found");
  assert.equal(matchRoute("/events/event/Bad_Id").page, "not-found");
  assert.equal(matchRoute("/events/event/a/b").page, "not-found");
  assert.equal(requestedVersion(""), null);
  assert.equal(requestedVersion("?version=1"), 1);
  assert.equal(requestedVersion("?version=12"), 12);
  for (const bad of ["?version=0", "?version=abc", "?version=1.5", "?version=", "?version=01", "?version=-1"]) {
    assert.equal(requestedVersion(bad), "invalid", bad);
  }
});

test("the three times apart are the server's, worded by the feed row's own rule; the chain link is the server's path", () => {
  const view = makeView() as ManualEventView;
  assert.deepEqual(eventTimes(view.times), {
    published: "Reports published 1 Nov to 2 Nov 2026",
    observed: "Latest observation 11 Nov 2026 (prices) · week ending 6 Nov 2026",
    retrieved: "Retrieved 18 Nov 2026" });
  assert.equal(eventTimes({ ...view.times, published: { ...view.times.published, count: 1 } }).published,
    "Reports published 1 Nov to 2 Nov 2026".replace("Reports", "Report"));
  assert.deepEqual(eventTimes({ published: { first: null, last: null, count: 0 }, observed: { price: null, weekly: null },
    retrieved: null }), { published: null, observed: null, retrieved: null });
  assert.equal(chainPath(view), "/events/chains/simulated-chain");
});
