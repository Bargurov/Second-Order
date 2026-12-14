// The call record's words (recordText.ts), against the replies captured from the server on SYNTHETIC worlds
// (fixtures/record-*.json, and the round page's fixtures/round-*.json wrapped as one entry each). Each EIA row answers
// three questions in three cells built from the round page's helpers (roundText.ts); the owner's words always come with
// the personal mark; nothing counts verdict words. Every owner text is a marked test value and every figure is made up.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { LANE_NAMES } from "../src/roundText.ts";
import { PERSONAL_MARK } from "../src/personalMark.ts";
import { expectedStage, recordRefusal, type RecordView, type RoundEntry } from "../src/record.ts";
import {
  aimLine, arrivedLines, CELL_LABELS, COUNTER_NAMES, counterText, COUNT_NOT_KNOWN, COUNTS_LABEL, COUNTS_SCOPE, NO_NOTE_CALLS,
  NOTE_CLOSING, NOTE_CLOSING_UNKNOWN, NOTE_OPEN, noteLines, noteSourceLines, nothingSavedLine, PAGE_INTRO, pilotLines,
  REOPEN_TO_JUDGE, SHOWCASE_APART, STAGE_TAG, verdictCell, WAIT_CLOSE, WAIT_FIGURE, WAIT_REOPEN, yoursLines,
  type Part,
} from "../src/recordText.ts";
import type { RoundView } from "../src/round.ts";
import {
  dateOnly, earlyReleaseLine, heldPanelLines, loadedAfterMarks, MISSED, NOT_HELD_YET, PANEL_RECORDED, PUBLICATION,
  RECOMPUTED_01, stateLine, VERDICT_NULL_HINT,
} from "../src/roundText.ts";

const json = (file: string) => JSON.parse(readFileSync(new URL(`./fixtures/${file}`, import.meta.url), "utf8"));
const record = (name: string): RecordView => json(`record-${name}.json`);
/** A round page's captured read as one entry of the record, with the stage its read gives; the refresh command due as
 * the server gives it to these captures: a waiting round, and none of them is a closed round still waiting. */
const asEntry = (name: string): RoundEntry => {
  const read: RoundView = json(`round-${name}.json`);
  return { stage: expectedStage(read), refresh_due: read.state === "waiting", read };
};
const week = (view: RecordView, day: string): RoundEntry =>
  view.rounds.items.find((one) => one.read.round_id.endsWith(day)) as RoundEntry;
/** Every text a cell shows, in order: its lines, the owner's words, the panel's label and lines, the command. */
const texts = (parts: Part[]): string[] => parts.flatMap((part) => (part.kind === "panel"
  ? [part.label, ...Object.values(part.lines)].filter((one): one is string => one !== null) : [part.text]));
const keys = (parts: Part[]) => parts.map((part) => part.key);
const world = record("world");
const NOW = new Date(world.read_at);

test("the stage tags, the counters' names and the board's words", () => {
  assert.deepEqual(STAGE_TAG, { with_verdict: "With your verdict", waiting_for_verdict: "Waiting for your verdict",
    waiting_for_figure: "Waiting for a figure", open: "Open now", missed: "Missed", planned: "Planned",
    nothing_to_judge: "Nothing to judge" });
  assert.deepEqual(COUNTER_NAMES, [{ name: "with_verdict", label: "With your verdict" },
    { name: "waiting_for_verdict", label: "Waiting for your verdict" },
    { name: "waiting_for_figure", label: "Waiting for a figure" }, { name: "open", label: "Open now" },
    { name: "missed", label: "Missed" }]);
  assert.equal(PAGE_INTRO, "Every expectation you saved, read from the ledger you saved it in: what was held when you "
    + "saved, what was published and retrieved afterwards, and your verdict. This page only reads; it writes nothing.");
  assert.equal(aimLine(world.aim), "Your aim for track A: 8 dated expectations with an outcome by 31 Jan 2027");
  assert.equal(SHOWCASE_APART, "Read only · never in research scores, and never in your counts above");
});

