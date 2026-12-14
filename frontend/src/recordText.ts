// The call record's words (spec 5.1, 5.9 and 5.10; board Index): the counters and the line under them, each EIA
// round's three cells (what you wrote and what was on screen when you saved; what figure arrived and when it was first
// held here; your verdict, or what is still waiting), the expectations in notes and the pilot's rows. The cells are
// built from the round page's helpers (roundText.ts), so the two pages cannot drift apart; the owner's words always
// come with the personal mark; nothing here judges, ranks or counts a call or a verdict word. Pure functions of a
// reply record.ts has read; nothing here requests anything.
import { dueLabel } from "./desk.ts";
import { recordVersionLine } from "./eventFollowWords.ts";
import { formatDay, VERDICT_LABEL } from "./format.ts";
import { savedOnLine, type NoteRecord } from "./followUp.ts";
import { PERSONAL_MARK } from "./personalMark.ts";
import {
  COUNTED, type Counted, type Counts, type NoteCall, type NoteSource, type NoteSourceState, type PilotRow,
  type PilotState, type RecordView, type RoundEntry, type Stage,
} from "./record.ts";
import { ROUND_ID, type RoundState } from "./round.ts";
import { VERDICT_WORDS } from "./roundHeld.ts";
import {
  changedBeforeLine, closingLine, dateOnly, earlyReleaseLine, figureCard, HELD_BEFORE, heldPanelLines,
  heldSnapshotsLine, LANE_NAMES, laneGaps, laneRows, leadLine, loadedAfterMarks, MISSED, NOT_HELD_YET, PUBLICATION,
  rangeLoadedAfterLine, roundRefreshCommand, savedAtLine, scheduledStamp, setLine, shownFromLine, STATE_TAG, stateLine,
  utcStamp, VERDICT_NULL_HINT, VERDICT_TEXT, verdictLines, type PanelLines, type TimeRow,
} from "./roundText.ts";
import type { DossierVerdict } from "./types.ts";

/** One piece of a cell, in the order shown: a line of the page's words; the owner's words, which the page shows under
 * their personal mark with dir="auto"; part 1's panel under the line saying what it is; or the refresh command. */
export type Part =
  | { kind: "line"; key: string; text: string }
  | { kind: "own"; key: string; mark: string; text: string }
  | { kind: "panel"; key: "panel"; label: string | null; lines: PanelLines }
  | { kind: "command"; key: "command"; text: string };
const line = (key: string, text: string): Part => ({ kind: "line", key, text });
const own = (key: string, text: string): Part => ({ kind: "own", key, mark: PERSONAL_MARK, text });

// ---------------------------------------------------------------- the head and the counters

export const PAGE_INTRO = "Every expectation you saved, read from the ledger you saved it in: what was held when you "
  + "saved, what was published and retrieved afterwards, and your verdict. This page only reads; it writes nothing.";
export const STAGE_TAG: Record<Stage, string> = { with_verdict: "With your verdict",
  waiting_for_verdict: "Waiting for your verdict", waiting_for_figure: "Waiting for a figure", open: "Open now",
  missed: "Missed", planned: STATE_TAG.planned, nothing_to_judge: "Nothing to judge" };
/** The five counters, in their order, each named as its stage is. */
export const COUNTER_NAMES: readonly { name: Counted; label: string }[] =
  COUNTED.map((name) => ({ name, label: STAGE_TAG[name] }));
export const COUNTS_LABEL = "EIA round counts";
export const COUNTS_SCOPE = "Counted from the EIA weekly rounds only: the expectations in your notes and the FOMC "
  + "pilot below are not part of these counts.";
export const COUNT_NOT_KNOWN = "not known";
/** A counter's figure: the code's tally, or "not known" (never 0) while the rounds cannot be read. */
export const counterText = (counts: Counts, name: Counted): string => (counts[name] === null ? COUNT_NOT_KNOWN
  : String(counts[name]));
/** "Your aim for track A: 8 dated expectations with an outcome by 31 Jan 2027", beside the first counter. */
export const aimLine = (aim: RecordView["aim"]): string => `Your aim for track A: ${aim.calls} dated expectation`
  + `${aim.calls === 1 ? "" : "s"} with an outcome by ${formatDay(aim.by)}`;

