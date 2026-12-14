// The round page of the expectation trial (round.ts and its words, roundText.ts), against replies captured from the server on SYNTHETIC worlds
// (tests/test_fuels_round_fixtures.py writes fixtures/round-*.json and rounds-group.json). The reader is fail-closed and
// names the place and rule of each refusal; the times are computed from the instant, never from a written offset; each
// state reads as spec section 7 says. Every owner text is a marked test value and every figure is made up.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { bindAdminAccount } from "../src/admin/adminApi.ts";
import {
  canExpect, canWrite, closingWithVerdict, evidenceChanged, isRoundSent, RECORD_VERSIONS, ROUND_HEADER,
  ROUND_VIEW_VERSION, roundNoteBody, roundRefusal, roundsGroupRefusal, saveRoundClosing, saveRoundNote, sentRoundClosing,
  sentRoundNote, settleRound, type RoundView,
} from "../src/round.ts";
import {
  closeName, closingLine, dateOnly, durationText, earlyReleaseLine, figureCard, HELD_BEFORE, heldPanelLines,
  loadedAfterMarks, rangeStrip, roundRefreshCommand, roundStateShort, scheduledStamp, setLine, sourceLine, VERDICT_TEXT,
  verdictLines, israelTime, leadLine, MISSED, newYorkTime, NOT_HELD_HERE, recordLine,
  laneGaps, laneRows, roundKicker, roundTitle, scheduleLine, STATE_TAG, stateLine, utcStamp, utcTime, weekEndingRow,
  whenSavedLine,
} from "../src/roundText.ts";
import { matchRoute, sectionOf } from "../src/routes.ts";

type Name = "planned" | "open" | "recorded" | "waiting" | "figure" | "closed" | "postponed" | "already-held"
  | "no-value" | "null-then-number" | "terms-changed" | "terms-refreshed" | "revisions" | "history-file"
  | "open-refreshed" | "held-later" | "early-release" | "verdict" | "text-only" | "null-verdict" | "release-note-01"
  | "standing-open";
/** Every captured reply, the call record's included. */
const ALL: readonly Name[] = ["planned", "open", "recorded", "waiting", "figure", "closed", "postponed", "already-held",
  "no-value", "null-then-number", "terms-changed", "terms-refreshed", "revisions", "history-file", "open-refreshed",
  "held-later", "early-release", "verdict", "text-only", "null-verdict", "release-note-01", "standing-open"];
const NAMES: readonly Name[] = ["planned", "open", "recorded", "waiting", "figure", "closed", "postponed",
  "already-held", "no-value", "null-then-number", "terms-changed", "terms-refreshed", "revisions", "history-file"];
const TERMS_CHANGED = "The source-terms record changed after this snapshot; refresh to apply it";
const read = (file: string) => JSON.parse(readFileSync(new URL(`./fixtures/${file}`, import.meta.url), "utf8"));
const fixture = (name: Name): RoundView => read(`round-${name}.json`);
const ROUND_1 = "eia-weekly:WDISTUS1:2026-10-30";
const ROUND_2 = "eia-weekly:WDISTUS1:2026-11-06";
const idOf = (view: RoundView) => view.round_id;
/** Every time the page shows, as label, value and note: the lanes in time order, the week ending, then the times not
 * held, said in words. */
const timesOf = (view: RoundView, now: Date) => [...laneRows(view, now), weekEndingRow(view), ...laneGaps(view)]
  .map(({ key, label, value, note }) => ({ key, label, value, note }));
const rowOf = (rows: { key: string }[], key: string) => rows.find((row) => row.key === key) as
  { key: string; label: string; value: string; note: string | null } | undefined;
const loose = (value: unknown) => value as Record<string, any>;

function refusedAt(place: string, name: Name, change: (view: Record<string, any>) => void): void {
  const view = fixture(name);
  change(view as unknown as Record<string, any>);
  const refusal = roundRefusal(view, idOf(view));
  assert.ok(refusal !== null && refusal.startsWith(place), `${place}: ${refusal}`);
}

type Call = { url: string; init: RequestInit };
async function withFetch<T>(fake: typeof fetch, run: () => Promise<T>): Promise<T> {
  const original = globalThis.fetch;
  globalThis.fetch = fake;
  try {
    return await run();
  } finally {
    globalThis.fetch = original;
  }
}
const replying = (status: number, body: unknown, seen: Call[] = []) => (async (input: RequestInfo | URL,
  init?: RequestInit) => {
  seen.push({ url: String(input), init: init ?? {} });
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}) as typeof fetch;

test("the reader accepts every captured reply and refuses another version", () => {
  assert.equal(ROUND_VIEW_VERSION, "fuels-round-view-0.4");
  for (const name of NAMES) assert.equal(roundRefusal(fixture(name), idOf(fixture(name))), null, name);
  refusedAt("view_version", "open", (view) => { view.view_version = "fuels-round-view-0.1"; });
  assert.equal(roundRefusal(fixture("open"), ROUND_2), "round_id: is not the round that was asked for");
});

test("a missing or an extra key, and a served rule broken, are refused by place", () => {
  refusedAt("reply", "open", (view) => { delete view.held_now; });
  refusedAt("reply", "open", (view) => { view.extra = true; });
  refusedAt("figure", "figure", (view) => { delete view.figure.revisions; });
  refusedAt("provider_called", "open", (view) => { view.provider_called = true; });
  refusedAt("publication", "figure", (view) => { view.publication = "2026-11-04T15:30:00+00:00"; });
  refusedAt("synthetic", "open", (view) => { view.synthetic = false; });
  refusedAt("state", "open", (view) => { view.state = "verdict"; });
  refusedAt("state", "open", (view) => { view.state = "figure_held"; });  // no figure is held
  refusedAt("round.window_close", "postponed", (view) => { view.round.window_close = view.round.expected_at; });
  refusedAt("round.expected_at", "postponed", (view) => { view.round.expected_at = view.round.scheduled_utc; });
  refusedAt("figure.change", "figure", (view) => { view.figure.change.value = "-1"; });
  refusedAt("figure.change.word", "figure", (view) => { view.figure.change.word = "build"; });
  refusedAt("figure.range.position", "figure", (view) => { view.figure.range.position = "within"; });
  refusedAt("figure", "null-then-number", (view) => { view.figure.first_value = null; });
  refusedAt("expectation_of_record", "recorded", (view) => {
    view.expectation_of_record.expectation = view.later_expectations[0].expectation; });
  refusedAt("expectation_of_record.lead_seconds", "recorded", (view) => { view.expectation_of_record.lead_seconds += 60; });
  refusedAt("later_expectations", "recorded", (view) => { view.later_expectations = []; });
  refusedAt("thread.records[0]", "recorded", (view) => { view.thread.records[0].about.id = ROUND_2; });
  refusedAt("thread", "closed", (view) => { view.thread.state = "open"; });
  refusedAt("postponed", "open", (view) => { view.postponed = true; });
});