test("R2: the counters are labelled EIA round counts, and a count not known reads so, never 0", () => {
  assert.equal(COUNTS_LABEL, "EIA round counts");
  assert.equal(COUNTS_SCOPE, "Counted from the EIA weekly rounds only: the expectations in your notes and the FOMC "
    + "pilot below are not part of these counts.");
  assert.equal(COUNT_NOT_KNOWN, "not known");
  const empty = record("empty");
  assert.deepEqual(COUNTER_NAMES.map(({ name }) => counterText(empty.counts, name)), ["0", "0", "0", "1", "2"]);
  for (const name of ["unreadable", "unconfigured"]) {
    assert.deepEqual(COUNTER_NAMES.map((one) => counterText(record(name).counts, one.name)),
      Array(5).fill(COUNT_NOT_KNOWN), name);
  }
});

test("round 1, saved under 0.1: the recomputed panel under its own line, and how a verdict can still be given", () => {
  const entry = week(world, "2026-10-30");
  assert.equal(entry.stage, "waiting_for_verdict");
  const yours = yoursLines(entry, NOW);
  const held = entry.read.expectation_of_record!.held_when_saved;
  assert.equal(held.shown_from, "recomputed");
  const panel = yours.find((part) => part.kind === "panel");
  assert.ok(panel !== undefined && panel.kind === "panel");
  assert.equal(panel.label, RECOMPUTED_01);
  assert.deepEqual(panel.lines, heldPanelLines(held.shown!, "saved"));
  assert.deepEqual(keys(yours), ["expectation", "saved", "lead", "panel", "set", "snapshots"]);
  assert.deepEqual(texts(yours).filter((_, at) => at !== 0 && at < 3), ["Saved Tue 3 Nov 2026, 21:00 UTC, by the "
    + "server's clock", "18 h 30 min before the first scheduled time, Wed 4 Nov 2026, 15:30 UTC (scheduled)"]);
  assert.ok(texts(yours).includes("1 verified weekly snapshot held when you saved, the newest retrieved Wed 28 Oct "
    + "2026, 06:00 UTC"));
  // The 0.1 closing came before the figure was judged: the round is closed, and the row says how to give a verdict.
  const verdict = verdictCell(entry);
  assert.deepEqual(texts(verdict).slice(0, 2), [WAIT_REOPEN, "Closed without a verdict: closings saved before "
    + "verdicts were recorded carry none."]);
  assert.equal(WAIT_REOPEN, "The figure is held now. To record a verdict, add a note on the round's page (it opens the "
    + "round again), then close it with your verdict.");
  assert.equal(REOPEN_TO_JUDGE, "To record a verdict, add a note on the round's page (it opens the round again), then "
    + "close it with your verdict.");
  assert.equal(WAIT_REOPEN, `The figure is held now. ${REOPEN_TO_JUDGE}`);
  assert.deepEqual(verdict.at(-1), { kind: "own", key: "closing-words", mark: PERSONAL_MARK,
    text: entry.read.thread.records.at(-1)!.text });
});

test("R8: a 0.2 panel shows exactly the panel the note recorded, under its own line; nothing recomputes it", () => {
  const entry = week(world, "2026-11-06");
  const saved = entry.read.expectation_of_record!;
  assert.equal(saved.held_when_saved.shown_from, "record");
  const panel = yoursLines(entry, NOW).find((part) => part.kind === "panel");
  assert.ok(panel !== undefined && panel.kind === "panel");
  assert.equal(panel.label, PANEL_RECORDED);
  assert.deepEqual(panel.lines, heldPanelLines(saved.basis.shown!, "saved"));
});

