// One round of the EIA weekly expectation trial (second_order/fuels_round_view.py, fuels-round-view-0.4), the rounds
// group the desk and fuels views carry and the page's two writes (second_order/fuels_round_api.py); its words and times
// are in roundText.ts, and the read's parts about what was held and judged in roundHeld.ts. Records are read under both
// versions of the round ledger (release-note-0.1 and 0.2). The reply is read fail-closed, as the follow-up page's is (followUp.ts): the reader refuses the
// whole reply, naming the place and rule and never the value. A save is one POST; a lost reply is settled from the
// round ledger (GET /api/watch/rounds/after), never by sending again. Reading requests nothing but the one GET: no
// provider, no model, no crack or barrel figure.
import type { Loaded } from "./api.ts";
import { accountBinding } from "./admin/adminApi.ts";
import { equal, ofPlain, type Rat } from "./copperNumbers.ts";
import type { SaveResult } from "./desk.ts";
import {
  basisEvidenceOf, changeOf, earlyReleaseOf, evidenceOf, heldWhenSavedOf, rangeOf, same, verdictOf, verdictsOf,
  type EarlyRelease, type Evidence, type HeldWhenSaved, type Shown, type Verdict, type VerdictBrief,
  type VerdictOfRecord, type VerdictTerms, type VerdictWord,
} from "./roundHeld.ts";
export type { Against, Evidence, HeldWhenSaved, Shown, Verdict, VerdictBrief, VerdictOfRecord, VerdictTerms,
  VerdictWord } from "./roundHeld.ts";
import { serverTrim } from "./serverText.ts";

export const ROUND_VIEW_VERSION = "fuels-round-view-0.4";
const SETTLE_VERSION = "round-settle-0.1";
/** The round ledger's versions, oldest first: 0.2 is written now; 0.1 records saved before it still read. */
export const RECORD_VERSIONS = ["release-note-0.1", "release-note-0.2"] as const;
/** The follow-up routes' write header, which the round routes take as they are (desk.ts FOLLOW_UP_HEADER). */
export const ROUND_HEADER = "X-Second-Order-Follow-Up";
export const ROUND_ID = /^eia-weekly:([A-Z0-9]+):(\d{4}-\d{2}-\d{2})$/;
export const ROUND_STATES = ["planned", "open", "expectation_recorded", "postponed", "already_held", "waiting",
  "behind", "no_value", "withheld", "figure_held", "not_held", "closed", "not_in_file"] as const;
export const MAX_NOTE = 2000;  // follow_ups.MAX_TEXT
export const MAX_EXPECTATION = 500;
export const MAX_QUESTION = 280;
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";
const NO_REPLY = "No reply arrived from the local server.";
const UNREADABLE = "The reply could not be read as the record that was sent; the saved round notes are checked before "
  + "anything else.";

// ---------------------------------------------------------------- the reply

export type RoundState = (typeof ROUND_STATES)[number];
type Account = { user_id: string; username: string };
type About = { kind: "release"; id: string };
export type DataState = { store: "verified" | "missing" | "changed"; problem: string | null; snapshots_checked: number;
  newest_snapshot_id: string | null; newest_retrieved_at: string | null; latest_week_held: string | null;
  week_held: boolean };
/** What a note was saved against. Under release-note-0.2 it adds the evidence the page showed (the panel and every
 * snapshot id) and the server's digest of it, which the request echoed. */
export type Basis = { trial_sha256: string; round: number; week_ending: string; window_close: string;
  expected_at: string; moves: number; timing: "before" | "after"; data: DataState; shown?: Shown;
  snapshot_ids?: string[]; evidence_sha256?: string };
export type StoredNote = { record_version: string; record_kind: "release_note"; note_id: string;
  parent_note_id: string | null; sequence: number; about: About; account: Account; saved_at: string;
  follows: string | null; text: string; question: string | null; expectation: string | null; check_by: string;
  basis: Basis };
export type StoredClosing = { record_version: string; record_kind: "closing"; note_id: string;
  parent_note_id: string | null; sequence: number; about: About; account: Account; saved_at: string;
  closes: { ledger: "rounds"; note_id: string }; text: string; verdict?: Verdict | null };
export type RoundRecord = StoredNote | StoredClosing;
export type ThreadRecord = (StoredNote & { held_before_saved: boolean }) | StoredClosing;
/** Where a snapshot was read from: null for EIA's API; for EIA's history file (`fuels refresh --weekly-only --series ID
 * --history-file`), the file's address, SHA-256, the server's Last-Modified and the release date the file states. */
export type FileSource = { kind: "history_file"; url: string; sha256: string; last_modified: string | null;
  release_date: string | null };
export type Seen = { snapshot_id: string; retrieved_at: string | null; value: string | null;
  source: FileSource | null };
/** The earliest snapshot listing the week, with its entry's state under the current weekly source record: only an
 * entry that verifies gives its number ("value") or EIA's null ("no_value"); from any other the value is not sent
 * ("withheld") and `problem` says why. */
export type FirstHeld = { snapshot_id: string; retrieved_at: string | null;
  state: "verified" | "refused" | "terms_changed"; problem: string | null;
  value_state: "value" | "no_value" | "withheld"; value: string | null; source: FileSource | null };
/** A later snapshot whose value differs from the one shown just before it (`from`; null for EIA's null). */
export type Revision = { snapshot_id: string; retrieved_at: string | null; from: string | null; value: string | null;
  source: FileSource | null };
export type Range = { state: "computed" | "unavailable"; problem: string | null;
  weeks: { year: number; target: string; week: string; held: boolean; value: string | null }[];
  low: string | null; high: string | null; position: "below" | "within" | "above" | null };