test("an expectation the page would call saved before the scheduled time must have been saved so", () => {
  // Every note with an expectation: before the close, the week not held, the store verified or missing.
  const both = (change: (basis: Record<string, any>) => void) => (view: Record<string, any>) => {
    change(view.thread.records[0].basis);
    change(view.expectation_of_record.basis);
  };
  refusedAt("thread.records[0].basis", "recorded", both((basis) => { basis.timing = "after"; }));
  refusedAt("thread.records[0].basis", "recorded", both((basis) => { basis.data.week_held = true; }));
  const unverified = (basis: Record<string, any>) => {
    Object.assign(basis.data, { store: "changed", problem: "SYNTHETIC: the store does not verify", snapshots_checked: 0,
      newest_snapshot_id: null, newest_retrieved_at: null, latest_week_held: null, week_held: false });
  };
  refusedAt("thread.records[0].basis", "recorded", both(unverified));
  refusedAt("thread.records[1].basis", "recorded", (view) => { view.thread.records[1].basis.timing = "after"; });
  refusedAt("expectation_of_record.lead_seconds", "recorded", (view) => { view.expectation_of_record.lead_seconds = 0; });
  refusedAt("expectation_of_record.lead_seconds", "recorded", (view) => { view.expectation_of_record.lead_seconds = -1; });
  refusedAt("later_expectations", "recorded", (view) => { view.later_expectations[0].timing = "after"; });
  // No weekly snapshot on the machine holds no week (A14): such an expectation is read.
  const missing = fixture("recorded");
  const none = { state: "none", problem: "SYNTHETIC: no weekly snapshot", snapshot_id: null, retrieved_at: null,
    week: null, value: null, previous: null, change: null, change_problem: null, range: null };
  both((basis) => {
    Object.assign(basis.data, { store: "missing", problem: "SYNTHETIC: no weekly snapshot", snapshots_checked: 0,
      newest_snapshot_id: null, newest_retrieved_at: null, latest_week_held: null, week_held: false });
    Object.assign(basis, { shown: none, snapshot_ids: [] });  // what a 0.2 note saved over a missing store holds
  })(missing as unknown as Record<string, any>);
  Object.assign(missing.expectation_of_record!.held_when_saved, { shown: none, snapshots: [] });
  assert.equal(roundRefusal(missing, ROUND_1), null);
});

test("an expectation saved 0.4 s before the close: 0 whole seconds ahead, and the round is still read", () => {
  // The server truncates the lead to whole seconds, so a save in the last second before the close gives 0.
  const view = fixture("recorded");
  const lastSecond = "2026-11-04T15:29:59.600000+00:00";
  view.thread.records[0].saved_at = lastSecond;
  view.expectation_of_record!.saved_at = lastSecond;
  view.expectation_of_record!.lead_seconds = 0;
  assert.equal(roundRefusal(view, ROUND_1), null);
  assert.equal(leadLine(view),
    "less than a minute before the first scheduled time, Wed 4 Nov 2026, 15:30 UTC (scheduled)");
});

test("after an edit of the weekly source record: withheld with the first held time, then the refreshed figure", () => {
  const heldRows = (row: { key: string }) => row.key === "first-held" || row.key === "first-value";
  const changed = fixture("terms-changed");
  assert.equal(stateLine(changed, new Date("2026-11-05T12:00:00Z")), TERMS_CHANGED);
  const held = timesOf(changed, new Date("2026-11-05T12:00:00Z")).filter(heldRows);
  const withheldRow = { key: "first-held", label: "First held", value: "Thu 5 Nov 2026, 06:00 UTC",
    note: `possession, not publication · the value from this snapshot is not shown: ${TERMS_CHANGED} · by your `
      + "refresh, 14 h 30 min after the scheduled time" };
  assert.deepEqual(held, [withheldRow]);
  assert.equal(figureCard(changed), null);
  // A refresh under the new terms: the new snapshot gives the figure; the old one stays the first held, its value
  // still not shown.
  const refreshed = fixture("terms-refreshed");
  const rows = timesOf(refreshed, new Date("2026-11-06T12:00:00Z")).filter(heldRows);
  assert.deepEqual(rows, [withheldRow,
    { key: "first-value", label: "First value held", value: "Fri 6 Nov 2026, 06:00 UTC",
      note: "the first snapshot holding a number for the week under the source record's current terms · by your "
        + "refresh, 1 d 14 h 30 min after the scheduled time" }]);
  assert.equal(figureCard(refreshed)?.snapshot, "Snapshot shown: retrieved Fri 6 Nov 2026, 06:00 UTC");
  // The first held is never later than the first value.
  refusedAt("figure", "terms-refreshed", (view) => { view.figure.first_held.retrieved_at = "2026-11-07T06:00:00+00:00"; });
  // A value held under old terms, and only a null under the current ones: no value, the first held time said plainly.
  const noValue = fixture("no-value");
  Object.assign(noValue.figure.first_held!, { state: "terms_changed", problem: TERMS_CHANGED, value_state: "withheld",
    value: null });
  assert.equal(roundRefusal(noValue, ROUND_1), null);
  assert.equal(stateLine(noValue, new Date("2026-11-06T12:00:00Z")),
    "EIA gave no value for the week ending 30 October 2026. First held Wed 4 Nov 2026, 09:00 UTC.");
  refusedAt("figure", "no-value", (view) => { view.figure.first_held = null; });
});

test("a move to an earlier time: the window closes at that move, and the page says so (A7)", () => {
  const view = fixture("open");
  const earlier = "2026-11-03T10:30:00-05:00";  // 15:30 UTC, a day before the first scheduled time
  view.round!.moves = [{ to: earlier, to_utc: "2026-11-03T15:30:00+00:00", reason: "SYNTHETIC: EIA moved it earlier",
    recorded_on: "2026-11-02" }];
  view.round!.window_close = "2026-11-03T15:30:00+00:00";
  view.round!.expected_at = "2026-11-03T15:30:00+00:00";
  assert.equal(roundRefusal(view, ROUND_1), null);
  const now = new Date("2026-11-03T12:00:00Z");
  const rows = timesOf(view, now);
  assert.deepEqual(rows.slice(0, 2).map((row) => row.key), ["moved-0", "first-scheduled"]);  // in time order
  assert.equal(rowOf(rows, "first-scheduled")?.note, "from the trial file: SYNTHETIC: EIA schedule, read 1 Nov 2026");
  assert.equal(rowOf(rows, "moved-0")?.note, "SYNTHETIC: EIA moved it earlier · recorded 2 Nov 2026 · the window "
    + "closes here · the figure is expected after this");
  assert.equal(closeName(view), "the earlier time the release was moved to");
  assert.equal(stateLine(view, now),
    "Expectation not recorded · the window closes Tue 3 Nov 2026, 15:30 UTC (scheduled), in 3 h 30 min");
  assert.equal(closeName(fixture("open")), "the first scheduled time");
  assert.equal(closeName(fixture("postponed")), "the first scheduled time");
  // A lead is said against the close it was saved against, in today's words when that is the first scheduled time.
  const recorded = fixture("recorded");
  assert.equal(leadLine(recorded),
    "18 h 20 min before the first scheduled time, Wed 4 Nov 2026, 15:30 UTC (scheduled)");
  recorded.expectation_of_record!.basis.window_close = "2026-11-03T22:00:00+00:00";
  recorded.expectation_of_record!.lead_seconds = 3000;
  assert.equal(leadLine(recorded), "50 min before the window's close, Tue 3 Nov 2026, 22:00 UTC (scheduled)");
  recorded.thread.records[0].basis.window_close = "2026-11-03T22:00:00+00:00";
  assert.equal(recordLine(recorded, recorded.thread.records[0]),
    "Note saved Tue 3 Nov 2026, 21:10 UTC · before the window's close · the expectation of record");
  assert.equal(leadLine(fixture("open")), null);
});