test("round 2's verdict of record: the word, your closing's words, what it judged; the figure and its times", () => {
  const entry = week(world, "2026-11-06");
  assert.equal(entry.stage, "with_verdict");
  const verdict = verdictCell(entry);
  assert.equal(verdict[0].kind === "line" && verdict[0].text, "Your verdict of record: Held");
  const closing = entry.read.thread.records.find((one) => one.note_id === entry.read.verdict_of_record?.closing_id);
  assert.deepEqual(verdict[1], { kind: "own", key: "closing-words", mark: PERSONAL_MARK, text: closing?.text });
  assert.deepEqual(texts(verdict).slice(2), ["Judged against 98,113 from the snapshot retrieved Thu 12 Nov 2026, "
    + "06:00 UTC"]);
  const arrived = arrivedLines(entry, NOW);
  assert.deepEqual(keys(arrived), ["value", "change", "range", "range-loaded-after", "published", "retrieved"]);
  assert.equal(texts(arrived)[0], "98,113 thousand barrels");
  // Held when saved stays apart from loaded later: the five range weeks were first loaded after the saving time.
  assert.equal(texts(arrived)[3], "Range weeks loaded after you saved: Fri 5 Nov 2021, Fri 4 Nov 2022, Fri 3 Nov "
    + "2023, Fri 8 Nov 2024, Fri 7 Nov 2025");
  assert.equal(texts(arrived)[4], PUBLICATION);
  assert.equal(texts(arrived)[5], "Retrieved here: Thu 12 Nov 2026, 06:00 UTC · possession, not publication · by "
    + "your refresh, 14 h 30 min after the scheduled time");
});

test("the waiting weeks: no figure yet, a missed week, and the open week's close", () => {
  const figure = week(world, "2026-11-20");
  assert.equal(figure.stage, "waiting_for_figure");
  assert.equal(WAIT_FIGURE, "Nothing to judge yet: no figure for this week is held here.");
  assert.deepEqual(texts(verdictCell(figure)).slice(0, 2), [WAIT_FIGURE, "Closed with your words only: no figure "
    + "could be judged then, so this closing carries no verdict."]);
  // R10: closed in words only, its expected time passed, nothing of the week held: the refresh command, as for a round
  // still open (its thread does not change what brings the figure).
  assert.equal(figure.read.state, "closed");
  assert.deepEqual(arrivedLines(figure, NOW), [{ kind: "line", key: "state", text: NOT_HELD_YET },
    { kind: "command", key: "command",
      text: "python -m second_order fuels refresh --weekly-only --series WDISTUS1 --history-file" }]);
  // Not due (the server's call: too early, not published, EIA's null, or another remedy): the figure's sentence only.
  assert.deepEqual(arrivedLines({ ...figure, refresh_due: false }, NOW),
    [{ kind: "line", key: "state", text: "No figure is held for the week ending 20 November 2026." }]);

  const missed = week(world, "2026-11-13");
  assert.equal(missed.stage, "missed");
  assert.deepEqual(texts(yoursLines(missed, NOW)), [`${MISSED}, Wed 18 Nov 2026, 15:30 UTC (scheduled)`]);
  assert.deepEqual(texts(verdictCell(missed)), ["Nothing to judge"]);
  assert.equal(NOT_HELD_YET, "Not held yet. Run the refresh command:");
  assert.equal(missed.refresh_due, true);
  assert.deepEqual(arrivedLines(missed, NOW), [
    { kind: "line", key: "state", text: "Not held yet. Run the refresh command:" },
    { kind: "command", key: "command",
      text: "python -m second_order fuels refresh --weekly-only --series WDISTUS1 --history-file" }]);

  const open = week(world, "2026-11-27");
  assert.equal(open.stage, "open");
  assert.deepEqual(texts(yoursLines(open, NOW)), ["Expectation not recorded · the window closes Wed 2 Dec 2026, 15:30 "
    + "UTC (scheduled), in 6 d 3 h 30 min"]);
  assert.deepEqual(verdictCell(open), []);
});