export type Figure = { state: "value" | "no_value" | "withheld" | "not_held"; problem: string | null;
  first_held: FirstHeld | null; first_value: Seen | null; previous: { week: string; value: string | null } | null;
  change: { value: string; word: "build" | "draw" | null } | null; change_problem: string | null; range: Range | null;
  revisions: Revision[];
  newest_without_week: { snapshot_id: string; retrieved_at: string | null; source: FileSource | null } | null;
  /** The first verified snapshot holding EIA's null, in state no_value only. */
  first_null: { snapshot_id: string; retrieved_at: string | null } | null };
export type Schedule = { round: number; series_id: string; week_ending: string; scheduled: string;
  scheduled_utc: string; moves: { to: string; to_utc: string; reason: string; recorded_on: string }[];
  window_close: string; expected_at: string; not_held: { reason: string; recorded_on: string } | null;
  note: string | null };
export type RoundView = {
  view_version: string; provider_called: false; synthetic?: true; round_id: string;
  trial: { state: "ready" | "unreadable"; problem: string | null; status: "proposed" | "approved" | null;
    sha256: string | null; schedule_source: { title: string; url: string; read_on: string | null } | null };
  schedule_file: "trial" | "standing" | null;
  in_file: boolean; round: Schedule | null; state: RoundState; postponed: boolean; missed: boolean;
  ledger: { state: "valid" | "invalid"; problem: string | null; latest: string | null };
  thread: { state: "open" | "closed" | null; latest_note_id: string | null; records: ThreadRecord[] };
  expectation_of_record: { note_id: string; expectation: string; saved_at: string; lead_seconds: number; basis: Basis;
    held_before_saved: boolean; held_when_saved: HeldWhenSaved; early_release: EarlyRelease | null } | null;
  later_expectations: { note_id: string; expectation: string; saved_at: string; timing: "before" }[];
  figure: Figure; held_now: DataState;
  /** The evidence before entry, with the digest a note request echoes. */
  before_entry: Evidence;
  /** Null, or the release date a history file states when the first value came from it and the round's week is that
   * file's newest week (fuels_round_view._publication); never a time, never inferred. */
  publication: { date: string; source: "history_file" } | null;
  verdict_terms: VerdictTerms; verdict_of_record: VerdictOfRecord | null; later_verdicts: VerdictBrief[] };
export type RoundItem = { id: string; round: number | null; title: string; week_ending: string;
  first_scheduled: string | null; expected_at: string | null; state: RoundState; postponed: boolean; missed: boolean;
  path: string };
export type RoundsGroup = { state: "ready" | "unreadable"; problem: string | null; items: RoundItem[] };

// ---------------------------------------------------------------- the reader

// The fail-closed rules, shared with roundHeld.ts.
class Refused extends Error {}
export type Rec = Record<string, unknown>;
export function need(ok: unknown, where: string, rule: string): asserts ok {
  if (!ok) throw new Refused(`${where}: ${rule}`);
}
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
export const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNullText = (value: unknown): value is string | null => value === null || isText(value);
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 0;
export const isSha = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
export const isDay = (value: unknown): value is string => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(`${value}T00:00:00Z`));
export const isMoment = (value: unknown): value is string => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/.test(value)
  && !Number.isNaN(Date.parse(value));
export const isFriday = (value: unknown): value is string => isDay(value)
  && new Date(`${value}T00:00:00Z`).getUTCDay() === 5;
export const isPlain = (value: unknown): value is string => ofPlain(value) !== null;
export const ms = (iso: string) => Date.parse(iso);

export function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
export function list(value: unknown, where: string): unknown[] {
  need(Array.isArray(value), where, "is not a list");
  return value;
}

const DATA = ["store", "problem", "snapshots_checked", "newest_snapshot_id", "newest_retrieved_at", "latest_week_held",
  "week_held"];
function dataOf(value: unknown, where: string): DataState {
  const data = rec(value, DATA, where);
  need(["verified", "missing", "changed"].includes(data.store as string)
    && (data.store === "verified" ? data.problem === null : isText(data.problem)), `${where}.store`,
  "is not a store state with its sentence only when it does not verify");
  need(isCount(data.snapshots_checked) && (data.newest_snapshot_id === null || isSha(data.newest_snapshot_id))
    && (data.newest_retrieved_at === null || isMoment(data.newest_retrieved_at))
    && (data.latest_week_held === null || isDay(data.latest_week_held)) && typeof data.week_held === "boolean", where,
  "does not say what the snapshots held");
  need(data.store === "verified" || (data.snapshots_checked === 0 && !data.week_held), where,
    "counts snapshots of a store that does not verify");
  return data as unknown as DataState;
}

const BASIS = ["trial_sha256", "round", "week_ending", "window_close", "expected_at", "moves", "timing", "data"];
const EVIDENCE = ["shown", "snapshot_ids", "evidence_sha256"];
function basisOf(value: unknown, week: string, version: string, where: string): Basis {
  const basis = rec(value, version === RECORD_VERSIONS[0] ? BASIS : [...BASIS, ...EVIDENCE], where);
  need(isSha(basis.trial_sha256) && isCount(basis.round) && basis.week_ending === week && isMoment(basis.window_close)
    && isMoment(basis.expected_at) && isCount(basis.moves) && (basis.timing === "before" || basis.timing === "after"),
  where, "does not bind the round as it stood at saving");
  dataOf(basis.data, `${where}.data`);
  if (version !== RECORD_VERSIONS[0]) basisEvidenceOf(basis, where);
  return basis as unknown as Basis;
}

