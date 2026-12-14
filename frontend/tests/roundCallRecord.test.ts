// The call record's slice 2 on the round page, beside round.test.ts (which nears the 800-line rule): a chain of
// release-note-0.1 records followed by 0.2 records (Review Focus 1), the New York day the release-day guard compares,
// and the line of range weeks first loaded after the saving time; slice 3 adds the line saying what part 1's panel is,
// and the lines the round page and the call record share, so that the two cannot word them apart.
// The replies are the captured SYNTHETIC fixtures (tests/test_fuels_round_fixtures.py); every owner text is a marked
// test value and every figure is made up.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { roundRefusal, type RoundView } from "../src/round.ts";
import { newYorkDate } from "../src/roundHeld.ts";
import {
  changedBeforeLine, closingLine, heldSnapshotsLine, loadedAfterMarks, PANEL_RECORDED, rangeLoadedAfterLine,
  RECOMPUTED_01, savedAtLine, shownFromLine, verdictLines,
} from "../src/roundText.ts";

const fixture = (name: string): RoundView =>
  JSON.parse(readFileSync(new URL(`./fixtures/round-${name}.json`, import.meta.url), "utf8"));
const ROUND_1 = "eia-weekly:WDISTUS1:2026-10-30";

test("a round whose 0.1 note and closing are followed by a 0.2 note and a closing with a verdict reads", () => {
  const view = fixture("mixed-chain");
  assert.equal(roundRefusal(view, ROUND_1), null);
  const records = view.thread.records;
  assert.deepEqual(records.map((one) => [one.record_kind, one.record_version]), [
    ["release_note", "release-note-0.1"], ["closing", "release-note-0.1"],
    ["release_note", "release-note-0.2"], ["closing", "release-note-0.2"]]);
  assert.equal(closingLine(view, records[1]), "Closed without a verdict: closings saved before verdicts were recorded "
    + "carry none.");
  assert.equal(view.verdict_of_record?.closing_id, records[3].note_id);
  assert.equal(verdictLines(view)?.record, "Your verdict of record: Held");
  assert.deepEqual(view.later_verdicts, []);
});

test("the mixed chain is refused when its 0.1 closing is made to hold the verdict of record", () => {
  const bad = structuredClone(fixture("mixed-chain"));
  (bad.verdict_of_record as { closing_id: string }).closing_id = bad.thread.records[1].note_id;
  assert.match(roundRefusal(bad, ROUND_1) ?? "", /^verdict_of_record/);
});

test("the New York day is computed from the instant, across midnight and the clock change", () => {
  assert.equal(newYorkDate("2026-11-05T04:59:59Z"), "2026-11-04");
  assert.equal(newYorkDate("2026-11-05T05:00:00Z"), "2026-11-05");
  assert.equal(newYorkDate("2026-10-31T03:59:59Z"), "2026-10-30");  // EDT, UTC-4
  assert.equal(newYorkDate("2026-11-04T10:30:00-05:00"), "2026-11-04");
});

test("range weeks first loaded after the saving time are listed apart from the week before, whose mark is on the change",
  () => {
    const view = fixture("held-later");
    assert.equal(rangeLoadedAfterLine(view), null);
    assert.match(loadedAfterMarks(view).change ?? "", /^ · from a week loaded after you saved \(first loaded /);
    const more = structuredClone(view);
    more.expectation_of_record?.held_when_saved.loaded_after.weeks.push(
      { week: "2025-10-31", first_loaded: "2026-11-05T09:00:00+00:00", rule_time: null },
      { week: "2024-11-01", first_loaded: "2026-11-05T09:00:00+00:00", rule_time: null });
    assert.equal(rangeLoadedAfterLine(more), "Range weeks loaded after you saved: Fri 31 Oct 2025, Fri 1 Nov 2024");
  });

test("a closing in words only says why: no figure could be judged then, or no expectation to judge", () => {
  const view = fixture("text-only");
  const words = view.thread.records.find((one) => one.record_kind === "closing" && one.verdict === null);
  assert.ok(words !== undefined);
  assert.equal(closingLine(view, words), "Closed with your words only: no figure could be judged then, so this "
    + "closing carries no verdict.");
  const none = structuredClone(view);
  none.expectation_of_record = null;
  assert.equal(closingLine(none, words), "Closed with your words only: no expectation was recorded for this round, so "
    + "there was nothing to judge.");
});

test("the 0.1 line on part 1: the panel a 0.2 note recorded, or lines recomputed for a 0.1 note, or none", () => {
  const recorded = fixture("recorded").expectation_of_record!.held_when_saved;
  const older = fixture("release-note-01").expectation_of_record!.held_when_saved;
  assert.equal(PANEL_RECORDED, "The panel above your note form, as the note recorded it.");
  assert.equal(RECOMPUTED_01, "Saved under release-note-0.1, which did not record what the page showed: these lines "
    + "are recomputed from the snapshots retrieved by the time you saved.");
  assert.equal(recorded.shown_from, "record");
  assert.equal(shownFromLine(recorded), PANEL_RECORDED);
  assert.equal(older.shown_from, "recomputed");
  assert.equal(shownFromLine(older), RECOMPUTED_01);
  assert.equal(shownFromLine({ ...older, shown: null, shown_from: null }), null);
});

// One wording for the round page and the call record (the controller's ruling R12): both call these.
test("a record's saving time, by the server's clock", () => {
  const view = fixture("figure");
  assert.equal(savedAtLine(view.expectation_of_record!.saved_at), "Saved Tue 3 Nov 2026, 21:10 UTC, by the server's "
    + "clock");
});

test("a later expectation, changed before the scheduled time and listed apart", () => {
  const view = fixture("figure");
  assert.equal(changedBeforeLine(view.later_expectations[0].saved_at), "Changed before the scheduled time, at Tue 3 "
    + "Nov 2026, 21:30 UTC");
});

test("the snapshots held when the expectation was saved, the newest with its retrieval time", () => {
  const held = fixture("figure").expectation_of_record!.held_when_saved;
  assert.equal(heldSnapshotsLine(held), "1 verified weekly snapshot held when you saved, the newest retrieved Wed 28 "
    + "Oct 2026, 06:00 UTC");
  const two = { ...held, snapshots: [...held.snapshots, { snapshot_id: "f".repeat(64), retrieved_at: null }] };
  assert.equal(heldSnapshotsLine(two), "2 verified weekly snapshots held when you saved, the newest retrieved at a "
    + "time no longer held here");
  assert.equal(heldSnapshotsLine({ ...held, snapshots: [] }), "0 verified weekly snapshots held when you saved");
});