test("the waiting line for a verdict: close the open round, or EIA's null; a figure published and retrieved", () => {
  const figure = asEntry("figure");
  assert.equal(figure.stage, "waiting_for_verdict");
  assert.equal(WAIT_CLOSE, "Waiting for your verdict: close the round on its page with Held, Didn't hold, Partly or "
    + "Can't judge, and your words.");
  assert.deepEqual(texts(verdictCell(figure)), [WAIT_CLOSE]);
  const empty = asEntry("no-value");
  assert.equal(empty.stage, "waiting_for_verdict");
  assert.equal(empty.read.thread.state, "open");
  assert.deepEqual(texts(verdictCell(empty)), [VERDICT_NULL_HINT]);
  assert.deepEqual(texts(arrivedLines(empty, NOW)), [stateLine(empty.read, NOW)]);
  // R14: EIA's null on a round closed in words only: Can't judge, and how to reopen the round to record it.
  const closed = asEntry("no-value");
  const note = closed.read.thread.records[0];
  closed.read.thread.records.push({ ...note, record_kind: "closing", note_id: "c".repeat(64),
    parent_note_id: note.note_id, sequence: 2, saved_at: "2026-11-05T12:00:00+00:00",
    closes: { ledger: "rounds", note_id: note.note_id }, text: "TEST VALUE, not the owner's view: closed early.",
    verdict: null } as unknown as RoundView["thread"]["records"][number]);
  closed.read.thread.state = "closed";
  assert.equal(expectedStage(closed.read), "waiting_for_verdict");
  assert.deepEqual(texts(verdictCell(closed)), [VERDICT_NULL_HINT, REOPEN_TO_JUDGE, "Closed with your words only: no "
    + "figure could be judged then, so this closing carries no verdict.", "TEST VALUE, not the owner's view: closed "
    + "early."]);
  // A missed week whose figure came from EIA's history file: its stated day, and the retrieval by your refresh.
  const file = asEntry("history-file");
  assert.equal(file.stage, "missed");
  const arrived = texts(arrivedLines(file, NOW));
  assert.ok(arrived.includes(`Published by EIA: ${dateOnly(file.read.publication!.date)}`), arrived.join("\n"));
  assert.match(arrived.at(-1) ?? "", /^Retrieved here: .+ · by your refresh, .+ after the scheduled time$/);
  // The week before loaded after the saving time is marked on the change.
  const later = asEntry("held-later");
  const change = arrivedLines(later, NOW).find((part) => part.key === "change");
  assert.ok(change?.kind === "line" && change.text.endsWith(loadedAfterMarks(later.read).change ?? "-"));
});

/** Q2's retrieval lines, in order: the first held, and the first value when a later snapshot first held it. */
const retrievals = (entry: RoundEntry) => arrivedLines(entry, NOW).filter((part) => part.key.startsWith("retrieved"))
  .map((part) => [part.key, part.kind === "line" ? part.text : "-"]);

test("the time the number became available: first held without a value, then the first value, each with its time", () => {
  const entry = asEntry("null-then-number");
  assert.equal(texts(arrivedLines(entry, NOW))[0], "99,259 thousand barrels");
  assert.deepEqual(retrievals(entry), [
    ["retrieved", "Retrieved here, first held without a value: Wed 4 Nov 2026, 09:00 UTC · possession, not "
      + "publication; EIA gave no figure for the week then"],
    ["retrieved-value", "Retrieved here, first value held: Thu 12 Nov 2026, 06:00 UTC · the first snapshot holding a "
      + "number for the week · by your refresh, 7 d 14 h 30 min after the scheduled time"]]);
  // The publication stays its own line: EIA's API states no day, and no retrieval time is put in its place.
  assert.deepEqual(texts(arrivedLines(entry, NOW)).filter((text) => !text.startsWith(LANE_NAMES.retrieved)).at(-1),
    PUBLICATION);
});

test("the time the number became available: a value withheld under old terms, then the refreshed one", () => {
  assert.deepEqual(retrievals(asEntry("terms-refreshed")), [
    ["retrieved", "Retrieved here, first held: Thu 5 Nov 2026, 06:00 UTC · possession, not publication · the value "
      + "from this snapshot is not shown: The source-terms record changed after this snapshot; refresh to apply it · by "
      + "your refresh, 14 h 30 min after the scheduled time"],
    ["retrieved-value", "Retrieved here, first value held: Fri 6 Nov 2026, 06:00 UTC · the first snapshot holding a "
      + "number for the week under the source record's current terms · by your refresh, 1 d 14 h 30 min after the "
      + "scheduled time"]]);
});