test("the times are computed from the instant, never from the offset the file wrote (Review Focus 3)", () => {
  // 2 December is in standard time: the written -04:00 names the instant 14:30 UTC, 09:30 in New York.
  assert.equal(newYorkTime("2026-12-02T10:30:00-04:00"), "09:30");
  assert.equal(utcTime("2026-12-02T10:30:00-04:00"), "14:30");
  assert.equal(israelTime("2026-12-02T10:30:00-04:00"), "16:30");
  assert.equal(scheduleLine("2026-11-04T10:30:00-05:00"), "Wed 4 Nov 2026, 10:30 New York · 15:30 UTC · 17:30 Israel");
  // A day that differs from New York's is named.
  assert.equal(scheduleLine("2026-11-04T23:30:00+00:00"),
    "Wed 4 Nov 2026, 18:30 New York · 23:30 UTC · 01:30 Israel (Thu 5 Nov)");
  assert.equal(utcStamp("2026-11-18T05:56:00+00:00"), "Wed 18 Nov 2026, 05:56 UTC");
  assert.equal(durationText(66000), "18 h 20 min");
  assert.equal(durationText(60), "1 min");
  assert.equal(durationText(7 * 86400 + 66000 + 59), "7 d 18 h 20 min");
  assert.equal(durationText(59), "less than a minute");
});

test("each state reads as spec section 7 says", () => {
  const now = new Date("2026-11-03T21:10:00Z");
  assert.equal(STATE_TAG.open, "Open");
  assert.equal(stateLine(fixture("open"), now),
    "Expectation not recorded · the window closes Wed 4 Nov 2026, 15:30 UTC (scheduled), in 18 h 20 min");
  assert.equal(stateLine(fixture("recorded"), new Date("2026-11-05T00:00:00Z")),
    "Expectation recorded before the scheduled time · the window closes Wed 4 Nov 2026, 15:30 UTC (scheduled)");
  assert.match(stateLine(fixture("planned"), now), /^Planned: the trial file is still proposed/);
  assert.equal(stateLine(fixture("postponed"), new Date("2026-11-11T18:45:00Z")),
    "The window closed at the first scheduled time · the figure is expected after Thu 12 Nov 2026, 15:30 UTC (scheduled), "
    + "in 20 h 45 min");
  assert.equal(stateLine(fixture("already-held"), now), "Held before the scheduled time: check the time in the trial file");
  assert.equal(stateLine(fixture("waiting"), now), "Not held yet. Run the refresh command:");
  assert.equal(stateLine(fixture("no-value"), now),
    "EIA gave no value for the week ending 30 October 2026. First held without a value Wed 4 Nov 2026, 09:00 UTC.");
  assert.equal(stateLine(fixture("figure"), now), "Figure held. Close the round in your own words when you are ready.");
  assert.equal(stateLine(fixture("closed"), now), "Closed Thu 19 Nov 2026, 12:05 UTC. A note saved now opens the round again.");
  const behind = fixture("waiting");
  behind.state = "behind";
  behind.figure.newest_without_week = { snapshot_id: "f".repeat(64), retrieved_at: "2026-11-25T06:00:00+00:00" };
  assert.equal(stateLine(behind, now), "Behind: the newest snapshot, retrieved 25 Nov 2026, does not hold this week, "
    + "more than 13 days after the week ended. At least one weekly release is missing here.");
  const withheld = fixture("waiting");
  withheld.state = "withheld";
  withheld.figure = { ...withheld.figure, state: "withheld", problem: "SYNTHETIC: the series was refused at retrieval." };
  assert.equal(stateLine(withheld, now), "SYNTHETIC: the series was refused at retrieval.");
  const notHeld = fixture("waiting");
  notHeld.state = "not_held";
  notHeld.round!.not_held = { reason: "SYNTHETIC: the release was cancelled", recorded_on: "2026-11-12" };
  assert.equal(stateLine(notHeld, now), "EIA did not publish this release: SYNTHETIC: the release was cancelled");
  assert.equal(MISSED, "No expectation was recorded before the scheduled time");
  assert.equal(fixture("waiting").missed, true);
});

test("the times stay apart, each under its own label, and a missing one says so in words", () => {
  const open = timesOf(fixture("open"), new Date("2026-11-03T21:10:00Z"));
  assert.deepEqual(open.map((row) => row.label), ["First scheduled", "Week ending", "Publication", "First held",
    "Expectation saved"]);
  assert.equal(open[0].value, "Wed 4 Nov 2026, 10:30 New York · 15:30 UTC · 17:30 Israel");
  assert.match(open[0].note ?? "", /^the window closes here · from the trial file: SYNTHETIC: EIA schedule, read 1 Nov 2026$/);
  assert.equal(open[1].value, "Fri 30 Oct 2026");
  assert.equal(open[2].value, "Publication time not known");
  assert.equal(open[3].value, "This week is not held here");
  assert.equal(NOT_HELD_HERE, "This week is not held here");
  assert.equal(open[3].note, "checked in 1 verified weekly snapshot, the newest retrieved Wed 28 Oct 2026, 06:00 UTC");
  assert.equal(open[4].value, "No expectation yet");
  const missed = timesOf(fixture("waiting"), new Date("2026-11-12T12:00:00Z")).find((row) => row.key === "saved");
  assert.deepEqual([missed?.value, missed?.note], ["Not recorded", MISSED]);
  const postponed = timesOf(fixture("postponed"), new Date("2026-11-11T18:45:00Z"));
  assert.deepEqual(postponed.map((row) => row.label).slice(0, 3), ["Expectation saved", "First scheduled", "Moved to"]);
  assert.match(rowOf(postponed, "first-scheduled")?.note ?? "", /^the window closed here/);
  assert.equal(rowOf(postponed, "moved-0")?.value, "Thu 12 Nov 2026, 10:30 New York · 15:30 UTC · 17:30 Israel");
  assert.equal(rowOf(postponed, "moved-0")?.note,
    "SYNTHETIC: EIA moved the release · recorded 9 Nov 2026 · the figure is expected after this");
  const after = timesOf(fixture("figure"), new Date("2026-11-19T12:00:00Z"));
  assert.deepEqual(after.find((row) => row.label === "First held"),
    { key: "first-held", label: "First held", value: "Wed 18 Nov 2026, 05:56 UTC",
      note: "possession, not publication · by your refresh, 13 d 14 h 26 min after the scheduled time" });
  assert.equal(after.find((row) => row.label === "Expectation saved")?.value, "Tue 3 Nov 2026, 21:10 UTC");
  assert.ok(!after.some((row) => row.label === "First value held"), "the first value is the first held");
});

test("a week first held without a value, then with a number, shows both times (A28)", () => {
  const rows = timesOf(fixture("null-then-number"), new Date("2026-11-18T12:00:00Z"));
  const nullRow = rows.find((row) => row.label === "First held without a value");
  const valueRow = rows.find((row) => row.label === "First value held");
  assert.equal(nullRow?.value, "Wed 4 Nov 2026, 09:00 UTC");
  assert.equal(valueRow?.value, "Thu 12 Nov 2026, 06:00 UTC");
  assert.ok(!rows.some((row) => row.label === "First held"));
  const view = fixture("null-then-number");
  assert.equal(view.expectation_of_record?.held_before_saved, false);
  assert.equal(figureCard(view)?.snapshot, "Snapshot shown: retrieved Thu 12 Nov 2026, 06:00 UTC");
});

