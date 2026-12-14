// The manual events' follow-ups as My tracking carries them (second_order/event_follow_view.py, tracking_group; the
// Desk's follow_ups.events): one line per event thread and each closing, read fail-closed. The reader refuses the whole
// group, naming the place and rule and never a value; a group that cannot be read lists nothing. A line says "Updated
// after you closed it" only on a closed thread and "Basis changed" only on an open one, and a thread whose event cannot
// be read carries the sentence and no line and no mark. Reading requests nothing.
//
// The event page's own reads and writes are here too (second_order/event_follow_api.py): the follow-up read, a note and
// a closing as one POST each, and the one GET that settles a lost reply. A write names as `origin` the event version on
// the screen where it was opened (never read again before the send) and carries a request id drawn for that one send;
// a lost reply is "saved" only when the record that follows the sent parent has that request id, the caller's account
// and the whole request. Nothing is ever sent twice.
import type { Loaded } from "./api.ts";
import { accountBinding } from "./admin/adminApi.ts";
import { need, Refused } from "./deskChains.ts";
import type { Ledger, SaveResult } from "./desk.ts";
import type { Closer } from "./components/CloseFollowUp.tsx";
import type { Draft } from "./followUp.ts";
import type { ManualEventView } from "./manualEvent.ts";
import { updateWords } from "./manualEventWords.ts";
import { ROUND_HEADER as FOLLOW_UP_HEADER } from "./round.ts";
import { serverTrim } from "./serverText.ts";

export type EventLine = { id: string; title: string | null; path: string; state: "open" | "closed";
  latest_note_id: string; notes: number; question: string | null; expectation: string | null;
  check_by: string | null; due: string; opening_words: string; last_saved_at: string;
  closed: { note_id: string; saved_at: string } | null; basis: { version: number; sha256: string };
  basis_verifies: boolean; event: { version: number; sha256: string } | null; event_problem: string | null;
  since: { version: number; reason: string; on: string; what: string }[];
  update: { reason: string; on: string; what: string } | null;
  line: "updated_after_closing" | "basis_changed" | null; marks: string[] };
export type EventClosing = { note_id: string; parent_note_id: string | null; about: { kind: "manual_event"; id: string };
  closes: { ledger: "event-follow-ups"; note_id: string }; text: string; saved_at: string;
  account: { username: string }; reopened: boolean; title: string | null; path: string;
  named: { version: number; sha256: string } };
export type EventTracking = { state: "ready" | "unreadable"; problem: string | null; ledger: Ledger;
  threads: EventLine[]; closings: EventClosing[] };

type Rec = Record<string, unknown>;
const DUES = ["overdue", "due", "later", "undated"];
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNullText = (value: unknown): value is string | null => value === null || isText(value);
const isSha = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
const RECORD_VERSION = "event-follow-up-0.1";
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 0;
const isDay = (value: unknown): value is string => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(`${value}T00:00:00Z`));
const isMoment = (value: unknown): value is string => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/.test(value)
  && !Number.isNaN(Date.parse(value));

function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
function list(value: unknown, where: string): unknown[] {
  need(Array.isArray(value), where, "is not a list");
  return value;
}
function versionOf(value: unknown, where: string): { version: number; sha256: string } {
  const named = rec(value, ["version", "sha256"], where);
  need(isCount(named.version) && named.version >= 1 && isSha(named.sha256), where, "is not a version with its SHA-256");
  return named as { version: number; sha256: string };
}

const LINE_KEYS = ["id", "title", "path", "state", "latest_note_id", "notes", "question", "expectation", "check_by",
  "due", "opening_words", "last_saved_at", "closed", "basis", "basis_verifies", "event", "event_problem", "since",
  "update", "line", "marks"];