const COMMON = ["record_version", "record_kind", "note_id", "parent_note_id", "sequence", "about", "account",
  "saved_at"];
const NOTE = [...COMMON, "follows", "text", "question", "expectation", "check_by", "basis"];

/** A record of the round ledger as fuels_round_notes writes it, under its own version: a release-note-0.2 note adds
 * the evidence to its basis, and a 0.2 closing its verdict (null for words only). In the round's read a note also
 * says whether a snapshot retrieved before it held the week (`held`). */
function recordOf(value: unknown, where: string, held: boolean): RoundRecord {
  need(isRec(value) && (value.record_kind === "release_note" || value.record_kind === "closing"),
    `${where}.record_kind`, "is not a release note or a closing");
  need(RECORD_VERSIONS.includes(value.record_version as typeof RECORD_VERSIONS[number]), `${where}.record_version`,
    "is not a version this page reads");
  const note = value.record_kind === "release_note";
  const older = value.record_version === RECORD_VERSIONS[0];
  const found = rec(value, note ? [...NOTE, ...(held ? ["held_before_saved"] : [])]
    : [...COMMON, "closes", "text", ...(older ? [] : ["verdict"])], where);
  need(isSha(found.note_id) && isCount(found.sequence)
    && (found.parent_note_id === null || isSha(found.parent_note_id)), where, "does not name its record");
  const about = rec(found.about, ["kind", "id"], `${where}.about`);
  need(about.kind === "release" && typeof about.id === "string" && ROUND_ID.test(about.id), `${where}.about`,
    "is not a round");
  const account = rec(found.account, ["user_id", "username"], `${where}.account`);
  need(isText(account.user_id) && isText(account.username) && isMoment(found.saved_at) && isText(found.text), where,
    "does not hold its account, saving time and words");
  if (!note) {
    const closes = rec(found.closes, ["ledger", "note_id"], `${where}.closes`);
    need(closes.ledger === "rounds" && isSha(closes.note_id), `${where}.closes`, "is not a note of the round ledger");
    if (!older) verdictOf(found.verdict, `${where}.verdict`);
    return found as unknown as StoredClosing;
  }
  need((found.follows === null || isSha(found.follows)) && isNullText(found.question)
    && isNullText(found.expectation) && isDay(found.check_by), where,
  "does not hold its follows, question, expectation and date");
  need(!held || typeof found.held_before_saved === "boolean", `${where}.held_before_saved`, "is not true or false");
  basisOf(found.basis, (ROUND_ID.exec(about.id as string) as RegExpExecArray)[2], found.record_version as string,
    `${where}.basis`);
  return found as unknown as StoredNote;
}

function scheduleOf(value: unknown, id: string): Schedule {
  const round = rec(value, ["round", "series_id", "week_ending", "scheduled", "scheduled_utc", "moves", "window_close",
    "expected_at", "not_held", "note"], "round");
  const [, series, week] = ROUND_ID.exec(id) as RegExpExecArray;
  need(isCount(round.round) && round.round >= 1 && round.series_id === series && round.week_ending === week,
    "round", "is not the round that was asked for");
  need(isMoment(round.scheduled) && isMoment(round.scheduled_utc) && ms(round.scheduled) === ms(round.scheduled_utc),
    "round.scheduled", "is not one instant written and in UTC");
  const moves = list(round.moves, "round.moves").map((one, at) => {
    const move = rec(one, ["to", "to_utc", "reason", "recorded_on"], `round.moves[${at}]`);
    need(isMoment(move.to) && isMoment(move.to_utc) && ms(move.to) === ms(move.to_utc) && isText(move.reason)
      && isDay(move.recorded_on), `round.moves[${at}]`, "is not a move with its reason");
    return move.to as string;
  });
  need(isMoment(round.window_close)
    && ms(round.window_close) === Math.min(ms(round.scheduled as string), ...moves.map(ms)), "round.window_close",
  "is not the earliest time the release was scheduled for");
  need(isMoment(round.expected_at) && ms(round.expected_at) === ms(moves.at(-1) ?? round.scheduled as string),
    "round.expected_at", "is not the last move's time, or the scheduled time");
  if (round.not_held !== null) {
    const held = rec(round.not_held, ["reason", "recorded_on"], "round.not_held");
    need(isText(held.reason) && isDay(held.recorded_on), "round.not_held", "is not a reason with its day");
  }
  need(isNullText(round.note), "round.note", "is not a note");
  return round as unknown as Schedule;
}

const HISTORY_FILE_URL = /^https:\/\/www\.eia\.gov\/dnav\/pet\/hist_xls\/[A-Z0-9_]+w\.xls$/;
/** A snapshot's source: null (EIA's API) or EIA's history file, its address on EIA's site, its SHA-256, and a
 * Last-Modified and a release day each null or given. */
function sourceOf(value: unknown, where: string): FileSource | null {
  if (value === null) return null;
  const source = rec(value, ["kind", "url", "sha256", "last_modified", "release_date"], where);
  need(source.kind === "history_file" && typeof source.url === "string" && HISTORY_FILE_URL.test(source.url)
    && isSha(source.sha256) && isNullText(source.last_modified)
    && (source.release_date === null || isDay(source.release_date)), where, "is not EIA's history file");
  return source as unknown as FileSource;
}

function seenOf(value: unknown, where: string): Seen {
  const seen = rec(value, ["snapshot_id", "retrieved_at", "value", "source"], where);
  need(isSha(seen.snapshot_id) && (seen.retrieved_at === null || isMoment(seen.retrieved_at))
    && (seen.value === null || isPlain(seen.value)), where, "is not a snapshot's figure for the week");
  sourceOf(seen.source, where);
  return seen as unknown as Seen;
}

