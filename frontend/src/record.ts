// The call record (second_order/record_view.py, call-record-view-0.1): every EIA weekly round with its stage, the five
// counts, the expectations saved in notes, and the FOMC pilot apart. The reply is read fail-closed, as the round page's
// is (round.ts): every embedded round passes roundRefusal, the stages and counts are re-derived only to refuse a reply
// that disagrees, and a refusal names the place and the rule, never the value. Its words are in recordText.ts. One GET;
// nothing here writes, and no count is ever made of verdict words.
import type { Loaded } from "./api.ts";
import { need, Refused } from "./deskChains.ts";
import { isDay, isMoment, isSha, isText, roundRefusal, type Rec, type RoundView } from "./round.ts";

export const RECORD_VIEW_VERSION = "call-record-view-0.1";
/** record_view.STAGES: the first rule that applies gives a round its stage (expectedStage). */
export const STAGES = ["with_verdict", "waiting_for_verdict", "waiting_for_figure", "open", "missed", "planned",
  "nothing_to_judge"] as const;
export type Stage = (typeof STAGES)[number];
/** The stages the counters count (record_view.COUNTED); planned and nothing_to_judge are listed, never counted. */
export const COUNTED = ["with_verdict", "waiting_for_verdict", "waiting_for_figure", "open", "missed"] as const;
export type Counted = (typeof COUNTED)[number];
/** The three ledgers that hold notes with an expectation, in the order the read lists them. */
export const NOTE_SOURCES = ["follow_ups", "copper", "event_follow_ups"] as const;
export type NoteSource = (typeof NOTE_SOURCES)[number];
export const PILOT_STATES = ["scheduled", "open", "missed", "pending", "assessed", "nonconforming", "not_held",
  "not_started", "before_start"] as const;
export type PilotState = (typeof PILOT_STATES)[number];
const PILOT_VERSION = "fomc-pilot-ledger-0.3";
const PILOT_LABELS = ["supported", "contradicted", "inconclusive", "unavailable", "excluded", "pending"];
const PHASES = ["proposed", "approved_not_started", "running", "intake_ended"];
const COUNTS_UNKNOWN = "The EIA round counts are not known: ";  // record_view.COUNTS_UNKNOWN, before its reason
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

// ---------------------------------------------------------------- the reply

/** One round: its stage, whether the round page's refresh command applies to it (R10), and its whole read. */
export type RoundEntry = { stage: Stage; refresh_due: boolean; read: RoundView };
export type Rounds = { state: "ready" | "unreadable" | "not_configured"; problem: string | null; items: RoundEntry[] };
export type Counts = { state: "known" | "not_known"; problem: string | null } & Record<Counted, number | null>;
/** One note that holds an expectation, a call of its own: listed, never counted (record_notes._call). */
export type NoteCall = { source: NoteSource; note_id: string; saved_at: string; expectation: string;
  check_by: string | null; subject: { kind: string; id: string; title: string | null; path: string };
  /** An entry note's "version n of m" (n null when the archive does not number it); a copper or event note's n. */
  saved_on: { version: number | null; versions: number | null }; since: string[]; masked: boolean;
  closing: { note_id: string; saved_at: string; text: string } | null };
export type NoteSourceState = { source: NoteSource; state: "ready" | "unreadable"; problem: string | null };
export type Notes = { state: "ready"; problem: null; sources: NoteSourceState[]; items: NoteCall[] };
/** One scheduled FOMC statement of the pilot (record_view._statement): never counted, no verdict. */
export type PilotRow = { date: string; story_id: string; note: string | null; state: PilotState;
  reason: string | null; case: string | null; frozen_at: string | null;
  directions: Record<string, string | null> | null;
  labels: { primary: string | null; secondary: string | null }; in_summary: boolean; path: string | null };
export type Pilot = { ledger_version: string; status: "proposed" | "approved"; phase: { phase: string; text: string };
  today_new_york: string; statements: PilotRow[] };
export type RecordView = { view_version: string; provider_called: false; synthetic?: true; read_at: string;
  aim: { calls: number; by: string }; counts: Counts; rounds: Rounds; notes: Notes;
  showcase: { state: "ready" | "unreadable"; problem: string | null; pilot: Pilot | null } };