function ledgerOf(value: unknown, where: string): Rec {
  const ledger = rec(value, ["state", "problem", "latest"], where);
  need(ledger.state === "valid" ? ledger.problem === null && (ledger.latest === null || isSha(ledger.latest))
    : ledger.state === "invalid" && isText(ledger.problem) && ledger.latest === null, where,
  "is not a ledger state with its problem and latest id");
  return ledger;
}

function lineOf(value: unknown, where: string): Rec {
  const line = rec(value, LINE_KEYS, where);
  need(isText(line.id) && isNullText(line.title), where, "does not name its event");
  need(line.path === `/events/event/${encodeURIComponent(line.id as string)}`, `${where}.path`,
    "is not the page of its event");
  need(line.state === "open" || line.state === "closed", `${where}.state`, "is not open or closed");
  const open = line.state === "open";
  need(isSha(line.latest_note_id) && isCount(line.notes) && line.notes >= 1, where, "does not name its notes");
  need(isNullText(line.question) && isNullText(line.expectation) && isText(line.opening_words), where,
    "does not hold its words");
  need(line.check_by === null || isDay(line.check_by), `${where}.check_by`, "is not a date");
  need(DUES.includes(line.due as string), `${where}.due`, "is not a due state");
  need(isMoment(line.last_saved_at), `${where}.last_saved_at`, "is not a time");
  if (open) need(line.closed === null, `${where}.closed`, "is set on an open thread");
  else {
    const closed = rec(line.closed, ["note_id", "saved_at"], `${where}.closed`);
    need(isSha(closed.note_id) && isMoment(closed.saved_at), `${where}.closed`, "is not a closing");
  }
  versionOf(line.basis, `${where}.basis`);
  need(typeof line.basis_verifies === "boolean", `${where}.basis_verifies`, "is not true or false");
  const read = line.event !== null;
  if (read) versionOf(line.event, `${where}.event`);
  need(read ? line.event_problem === null : isText(line.event_problem), `${where}.event_problem`,
    "is not the sentence of an event that cannot be read, and only that");
  const since = list(line.since, `${where}.since`);
  since.forEach((one, at) => {
    const change = rec(one, ["version", "reason", "on", "what"], `${where}.since[${at}]`);
    need(isCount(change.version) && change.version >= 2 && isText(change.reason) && isText(change.on)
      && isText(change.what), `${where}.since[${at}]`, "is not a change with its version");
  });
  need(since.length === 0 || (read && line.basis_verifies === true), `${where}.since`,
    "lists changes of an event that cannot be read or whose basis does not verify");
  if (line.update === null) need(since.length === 0, `${where}.update`, "is missing although changes are listed");
  else {
    const update = rec(line.update, ["reason", "on", "what"], `${where}.update`);
    need(since.length > 0 && isText(update.reason) && isText(update.on) && isText(update.what), `${where}.update`,
      "is not the latest change since");
  }
  need(line.line === null || line.line === "updated_after_closing" || line.line === "basis_changed",
    `${where}.line`, "is not a line state");
  need(line.line !== "updated_after_closing" || (!open && since.length > 0), `${where}.line`,
    "is Updated after you closed it on a thread that is open or has no change since");
  need(line.line !== "basis_changed" || (open && read), `${where}.line`,
    "is Basis changed on a thread that is closed or whose event cannot be read");
  need(open || (line.line === null) === (since.length === 0), `${where}.line`,
    "does not follow from the changes since a closing");
  const marks = list(line.marks, `${where}.marks`);
  need(marks.every(isText), `${where}.marks`, "is not a list of marks");
  need(marks.length === 0 || (open && read), `${where}.marks`, "are given on a closed thread or one whose event cannot be read");
  return line;
}