const ENTRY_STATES = ["verified", "refused", "terms_changed"];
const VALUE_STATES = ["value", "no_value", "withheld"];
function firstHeldOf(value: unknown): FirstHeld {
  const where = "figure.first_held";
  const held = rec(value, ["snapshot_id", "retrieved_at", "state", "problem", "value_state", "value", "source"], where);
  sourceOf(held.source, where);
  need(isSha(held.snapshot_id) && (held.retrieved_at === null || isMoment(held.retrieved_at))
    && ENTRY_STATES.includes(held.state as string) && VALUE_STATES.includes(held.value_state as string), where,
  "is not a snapshot with its entry's state and its value's");
  // Only an entry that verifies under the current source record gives its number or EIA's null; from any other the
  // value is withheld, with the weekly view's reason, and never sent (spec 6, A29).
  need(held.value_state === "withheld" ? held.state !== "verified" && isText(held.problem)
    : held.state === "verified" && held.problem === null, where,
  "withholds a value from an entry that verifies, or shows one from an entry that does not");
  need(held.value_state === "value" ? isPlain(held.value) : held.value === null, where,
    "carries a value its value state does not show");
  return held as unknown as FirstHeld;
}

function revisionOf(value: unknown, where: string): Revision {
  const one = rec(value, ["snapshot_id", "retrieved_at", "from", "value", "source"], where);
  sourceOf(one.source, where);
  need(isSha(one.snapshot_id) && (one.retrieved_at === null || isMoment(one.retrieved_at))
    && (one.from === null || isPlain(one.from)) && (one.value === null || isPlain(one.value)), where,
  "is not a snapshot's revision of the week");
  return one as unknown as Revision;
}

/** Whether two values of the week are the same: both EIA's null, or equal numbers. */
const sameValue = (a: string | null, b: string | null) => (a === null || b === null ? a === b
  : equal(ofPlain(a) as Rat, ofPlain(b) as Rat));

/** Revisions follow the values in order (spec 6, A30): each from the value shown just before it (the first value held,
 * then the previous revision's) to another, in the order the snapshots were retrieved. */
function revisionsFollow(revisions: Revision[], first: Seen): void {
  let shown = first.value;
  let after = first.retrieved_at;
  for (const one of revisions) {
    need(sameValue(one.from, shown) && !sameValue(one.value, one.from)
      && (after === null || one.retrieved_at === null || ms(after) <= ms(one.retrieved_at)), "figure.revisions",
    "do not follow the values in order, each from the value shown before it to another");
    shown = one.value;
    after = one.retrieved_at ?? after;
  }
}

function figureOf(value: unknown, week: string): Figure {
  const figure = rec(value, ["state", "problem", "first_held", "first_value", "previous", "change", "change_problem",
    "range", "revisions", "newest_without_week", "first_null"], "figure");
  need(["value", "no_value", "withheld", "not_held"].includes(figure.state as string), "figure.state",
    "is not a figure state");
  const firstHeld = figure.first_held === null ? null : firstHeldOf(figure.first_held);
  const firstValue = figure.first_value === null ? null : seenOf(figure.first_value, "figure.first_value");
  const revisions = list(figure.revisions, "figure.revisions")
    .map((one, at) => revisionOf(one, `figure.revisions[${at}]`));
  if (figure.newest_without_week !== null) {
    const newest = rec(figure.newest_without_week, ["snapshot_id", "retrieved_at", "source"],
      "figure.newest_without_week");
    sourceOf(newest.source, "figure.newest_without_week");
    need(isSha(newest.snapshot_id) && (newest.retrieved_at === null || isMoment(newest.retrieved_at)),
      "figure.newest_without_week", "is not a snapshot");
  }
  if (figure.first_null !== null) {
    const first = rec(figure.first_null, ["snapshot_id", "retrieved_at"], "figure.first_null");
    need(figure.state === "no_value" && isSha(first.snapshot_id)
      && (first.retrieved_at === null || isMoment(first.retrieved_at)), "figure.first_null",
    "is not the first verified snapshot holding EIA's null");
  }
  need(figure.state !== "no_value" || figure.first_null !== null, "figure.first_null",
    "is missing although the week is held with EIA's null");
  if (figure.state !== "value") {
    need(isText(figure.problem) && firstValue === null && figure.previous === null && figure.change === null
      && figure.change_problem === null && figure.range === null && revisions.length === 0, "figure",
    "shows a figure in a state that holds none");
    // A week held keeps its first held time (spec 6): a week held only with a null so far, with EIA's null or a value
    // withheld; a withheld figure, with a value withheld when no snapshot listing the week verifies, or none when the
    // store does not verify or nothing lists the week; a week not held, none (fuels_round_view._figure).
    const kind = firstHeld === null ? null : firstHeld.value_state;
    need(figure.state === "no_value" ? kind === "no_value" || kind === "withheld"
      : figure.state === "withheld" ? kind === null || kind === "withheld" : kind === null, "figure",
    "does not say when the week was first held, as its state requires");
    return figure as unknown as Figure;
  }
  need(figure.problem === null && firstHeld !== null && firstValue !== null && firstValue.value !== null, "figure",
    "is held with a value without its first held and first value");
  // The first value is the earliest snapshot whose entry verifies under the current source record and holds a number.
  // A first held showing a value is that snapshot; one with EIA's null or a value withheld is an earlier one.
  need(firstHeld.value_state === "value" ? firstHeld.snapshot_id === firstValue.snapshot_id
    && firstHeld.retrieved_at === firstValue.retrieved_at && firstHeld.value === firstValue.value
    : firstHeld.snapshot_id !== firstValue.snapshot_id && (firstHeld.retrieved_at === null
      || firstValue.retrieved_at === null || ms(firstHeld.retrieved_at) <= ms(firstValue.retrieved_at)), "figure",
  "is held with a first held that is not the first value's own snapshot, or one after it");
  const first = ofPlain(firstValue.value) as Rat;
  changeOf(figure.previous, figure.change, figure.change_problem, first, week, "figure");
  if (figure.range !== null) rangeOf(figure.range, first, "figure.range");
  revisionsFollow(revisions, firstValue);
  return figure as unknown as Figure;
}