test("a first value whose retrieval time is not recorded is said under the lanes, never dropped", () => {
  const view = fixture("null-then-number");
  view.figure.first_value!.retrieved_at = null;
  const rows = timesOf(view, new Date("2026-11-18T12:00:00Z"));
  assert.ok(!laneRows(view, new Date("2026-11-18T12:00:00Z")).some((row) => row.key === "first-value"));
  assert.deepEqual(laneGaps(view).find((row) => row.key === "first-value"), { key: "first-value",
    label: "First value held", value: "Time not recorded", note: "the first snapshot holding a number for the week" });
  assert.equal(rows.find((row) => row.label === "First held without a value")?.value, "Wed 4 Nov 2026, 09:00 UTC");
  // One snapshot first held the number: no gap for a first value of its own.
  const one = fixture("figure");
  one.figure.first_value!.retrieved_at = null;
  assert.ok(!laneGaps(one).some((row) => row.key === "first-value"));
});

test("the expectation of record, when saved and the later change are said in words (A16)", () => {
  const view = fixture("recorded");
  const record = view.expectation_of_record!;
  assert.equal(whenSavedLine(record.basis.data, view.round!.week_ending),
    "The week ending 30 Oct 2026 was not held here · 1 verified weekly snapshot checked, the newest retrieved "
    + "Wed 28 Oct 2026, 06:00 UTC · latest week held then: Fri 23 Oct 2026");
  assert.equal(durationText(record.lead_seconds), "18 h 20 min");
  const missing = { ...record.basis.data, store: "missing" as const, snapshots_checked: 0, newest_snapshot_id: null,
    newest_retrieved_at: null, latest_week_held: null, problem: "SYNTHETIC: no weekly snapshot" };
  assert.equal(whenSavedLine(missing, "2026-10-30"),
    "No weekly snapshot was held on this machine, so the week ending 30 Oct 2026 was not held here");
  assert.match(HELD_BEFORE, /not shown as saved before the figure was held/);
  const lines = view.thread.records.map((one) => recordLine(view, one));
  assert.deepEqual(lines, ["Note saved Tue 3 Nov 2026, 21:10 UTC · before the first scheduled time · the expectation of record",
    "Note saved Tue 3 Nov 2026, 21:30 UTC · before the first scheduled time · changed before the scheduled time"]);
  const postponed = fixture("postponed");
  assert.equal(recordLine(postponed, postponed.thread.records[1]),
    "Note saved Wed 11 Nov 2026, 18:40 UTC · after the first scheduled time · no expectation");
  const closed = fixture("closed");
  assert.equal(recordLine(closed, closed.thread.records[2]), "Closed Thu 19 Nov 2026, 12:05 UTC by owner");
});

test("the figure stands beside the expectation with its change, range and revision; no comparison", () => {
  const card = figureCard(fixture("figure"))!;
  assert.equal(card.value, "99,259");
  assert.equal(card.change, "A draw of 3,565 from 102,824 on Fri 23 Oct 2026");
  assert.equal(card.range, "Five-year range for this week: 110,000 to 114,000 · below the range");
  assert.deepEqual(card.revisions, ["Revised in the snapshot of 19 Nov 2026: 99,259 to 99,301"]);
  assert.equal(card.newest, null);
  assert.equal(figureCard(fixture("open")), null);
  assert.equal(figureCard(fixture("no-value")), null);
});

test("revisions follow the values in order: A, B, B, A is two revisions, each from the value shown before it (A30)", () => {
  const view = fixture("revisions");
  assert.equal(roundRefusal(view, ROUND_1), null);
  const card = figureCard(view)!;
  assert.deepEqual([card.value, card.snapshot], ["99,259", "Snapshot shown: retrieved Thu 5 Nov 2026, 06:00 UTC"]);
  assert.deepEqual(card.revisions, ["Revised in the snapshot of 6 Nov 2026: 99,259 to 99,301",
    "Revised in the snapshot of 8 Nov 2026: 99,301 to 99,259"]);
  // A broken chain is refused: a repeated value listed as a revision, a "from" that is not the value shown before it,
  // a first "from" that is not the first value held, and retrieval times out of order.
  refusedAt("figure.revisions:", "revisions", (view) => {
    view.figure.revisions.splice(1, 0, { snapshot_id: "e".repeat(64), retrieved_at: "2026-11-07T06:00:00+00:00",
      from: "99301", value: "99301", source: null }); });
  refusedAt("figure.revisions:", "revisions", (view) => { view.figure.revisions[1].from = "99300"; });
  refusedAt("figure.revisions:", "revisions", (view) => { view.figure.revisions[0].from = "99300"; });
  refusedAt("figure.revisions:", "revisions", (view) => {
    view.figure.revisions[1].retrieved_at = "2026-11-05T12:00:00+00:00"; });
  refusedAt("figure.revisions:", "revisions", (view) => {  // before the first value held
    view.figure.revisions[0].retrieved_at = "2026-11-04T06:00:00+00:00"; });
  refusedAt("figure.revisions[0]", "revisions", (view) => { delete view.figure.revisions[0].from; });
  // A null between two values: the value to no value, then no value to the value, each said in words.
  const nulled = fixture("revisions");
  nulled.figure.revisions[0].value = null;
  nulled.figure.revisions[1].from = null;
  assert.equal(roundRefusal(nulled, ROUND_1), null);
  assert.deepEqual(figureCard(nulled)!.revisions, ["The snapshot of 6 Nov 2026 gives no value for this week.",
    "Revised in the snapshot of 8 Nov 2026: no value to 99,259"]);
  refusedAt("figure.revisions:", "revisions", (view) => { view.figure.revisions[0].value = null; });
});

test("first held keeps a value shown, EIA's null and a withheld value apart; a withheld one has no number (A29)", () => {
  // The fields of a first held agree: a number only with "value", from an entry that verifies; "withheld" only from
  // an entry that does not, with its reason.
  refusedAt("figure.first_held:", "terms-changed", (view) => { view.figure.first_held.value = "98765"; });
  refusedAt("figure.first_held:", "terms-refreshed", (view) => {
    Object.assign(view.figure.first_held, { value_state: "value", value: "98765" }); });
  refusedAt("figure.first_held:", "terms-changed", (view) => { view.figure.first_held.value_state = "no_value"; });
  refusedAt("figure.first_held:", "terms-changed", (view) => { view.figure.first_held.problem = null; });
  refusedAt("figure.first_held:", "terms-changed", (view) => {
    Object.assign(view.figure.first_held, { state: "verified", problem: null }); });
  refusedAt("figure.first_held:", "terms-changed", (view) => { view.figure.first_held.state = "missing"; });
  refusedAt("figure.first_held:", "no-value", (view) => { view.figure.first_held.value = "99259"; });
  refusedAt("figure.first_held:", "figure", (view) => { view.figure.first_held.value = null; });
  refusedAt("figure.first_held:", "figure", (view) => { view.figure.first_held.problem = TERMS_CHANGED; });
  refusedAt("figure.first_held", "figure", (view) => { delete view.figure.first_held.value_state; });
  // Each figure state takes only the first held its rule gives (fuels_round_view._figure).
  const withheld = fixture("terms-changed").figure.first_held;
  const nullHeld = fixture("no-value").figure.first_held;
  refusedAt("figure:", "waiting", (view) => { view.figure.first_held = withheld; });  // not held: none
  const storeChanged = fixture("terms-changed");  // withheld: none (the store, or nothing lists the week) or withheld
  storeChanged.figure.first_held = null;
  assert.equal(roundRefusal(storeChanged, ROUND_1), null);
  refusedAt("figure:", "terms-changed", (view) => { view.figure.first_held = nullHeld; });
  refusedAt("figure:", "no-value", (view) => { view.figure.first_held = fixture("figure").figure.first_held; });
  refusedAt("figure:", "figure", (view) => { view.figure.first_held.value = "99300"; });  // value: the first value's own
  refusedAt("figure:", "figure", (view) => { view.figure.first_held.snapshot_id = "e".repeat(64); });
  refusedAt("figure:", "figure", (view) => { view.figure.first_held.retrieved_at = "2026-11-18T05:00:00+00:00"; });
  refusedAt("figure:", "terms-refreshed", (view) => {
    view.figure.first_held.snapshot_id = view.figure.first_value.snapshot_id; });
  assert.equal(roundRefusal(fixture("null-then-number"), ROUND_1), null);  // value after EIA's null
  assert.equal(roundRefusal(fixture("terms-refreshed"), ROUND_1), null);  // value after a withheld first held
  // The page: the withheld first held says why its value is not shown, and no number; the server never sent it.
  const changed = fixture("terms-changed");
  const row = timesOf(changed, new Date("2026-11-05T12:00:00Z")).find((one) => one.key === "first-held")!;
  assert.deepEqual([row.label, row.value], ["First held", "Thu 5 Nov 2026, 06:00 UTC"]);
  assert.match(row.note ?? "", /the value from this snapshot is not shown: The source-terms record changed/);
  assert.doesNotMatch(JSON.stringify(timesOf(changed, new Date("2026-11-05T12:00:00Z"))), /\d,\d{3}/);
  assert.ok(!JSON.stringify(changed).includes("99259"), "the level listed under the old terms is not in the reply");
  const nullRow = timesOf(fixture("no-value"), new Date("2026-11-06T12:00:00Z")).find((one) => one.key === "first-held");
  assert.equal(nullRow?.label, "First held without a value");
});