function closingOf(value: unknown, where: string): void {
  const closing = rec(value, ["note_id", "parent_note_id", "about", "closes", "text", "saved_at", "account",
    "reopened", "title", "path", "named"], where);
  need(isSha(closing.note_id) && (closing.parent_note_id === null || isSha(closing.parent_note_id)), where,
    "does not name its record");
  const about = rec(closing.about, ["kind", "id"], `${where}.about`);
  need(about.kind === "manual_event" && isText(about.id), `${where}.about`, "is not a manual event");
  const closes = rec(closing.closes, ["ledger", "note_id"], `${where}.closes`);
  need(closes.ledger === "event-follow-ups" && isSha(closes.note_id), `${where}.closes`,
    "is not a note of the event ledger");
  need(isText(closing.text) && isMoment(closing.saved_at), where, "does not hold its words and saving time");
  need(isText(rec(closing.account, ["username"], `${where}.account`).username), `${where}.account`,
    "is not an account");
  need(typeof closing.reopened === "boolean", `${where}.reopened`, "is not true or false");
  need(isNullText(closing.title), `${where}.title`, "is not a title");
  need(closing.path === `/events/event/${encodeURIComponent(about.id as string)}`, `${where}.path`,
    "is not the page of its event");
  versionOf(closing.named, `${where}.named`);
}

/** Why a served event group (the Desk's follow_ups.events) cannot be read, naming the place and rule, or null when it
 * can. A group that cannot be read lists no thread and no closing. */
export function eventTrackingRefusal(value: unknown, where: string): string | null {
  try {
    const group = rec(value, ["state", "problem", "ledger", "threads", "closings"], where);
    need(group.state === "ready" || group.state === "unreadable", `${where}.state`, "is not a group state");
    need(group.state === "ready" ? group.problem === null : isText(group.problem), `${where}.problem`,
      "is not a sentence only when the group cannot be read");
    const ledger = ledgerOf(group.ledger, `${where}.ledger`);
    need((group.state === "ready") === (ledger.state === "valid"), `${where}.ledger`,
      "does not follow from the group's state");
    const threads = list(group.threads, `${where}.threads`);
    const closings = list(group.closings, `${where}.closings`);
    need(group.state === "ready" || threads.length === 0, `${where}.threads`,
      "lists threads in a group that cannot be read");
    need(group.state === "ready" || closings.length === 0, `${where}.closings`,
      "lists closings in a group that cannot be read");
    threads.forEach((one, at) => lineOf(one, `${where}.threads[${at}]`));
    closings.forEach((one, at) => closingOf(one, `${where}.closings[${at}]`));
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return `${where}: is not shaped as expected`;
    throw error;
  }
}

// ---------------------------------------------------------------- the event page's read

export const EVENT_FOLLOW_VIEW_VERSION = "event-follow-up-view-0.1";
const SETTLE_VERSION = "event-follow-up-settle-0.1";
const NOTE_KIND = "event_follow_note";
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";
const NO_REPLY = "No reply arrived from the local server.";
const UNREADABLE = "The reply could not be read as the record that was sent; the saved event follow-ups are checked "
  + "before anything else.";
const NOT_AS_SAVED = (version: number): string => `Version ${version} is not as it was when your record named it`;

export type EventOrigin = { id: string; version: number; sha256: string };
export type EventRecord = { about: { kind: "manual_event"; id: string }; account: { user_id: string; username: string };
  basis: { event: EventOrigin }; note_id: string; parent_note_id: string | null; record_version: string;
  request_id: string; saved_at: string; sequence: number; text: string } & (
  { record_kind: "event_follow_note"; follows: string | null; question: string | null; expectation: string | null;
    check_by: string | null }
  | { record_kind: "closing"; closes: { ledger: "event-follow-ups"; note_id: string } });
/** A record as the page's read lists it: the version it named, and whether that is the latest as held now. */
export type EventListed = EventRecord & { named: { version: number; sha256: string }; on_latest: boolean };
export type EventFollowView = { view_version: string; provider_called: false; id: string; ledger: Ledger;
  event: { version: number; sha256: string; title: string; latest: number } | null; event_problem: string | null;
  records: EventListed[]; thread: EventLine | null };

