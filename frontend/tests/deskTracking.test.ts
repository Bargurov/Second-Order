// My tracking (spec 5): the few rows the Desk shows. The 16 Nov shape is built here as SYNTHETIC rows with marked
// test values, because the captured fixture does not hold that mix.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { ChainRow, DeskView, Family, FollowUps, HypothesisRow, Thread } from "../src/desk.ts";
import { closedRows, nextLabel, openRows, trackingClear, trackingOf, trackingStrip } from "../src/deskTracking.ts";
import type { RoundsGroup } from "../src/round.ts";

const ready: DeskView = JSON.parse(readFileSync(new URL("./fixtures/desk-ready.json", import.meta.url), "utf8"));
const TEST = "TEST VALUE, not the owner's view: ";
const baseThread: Thread = ready.follow_ups.threads.items[0];
const thread = (id: string, change: Partial<Thread>): Thread => ({ ...baseThread, about: { kind: "event", id },
  title: `Synthetic thread ${id}`, path: `/events/inbox/${id}`, question: TEST + id, marks: [], ...change });
const chain = (id: string, waiting: string): ChainRow => ({ id, title: `Synthetic chain ${id}`, waiting,
  path: `/events/chains/${id}` });
const hypothesis = (id: string, date: string | null): HypothesisRow => ({ id, title: `Synthetic pilot ${id}`, date,
  waiting: "The next scheduled statement of the approved pilot (SYNTHETIC)", path: "/hypotheses" });
const group = <T,>(items: T[]) => ({ state: "ready" as const, problem: null, items });
const area = (threads: Thread[], chains: ChainRow[], hypotheses: HypothesisRow[]): FollowUps => ({
  ...ready.follow_ups, threads: group(threads), chains: group(chains), hypotheses: group(hypotheses) });
const analyses = (members: { id: string; state: string; sentence: string }[]): Family => {
  const family = ready.status.families.find((one) => one.id === "analyses")!;
  const model = family.members[0];
  return { ...family, members: members.map((m) => ({ ...model, title: `Synthetic analysis ${m.id}`,
    path: `/analysis/${m.id}`, ...m })) };
};

test("the real 16 Nov shape: nothing due, two changed, four chains awaiting, next 9 Dec", () => {
  const t = trackingOf(
    area([thread("a", { check_by: null, due: "undated", marks: ["saved on an earlier basis"] })],
      [1, 2, 3, 4].map((n) => chain(`c${n}`, "Awaiting your review")), [hypothesis("fomc", "2026-12-09")]),
    analyses([{ id: "copper", state: "newer_held", sentence: "Newer data is held; the analysis rests on older data." }]),
    "2026-11-16");
  assert.equal(t.due.length, 0);
  assert.equal(t.changed.length, 2);
  assert.equal(t.awaitingReview, 4);
  assert.equal(t.next?.date, "2026-12-09");
  assert.equal(t.next?.title, "Synthetic pilot fomc");
  assert.equal(t.open, 6);
  assert.equal(t.changed[1].line, "Newer data is held");
});

test("chains other than awaiting review go to basis changed; one analyses member of a listed path is not repeated", () => {
  const t = trackingOf(
    area([], [chain("x", "Approved on an earlier basis"), chain("y", "chain awaiting your review"),
      chain("z", "Some wording the page does not know")], []),
    analyses([{ id: "x", state: "cannot_verify", sentence: "Cannot be verified. Why.", path: "/events/chains/x" },
      { id: "w", state: "cannot_verify", sentence: "Cannot be verified. Why." }]), "2026-11-16");
  assert.deepEqual(t.changed.map((row) => row.title).sort(),
    ["Synthetic analysis w", "Synthetic chain x", "Synthetic chain z"]);
  assert.equal(t.awaitingReview, 1);
});

test("an analyses member that is current is not listed, and with no dated row there is no next", () => {
  const t = trackingOf(area([], [], []), analyses([{ id: "x", state: "current", sentence: "Fine." }]), "2026-11-16");
  assert.equal(t.changed.length, 0);
  assert.equal(t.next, null);
});