const NOTHING_SAVED = "No expectation is saved yet.";
/** The line under the counters while nothing is saved: it names the open round and its close (scheduled), or neither
 * when no round is open. Null while an expectation is saved, and while the rounds or a note ledger cannot be read: no
 * claim is made about what cannot be read. */
export function nothingSavedLine(view: RecordView): string | null {
  const { rounds, notes } = view;
  if (rounds.state !== "ready" || rounds.items.some((one) => one.read.expectation_of_record !== null)
    || notes.items.length > 0 || notes.sources.some((one) => one.state !== "ready")) return null;
  const open = rounds.items.find((one) => one.read.state === "open")?.read.round ?? null;
  return open === null ? NOTHING_SAVED
    : `${NOTHING_SAVED} Round ${open.round} takes one until ${scheduledStamp(open.window_close)}.`;
}

// ---------------------------------------------------------------- one round, three cells

/** The three cells' labels, "Yours" being the round page's own lane name. */
export const CELL_LABELS = { yours: LANE_NAMES.yours, arrived: "Published · retrieved here",
  verdict: "Your verdict" } as const;

/** Q1, "Yours": the expectation of record under the personal mark; the release-day guard or the held-before line;
 * when it was saved and its lead before the close; part 1's panel exactly as the read gives it, under the line saying
 * whether the note recorded it or it was recomputed (no panel when the set check fails: the set line says why); the set
 * line and the snapshots held then; later expectations listed apart, never of record. Without an expectation: the
 * missed line with the window's close, or the round's state line. */
export function yoursLines(entry: RoundEntry, now: Date): Part[] {
  const read = entry.read;
  const record = read.expectation_of_record;
  if (record === null) {
    return [read.missed && read.round !== null
      ? line("missed", `${MISSED}, ${scheduledStamp(read.round.window_close)}`) : line("state", stateLine(read, now))];
  }
  const held = record.held_when_saved;
  const guard = earlyReleaseLine(read) ?? (record.held_before_saved ? HELD_BEFORE : null);
  const shown: Part[] = held.shown === null ? []
    : [{ kind: "panel", key: "panel", label: shownFromLine(held), lines: heldPanelLines(held.shown, "saved") }];
  return [
    own("expectation", record.expectation),
    ...(guard === null ? [] : [line("guard", guard)]),
    line("saved", savedAtLine(record.saved_at)),
    line("lead", leadLine(read) ?? ""),
    ...shown,
    line("set", setLine(read) ?? ""),
    ...(held.shown === null ? [] : [line("snapshots", heldSnapshotsLine(held))]),
    ...read.later_expectations.flatMap((one) => [
      line("later", changedBeforeLine(one.saved_at)),
      own("later-words", one.expectation)]),
  ];
}

/** States whose sentence is about the figure; the others are about the window or the thread, which the other cells
 * say, so the figure's own sentence is shown for them. */
const FIGURE_STATES: RoundState[] = ["postponed", "already_held", "waiting", "behind", "no_value", "withheld",
  "not_held"];

/** Q2, "Published · retrieved here": the figure card (the first value held, its change with the loaded-after mark,
 * the range and the revisions); the day EIA's history file states, or that the publication time is not known; and
 * when the week was first held here, possession and not publication, with how long after the scheduled time your
 * refresh was, then, when a later snapshot first held the number (after EIA's null, or a value withheld), that time
 * under its own name: the round page's lanes (laneRows, laneGaps), a time not recorded said as such. Without a
 * figure: the waiting sentence and the refresh command where it is due (refresh_due), else the state's sentence or
 * the figure's own. */