const NOTE_KEYS = ["about", "account", "basis", "check_by", "expectation", "follows", "note_id", "parent_note_id",
  "question", "record_kind", "record_version", "request_id", "saved_at", "sequence", "text"];
const CLOSING_KEYS = ["about", "account", "basis", "closes", "note_id", "parent_note_id", "record_kind",
  "record_version", "request_id", "saved_at", "sequence", "text"];
const isRequestId = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{32}$/.test(value);

/** One stored record, as a save or the settle read returns it (`listed`: as the page's read lists it, with the version
 * it named and whether that is the latest). */
function recordOf(value: unknown, where: string, listed: boolean): EventRecord {
  const kind = isRec(value) ? value.record_kind : undefined;
  need(kind === NOTE_KIND || kind === "closing", `${where}.record_kind`, "is not a note or a closing");
  const keys = [...(kind === "closing" ? CLOSING_KEYS : NOTE_KEYS), ...(listed ? ["named", "on_latest"] : [])];
  const record = rec(value, keys, where);
  const about = rec(record.about, ["kind", "id"], `${where}.about`);
  need(about.kind === "manual_event" && isText(about.id), `${where}.about`, "is not a manual event");
  const account = rec(record.account, ["user_id", "username"], `${where}.account`);
  need(isText(account.user_id) && isText(account.username), `${where}.account`, "is not an account");
  const event = rec(rec(record.basis, ["event"], `${where}.basis`).event, ["id", "version", "sha256"],
    `${where}.basis.event`);
  need(event.id === about.id && isCount(event.version) && event.version >= 1 && isSha(event.sha256),
    `${where}.basis.event`, "is not the version of its own event");
  need(isSha(record.note_id) && (record.parent_note_id === null || isSha(record.parent_note_id)), where,
    "does not name its record");
  need(isRequestId(record.request_id) && isMoment(record.saved_at) && isCount(record.sequence) && isText(record.text)
    && record.record_version === RECORD_VERSION, where, "does not hold its request id, time and words");
  if (kind === "closing") {
    const closes = rec(record.closes, ["ledger", "note_id"], `${where}.closes`);
    need(closes.ledger === "event-follow-ups" && isSha(closes.note_id), `${where}.closes`,
      "is not a note of the event ledger");
  } else {
    need(record.follows === null || isSha(record.follows), `${where}.follows`, "is not a note");
    need(isNullText(record.question) && isNullText(record.expectation), where, "does not hold its words");
    need(record.check_by === null || isDay(record.check_by), `${where}.check_by`, "is not a date");
  }
  if (listed) {
    const named = versionOf(record.named, `${where}.named`);
    need(named.version === event.version && named.sha256 === event.sha256, `${where}.named`,
      "is not the version the record's basis names");
    need(typeof record.on_latest === "boolean", `${where}.on_latest`, "is not true or false");
  }
  return record as unknown as EventRecord;
}