/** A round's stage from its read, by record_view.stage's rules: the first that applies. */
export function expectedStage(read: RoundView): Stage {
  if (read.verdict_of_record !== null) return "with_verdict";
  if (read.verdict_terms.words.length > 0) return "waiting_for_verdict";
  if (read.expectation_of_record !== null) {
    if (read.round !== null && read.round.not_held !== null) return "nothing_to_judge";
    return read.state === "expectation_recorded" ? "open" : "waiting_for_figure";
  }
  if (read.missed) return "missed";
  if (read.state === "open" || read.state === "withheld") return "open";
  if (read.state === "planned") return "planned";
  return "nothing_to_judge";
}

/** Whether a round's refresh command can be due (record_view's refresh_due, the server's call: the round's state, its
 * thread read as open, is waiting). A round waiting for its figure always has it. Otherwise only a closed round can:
 * in an approved file, at or after its expected time, its release not marked not held, nothing of its week held (no
 * value, no null, nothing withheld). Whether the store is behind is the server's to say; the page only refuses a reply
 * that gives the command where none of this holds. */
export function refreshCanBeDue(read: RoundView, readAt: string): boolean {
  if (read.state === "waiting") return true;
  return read.state === "closed" && read.trial.status === "approved" && read.round !== null
    && read.round.not_held === null && read.figure.state === "not_held"
    && Date.parse(readAt) >= Date.parse(read.round.expected_at);
}

// ---------------------------------------------------------------- the reader

const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isNullText = (value: unknown) => value === null || isText(value);
const isPositive = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value)
  && value >= 1;
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value)
  && value >= 0;
const isPage = (value: unknown) => typeof value === "string" && /^\/[^/]/.test(value);
const has = (names: readonly string[], value: unknown) => typeof value === "string" && names.includes(value);
function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
function list(value: unknown, where: string): unknown[] {
  need(Array.isArray(value), where, "is not a list");
  return value;
}
const weekOf = (entry: RoundEntry) => entry.read.round_id.slice(-10);

/** One round's entry: its whole read as the round page reads it, the stage that read gives, and the refresh command
 * due only where the round can wait for its figure (refreshCanBeDue), always where it does. */
function entryOf(value: unknown, where: string, readAt: string): RoundEntry {
  const entry = rec(value, ["stage", "refresh_due", "read"], where);
  need(has(STAGES, entry.stage), `${where}.stage`, "is not a stage");
  const id = isRec(entry.read) && typeof entry.read.round_id === "string" ? entry.read.round_id : "";
  const refusal = roundRefusal(entry.read, id);
  // The round reader names "reply" for the read as a whole.
  if (refusal !== null) {
    throw new Refused(refusal.startsWith("reply:") ? `${where}.read${refusal.slice(5)}` : `${where}.read.${refusal}`);
  }
  const read = entry.read as RoundView;
  need(entry.stage === expectedStage(read), `${where}.stage`, "is not the stage its round's read gives");
  need(typeof entry.refresh_due === "boolean" && (read.state === "waiting" ? entry.refresh_due
    : !entry.refresh_due || refreshCanBeDue(read, readAt)), `${where}.refresh_due`,
  "is not due exactly where its round waits for the figure");
  return entry as unknown as RoundEntry;
}

function roundsOf(value: unknown, readAt: string): Rounds {
  const rounds = rec(value, ["state", "problem", "items"], "rounds");
  need(rounds.state === "ready" ? rounds.problem === null
    : (rounds.state === "unreadable" || rounds.state === "not_configured") && isText(rounds.problem), "rounds",
  "is not a rounds state with its sentence only when they cannot be read");
  const items = list(rounds.items, "rounds.items");
  need(rounds.state === "ready" || items.length === 0, "rounds.items", "list rounds that cannot be read");
  const entries = items.map((one, at) => entryOf(one, `rounds.items[${at}]`, readAt));
  need(new Set(entries.map((one) => one.read.round_id)).size === entries.length
    && entries.every((one, at) => at === 0 || weekOf(entries[at - 1]) >= weekOf(one)), "rounds.items",
  "are not listed newest week first, each round once");
  return rounds as unknown as Rounds;
}