test("the expectation field is offered only while the round is open or recorded; a note while writable", () => {
  assert.deepEqual(NAMES.map((name) => canExpect(fixture(name))), NAMES.map((name) => name === "open"
    || name === "recorded"));
  assert.equal(canWrite(fixture("planned")), false);
  assert.equal(canWrite(fixture("postponed")), true);
  assert.equal(canWrite(fixture("closed")), true);
  assert.equal(roundTitle(ROUND_1), "EIA weekly: distillate stocks, week ending Fri 30 Oct 2026");
});

test("a note is one POST with the follow-up header and the account, its words trimmed as the server stores them", async () => {
  const view = fixture("recorded");
  const body = roundNoteBody(view, { text: "  TEST VALUE, not the owner's view: a note.  ", question: "",
    expectation: " TEST VALUE, not the owner's view: a change. ", checkBy: "" }, true);
  assert.deepEqual(body, { parent_note_id: view.ledger.latest, follows: view.thread.latest_note_id,
    text: "TEST VALUE, not the owner's view: a note.", question: null,
    expectation: "TEST VALUE, not the owner's view: a change.", check_by: null,
    evidence_sha256: view.before_entry.sha256 });
  assert.equal(roundNoteBody(view, { text: "x", question: "", expectation: "kept", checkBy: "" }, false).expectation, null);
  const record = { ...view.thread.records[1] } as Record<string, unknown>;
  delete record.held_before_saved;
  const seen: Call[] = [];
  bindAdminAccount("local-operator-id");
  try {
    const sent = { ...body, text: String(record.text), expectation: record.expectation as string, follows: record.follows as string,
      parent_note_id: record.parent_note_id as string, check_by: record.check_by as string,
      evidence_sha256: (record.basis as { evidence_sha256: string }).evidence_sha256 };
    assert.deepEqual(await withFetch(replying(201, { record }, seen), () => saveRoundNote(ROUND_1, sent)),
      { state: "saved", record });
  } finally {
    bindAdminAccount(null);
  }
  assert.equal(seen[0].url, "/api/watch/rounds/eia-weekly%3AWDISTUS1%3A2026-10-30/notes");
  assert.deepEqual(seen[0].init.headers, { "Content-Type": "application/json", Accept: "application/json",
    [ROUND_HEADER]: "1", "X-Second-Order-Account": "local-operator-id" });
  // The server's two refusals of an expectation are refusals with their own sentence, and the words stay with the page.
  const late = "The first scheduled time has passed; a note can still be saved, without an expectation.";
  assert.deepEqual(await withFetch(replying(422, { detail: late }), () => saveRoundNote(ROUND_1, body)),
    { state: "refused", status: 422, detail: late, latest: null });
  assert.deepEqual(await withFetch(replying(409, { detail: "stale", latest: "f".repeat(64) }), () => saveRoundNote(ROUND_1, body)),
    { state: "refused", status: 409, detail: "stale", latest: "f".repeat(64) });
  assert.equal((await withFetch(replying(500, { detail: "x" }), () => saveRoundNote(ROUND_1, body))).state, "unconfirmed");
  assert.equal((await withFetch(replying(201, { record: { ...record, text: "other" } }), () => saveRoundNote(ROUND_1, body))).state,
    "unconfirmed");
});

test("a round closing is one POST of exactly its four fields; a lost reply is settled from the round ledger", async () => {
  const view = fixture("figure");
  const closing = read("round-closed.json").thread.records[2];
  const seen: Call[] = [];
  const body = { parent_note_id: view.ledger.latest, closes: view.thread.latest_note_id!, text: closing.text,
    verdict: null };
  assert.deepEqual(await withFetch(replying(201, { record: closing }, seen), () => saveRoundClosing(ROUND_1, body)),
    { state: "saved", record: closing });
  assert.equal(seen[0].url, "/api/watch/rounds/eia-weekly%3AWDISTUS1%3A2026-10-30/closings");
  assert.deepEqual(JSON.parse(String(seen[0].init.body)), { parent_note_id: view.ledger.latest,
    closes: view.thread.latest_note_id, text: closing.text, verdict: null });
  const sent = { record_kind: "closing" as const, round_id: ROUND_1, parent_note_id: view.ledger.latest,
    closes: view.thread.latest_note_id!, text: closing.text, verdict: null };
  assert.equal(isRoundSent(closing, sent), true);
  assert.equal(isRoundSent({ ...closing, text: "other" }, sent), false);
  const settled: Call[] = [];
  const after = { view_version: "round-settle-0.1", ledger: { state: "valid", problem: null, latest: closing.note_id },
    record: closing };
  assert.deepEqual(await withFetch(replying(200, after, settled), () => settleRound(sent)), { state: "saved", record: closing });
  assert.equal(settled[0].url, `/api/watch/rounds/after?parent=${view.ledger.latest}`);
  assert.deepEqual(await withFetch(replying(200, { ...after, record: null }), () => settleRound(sent)), { state: "not_saved" });
  assert.equal((await withFetch(replying(200, { ...after, view_version: "follow-up-settle-0.1" }), () => settleRound(sent)))
    .state, "unknown");
  // A note's settle read: the record the server filled the date of is still the note that was sent without one.
  const note = { ...read("round-recorded.json").thread.records[0] };
  delete note.held_before_saved;
  const noteSent = sentRoundNote(ROUND_1, { parent_note_id: null, follows: null, text: note.text, question: null,
    expectation: note.expectation, check_by: null, evidence_sha256: note.basis.evidence_sha256 });
  assert.equal(isRoundSent(note, noteSent), true);
  assert.equal(isRoundSent(note, { ...noteSent, evidence_sha256: "0".repeat(64) }), false);
  assert.equal(isRoundSent(note, { ...noteSent, expectation: null }), false);
  assert.equal(isRoundSent(note, { ...noteSent, check_by: "2026-11-09" }), false);
});