/** Why the page's follow-up read cannot be read (naming the place and rule, never a value), or null when it can. */
export function eventFollowUpRefusal(body: unknown, id: string): string | null {
  try {
    const view = rec(body, ["view_version", "provider_called", "id", "ledger", "event", "event_problem", "records",
      "thread"], "reply");
    need(view.view_version === EVENT_FOLLOW_VIEW_VERSION, "view_version", "is not the version this page reads");
    need(view.provider_called === false, "provider_called", "is not false");
    need(view.id === id, "id", "is not the event that was asked for");
    const ledger = ledgerOf(view.ledger, "ledger");
    const readable = view.event !== null;
    let latest: { version: number; sha256: string } | null = null;
    if (readable) {
      const event = rec(view.event, ["version", "sha256", "title", "latest"], "event");
      latest = versionOf({ version: event.version, sha256: event.sha256 }, "event");
      need(event.latest === event.version && isText(event.title), "event", "is not the latest version with its title");
    }
    need(readable ? view.event_problem === null : isText(view.event_problem), "event_problem",
      "is not the sentence of an event that cannot be read, and only that");
    const records = list(view.records, "records").map((one, at) => recordOf(one, `records[${at}]`, true) as EventListed);
    records.forEach((one, at) => {
      need(one.about.id === id, `records[${at}].about`, "names another event");
      need(one.on_latest === (latest !== null && one.named.version === latest.version && one.named.sha256 === latest.sha256),
        `records[${at}].on_latest`, "does not follow from the latest version");
    });
    need(ledger.state === "valid" || records.length === 0, "records", "lists records of a ledger that cannot be verified");
    if (view.thread === null) {
      need(records.length === 0, "thread", "is missing although records are listed");
      return null;
    }
    need(records.length > 0, "thread", "is listed without a record");
    const thread = lineOf(view.thread, "thread") as unknown as EventLine;
    need(thread.id === id, "thread.id", "is not the event that was asked for");
    need((thread.event === null) === !readable && (latest === null || (thread.event?.version === latest.version
      && thread.event?.sha256 === latest.sha256)), "thread.event", "is not the latest version of the page's read");
    const last = records[records.length - 1];
    if (thread.state === "open") {
      need(last.record_kind === NOTE_KIND && last.note_id === thread.latest_note_id, "thread.latest_note_id",
        "is not the last record of the event");
    } else {
      need(last.record_kind === "closing" && last.closes.note_id === thread.latest_note_id
        && last.note_id === thread.closed?.note_id, "thread.closed", "is not the closing that ends the event's records");
    }
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return "reply: is not shaped as expected";
    throw error;
  }
}

const detailOf = (body: unknown): string | null => (isRec(body) && typeof body.detail === "string" ? body.detail
  : null);
const apiPath = (id: string) => `/api/events/manual/${encodeURIComponent(id)}`;