export function arrivedLines(entry: RoundEntry, now: Date): Part[] {
  const read = entry.read;
  const card = figureCard(read);
  if (card === null) {
    // R10: the refresh command where the server says it is due: a round waiting for its figure, or one closed in words
    // only that would be (its thread does not change what brings the figure), with the waiting sentence before it.
    if (entry.refresh_due) {
      const series = (ROUND_ID.exec(read.round_id) as RegExpExecArray)[1];
      return [line("state", NOT_HELD_YET), { kind: "command", key: "command", text: roundRefreshCommand(series) }];
    }
    return [line("state", FIGURE_STATES.includes(read.state) ? stateLine(read, now) : read.figure.problem ?? "")];
  }
  const marks = loadedAfterMarks(read);
  const range = rangeLoadedAfterLine(read);
  const times = [...laneRows(read, now), ...laneGaps(read)];
  const held = times.find((row) => row.key === "first-held");
  const value = times.find((row) => row.key === "first-value");
  // One snapshot first held the week and its number: one time. Otherwise each time under its own name (A28).
  const retrieved = (row: TimeRow) => `${LANE_NAMES.retrieved}${value === undefined ? ""
    : `, ${row.label.toLowerCase()}`}: ${row.value}${row.note === null ? "" : ` · ${row.note}`}`;
  return [
    line("value", `${card.value} thousand barrels`),
    line("change", card.change + (marks.change ?? "")),
    ...(card.range === null ? [] : [line("range", card.range)]),
    ...(range === null ? [] : [line("range-loaded-after", range)]),
    ...(marks.withheld === null ? [] : [line("loaded-after-withheld", marks.withheld)]),
    ...card.revisions.map((text) => line("revision", text)),
    ...(card.newest === null ? [] : [line("newest", card.newest)]),
    line("published", read.publication === null ? PUBLICATION
      : `${LANE_NAMES.published}: ${dateOnly(read.publication.date)}`),
    ...(held === undefined ? [] : [line("retrieved", retrieved(held))]),
    ...(value === undefined ? [] : [line("retrieved-value", retrieved(value))]),
  ];
}

const either = (words: string[]) => `${words.slice(0, -1).join(", ")} or ${words.at(-1)}`;
/** The waiting lines (Q3 without a verdict). */
export const WAIT_CLOSE = `${STAGE_TAG.waiting_for_verdict}: close the round on its page with `
  + `${either(VERDICT_WORDS.map((word) => VERDICT_TEXT[word]))}, and your words.`;
/** How a verdict can still be recorded on a closed round. */
export const REOPEN_TO_JUDGE = "To record a verdict, add a note on the round's page (it opens the round again), then "
  + "close it with your verdict.";
export const WAIT_REOPEN = `The figure is held now. ${REOPEN_TO_JUDGE}`;
export const WAIT_FIGURE = "Nothing to judge yet: no figure for this week is held here.";

/** What is left for a round without a verdict: close it, or reopen it then close it; Can't judge for EIA's null, with
 * how to reopen a closed round; a figure; or nothing to judge. Nothing while its window is open or it is planned. */
function waitingLines(entry: RoundEntry): string[] {
  const read = entry.read;
  const closed = read.thread.state === "closed";
  if (entry.stage === "waiting_for_verdict") {
    if (read.verdict_terms.against?.value_state === "no_value") {
      return closed ? [VERDICT_NULL_HINT, REOPEN_TO_JUDGE] : [VERDICT_NULL_HINT];
    }
    return [closed ? WAIT_REOPEN : WAIT_CLOSE];
  }
  if (entry.stage === "waiting_for_figure") return [WAIT_FIGURE];
  return entry.stage === "missed" || entry.stage === "nothing_to_judge" ? [STAGE_TAG.nothing_to_judge] : [];
}

/** Q3, "Your verdict": the verdict of record (its word, your closing's words under the personal mark, what it was
 * judged against and what was held after it) with later verdicts listed apart; without one, the waiting line and each
 * closing's line with its words. Nothing counts the words. */
export function verdictCell(entry: RoundEntry): Part[] {
  const read = entry.read;
  const closings = read.thread.records.filter((one) => one.record_kind === "closing");
  const lines = verdictLines(read);
  if (lines !== null) {
    const words = closings.find((one) => one.note_id === read.verdict_of_record?.closing_id);
    const later = read.later_verdicts
      .flatMap((one) => closings.filter((closing) => closing.note_id === one.closing_id));
    return [line("verdict", lines.record), ...(words === undefined ? [] : [own("closing-words", words.text)]),
      line("basis", lines.basis), ...lines.after.map((text) => line("after", text)),
      ...later.map((one) => line("later-verdict", closingLine(read, one) ?? ""))];
  }
  return [...waitingLines(entry).map((text) => line("waiting", text)),
    ...closings.flatMap((one) => [line("closing", closingLine(read, one) ?? ""), own("closing-words", one.text)])];
}

// ---------------------------------------------------------------- expectations in notes