test("the rounds group: each line read fail-closed, its path the round page's", () => {
  const group = read("rounds-group.json");
  assert.equal(roundsGroupRefusal(group, "rounds"), null);
  assert.equal(roundsGroupRefusal({ state: "ready", problem: null, items: [] }, "rounds"), null);
  assert.equal(roundsGroupRefusal({ state: "unreadable", problem: "SYNTHETIC: cannot be read", items: [] }, "rounds"), null);
  const broken = structuredClone(group);
  broken.items[0].path = "/events/watch/eia-weekly:WDISTUS1:2026-10-30";
  assert.match(roundsGroupRefusal(broken, "rounds") ?? "", /^rounds\.items\[0\]\.path/);
  const due = structuredClone(group);
  due.items[0].due = "due";
  assert.match(roundsGroupRefusal(due, "rounds") ?? "", /^rounds\.items\[0\]/);
  const listed = { state: "unreadable", problem: "SYNTHETIC", items: group.items };
  assert.match(roundsGroupRefusal(listed, "rounds") ?? "", /^rounds\.items/);
});

test("the round page has its own address, matched before the event overview; a malformed id is not found", () => {
  assert.deepEqual(matchRoute("/events/watch/eia-weekly%3AWDISTUS1%3A2026-10-30"), { page: "round", id: ROUND_1 });
  assert.deepEqual(matchRoute("/events/watch/eia-weekly:WDISTUS1:2026-10-30/"), { page: "round", id: ROUND_1 });
  assert.deepEqual(matchRoute("/events/watch/eia-weekly%3Awdistus1%3A2026-10-30"), { page: "not-found", reason: "unknown" });
  assert.deepEqual(matchRoute("/events/watch/not-a-round"), { page: "not-found", reason: "unknown" });
  assert.deepEqual(matchRoute("/events/watch/%E0%A4"), { page: "not-found", reason: "malformed" });
  assert.deepEqual(sectionOf({ page: "round", id: ROUND_1 }), { section: "events", item: "/" });
  assert.deepEqual(loose(matchRoute("/events/inbox/x:1")).page, "event-overview");
});

test("a figure read from EIA's history file names the file, its signature and its stated release", () => {
  const view = fixture("history-file");
  assert.equal(roundRefusal(view, ROUND_1), null);
  const source = view.figure.first_value!.source!;
  assert.equal(source.url, "https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls");
  const card = figureCard(view)!;
  const short = `${source.sha256.slice(0, 8)}…${source.sha256.slice(-4)}`;
  assert.deepEqual(card.source, { before: "From EIA's history file for WDISTUS1 (", file: "WDISTUS1w.xls",
    url: "https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls",
    after: `), released Wed 4 Nov 2026 (date only) · SHA-256 ${short} · Last-Modified from EIA's server (a file time, `
      + "not a stated publication): Wed, 02 Dec 2026 15:39:05 GMT" });
  assert.equal(card.source!.before + card.source!.file + card.source!.after,
    `From EIA's history file for WDISTUS1 (WDISTUS1w.xls), released Wed 4 Nov 2026 (date only) · SHA-256 ${short} · `
      + "Last-Modified from EIA's server (a file time, not a stated publication): Wed, 02 Dec 2026 15:39:05 GMT");
  const bare = structuredClone(view);
  bare.figure.first_value!.source = { ...source, release_date: null, last_modified: null };
  bare.figure.first_held!.source = bare.figure.first_value!.source;
  bare.publication = null;
  assert.equal(roundRefusal(bare, ROUND_1), null);
  assert.equal(figureCard(bare)!.source!.after, `) · SHA-256 ${short}`);
  assert.equal(figureCard(fixture("figure"))!.source, null);
});

test("the times say the stated release date and that the first held came from the history file", () => {
  const rows = timesOf(fixture("history-file"), new Date("2026-11-05T12:00:00Z"));
  assert.deepEqual(rows.find((row) => row.key === "publication"), { key: "publication", label: "Stated release day",
    value: "Wed 4 Nov 2026 (date only)", note: "the release date EIA's history file states for its newest week; no "
      + "time is given · EIA's history file states the release day; the API states none." });
  assert.deepEqual(rows.find((row) => row.key === "first-held"), { key: "first-held", label: "First held",
    value: "Thu 5 Nov 2026, 09:00 UTC", note: "possession, not publication · from EIA's history file · by your "
      + "refresh, 17 h 30 min after the scheduled time" });
  assert.equal(rows.find((row) => row.key === "saved")?.value, "Not recorded");
});

test("a history-file source or a publication that does not hold together is refused", () => {
  refusedAt("figure.first_value", "history-file", (view) => {
    view.figure.first_value.source.url = "https://example.invalid/hist_xls/WDISTUS1w.xls"; });
  refusedAt("figure.first_value", "history-file", (view) => { view.figure.first_value.source.sha256 = "x"; });
  refusedAt("figure.first_value", "history-file", (view) => { view.figure.first_value.source.kind = "api"; });
  refusedAt("figure.first_value", "history-file", (view) => { view.figure.first_value.source.release_date = "4 Nov"; });
  refusedAt("figure.first_value", "history-file", (view) => { delete view.figure.first_value.source; });
  refusedAt("figure.first_held", "history-file", (view) => { view.figure.first_held.source.extra = 1; });
  refusedAt("publication", "history-file", (view) => { view.publication.date = "2026-11-05"; });
  refusedAt("publication", "history-file", (view) => { view.publication.source = "api"; });
  refusedAt("publication", "figure", (view) => { view.publication = { date: "2026-11-04", source: "history_file" }; });
});

const STANDING_ID = "eia-weekly:WDISTUS1:2026-11-13";
test("a standing round names its file and its round", () => {
  const view: RoundView = read("round-standing-open.json");
  assert.equal(roundKicker(view), "Release · standing weekly round · round 3");
  assert.match(timesOf(view, new Date("2026-11-12T12:00:00Z")).find((row) => row.key === "first-scheduled")!.note!,
    /from the standing round file: SYNTHETIC: EIA schedule/);
});
test("a trial round keeps its kicker", () => {
  assert.equal(roundKicker(fixture("open")), "Release · expectation trial · round 1 of 2");
  assert.equal(roundKicker(fixture("planned")), "Release · expectation trial · round 1");
});
test("schedule_file must follow the round", () => {
  const standing = read("round-standing-open.json");
  assert.match(roundRefusal({ ...standing, schedule_file: null }, STANDING_ID)!, /schedule_file/);
  assert.match(roundRefusal({ ...standing, schedule_file: "elsewhere" }, STANDING_ID)!, /schedule_file/);
  assert.equal(roundRefusal(standing, STANDING_ID), null);
});

// ---------------------------------------------------------------- the call record (fuels-round-view-0.4)

const NOW = new Date("2026-11-05T12:00:00Z");
const DRAFT = { text: "TEST VALUE, not the owner's view: a note.", question: "", expectation: "", checkBy: "" };
const firstClosingOf = (view: RoundView) => view.thread.records.find((one) => one.record_kind === "closing")!;