test("an overdue thread with a basis mark is one row, in Due, whose line carries the mark", () => {
  const t = trackingOf(area([thread("a", { check_by: "2026-11-10", due: "overdue", marks: ["saved on an earlier basis"] })],
    [], []), undefined, "2026-11-16");
  assert.equal(t.due.length, 1);
  assert.equal(t.changed.length, 0);
  assert.equal(t.due[0].line, "Overdue · 2026-11-10 · saved on an earlier basis");
});

test("a due or overdue pilot statement leads with its due word and date, then what it waits for", () => {
  const waiting = "The next scheduled statement of the approved pilot (SYNTHETIC)";
  const t = trackingOf(area([], [], [hypothesis("soon", "2026-11-18")]), undefined, "2026-11-16");
  assert.deepEqual(t.due.map((row) => [row.date, row.line]), [["2026-11-18", `Due · 2026-11-18 · ${waiting}`]]);
  const late = trackingOf(area([], [], [hypothesis("late", "2026-11-12")]), undefined, "2026-11-16");
  assert.equal(late.due[0].line, `Overdue · 2026-11-12 · ${waiting}`);
  const plain = trackingOf(area([thread("a", { check_by: "2026-11-17", due: "due" })], [], []), undefined,
    "2026-11-16");
  assert.equal(plain.due[0].line, "Due · 2026-11-17");
});