/** R1: the tally of the counted stages while the rounds are read; otherwise no count, and the rounds' own reason. */
function countsOf(value: unknown, rounds: Rounds): void {
  const counts = rec(value, ["state", "problem", ...COUNTED], "counts");
  if (rounds.state === "ready") {
    need(counts.state === "known" && counts.problem === null, "counts", "are not known while the rounds are read");
    for (const name of COUNTED) {
      need(counts[name] === rounds.items.filter((one) => one.stage === name).length, `counts.${name}`,
        "is not the tally of the rounds' stages");
    }
    return;
  }
  need(counts.state === "not_known" && COUNTED.every((name) => counts[name] === null), "counts",
    "are given while the rounds cannot be read");
  need(counts.problem === COUNTS_UNKNOWN + rounds.problem, "counts.problem",
    "is not the reason the rounds cannot be read");
}

const CALL = ["source", "note_id", "saved_at", "expectation", "check_by", "subject", "saved_on", "since", "masked",
  "closing"];
/** One note call, from a ledger that was read. A copper note's closing is in the follow-ups ledger, so none is given
 * while that ledger cannot be read. */
function callOf(value: unknown, where: string, read: (source: NoteSource) => boolean): NoteCall {
  const call = rec(value, CALL, where);
  need(has(NOTE_SOURCES, call.source) && read(call.source as NoteSource), `${where}.source`,
    "is not a note ledger that was read");
  need(isSha(call.note_id) && isMoment(call.saved_at) && isText(call.expectation)
    && (call.check_by === null || isDay(call.check_by)), where,
    "does not hold its note, saving time, expectation and check-by day");
  const subject = rec(call.subject, ["kind", "id", "title", "path"], `${where}.subject`);
  need(isText(subject.kind) && isText(subject.id) && isPage(subject.path)
    && (isText(subject.title) || (subject.title === null && call.source !== "follow_ups")), `${where}.subject`,
  "does not name the subject and its page");
  const on = rec(call.saved_on, ["version", "versions"], `${where}.saved_on`);
  need(call.source === "follow_ups" ? isCount(on.versions)
    && (on.version === null || (isPositive(on.version) && on.version <= on.versions))
    : isPositive(on.version) && on.versions === null, `${where}.saved_on`,
  "is not the version the note was saved on, as its ledger names it");
  need(list(call.since, `${where}.since`).every(isText), `${where}.since`, "are not sentences");
  need(typeof call.masked === "boolean" && (!call.masked || call.source === "copper"), `${where}.masked`,
    "is not true or false, true only for a copper note");
  if (call.closing !== null) {
    const closing = rec(call.closing, ["note_id", "saved_at", "text"], `${where}.closing`);
    need(isSha(closing.note_id) && isMoment(closing.saved_at) && isText(closing.text), `${where}.closing`,
      "is not a closing with its time and words");
    need(call.source !== "copper" || read("follow_ups"), `${where}.closing`,
      "is given while the follow-ups that hold it cannot be read");
  }
  return call as unknown as NoteCall;
}

function notesOf(value: unknown): void {
  const notes = rec(value, ["state", "problem", "sources", "items"], "notes");
  need(notes.state === "ready" && notes.problem === null, "notes", "is not a notes section that was read");
  const sources = list(notes.sources, "notes.sources");
  need(sources.length === NOTE_SOURCES.length, "notes.sources", "are not the three note ledgers, in order");
  const states = sources.map((one, at) => {
    const source = rec(one, ["source", "state", "problem"], `notes.sources[${at}]`);
    need(source.source === NOTE_SOURCES[at] && (source.state === "ready" ? source.problem === null
      : source.state === "unreadable" && isText(source.problem)), `notes.sources[${at}]`,
    "is not the ledger in its place, with its sentence only when it cannot be read");
    return source.state;
  });
  const read = (source: NoteSource) => states[NOTE_SOURCES.indexOf(source)] === "ready";
  const calls = list(notes.items, "notes.items").map((one, at) => callOf(one, `notes.items[${at}]`, read));
  need(calls.every((one, at) => at === 0 || Date.parse(calls[at - 1].saved_at) >= Date.parse(one.saved_at)),
    "notes.items", "are not listed newest saved first");
}

const ROW = ["date", "story_id", "note", "state", "reason", "case", "frozen_at", "directions", "labels", "in_summary",
  "path"];