test("each fixture reads, and a release-note-0.1 round still reads after 0.2", () => {
  for (const name of ALL) assert.equal(roundRefusal(fixture(name), idOf(fixture(name))), null, name);
  assert.deepEqual(RECORD_VERSIONS, ["release-note-0.1", "release-note-0.2"]);
  const older = fixture("release-note-01");
  assert.deepEqual(older.thread.records.map((one) => one.record_version), ["release-note-0.1", "release-note-0.1"]);
  assert.equal(older.expectation_of_record?.held_when_saved.shown_from, "recomputed");
  assert.equal(closingLine(older, firstClosingOf(older)),
    "Closed without a verdict: closings saved before verdicts were recorded carry none.");
  refusedAt("thread.records[0].record_version", "recorded", (view) => {
    view.thread.records[0].record_version = "release-note-0.3"; });
  // A 0.2 record must hold what 0.2 writes: the evidence in a note's basis, the verdict in a closing.
  refusedAt("thread.records[0]", "recorded", (view) => { view.thread.records[0].record_version = "release-note-0.1"; });
  refusedAt("thread.records[2]", "closed", (view) => { delete view.thread.records[2].verdict; });
});

test("a note body echoes the digest the server issued with the evidence shown, and nothing more of it", () => {
  const view = fixture("open");
  const body = roundNoteBody(view, DRAFT, true);
  assert.equal(body.evidence_sha256, view.before_entry.sha256);
  assert.equal("shown" in body || "snapshot_ids" in body, false);
});

test("the evidence before entry: a malformed digest, a panel or ids that do not hold together are refused", () => {
  refusedAt("before_entry", "open", (view) => { view.before_entry.sha256 = "ABC"; });
  refusedAt("before_entry.sha256", "open", (view) => { view.before_entry.sha256 = "A".repeat(64); });
  refusedAt("before_entry.snapshot_ids", "open", (view) => { view.before_entry.snapshot_ids = []; });
  refusedAt("before_entry.shown", "open", (view) => { view.before_entry.shown.value = null; });
  refusedAt("before_entry.shown.change", "open", (view) => { view.before_entry.shown.change.value = "-1"; });
  refusedAt("before_entry.shown.range.position", "open", (view) => { view.before_entry.shown.range.position = "within"; });
  refusedAt("reply", "open", (view) => { view.context = null; });  // 0.3's context is gone
  refusedAt("thread.records[0].basis.evidence_sha256", "recorded", (view) => {
    view.thread.records[0].basis.evidence_sha256 = "x"; });
});

test("the panel is marked once the evidence changed after a save was tried", () => {
  assert.equal(evidenceChanged(null, fixture("open")), false);
  const sent = fixture("open").before_entry.sha256;
  assert.equal(evidenceChanged(sent, fixture("open")), false);
  assert.equal(evidenceChanged(sent, fixture("open-refreshed")), true);
  assert.notEqual(fixture("open-refreshed").before_entry.sha256, sent);
});

test("the panel before entry says the last week held, its change, range and snapshot", () => {
  const lines = heldPanelLines(fixture("open").before_entry.shown);
  assert.deepEqual(lines, { head: "Held here now, before you write",
    week: "Last week held: Fri 23 Oct 2026 · 102,824 thousand barrels",
    change: "A draw of 1,462 from 104,286 on Fri 16 Oct 2026",
    range: "Five-year range for this week: 110,000 to 114,000 · below the range",
    snapshot: "From the snapshot retrieved Wed 28 Oct 2026, 06:00 UTC", problem: null });
  assert.equal(heldPanelLines(fixture("open").before_entry.shown, "saved").head, "Held when you saved");
  const none = heldPanelLines(fixture("planned").before_entry.shown);
  assert.equal(none.week, null);
  assert.equal(none.problem, fixture("planned").before_entry.shown.problem);
});

test("verdict terms must follow the observation", () => {
  assert.deepEqual(fixture("figure").verdict_terms.words, ["held", "did_not_hold", "partly", "cant_judge"]);
  assert.deepEqual(fixture("no-value").verdict_terms.words, ["cant_judge"]);  // EIA's null, verified
  assert.deepEqual(fixture("null-verdict").verdict_terms.words.length, 4);  // a value held since
  refusedAt("verdict_terms", "figure", (view) => { view.verdict_terms.words = ["cant_judge"]; });
  refusedAt("verdict_terms", "waiting", (view) => { view.verdict_terms.words = ["cant_judge"]; });
  refusedAt("verdict_terms", "recorded", (view) => { view.verdict_terms.words = ["held"]; });  // pending
  refusedAt("verdict_terms", "figure", (view) => { view.verdict_terms.against.value = "1"; });
  refusedAt("figure.first_null", "no-value", (view) => { view.figure.first_null = null; });
});

test("a text-only closing never holds the verdict of record", () => {
  const view = fixture("text-only");
  assert.equal(firstClosingOf(view).verdict, null);
  assert.notEqual(view.verdict_of_record?.closing_id, firstClosingOf(view).note_id);
  assert.equal(closingLine(view, firstClosingOf(view)),
    "Closed with your words only: no figure could be judged then, so this closing carries no verdict.");
  refusedAt("verdict_of_record", "text-only", (view) => {
    view.verdict_of_record.closing_id = view.thread.records.find((one: any) => one.record_kind === "closing").note_id; });
});

test("the verdict of record is the first, later ones apart, and what was held after it is listed", () => {
  const view = fixture("verdict");
  assert.equal(view.verdict_of_record?.word, "held");
  assert.deepEqual(view.later_verdicts.map((one) => one.word), ["partly"]);
  const [first, later] = view.thread.records.filter((one) => one.record_kind === "closing");
  assert.equal(closingLine(view, first), "Your verdict of record: Held");
  assert.equal(closingLine(view, later), "A later verdict, after the round was reopened: Partly, Fri 6 Nov 2026, 10:00 "
    + "UTC. The verdict of record stays the first.");
  assert.deepEqual(verdictLines(view), { record: "Your verdict of record: Held",
    basis: "Judged against 99,259 from the snapshot retrieved Thu 5 Nov 2026, 06:00 UTC",
    after: ["Held after your verdict: revised in the snapshot of 6 Nov 2026: 99,259 to 99,300. Your verdict stays as "
      + "saved."] });
  refusedAt("later_verdicts", "verdict", (view) => { view.later_verdicts = []; });
  refusedAt("verdict_of_record.revisions_after", "verdict", (view) => { view.verdict_of_record.revisions_after = []; });
  refusedAt("verdict_of_record", "verdict", (view) => { view.verdict_of_record.word = "partly"; });
});

test("Can't judge on EIA's null, then a value held after it", () => {
  const view = fixture("null-verdict");
  assert.deepEqual(verdictLines(view), { record: "Your verdict of record: Can't judge",
    basis: "Judged against EIA's published “no value”, from the snapshot retrieved Wed 4 Nov 2026, 06:00 UTC",
    after: ["Held after your verdict: a value of 99,259, from the snapshot retrieved Wed 11 Nov 2026, 06:00 UTC. Your "
      + "verdict stays as saved."] });
});

test("an early release must be named, in New York days", () => {
  const view = fixture("early-release");
  assert.deepEqual(view.expectation_of_record?.early_release, { release_date: "2026-11-03", close_day: "2026-11-04" });
  assert.equal(earlyReleaseLine(view), "EIA's history file states a release on Tue 3 Nov 2026 (date only), before the "
    + "window closed on Wed 4 Nov 2026, and this expectation was saved on or after that day in New York, so it is not "
    + "shown as saved before publication.");
  refusedAt("expectation_of_record.early_release", "early-release", (view) => {
    view.expectation_of_record.early_release = null; });
  refusedAt("expectation_of_record.early_release", "held-later", (view) => {
    view.expectation_of_record.early_release = { release_date: "2026-11-04", close_day: "2026-11-04" }; });
  assert.equal(earlyReleaseLine(fixture("held-later")), null);
});