function threadOf(value: unknown, id: string, ledger: Rec): RoundView["thread"] {
  const thread = rec(value, ["state", "latest_note_id", "records"], "thread");
  const records = list(thread.records, "thread.records").map((one, at) => recordOf(one, `thread.records[${at}]`, true));
  records.forEach((one, at) => need(one.about.id === id && (at === 0 || one.sequence > records[at - 1].sequence),
    `thread.records[${at}]`, "is not this round's, in the order it was saved"));
  need(ledger.state === "valid" || records.length === 0, "thread.records", "are listed while the ledger is invalid");
  const notes = records.filter((one) => one.record_kind === "release_note");
  const last = records.at(-1);
  need(notes.length === 0 ? thread.state === null && thread.latest_note_id === null
    : thread.latest_note_id === notes.at(-1)!.note_id
      && thread.state === (last?.record_kind === "closing" ? "closed" : "open"), "thread",
  "does not follow from its records");
  return thread as unknown as RoundView["thread"];
}

function expectationsOf(view: Rec, records: ThreadRecord[], figure: Figure): void {
  const notes = records.filter((one): one is StoredNote & { held_before_saved: boolean } =>
    one.record_kind === "release_note" && one.expectation !== null);
  // An expectation is saved only before the window's close while no verified snapshot holds the week, and never while
  // the store does not verify (fuels_round_notes.save_note); a store that is missing holds no week (A14).
  notes.forEach((note) => need(note.basis.timing === "before" && !note.basis.data.week_held
    && note.basis.data.store !== "changed", `thread.records[${records.indexOf(note)}].basis`,
  "holds an expectation that was not saved before the close with the week not held"));
  const first = notes[0];
  if (view.expectation_of_record === null) {
    need(first === undefined, "expectation_of_record", "is missing although an expectation is saved");
  } else {
    const record = rec(view.expectation_of_record, ["note_id", "expectation", "saved_at", "lead_seconds", "basis",
      "held_before_saved", "held_when_saved", "early_release"], "expectation_of_record");
    need(first !== undefined && record.note_id === first.note_id && record.expectation === first.expectation
      && record.saved_at === first.saved_at && record.held_before_saved === first.held_before_saved
      && same(record.basis, first.basis), "expectation_of_record", "is not the first note with an expectation");
    heldWhenSavedOf(record.held_when_saved, first, figure);
    earlyReleaseOf(record.early_release, view.publication as { date: string } | null, first);
    // Whole seconds, as the server truncates them (a save in the last second before the close is 0 seconds ahead); a
    // time is read here to the millisecond, so within one second.
    need(typeof record.lead_seconds === "number" && Number.isInteger(record.lead_seconds) && record.lead_seconds >= 0,
      "expectation_of_record.lead_seconds", "is not a whole number of seconds before the window's close");
    need(Math.abs(record.lead_seconds as number - (ms(first.basis.window_close) - ms(first.saved_at)) / 1000) < 1,
      "expectation_of_record.lead_seconds", "is not the time from its saving to the window's close");
  }
  const later = list(view.later_expectations, "later_expectations");
  need(later.length === Math.max(0, notes.length - 1) && later.every((one, at) => {
    const note = notes[at + 1];
    return isRec(one) && Object.keys(one).length === 4 && one.note_id === note.note_id
      && one.expectation === note.expectation && one.saved_at === note.saved_at && one.timing === "before"
      && note.basis.timing === "before";
  }), "later_expectations", "are not the later notes with an expectation, in order");
}

const TOP = ["view_version", "provider_called", "round_id", "trial", "schedule_file", "in_file", "round", "state",
  "postponed", "missed", "ledger", "thread", "expectation_of_record", "later_expectations", "figure", "held_now",
  "before_entry", "publication", "verdict_terms", "verdict_of_record", "later_verdicts"];
/** States that hold no figure value, and those in which the window has not closed. */
const WAITING_STATES = ["open", "expectation_recorded", "postponed", "waiting", "behind"];

/** Why a served round cannot be read, naming the place and rule (never a value), or null when it can. `roundId` is
 * the round that was asked for. */