export const NO_NOTE_CALLS = "No expectation is saved in a note yet.";
export const NOTE_CLOSING = "Closed in your words; note closings carry no verdict.";
export const NOTE_CLOSING_UNKNOWN = "Whether it was closed cannot be read here: your follow-ups could not be read on "
  + "this machine.";
export const NOTE_OPEN = "Not closed yet.";
const NOTE_SOURCE_NAMES: Record<NoteSource, string> = { follow_ups: "Follow-ups", copper: "Copper notes",
  event_follow_ups: "Event follow-ups" };

/** Above the notes: each ledger that cannot be read, with its sentence; "none saved" only when every ledger was read
 * and none holds a call. */
export function noteSourceLines(view: RecordView): string[] {
  const problems = view.notes.sources.filter((one) => one.state !== "ready")
    .map((one) => `${NOTE_SOURCE_NAMES[one.source]} · ${one.problem}`);
  return problems.length === 0 && view.notes.items.length === 0 ? [NO_NOTE_CALLS] : problems;
}

/** One note call: its ledger and subject, the expectation under the personal mark, when it was saved, its check-by
 * day, the version it was saved on, its own since-saved lines, and its closing's words (a note closing carries no
 * verdict) or that it is not closed. A copper note's closing is in the follow-ups ledger: while that ledger cannot be
 * read, whether it was closed is not known, never "not closed" (R10). */
export function noteLines(note: NoteCall, sources: NoteSourceState[]): Part[] {
  const followUps = sources.find((one) => one.source === "follow_ups")?.state === "ready";
  // savedOnLine reads the note's saved_on only: an entry note's "version n of m" as its record names them.
  const savedOn = note.source === "follow_ups" ? savedOnLine({ saved_on: note.saved_on } as unknown as NoteRecord)
    : recordVersionLine("note", note.saved_on.version ?? 0);
  const closing = note.closing;
  return [
    line("subject", `${NOTE_SOURCE_NAMES[note.source]} · ${note.subject.title ?? note.subject.id}`),
    own("expectation", note.expectation),
    line("saved", savedAtLine(note.saved_at)),
    line("check-by", note.check_by === null ? dueLabel({ due: "undated", check_by: null })
      : `Check by ${note.check_by}`),
    line("saved-on", savedOn),
    ...note.since.map((text) => line("since", text)),
    ...(closing !== null
      ? [line("closing", NOTE_CLOSING), line("closed", savedAtLine(closing.saved_at)),
        own("closing-words", closing.text)]
      : [line("closing", note.source === "copper" && !followUps ? NOTE_CLOSING_UNKNOWN : NOTE_OPEN)]),
  ];
}

// ---------------------------------------------------------------- the pilot, apart

export const SHOWCASE_APART = "Read only · never in research scores, and never in your counts above";
const PILOT_STATE_TAG: Record<PilotState, string> = { scheduled: "Scheduled",
  open: "Open: its freeze window is on this New York date", missed: STAGE_TAG.missed,
  pending: "Frozen, not assessed yet",
  assessed: "Assessed", nonconforming: "Frozen, outside the protocol: not in the summary", not_held: STATE_TAG.not_held,
  not_started: "Not started", before_start: "Before the pilot's start" };
const labelText = (label: string | null) => (label === null ? "none" : VERDICT_LABEL[label as DossierVerdict]);

/** One statement of the FOMC pilot: its day, its state, the definition's note and the ledger's reason (an open day's
 * reason is said by its state), and a frozen case with its freeze time, directions and the engine's labels. */
export function pilotLines(row: PilotRow): Part[] {
  const { primary, secondary } = row.labels;
  return [
    line("date", dateOnly(row.date)),
    line("state", PILOT_STATE_TAG[row.state]),
    ...(row.note === null ? [] : [line("note", row.note)]),
    ...(row.reason === null || row.state === "open" ? [] : [line("reason", row.reason)]),
    ...(row.case === null || row.frozen_at === null ? []
      : [line("case", `Case ${row.case}, frozen ${utcStamp(row.frozen_at)}`)]),
    ...(row.directions === null ? [] : [line("directions", `Directions: ${Object.entries(row.directions)
      .map(([id, way]) => `${id} ${way ?? "not stated"}`).join(" · ")}`)]),
    ...(primary === null && secondary === null ? []
      : [line("labels", `The engine's labels: ${labelText(primary)} (primary) · ${labelText(secondary)} (secondary)`)]),
  ];
}