test("the control: one snapshot first held the number, so one retrieval time is shown", () => {
  const entry = asEntry("figure");
  assert.equal(entry.read.figure.first_held?.snapshot_id, entry.read.figure.first_value?.snapshot_id);
  assert.deepEqual(retrievals(entry), [["retrieved", "Retrieved here: Wed 18 Nov 2026, 05:56 UTC · possession, not "
    + "publication · by your refresh, 13 d 14 h 26 min after the scheduled time"]]);
});

test("a retrieval time not recorded is said, never dropped", () => {
  const held = asEntry("null-then-number");
  held.read.figure.first_held!.retrieved_at = null;
  assert.deepEqual(retrievals(held).map(([, text]) => text.split(" · ")[0]), [
    "Retrieved here, first held: Time not recorded", "Retrieved here, first value held: Thu 12 Nov 2026, 06:00 UTC"]);
  const value = asEntry("null-then-number");
  value.read.figure.first_value!.retrieved_at = null;
  assert.deepEqual(retrievals(value), [
    ["retrieved", "Retrieved here, first held without a value: Wed 4 Nov 2026, 09:00 UTC · possession, not "
      + "publication; EIA gave no figure for the week then"],
    ["retrieved-value", "Retrieved here, first value held: Time not recorded · the first snapshot holding a number for "
      + "the week"]]);
  const one = asEntry("figure");
  one.read.figure.first_held!.retrieved_at = null;
  one.read.figure.first_value!.retrieved_at = null;
  assert.deepEqual(retrievals(one), [["retrieved", "Retrieved here: Time not recorded · possession, not publication"]]);
});

test("publication, retrieval and later revisions stay apart: a revision is never a retrieval line", () => {
  const entry = asEntry("revisions");
  const parts = arrivedLines(entry, NOW);
  const revisions = parts.filter((part) => part.key === "revision");
  assert.equal(revisions.length, entry.read.figure.revisions.length);
  assert.ok(revisions.every((part) => part.kind === "line" && !part.text.startsWith(LANE_NAMES.retrieved)));
  assert.deepEqual(retrievals(entry).map(([key]) => key), ["retrieved"]);
  assert.deepEqual(keys(parts).slice(-2), ["published", "retrieved"]);
  assert.equal(texts(parts).at(-2), PUBLICATION);
});

test("Q1's other cases: the release-day guard, a set check that fails, and later expectations listed apart", () => {
  const early = asEntry("early-release");
  assert.ok(texts(yoursLines(early, NOW)).includes(earlyReleaseLine(early.read) ?? "-"));
  const failed = asEntry("release-note-01");
  const held = failed.read.expectation_of_record!.held_when_saved;
  Object.assign(held, { set: { state: "cannot_confirm", problem: "A snapshot counted then is no longer held here" },
    shown: null, shown_from: null, snapshots: [] });
  const yours = yoursLines(failed, NOW);
  assert.ok(!yours.some((part) => part.kind === "panel"));
  assert.ok(!keys(yours).includes("snapshots"));
  assert.ok(texts(yours).includes("What was held when you saved cannot be shown: A snapshot counted then is no "
    + "longer held here"));
  const changed = asEntry("figure");
  assert.equal(changed.read.later_expectations.length, 1);
  assert.deepEqual(yoursLines(changed, NOW).slice(-2), [{ kind: "line", key: "later",
    text: "Changed before the scheduled time, at Tue 3 Nov 2026, 21:30 UTC" }, { kind: "own", key: "later-words",
    mark: PERSONAL_MARK, text: changed.read.later_expectations[0].expectation }]);
  assert.equal(texts(yoursLines(changed, NOW))[0], changed.read.expectation_of_record!.expectation);
});

test("every word of the owner's in a cell comes with the personal mark", () => {
  for (const entry of world.rounds.items) {
    for (const part of [...yoursLines(entry, NOW), ...arrivedLines(entry, NOW), ...verdictCell(entry)]) {
      if (part.kind === "own") assert.equal(part.mark, PERSONAL_MARK);
    }
  }
});