export function roundRefusal(body: unknown, roundId: string): string | null {
  try {
    need(isRec(body), "reply", "does not have exactly the expected fields");
    const synthetic = Object.hasOwn(body, "synthetic");
    need(!synthetic || body.synthetic === true, "synthetic", "is present but not true");
    const found = rec(synthetic ? Object.fromEntries(Object.entries(body).filter(([key]) => key !== "synthetic"))
      : body, TOP, "reply");
    need(found.view_version === ROUND_VIEW_VERSION, "view_version", "is not the version this page reads");
    need(found.provider_called === false, "provider_called", "is not false");
    if (found.publication !== null) {
      const publication = rec(found.publication, ["date", "source"], "publication");
      need(isDay(publication.date) && publication.source === "history_file", "publication",
        "is not a release date a history file states");
    }
    need(found.round_id === roundId && ROUND_ID.test(roundId), "round_id", "is not the round that was asked for");
    const trial = rec(found.trial, ["state", "problem", "status", "sha256", "schedule_source"], "trial");
    if (trial.state === "ready") {
      const source = rec(trial.schedule_source, ["title", "url", "read_on"], "trial.schedule_source");
      need(trial.problem === null && (trial.status === "proposed" || trial.status === "approved")
        && isSha(trial.sha256) && isText(source.title) && isText(source.url)
        && (source.read_on === null || isDay(source.read_on)), "trial", "is not a read trial file with its source");
    } else {
      need(trial.state === "unreadable" && isText(trial.problem) && trial.status === null && trial.sha256 === null
        && trial.schedule_source === null, "trial", "is not a trial file that cannot be read, with its sentence");
    }
    need(found.schedule_file === "trial" || found.schedule_file === "standing" || found.schedule_file === null,
      "schedule_file", "is not trial, standing or null");
    need((found.schedule_file === null) === (found.round === null), "schedule_file",
      "is not null exactly when the round is null");
    need(typeof found.in_file === "boolean" && found.in_file === (found.round !== null), "in_file",
      "does not follow from the round");
    const round = found.round === null ? null : scheduleOf(found.round, roundId);
    need(ROUND_STATES.includes(found.state as RoundState), "state", "is not a round state");
    const state = found.state as RoundState;
    const ledger = rec(found.ledger, ["state", "problem", "latest"], "ledger");
    need(ledger.state === "valid" ? ledger.problem === null && (ledger.latest === null || isSha(ledger.latest))
      : ledger.state === "invalid" && isText(ledger.problem) && ledger.latest === null, "ledger",
    "is not a ledger state with its problem and latest id");
    const thread = threadOf(found.thread, roundId, ledger);
    const week = (ROUND_ID.exec(roundId) as RegExpExecArray)[2];
    const figure = figureOf(found.figure, week);
    // A publication date is only ever the release date stated by the history file the first value came from.
    need(found.publication === null || (found.publication as Rec).date === figure.first_value?.source?.release_date,
      "publication", "is not the release date of the first value's history file");
    expectationsOf(found, thread.records, figure);
    const held = dataOf(found.held_now, "held_now");
    evidenceOf(found.before_entry, held);
    verdictsOf(found, thread.records, figure, week);
    need(typeof found.postponed === "boolean" && (!found.postponed || (round !== null
      && round.moves.some((move) => ms(move.to) > ms(round.scheduled)))), "postponed",
    "does not follow from the round's moves");
    need(typeof found.missed === "boolean" && (!found.missed || (round !== null && found.expectation_of_record === null)),
      "missed", "is set on a round with an expectation of record or not in the file");
    // The state follows from the file, the records and the snapshots (fuels_round_view._state).
    need(state === "closed" ? thread.state === "closed" : thread.state !== "closed", "state",
      "does not follow from the thread");
    need(state === "not_in_file" ? round === null : state === "closed" || round !== null, "state",
      "does not follow from the trial file");
    need(state !== "planned" || trial.status === "proposed", "state", "is planned in an approved trial");
    need(state !== "figure_held" || figure.state === "value", "state", "is figure held without a figure value");
    need(state !== "no_value" || figure.state === "no_value", "state", "is no value without a week held with a null");
    need(state !== "withheld" || figure.state === "withheld", "state", "is withheld without the figure's reason");
    need(!WAITING_STATES.includes(state) || (figure.state !== "value" && figure.state !== "no_value"), "state",
      "waits for a figure that is held");
    need(state !== "already_held" || held.week_held, "state", "is already held while no snapshot holds the week");
    need(state !== "open" || found.expectation_of_record === null, "state", "is open with an expectation of record");
    need(state !== "expectation_recorded" || found.expectation_of_record !== null, "state",
      "is recorded without an expectation of record");
    need(state !== "behind" || figure.newest_without_week !== null, "state", "is behind while the newest snapshot holds the week");
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return "reply: is not shaped as expected";
    throw error;
  }
}

/** The round page's address: the id encoded once (its colons too), as the server builds the path. */
export const roundPath = (id: string): string => `/events/watch/${encodeURIComponent(id)}`;

function itemOf(value: unknown, where: string): void {
  const item = rec(value, ["id", "round", "title", "week_ending", "first_scheduled", "expected_at", "state",
    "postponed", "missed", "path"], where);
  const id = typeof item.id === "string" ? ROUND_ID.exec(item.id) : null;
  need(id !== null && item.week_ending === id[2] && isText(item.title), where, "does not name a round");
  need(item.round === null ? item.first_scheduled === null && item.expected_at === null
    : isCount(item.round) && item.round >= 1 && isMoment(item.first_scheduled) && isMoment(item.expected_at), where,
  "does not hold its round's times");
  need(ROUND_STATES.includes(item.state as RoundState), `${where}.state`, "is not a round state");
  need(typeof item.postponed === "boolean" && typeof item.missed === "boolean", where, "does not say whether it was "
    + "postponed or missed");
  need(item.path === roundPath(item.id as string), `${where}.path`, "is not the round's page");
}

/** Why a served rounds group (the desk view's follow_ups.rounds, the fuels view's rounds) cannot be read, naming the
 * place and rule, or null when it can. A group that cannot be read lists no round. */