/** One GET: the event's records and thread, shown only after the reader has accepted it. */
export async function fetchEventFollowUp(id: string, signal?: AbortSignal): Promise<Loaded<EventFollowView>> {
  let response: Response;
  try {
    response = await fetch(`${apiPath(id)}/follow-up`, { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const message = detailOf(body) ?? `Unexpected response (${response.status}).`;
  if (response.status === 404) return { state: "missing", message };
  if (!response.ok) return { state: "error", message };
  const refusal = eventFollowUpRefusal(body, id);
  return refusal === null ? { state: "ready", data: body as EventFollowView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}

// ---------------------------------------------------------------- the writes, and settling a lost reply

export type EventNoteBody = { parent_note_id: string | null; request_id: string; origin: EventOrigin;
  follows: string | null; text: string; question: string | null; expectation: string | null;
  check_by: string | null };
/** The whole request of a save, as the server will store it: the record to look for when its reply is lost. */
export type EventSent = { event_id: string; request_id: string; origin: EventOrigin; parent_note_id: string | null;
  text: string } & (
  { record_kind: "event_follow_note"; follows: string | null; question: string | null; expectation: string | null;
    check_by: string | null }
  | { record_kind: "closing"; closes: string });
export type EventSettled = { state: "saved"; record: EventRecord } | { state: "not_saved" }
  | { state: "unknown"; message: string };

/** 32 lowercase hexadecimal characters for one send: never reused, and no send is ever repeated with it. */
export function newRequestId(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** The event version on the screen where an action was opened: the page's own read, never the follow-up read's. */
export const screenOrigin = (page: ManualEventView): EventOrigin => ({ id: page.id, version: page.version,
  sha256: page.sha256 });

const orNull = (value: string) => (serverTrim(value) === "" ? null : serverTrim(value));

/** The request for the draft: the origin as it was when the form opened, the ledger's latest record as its parent, a
 * request id drawn for this send. The owner's words are trimmed as the server stores them, never changed. */
export const eventNoteBody = (origin: EventOrigin, parent: string | null, draft: Draft, requestId: string):
  EventNoteBody => ({ parent_note_id: parent, request_id: requestId, origin, follows: draft.follows,
  text: serverTrim(draft.text), question: orNull(draft.question), expectation: orNull(draft.expectation),
  check_by: orNull(draft.checkBy) });

export const sentEventNote = (id: string, body: EventNoteBody): EventSent => ({ record_kind: NOTE_KIND, event_id: id,
  request_id: body.request_id, origin: body.origin, parent_note_id: body.parent_note_id, follows: body.follows,
  text: body.text, question: body.question, expectation: body.expectation, check_by: body.check_by });

const asStored = (value: string | null) => (value === null ? null : serverTrim(value));

/** Whether a stored record is the one that was sent: the request id, the account (when one is given), the parent, the
 * event, the origin, the kind, the words (as Python's strip() leaves them), and a note's follows, question, expectation
 * and date (stored exactly as sent: a date left empty stays null) or the note a closing closes. The one rule of the 201 reply and of the
 * settle read. */
export function isEventSent(record: unknown, sent: EventSent, account: { user_id: string } | null): boolean {
  if (!isRec(record) || !isRec(record.about) || !isRec(record.account) || !isRec(record.basis)
    || !isRec(record.basis.event)) return false;
  const origin = record.basis.event;
  if (record.request_id !== sent.request_id || (account !== null && record.account.user_id !== account.user_id)
    || record.parent_note_id !== sent.parent_note_id || record.about.kind !== "manual_event"
    || record.about.id !== sent.event_id || origin.id !== sent.origin.id || origin.version !== sent.origin.version
    || origin.sha256 !== sent.origin.sha256 || record.record_kind !== sent.record_kind
    || record.text !== serverTrim(sent.text)) return false;
  if (sent.record_kind === "closing") return isRec(record.closes) && record.closes.note_id === sent.closes;
  return record.follows === sent.follows && record.question === asStored(sent.question)
    && record.expectation === asStored(sent.expectation) && record.check_by === sent.check_by;
}

/** The account this page was opened for, as its binding names it; null when the page has none. */
export function boundUser(): { user_id: string } | null {
  const [bound] = Object.values(accountBinding());
  return bound === undefined ? null : { user_id: bound };
}

/** One POST with the follow-up header and the account binding. A 201 holding the sent record is "saved"; a 409 with
 * exactly {detail, latest} and another 4xx are "refused", keeping the owner's words; a 5xx, a lost reply or one that is
 * not the sent request (its request id and account among them) is "unconfirmed" and is never sent again from here. */
async function post(url: string, body: Rec, sent: EventSent): Promise<SaveResult> {
  let response: Response;
  try {
    response = await fetch(url, { method: "POST", body: JSON.stringify(body),
      headers: { "Content-Type": "application/json", Accept: "application/json", [FOLLOW_UP_HEADER]: "1",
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
    if (record !== null && isEventSent(record, sent, boundUser())) return { state: "saved", record };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
  }
  return { state: "unconfirmed", message: UNREADABLE };
}

export const saveEventFollowNote = (id: string, body: EventNoteBody): Promise<SaveResult> =>
  post(`${apiPath(id)}/notes`, { ...body }, sentEventNote(id, body));

const NOT_SAVED = "Not saved: the saved event follow-ups hold no such closing. Your words are kept; you may close it "
  + "again.";

/** Close the event's open thread at its latest note, bound to exactly `origin` (the event version on the screen where
 * Close… was opened): nothing is read before the POST, and every send draws a request id of its own (the one a
 * settling read looks for is the one that send carried). */
export function eventCloser(id: string, origin: EventOrigin): Closer {
  const drawn = new WeakMap<object, string>();
  const requestOf = (body: object): string => {
    let drawnId = drawn.get(body);
    if (drawnId === undefined) {
      drawnId = newRequestId();
      drawn.set(body, drawnId);
    }
    return drawnId;
  };
  const sentOf = (body: { parent_note_id: string | null; closes: string; text: string }): EventSent => ({
    record_kind: "closing", event_id: id, request_id: requestOf(body), origin, parent_note_id: body.parent_note_id,
    closes: body.closes, text: body.text });
  return {
    send: (body) => {
      const sent = sentOf(body);
      return post(`${apiPath(id)}/closings`, { parent_note_id: sent.parent_note_id, request_id: sent.request_id,
        origin, closes: body.closes, text: body.text }, sent);
    },
    sentOf: (body) => sentOf(body),
    settle: (sent) => settleEventFollowUp(sent as EventSent),
    clears: (outcome, sent) => outcome.state === "saved"
      && isEventSent((outcome as { record: unknown }).record, sent as EventSent, boundUser()),
    noun: "event follow-up", records: "event follow-ups", notSaved: NOT_SAVED };
}

/** What the event ledger says about a save whose reply was lost, from the one record that follows the sent parent,
 * read with the page's account binding: "saved" only when it is the whole sent request, by this account, with the sent
 * request id; "not_saved" when none follows the parent or another record does; "unknown" when the read fails (a 401
 * account_changed among them), cannot be read here, the ledger cannot be verified or the reply names another account
 * than the page's. A GET only: never sends again. */
export async function settleEventFollowUp(sent: EventSent): Promise<EventSettled> {
  const url = sent.parent_note_id === null ? "/api/events/manual/follow-ups/after"
    : `/api/events/manual/follow-ups/after?parent=${encodeURIComponent(sent.parent_note_id)}`;
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: "application/json", ...accountBinding() } });
  } catch {
    return { state: "unknown", message: NO_REPLY };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) return { state: "unknown", message: detailOf(body) ?? `Unexpected response (${response.status}).` };
  try {
    const found = rec(body, ["view_version", "ledger", "record", "account"], "reply");
    need(found.view_version === SETTLE_VERSION, "view_version", "is not the version this page reads");
    const ledger = ledgerOf(found.ledger, "ledger");
    if (ledger.state !== "valid") return { state: "unknown", message: ledger.problem as string };
    const account = rec(found.account, ["user_id", "username"], "account");
    need(isText(account.user_id) && isText(account.username), "account", "is not an account");
    const bound = boundUser();
    need(bound === null || account.user_id === bound.user_id, "account", "is not the account this page was opened for");
    if (found.record === null) return { state: "not_saved" };
    const record = recordOf(found.record, "record", false);
    need(record.parent_note_id === sent.parent_note_id, "record.parent_note_id", "is not the parent that was asked");
    return isEventSent(record, sent, account as { user_id: string }) ? { state: "saved", record }
      : { state: "not_saved" };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
    return { state: "unknown", message: `The saved event follow-ups could not be read by this page (${error.message}).` };
  }
}

// ---------------------------------------------------------------- what the page offers

/** Whether a note or a closing can be offered on the event page: the ledger verifies, the event reads, the page shows
 * the latest version, and the follow-up read's event is that version and file (the page's own read is the origin). */
export const canWriteEvent = (view: EventFollowView, page: ManualEventView): boolean => view.ledger.state === "valid"
  && view.event !== null && page.version === page.latest && view.id === page.id && view.event.version === page.version
  && view.event.sha256 === page.sha256;

/** "Saved on version 1 · Updated 18 Nov 2026 · new observation", "Saved on version 1 · no verified update since", or
 * the sentence of a version that is not as it was. */
export function basisLine(line: EventLine): string {
  if (!line.basis_verifies) return NOT_AS_SAVED(line.basis.version);
  return `Saved on version ${line.basis.version} · ${line.update === null ? "no verified update since"
    : updateWords(line.update as Parameters<typeof updateWords>[0])}`;
}