function rowOf(value: unknown, where: string): PilotRow {
  const row = rec(value, ROW, where);
  need(isDay(row.date) && row.story_id === `fomc-${row.date}`, where, "does not name a statement and its story");
  need(has(PILOT_STATES, row.state), `${where}.state`, "is not a statement state");
  need(isNullText(row.note) && isNullText(row.reason), where, "does not hold its note and reason");
  if (row.case === null) {
    need(row.frozen_at === null && row.directions === null && row.path === null, where,
      "shows a case it does not name");
  } else {
    need(isText(row.case) && isMoment(row.frozen_at) && row.path === `/hypotheses/${row.case}`, where,
      "does not link its case, with the time it was frozen");
    need(isRec(row.directions) && Object.values(row.directions).every(isNullText), `${where}.directions`,
      "are not the case's directions");
  }
  const labels = rec(row.labels, ["primary", "secondary"], `${where}.labels`);
  need([labels.primary, labels.secondary].every((one) => one === null || has(PILOT_LABELS, one)), `${where}.labels`,
    "are not the engine's labels");
  need(row.in_summary === (row.state === "assessed"), `${where}.in_summary`, "does not follow from its state");
  return row as unknown as PilotRow;
}

/** The pilot, read-only and apart: never the research store's path, never its counts. */
function showcaseOf(value: unknown): void {
  const showcase = rec(value, ["state", "problem", "pilot"], "showcase");
  if (showcase.state !== "ready") {
    need(showcase.state === "unreadable" && isText(showcase.problem) && showcase.pilot === null, "showcase",
      "is not a pilot that cannot be read, with its sentence");
    return;
  }
  need(showcase.problem === null, "showcase.problem", "is given for a pilot that was read");
  const pilot = rec(showcase.pilot, ["ledger_version", "status", "phase", "today_new_york", "statements"],
    "showcase.pilot");
  need(pilot.ledger_version === PILOT_VERSION, "showcase.pilot.ledger_version", "is not the version this page reads");
  need(pilot.status === "proposed" || pilot.status === "approved", "showcase.pilot.status",
    "is not proposed or approved");
  const phase = rec(pilot.phase, ["phase", "text"], "showcase.pilot.phase");
  need(has(PHASES, phase.phase) && isText(phase.text), "showcase.pilot.phase", "is not the pilot's phase");
  need(isDay(pilot.today_new_york), "showcase.pilot.today_new_york", "is not a day");
  const rows = list(pilot.statements, "showcase.pilot.statements")
    .map((one, at) => rowOf(one, `showcase.pilot.statements[${at}]`));
  need(rows.every((one, at) => at === 0 || rows[at - 1].date < one.date), "showcase.pilot.statements",
    "are not in date order");
}

const TOP = ["view_version", "provider_called", "read_at", "aim", "counts", "rounds", "notes", "showcase"];

/** Why a served call record cannot be read, naming the place and rule (never a value), or null when it can. */
export function recordRefusal(body: unknown): string | null {
  try {
    need(isRec(body), "reply", "does not have exactly the expected fields");
    const synthetic = Object.hasOwn(body, "synthetic");
    need(!synthetic || body.synthetic === true, "synthetic", "is present but not true");
    const found = rec(synthetic ? Object.fromEntries(Object.entries(body).filter(([key]) => key !== "synthetic"))
      : body, TOP, "reply");
    need(found.view_version === RECORD_VIEW_VERSION, "view_version", "is not the version this page reads");
    need(found.provider_called === false, "provider_called", "is not false");
    need(isMoment(found.read_at), "read_at", "is not an instant");
    const aim = rec(found.aim, ["calls", "by"], "aim");
    need(isPositive(aim.calls) && isDay(aim.by), "aim", "is not a number of calls by a day");
    const rounds = roundsOf(found.rounds, found.read_at as string);
    need(synthetic === rounds.items.some((one) => one.read.synthetic === true), "synthetic",
      "is not set exactly when a round's read is synthetic");
    countsOf(found.counts, rounds);
    notesOf(found.notes);
    showcaseOf(found.showcase);
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return "reply: is not shaped as expected";
    throw error;
  }
}

const detailOf = (body: unknown): string | null => (isRec(body) && typeof body.detail === "string" ? body.detail
  : null);

/** One GET: the call record, shown only after the reader has accepted it. */
export async function fetchRecord(signal?: AbortSignal): Promise<Loaded<RecordView>> {
  let response: Response;
  try {
    response = await fetch("/api/record", { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) return { state: "error", message: detailOf(body) ?? `Unexpected response (${response.status}).` };
  const refusal = recordRefusal(body);
  return refusal === null ? { state: "ready", data: body as RecordView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}