export function roundsGroupRefusal(value: unknown, where: string): string | null {
  try {
    const group = rec(value, ["state", "problem", "items"], where);
    need(group.state === "ready" ? group.problem === null : group.state === "unreadable" && isText(group.problem),
      where, "is not a group state with its sentence only when it cannot be read");
    const items = list(group.items, `${where}.items`);
    need(group.state === "ready" || items.length === 0, `${where}.items`, "lists rounds in a group that cannot be read");
    items.forEach((one, at) => itemOf(one, `${where}.items[${at}]`));
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return `${where}: is not shaped as expected`;
    throw error;
  }
}

const detailOf = (body: unknown): string | null => (isRec(body) && typeof body.detail === "string" ? body.detail
  : null);
const apiPath = (id: string) => `/api/watch/rounds/${encodeURIComponent(id)}`;

/** One GET: the round, shown only after the reader has accepted it. */
export async function fetchRound(id: string, signal?: AbortSignal): Promise<Loaded<RoundView>> {
  let response: Response;
  try {
    response = await fetch(apiPath(id), { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const message = detailOf(body) ?? `Unexpected response (${response.status}).`;
  if (response.status === 404) return { state: "missing", message };
  if (!response.ok) return { state: "error", message };
  const refusal = roundRefusal(body, id);
  return refusal === null ? { state: "ready", data: body as RoundView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}

// ---------------------------------------------------------------- the writes, and settling a lost reply

/** A note's request: the owner's fields and the digest of the evidence the page showed (`before_entry.sha256` of the
 * read it rendered, never one read again in the background). */
export type RoundNoteBody = { parent_note_id: string | null; follows: string | null; text: string;
  question: string | null; expectation: string | null; check_by: string | null; evidence_sha256: string };
/** A closing's request: its three fields and the verdict (null: the owner's words only). */
export type RoundClosingBody = { parent_note_id: string | null; closes: string; text: string;
  verdict: Verdict | null };
export type RoundDraft = { text: string; question: string; expectation: string; checkBy: string };
/** The whole request of a save, as the server stores it: the record to look for when its reply is lost. */
export type RoundSent = { round_id: string; parent_note_id: string | null; text: string } & (
  { record_kind: "release_note"; follows: string | null; question: string | null; expectation: string | null;
    check_by: string | null; evidence_sha256: string }
  | { record_kind: "closing"; closes: string; verdict: Verdict | null });
export type RoundSettled = { state: "saved"; record: RoundRecord } | { state: "not_saved" }
  | { state: "unknown"; message: string };

const orNull = (value: string) => (serverTrim(value) === "" ? null : serverTrim(value));

/** The request for the draft: the ledger's latest record as its parent, following the round's latest note; the
 * expectation only when the field is offered (`withExpectation`); the digest the server gave with the evidence this
 * view showed. The owner's words are trimmed as the server stores them, never changed. */
export const roundNoteBody = (view: RoundView, draft: RoundDraft, withExpectation: boolean): RoundNoteBody => ({
  parent_note_id: view.ledger.latest, follows: view.thread.latest_note_id, text: serverTrim(draft.text),
  question: orNull(draft.question), expectation: withExpectation ? orNull(draft.expectation) : null,
  check_by: orNull(draft.checkBy), evidence_sha256: view.before_entry.sha256 });

export const sentRoundNote = (id: string, body: RoundNoteBody): RoundSent => ({ record_kind: "release_note",
  round_id: id, parent_note_id: body.parent_note_id, follows: body.follows, text: body.text, question: body.question,
  expectation: body.expectation, check_by: body.check_by, evidence_sha256: body.evidence_sha256 });

export const sentRoundClosing = (id: string, body: RoundClosingBody): RoundSent => ({ record_kind: "closing",
  round_id: id, parent_note_id: body.parent_note_id, closes: body.closes, text: body.text, verdict: body.verdict });

/** Whether the evidence changed after a save was tried: a digest was sent (`sentSha256`) and the view's is another.
 * The page marks its panel so until the next save. */
export const evidenceChanged = (sentSha256: string | null, view: RoundView): boolean => sentSha256 !== null
  && view.before_entry.sha256 !== sentSha256;

const asStored = (value: string | null) => (value === null ? null : serverTrim(value));

const sameAgainst = (a: Verdict["against"], b: Verdict["against"]) => a.snapshot_id === b.snapshot_id
  && a.week === b.week && a.value_state === b.value_state && a.value === b.value
  && a.newest_revision_snapshot_id === b.newest_revision_snapshot_id;
/** The same verdict, field by field: both null, or the same word against the same observation. */
const sameVerdict = (a: Verdict | null, b: Verdict | null) => (a === null || b === null ? a === b
  : a.word === b.word && sameAgainst(a.against, b.against));

/** Whether a stored round record is the one that was sent: the parent, the round, the words (as Python's strip()
 * leaves them), and a note's follows, question, expectation, date (the server fills a date left empty) and the
 * evidence digest it echoed, or the note a closing closes and its verdict. A release-note-0.1 record, which holds
 * neither, is never a request sent from this page. The one rule of the 201 reply and of the settle read. */
export function isRoundSent(record: RoundRecord, sent: RoundSent): boolean {
  if (record.parent_note_id !== sent.parent_note_id || record.about.id !== sent.round_id
    || record.text !== serverTrim(sent.text) || record.record_kind !== sent.record_kind) return false;
  if (record.record_kind === "closing") {
    return sent.record_kind === "closing" && record.closes.note_id === sent.closes && record.verdict !== undefined
      && sameVerdict(record.verdict, sent.verdict);
  }
  return sent.record_kind === "release_note" && record.follows === sent.follows
    && record.question === asStored(sent.question) && record.expectation === asStored(sent.expectation)
    && (sent.check_by === null || record.check_by === sent.check_by)
    && record.basis.evidence_sha256 === sent.evidence_sha256;
}

/** One POST with the follow-up header and the account binding. 201 holding the sent record is "saved"; a 409 with
 * exactly {detail, latest} and another 4xx (the two refusals of an expectation among them) are "refused", keeping the
 * owner's words; a 5xx, a lost reply or one that cannot be read as the sent record is "unconfirmed" and is never sent
 * again from here. */
async function post(url: string, body: Rec, sent: RoundSent): Promise<SaveResult> {
  let response: Response;
  try {
    response = await fetch(url, { method: "POST", body: JSON.stringify(body),
      headers: { "Content-Type": "application/json", Accept: "application/json", [ROUND_HEADER]: "1",
                 ...accountBinding() } });
  } catch {
    return { state: "unconfirmed", message: NO_REPLY };
  }
  const payload: unknown = await response.json().catch(() => null);
  const detail = detailOf(payload);
  if (response.status === 409) {
    const latest = isRec(payload) ? payload.latest : undefined;
    return isRec(payload) && Object.keys(payload).length === 2 && detail !== null && (latest === null || isSha(latest))
      ? { state: "refused", status: 409, detail, latest: latest as string | null }
      : { state: "unconfirmed", message: `Unexpected response (${response.status}).` };
  }
  if (response.status >= 400 && response.status < 500) {
    return { state: "refused", status: response.status, detail: detail ?? `Unexpected response (${response.status}).`,
      latest: null };
  }
  if (!response.ok) return { state: "unconfirmed", message: detail ?? `Unexpected response (${response.status}).` };
  try {
    const record = response.status === 201 ? recordOf(rec(payload, ["record"], "reply").record, "record", false) : null;
    if (record !== null && isRoundSent(record, sent)) return { state: "saved", record };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
  }
  return { state: "unconfirmed", message: UNREADABLE };
}

export const saveRoundNote = (id: string, body: RoundNoteBody): Promise<SaveResult> =>
  post(`${apiPath(id)}/notes`, { ...body }, sentRoundNote(id, body));

/** Close the round's open thread at its latest note: the body holds exactly its four fields (the round is in the
 * address), the verdict null for the owner's words only. `body` is the closing control's
 * (components/CloseFollowUp.tsx). */
export function saveRoundClosing(id: string, body: RoundClosingBody): Promise<SaveResult> {
  const exact = { parent_note_id: body.parent_note_id, closes: body.closes, text: body.text, verdict: body.verdict };
  return post(`${apiPath(id)}/closings`, exact, sentRoundClosing(id, exact));
}

/** The closing body with the verdict the owner chose, under the terms the read gave: a word the terms list, against
 * their observation; no word (null) only when the terms list none. Anything else throws: the page never sends it. */
export function closingWithVerdict<T extends object>(body: T, word: VerdictWord | null, terms: VerdictTerms):
  T & { verdict: Verdict | null } {
  if (terms.words.length === 0) {
    if (word !== null) throw new Error("no verdict can be given on these terms");
    return { ...body, verdict: null };
  }
  if (word === null || !terms.words.includes(word) || terms.against === null) {
    throw new Error("the verdict must be one of the words the terms list");
  }
  return { ...body, verdict: { word, against: terms.against } };
}

/** What the round ledger says about a save whose reply was lost, from the one record that follows the sent parent:
 * "saved" when it is the whole sent request; "not_saved" when none follows it or another record does; "unknown" when
 * the read fails, cannot be read here or the ledger cannot be verified. A GET only: never sends again. */
export async function settleRound(sent: RoundSent): Promise<RoundSettled> {
  const url = sent.parent_note_id === null ? "/api/watch/rounds/after"
    : `/api/watch/rounds/after?parent=${encodeURIComponent(sent.parent_note_id)}`;
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: "application/json" } });
  } catch {
    return { state: "unknown", message: NO_REPLY };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) return { state: "unknown", message: detailOf(body) ?? `Unexpected response (${response.status}).` };
  try {
    const found = rec(body, ["view_version", "ledger", "record"], "reply");
    need(found.view_version === SETTLE_VERSION, "view_version", "is not the version this page reads");
    const ledger = rec(found.ledger, ["state", "problem", "latest"], "ledger");
    if (ledger.state !== "valid") {
      need(ledger.state === "invalid" && isText(ledger.problem), "ledger", "is not a ledger state with its problem");
      return { state: "unknown", message: ledger.problem as string };
    }
    if (found.record === null) return { state: "not_saved" };
    const record = recordOf(found.record, "record", false);
    need(record.parent_note_id === sent.parent_note_id, "record.parent_note_id", "is not the parent that was asked");
    return isRoundSent(record, sent) ? { state: "saved", record } : { state: "not_saved" };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
    return { state: "unknown", message: `The saved round notes could not be read by this page (${error.message}).` };
  }
}

// ---------------------------------------------------------------- what the page offers

/** Whether a note can be saved from the page: an approved round of the trial file with a ledger that verifies. */
export const canWrite = (view: RoundView): boolean => view.in_file && view.trial.status === "approved"
  && view.ledger.state === "valid";
/** Whether the expectation field is offered: only while the round is open or recorded (before the window's close,
 * the week not held). */
export const canExpect = (view: RoundView): boolean => canWrite(view)
  && (view.state === "open" || view.state === "expectation_recorded");
/** Whether the closing is offered: only while the round's thread is open. */
export const canCloseRound = (view: RoundView): boolean => view.thread.state === "open" && view.ledger.state === "valid";