test("at most five visible rows, dated first", () => {
  const threads = [3, 1, 2, 4].map((n) => thread(`t${n}`, { check_by: `2026-11-1${n}`, due: n === 4 ? "due" : "overdue" }));
  const t = trackingOf(area(threads, [chain("c", "Its evidence changed")], [hypothesis("h", "2026-11-18")]),
    analyses([{ id: "m", state: "evidence_changed", sentence: "Evidence changed." }]), "2026-11-16");
  assert.equal(t.due.length + t.changed.length, 5);
  assert.deepEqual(t.due.map((row) => row.date), ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-14", "2026-11-18"]);
  assert.equal(t.changed.length, 0);
});

test("a thread marked as changed shows once, with the mark as its line", () => {
  const t = trackingOf(area([thread("a", { marks: ["entry changed since your note"] })], [], []), undefined,
    "2026-11-16");
  assert.equal(t.changed.length, 1);
  assert.equal(t.changed[0].line, "Entry changed since your note");
  assert.equal(t.changed[0].path, "/events/inbox/a");
});

test("the next dated item: day and month, with the year when it is not this year's", () => {
  const next = { date: "2026-12-09", title: "Synthetic pilot fomc", path: "/hypotheses" };
  assert.equal(nextLabel(next, "2026-11-16"), "9 Dec, Synthetic pilot fomc");
  assert.equal(nextLabel({ ...next, date: "2027-01-05" }, "2026-12-30"), "5 Jan 2027, Synthetic pilot fomc");
});

test("the phone strip counts what could be read, and says so when the follow-ups cannot be verified or read", () => {
  const strip = (follow: FollowUps) => trackingStrip(follow, trackingOf(follow, undefined, "2026-11-16"));
  const due = thread("a", { check_by: "2026-11-17", due: "due" });
  const clear = area([due], [], []);
  assert.equal(trackingClear(clear), true);
  assert.equal(strip(clear), "My tracking: 1 due · 0 changed");
  assert.equal(strip(area([], [], [])), "My tracking: 0 due · 0 changed");
  // The saved follow-ups cannot be verified: the threads are withheld, so "0 due" would be false.
  const withheld = { state: "unreadable" as const, problem: "Follow-ups are not listed (SYNTHETIC).", items: [] };
  const invalid: FollowUps = { ...area([], [], []), ledger: { state: "invalid", problem: "SYNTHETIC", latest: null },
    threads: withheld, closed: { ...withheld } };
  assert.equal(trackingClear(invalid), false);
  assert.equal(strip(invalid), "My tracking: cannot be verified");
  assert.equal(strip({ ...invalid, chains: group([chain("c", "Its evidence changed")]) }),
    "My tracking: 0 due · 1 changed; the rest cannot be verified");
  // A group that cannot be read, or one read with a part missing, the same way in the area's words.
  assert.equal(strip({ ...area([], [], []), threads: withheld }), "My tracking: cannot be read");
  assert.equal(strip({ ...area([], [], []), hypotheses: { state: "unreadable", problem: "SYNTHETIC", items: [] } }),
    "My tracking: cannot be read");
  const partly = { ...clear, chains: { state: "ready" as const, problem: "Copper chains not read (SYNTHETIC).", items: [] } };
  assert.equal(trackingClear(partly), false);
  assert.equal(strip(partly), "My tracking: 1 due · 0 changed; the rest cannot be read");
});

const rounds: RoundsGroup = JSON.parse(readFileSync(new URL("./fixtures/rounds-group.json", import.meta.url), "utf8"));

test("the trial's rounds are listed apart, before the due rows, each with its state and never a due word", () => {
  const follow = { ...area([thread("a", { check_by: "2026-11-17", due: "due" })], [], []), rounds };
  const t = trackingOf(follow, undefined, "2026-11-16");
  assert.deepEqual(t.rounds.map((row) => [row.key, row.kind, row.line]), [
    ["round:eia-weekly:WDISTUS1:2026-10-30", "Release · EIA weekly round · round 1", "Closed"],
    ["round:eia-weekly:WDISTUS1:2026-11-06", "Release · EIA weekly round · round 2",
      "Figure held · no expectation recorded before the scheduled time"]]);
  assert.equal(t.rounds[0].schedule, "First scheduled Wed 4 Nov 2026, 10:30 New York · 15:30 UTC · 17:30 Israel");
  assert.equal(t.rounds[0].path, "/events/watch/eia-weekly%3AWDISTUS1%3A2026-10-30");
  assert.ok(t.rounds.every((row) => !/(Due|Overdue|Later|Undated)/.test(row.line)));
  // The rounds take no room from the five rows of due and changed.
  assert.deepEqual(t.due.map((row) => row.line), ["Due · 2026-11-17"]);
  assert.equal(trackingStrip(follow, t), "My tracking: 2 rounds · 1 due · 0 changed");
  assert.equal(trackingClear(follow), true);
});

test("a rounds group that cannot be read makes My tracking not clear, and lists no round", () => {
  const unreadable = { ...area([], [], []), rounds: { state: "unreadable" as const,
    problem: "The trial file cannot be read: SYNTHETIC", items: [] } };
  assert.equal(trackingClear(unreadable), false);
  const t = trackingOf(unreadable, undefined, "2026-11-16");
  assert.equal(t.rounds.length, 0);
  assert.equal(trackingStrip(unreadable, t), "My tracking: cannot be read");
});

// The manual events' threads in My tracking (desk-event-*.json: captured from SYNTHETIC worlds; the Desk's today is 20 Nov).
const eventDesk = (name: "updated" | "open"): FollowUps =>
  (JSON.parse(readFileSync(new URL(`./fixtures/desk-event-${name}.json`, import.meta.url), "utf8")) as DeskView).follow_ups;
/** The captured Desk also carries a copper chain and a pilot statement; these tests look at the events alone. */
const eventsOnly = (name: "updated" | "open"): FollowUps => ({ ...eventDesk(name), chains: group([]), hypotheses: group([]) });
const EVENT_ID = "refinery-runs-and-distillate";
const TODAY = "2026-11-20";

test("an event updated after its closing is one Updated row, outside the five rows", () => {
  const follow = eventsOnly("updated");
  const t = trackingOf(follow, undefined, TODAY);
  assert.deepEqual(t.updated, [{ key: `event:${EVENT_ID}`,
    title: "U.S. refineries: high run rates and a shift to middle distillates",
    path: `/events/event/${EVENT_ID}`, line: "Updated 18 Nov 2026 · new observation",
    reopen: `/events/event/${EVENT_ID}#reopen` }]);
  assert.equal(t.due.length + t.changed.length, 0);
  // It takes no room from five due rows.
  const five = [1, 2, 3, 4, 5].map((n) => thread(`t${n}`, { check_by: `2026-11-1${n}`, due: "overdue" }));
  const full = trackingOf({ ...follow, threads: group(five) }, undefined, TODAY);
  assert.equal(full.due.length, 5);
  assert.equal(full.updated.length, 1);
  assert.doesNotMatch(JSON.stringify(t.updated), /TEST VALUE/);  // the owner's words are never repeated in a row
  assert.equal(t.open, 0);   // a closed thread is not waiting
});

test("an open event thread that is due joins Due, and one saved on an earlier version joins Basis changed", () => {
  const t = trackingOf(eventsOnly("open"), undefined, TODAY);
  assert.deepEqual(t.due.map((row) => [row.key, row.title, row.path, row.date, row.line]),
    [[`event:${EVENT_ID}`, "U.S. refineries: high run rates and a shift to middle distillates",
      `/events/event/${EVENT_ID}`, "2026-11-25", "Due · 2026-11-25"]]);
  assert.deepEqual(t.changed.map((row) => [row.key, row.path, row.line]),
    [[`event:${EVENT_ID}:basis`, `/events/event/${EVENT_ID}`, "Saved on version 1 · Updated 18 Nov 2026 · new observation"]]);
  assert.equal(t.updated.length, 0);
});

test("Next: an event's check-by date counts, and the earlier of it and the pilot's statement is named", () => {
  const events = eventsOnly("open");
  const later = (check_by: string) => ({ ...events, events: { ...events.events,
    threads: events.events.threads.map((one) => ({ ...one, check_by, due: "later" as const })) },
    hypotheses: group([hypothesis("fomc", "2026-12-16")]) });
  const first = trackingOf(later("2026-12-12"), undefined, TODAY).next;
  assert.deepEqual([first?.date, first?.path], ["2026-12-12", `/events/event/${EVENT_ID}`]);
  assert.equal(trackingOf(later("2026-12-18"), undefined, TODAY).next?.title, "Synthetic pilot fomc");
});

test("openRows counts the event thread beside the follow-ups; closedRows lists its closing newest first", () => {
  const open = eventsOnly("open");
  const rows = openRows(open, TODAY);
  assert.deepEqual(rows.map((row) => [row.kind, row.key, row.due, row.date]), [["event", `event:${EVENT_ID}`, "due", "2026-11-25"]]);
  assert.equal(trackingOf(open, undefined, TODAY).open, 1);
  const mixed = openRows({ ...open, threads: group([thread("a", { check_by: "2026-11-27", due: "later" }),
    thread("b", { check_by: null, due: "undated" })]) }, TODAY);
  assert.deepEqual(mixed.map((row) => row.key), [`event:${EVENT_ID}`, "thread:event:a", "thread:event:b"]);
  assert.equal(openRows(eventsOnly("updated"), TODAY).length, 0);
  const closed = closedRows(eventDesk("updated"));
  assert.deepEqual(closed.map((row) => [row.title, row.path, row.words, row.reopened]),
    [["U.S. refineries: high run rates and a shift to middle distillates", `/events/event/${EVENT_ID}`,
      "TEST VALUE: closing this event follow-up.", null]]);
  assert.match(closed[0].closed, /^Closed .* by test-owner$/);
  const older = { ...eventDesk("updated"), closed: group([]) };
  assert.equal(closedRows(older).length, 1);
  const both = closedRows({ ...eventDesk("updated"), closed: { state: "ready", problem: null, items: [
    { ...ready.follow_ups.closed.items[0], saved_at: "2026-11-21T09:00:00+00:00" }] } });
  assert.equal(both.length, 2);
  assert.equal(both[1].path, `/events/event/${EVENT_ID}`);   // the newer follow-up closing is first
});

test("My tracking is clear only when the events group reads too; the strip counts what was updated", () => {
  const follow = eventsOnly("updated");
  assert.equal(trackingClear(follow), true);
  assert.equal(trackingStrip(follow, trackingOf(follow, undefined, TODAY)), "My tracking: 1 updated · 0 due · 0 changed");
  const sentence = "The event follow-ups could not be read on this machine (RuntimeError).";
  const unreadable: FollowUps = { ...area([], [], []), events: { state: "unreadable", problem: sentence,
    ledger: { state: "invalid", problem: sentence, latest: null }, threads: [], closings: [] } };
  assert.equal(trackingClear(unreadable), false);
  assert.equal(trackingStrip(unreadable, trackingOf(unreadable, undefined, TODAY)), "My tracking: cannot be read");
  const invalid: FollowUps = { ...area([], [], []), events: { ...unreadable.events, state: "ready", problem: null } };
  assert.equal(trackingClear(invalid), false);
});