test("a 0.2 note's shown must be frozen in part 1", () => {
  const view = fixture("held-later");
  const held = view.expectation_of_record!.held_when_saved;
  assert.deepEqual([held.set.state, held.shown_from, held.shown?.week], ["matches", "record", "2026-10-16"]);
  assert.equal(setLine(view), "Matches the snapshots held here");
  refusedAt("expectation_of_record.held_when_saved.shown", "held-later", (view) => {
    view.expectation_of_record.held_when_saved.shown.value = "1"; });
  refusedAt("expectation_of_record.held_when_saved.snapshots", "held-later", (view) => {
    view.expectation_of_record.held_when_saved.snapshots = []; });
});

test("the loaded-after marks sit on the change, or say why they are withheld", () => {
  const view = fixture("held-later");
  assert.deepEqual(loadedAfterMarks(view), { change: " · from a week loaded after you saved (first loaded Thu 5 Nov "
    + "2026, 09:00 UTC)", withheld: null, weeks: ["2026-10-23"] });
  refusedAt("expectation_of_record.held_when_saved.loaded_after.change_from_later", "held-later", (view) => {
    view.expectation_of_record.held_when_saved.loaded_after.change_from_later = false; });
  const lost = structuredClone(view);
  const problem = "the snapshots retrieved by the saving time are not the ones the note lists";
  Object.assign(lost.expectation_of_record!.held_when_saved, { set: { state: "cannot_confirm", problem },
    loaded_after: { state: "withheld", problem, weeks: [], change_from_later: null } });
  assert.equal(roundRefusal(lost, ROUND_1), null);
  assert.equal(setLine(lost), `The held set cannot be confirmed now: ${problem}`);
  assert.deepEqual(loadedAfterMarks(lost), { change: null, withheld: `Loaded-after marks not shown: ${problem}`,
    weeks: [] });
});

test("lanes are in time order and never merge", () => {
  const rows = laneRows(fixture("held-later"), NOW);
  assert.ok(rows.every((row, at) => at === 0 || Date.parse(rows[at - 1].at) <= Date.parse(row.at)));
  assert.deepEqual(new Set(rows.map((row) => row.lane)), new Set(["published", "retrieved", "yours"]));
  assert.deepEqual(rows.map((row) => row.key), ["rule-2026-10-23", "saved", "publication", "first-scheduled",
    "first-held", "loaded-2026-10-23"]);
  const closed = laneRows(fixture("verdict"), NOW);
  assert.equal(closed.filter((row) => row.key.startsWith("closing-")).length, 2);
  assert.ok(closed.some((row) => row.key.startsWith("retrieved-") && row.lane === "retrieved"));
});

test("scheduled times say so and a stated day has no clock", () => {
  const rows = laneRows(fixture("held-later"), NOW);
  for (const row of rows.filter((one) => ["first-scheduled", "rule"].some((key) => one.key.startsWith(key)))) {
    assert.deepEqual([row.timing, row.tag], ["scheduled", "Scheduled"]);
  }
  const rule = rows.find((row) => row.key === "rule-2026-10-23")!;
  assert.deepEqual([rule.label, rule.note], ["Week ending Fri 23 Oct 2026: EIA's usual time by the standing rule",
    "publication time not known"]);
  assert.match(rows.find((row) => row.key === "loaded-2026-10-23")!.note!, /^loaded after you saved · by your refresh, /);
  const day = rows.find((row) => row.key === "publication")!;
  assert.deepEqual([day.timing, day.tag, day.lane], ["date_only", "Date only", "published"]);
  assert.equal(day.at, "2026-11-04T05:00:00.000Z");  // 00:00 New York, never shown
  assert.doesNotMatch(day.value, /\d{2}:\d{2}/);
  for (const row of rows.filter((one) => one.timing === "recorded")) assert.equal(row.tag, null);
  assert.match(stateLine(fixture("open"), new Date("2026-11-03T21:10:00Z")), /\(scheduled\)/);
  assert.match(sourceLine("WDISTUS1", fixture("held-later").figure.first_value!.source)!.after, /\(date only\)/);
  assert.equal(scheduledStamp("2026-11-04T15:30:00+00:00"), "Wed 4 Nov 2026, 15:30 UTC (scheduled)");
  assert.equal(dateOnly("2026-11-04"), "Wed 4 Nov 2026 (date only)");
  assert.equal(roundStateShort({ state: "postponed", postponed: true, missed: false,
    expected_at: "2026-11-12T15:30:00+00:00" }), "Postponed: the figure is expected after Thu 12 Nov 2026, 15:30 UTC "
    + "(scheduled)");
});

test("the strip places the five years and the value", () => {
  const range = fixture("open").before_entry.shown.range!;
  const within = rangeStrip(range, "112000")!;
  assert.deepEqual([within.low, within.high, within.value], [5, 95, 50]);
  assert.deepEqual(within.years.map((one) => one.year), [2025, 2024, 2023, 2022, 2021]);
  const below = rangeStrip(range, "102824")!;  // the week held is below the range: it sets the strip's low end
  assert.equal(below.value, 5);
  assert.equal(below.high, 95);
  assert.ok(below.value < below.low);
  assert.equal(rangeStrip(fixture("held-later").expectation_of_record!.held_when_saved.shown!.range!, "103907"), null);
});

test("the round page recommends the history-file refresh", () => {
  assert.equal(roundRefreshCommand("WDISTUS1"),
    "python -m second_order fuels refresh --weekly-only --series WDISTUS1 --history-file");
});

test("verdict words", () => {
  assert.deepEqual(Object.values(VERDICT_TEXT), ["Held", "Didn't hold", "Partly", "Can't judge"]);
});

test("a sent closing is matched with its verdict, field by field", () => {
  const view = fixture("verdict");
  const record = firstClosingOf(view);
  const body = { parent_note_id: record.parent_note_id, closes: (record as any).closes.note_id, text: record.text,
    verdict: (record as any).verdict };
  const sent = sentRoundClosing(ROUND_1, body);
  assert.equal(isRoundSent(record, sent), true);
  assert.equal(isRoundSent(record, { ...sent, verdict: null } as any), false);
  assert.equal(isRoundSent(record, { ...sent, verdict: { ...body.verdict, word: "partly" } } as any), false);
  assert.equal(isRoundSent(record, { ...sent, verdict: { ...body.verdict,
    against: { ...body.verdict.against, newest_revision_snapshot_id: "0".repeat(64) } } } as any), false);
  // A release-note-0.1 closing holds no verdict, so it is never a closing sent from this page.
  const older = firstClosingOf(fixture("release-note-01"));
  assert.equal(isRoundSent(older, sentRoundClosing(ROUND_1, { parent_note_id: older.parent_note_id,
    closes: (older as any).closes.note_id, text: older.text, verdict: null })), false);
});

test("the closing's verdict comes from the terms the read gave", () => {
  const terms = fixture("figure").verdict_terms;
  const body = { parent_note_id: null, closes: "a".repeat(64), text: "TEST VALUE" };
  assert.deepEqual(closingWithVerdict(body, "partly", terms), { ...body, verdict: { word: "partly",
    against: terms.against } });
  assert.throws(() => closingWithVerdict(body, null, terms));
  const empty = fixture("waiting").verdict_terms;
  assert.deepEqual(closingWithVerdict(body, null, empty), { ...body, verdict: null });
  assert.throws(() => closingWithVerdict(body, "held", empty));
  assert.throws(() => closingWithVerdict(body, "held", fixture("no-value").verdict_terms));
  assert.equal("verdict" in body, false);  // the body it was given is never changed
});