test("an empty history says nothing is saved and names the open round's close; R3: no claim when unread", () => {
  const empty = record("empty");
  assert.equal(nothingSavedLine(empty), "No expectation is saved yet. Round 3 takes one until Wed 18 Nov 2026, 15:30 "
    + "UTC (scheduled).");
  const none = structuredClone(empty);
  none.rounds.items = none.rounds.items.filter((one) => one.stage !== "open");
  assert.equal(nothingSavedLine(none), "No expectation is saved yet.");
  assert.deepEqual(noteSourceLines(empty), [NO_NOTE_CALLS]);
  assert.equal(NO_NOTE_CALLS, "No expectation is saved in a note yet.");
  // No claim that nothing is saved while the rounds cannot be read, or while something is saved.
  assert.equal(nothingSavedLine(record("unreadable")), null);
  assert.equal(nothingSavedLine(record("unconfigured")), null);
  assert.equal(nothingSavedLine(world), null);
  const noted = structuredClone(empty);
  noted.notes = record("notes").notes;
  assert.equal(nothingSavedLine(noted), null);
});

test("notes: one call each, its check-by day, its version, its since-saved lines and its closing's words", () => {
  const view = record("notes");
  const sources = view.notes.sources;
  const [event, copper, entry] = view.notes.items;
  assert.deepEqual(noteSourceLines(view), []);
  assert.equal(NOTE_CLOSING, "Closed in your words; note closings carry no verdict.");
  const closed = noteLines(entry, sources);
  assert.deepEqual(texts(closed), ["Follow-ups · Synthetic refinery margins article", entry.expectation,
    "Saved Wed 11 Nov 2026, 15:01 UTC, by the server's clock", "Check by 2026-11-20", "Saved on version 1 of 1",
    NOTE_CLOSING, "Saved Wed 11 Nov 2026, 15:02 UTC, by the server's clock",
    "TEST VALUE, not the owner's view: nothing is left to check."]);
  assert.deepEqual(closed.filter((part) => part.kind === "own").map((part) => part.key),
    ["expectation", "closing-words"]);
  const copperLines = texts(noteLines(copper, sources));
  assert.ok(copperLines.includes("Saved on version 1"));
  assert.ok(copperLines.includes(copper.since[0]));
  assert.ok(copperLines.includes(NOTE_CLOSING));
  assert.deepEqual(texts(noteLines(event, sources)).slice(-2), ["Saved on version 1", NOTE_OPEN]);
});

test("R10: a copper note's closing cannot be read while the follow-ups cannot: never shown as open", () => {
  const view = structuredClone(record("notes"));
  view.notes.sources[0] = { source: "follow_ups", state: "unreadable",
    problem: "The saved follow-ups are inconsistent: record 2 does not follow the one before it" };
  view.notes.items = view.notes.items.filter((one) => one.source !== "follow_ups");
  const copper = view.notes.items.find((one) => one.source === "copper")!;
  copper.closing = null;  // as the server gives it: no closing is read from a ledger that cannot be read
  assert.equal(recordRefusal(view), null);
  const lines = texts(noteLines(copper, view.notes.sources));
  assert.equal(NOTE_CLOSING_UNKNOWN, "Whether it was closed cannot be read here: your follow-ups could not be read on "
    + "this machine.");
  assert.equal(lines.at(-1), NOTE_CLOSING_UNKNOWN);
  assert.ok(!lines.includes(NOTE_OPEN) && !lines.includes(NOTE_CLOSING));
  const event = view.notes.items.find((one) => one.source === "event_follow_ups")!;
  assert.equal(texts(noteLines(event, view.notes.sources)).at(-1), NOTE_OPEN);
  assert.deepEqual(noteSourceLines(view), ["Follow-ups · The saved follow-ups are inconsistent: record 2 does not "
    + "follow the one before it"]);
  assert.deepEqual(noteSourceLines(record("unreadable")), ["Copper notes · The saved notes are inconsistent: an "
    + "unexpected file stands where note 1 would"]);
});

test("the pilot's rows, apart: the statement's day, its state, its reason or note, and a frozen case", () => {
  const pilot = record("unconfigured").showcase.pilot!;
  assert.deepEqual(texts(pilotLines(pilot.statements[0])), ["Wed 9 Dec 2026 (date only)", "Missed",
    "no freeze recorded inside the window"]);
  assert.deepEqual(texts(pilotLines(pilot.statements[1])), ["Wed 27 Jan 2027 (date only)", "Scheduled",
    "Tentative until confirmed at the preceding meeting"]);
  const frozen = { ...pilot.statements[0], state: "assessed" as const, reason: null, case: "hyp-1",
    frozen_at: "2026-12-09T22:00:00Z", directions: { "yield:ust2y_cmt_h15": "down", "yield:ust10y_cmt_h15": null },
    labels: { primary: "supported", secondary: null }, in_summary: true, path: "/hypotheses/hyp-1" };
  assert.deepEqual(texts(pilotLines(frozen)).slice(2), ["Case hyp-1, frozen Wed 9 Dec 2026, 22:00 UTC",
    "Directions: yield:ust2y_cmt_h15 down · yield:ust10y_cmt_h15 not stated",
    "The engine's labels: Supported (primary) · none (secondary)"]);
  // The open day's reason names "today": the state says it instead.
  const open = { ...pilot.statements[1], state: "open" as const, reason: "The freeze window is today (New York date)" };
  assert.ok(texts(pilotLines(open)).every((line) => !/today/i.test(line)));
});

test("no cell tallies verdict words", () => {
  const all = world.rounds.items.flatMap((entry) => texts([...yoursLines(entry, NOW), ...arrivedLines(entry, NOW),
    ...verdictCell(entry)]));
  assert.ok(all.every((line) => !/\b\d+ (held|right) of \d+\b|hit rate/i.test(line)));
});

test("the cell labels take the round page's own lane name for Yours", () => {
  assert.equal(CELL_LABELS.yours, LANE_NAMES.yours);
});

test("F1: a note without a check-by day says it is undated, never 'Check by null'", () => {
  const view = record("notes");
  const event = view.notes.items.find((one) => one.source === "event_follow_ups")!;
  const lines = texts(noteLines(event, view.notes.sources));
  assert.ok(lines.includes("Undated"), lines.join("\n"));
  assert.ok(!lines.some((text) => text.includes("null")));
});

test("F2: a note saved on a version the archive does not number uses the existing sentence", () => {
  const view = structuredClone(record("notes"));
  const entry = view.notes.items.find((one) => one.source === "follow_ups")!;
  entry.saved_on = { version: null, versions: 0 };
  assert.equal(recordRefusal(view), null);
  assert.ok(texts(noteLines(entry, view.notes.sources))
    .includes("Saved on a version of the entry that the archive does not number"));
});

test("F3: a copper note whose subject is no longer listed falls back to its id", () => {
  const view = structuredClone(record("notes"));
  const copper = view.notes.items.find((one) => one.source === "copper")!;
  copper.subject.title = null;
  assert.equal(texts(noteLines(copper, view.notes.sources))[0], `Copper notes · ${copper.subject.id}`);
});

test("F8: a later verdict is listed apart, and the verdict of record is unchanged", () => {
  const entry = asEntry("verdict");
  assert.equal(entry.read.later_verdicts.length, 1);
  const cell = verdictCell(entry);
  const later = cell.filter((part) => part.key === "later-verdict");
  assert.equal(later.length, 1);
  assert.ok(later[0].kind === "line" && later[0].text.startsWith("A later verdict, after the round was reopened"),
    later[0].kind === "line" ? later[0].text : "");
  const of = cell.find((part) => part.key === "verdict");
  assert.ok(of?.kind === "line" && of.text.startsWith("Your verdict of record: "));
  assert.equal(cell.filter((part) => part.key === "verdict").length, 1);
  assert.notEqual(entry.read.verdict_of_record?.closing_id, entry.read.later_verdicts[0].closing_id);
});
