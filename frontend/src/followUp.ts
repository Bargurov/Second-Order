// The owner's follow-up on one Event Inbox entry (second_order/follow_ups.py, follow-up-view-0.2): the version on
// screen (and, when it has no number, why), every note and closing about the entry oldest first, the thread and the
// ledger's state, in one read, and the one write beside it, a note bound to the version on screen
// (second_order/desk_api.py). The reply is read fail-closed, as the Desk's is (desk.ts): the reader refuses the whole
// reply, naming the place and rule and never the value. A note is one POST; a lost reply is settled with
// `settleFollowUp` (desk.ts), never by sending again. Reading requests nothing but this one GET: no feed, no model, no
// write.
import type { Loaded } from "./api.ts";
import { accountBinding } from "./admin/adminApi.ts";
import { serverTrim } from "./serverText.ts";
import { FOLLOW_UP_HEADER, isSent, type SaveResult, type Sent, type StoredRecord } from "./desk.ts";

export const FOLLOW_UP_VIEW_VERSION = "follow-up-view-0.2";
export const MAX_NOTE = 2000;  // follow_ups.MAX_TEXT
export const MAX_EXPECTATION = 500;
export const MAX_QUESTION = 280;
const RECORD_VERSION = "follow-up-0.1";
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";
const NO_REPLY = "No reply arrived from the local server.";
const UNREADABLE = "The reply could not be read as the note that was sent; the saved follow-ups are checked before "
  + "anything else.";
const DIFFERING = ["title", "excerpt", "link", "timestamp"] as const;

// ---------------------------------------------------------------- the reply

export type Differing = (typeof DIFFERING)[number];
export type Current = { content_sha256: string; version: number | null; versions: number; title: string;
  excerpt: string; link: string; feed_timestamp_raw: string | null };
/** One version of the entry the archive holds (inbox_archive); this page reads the fields it shows. */
export type HeldVersion = { title: string; excerpt: string; link: string; content_sha256: string;
  first_seen_at: string; feed_timestamp: { raw: string | null } };
type Account = { user_id: string; username: string };
type About = { kind: "event"; id: string };
export type NoteRecord = {
  record_version: string; record_kind: "event_note"; note_id: string; parent_note_id: string | null; sequence: number;
  about: About; account: Account; saved_at: string; follows: string | null; text: string; question: string | null;
  expectation: string | null; check_by: string | null;
  basis: { event: { item_id: string; source: string; content_sha256: string; version: number | null;
    versions: number; location: string; title: string; link: string; feed_timestamp_raw: string | null } };
  saved_on: { version: number | null; versions: number }; on_latest: boolean; differs: Differing[];
  basis_held: boolean };
export type ClosingRecord = { record_version: string; record_kind: "closing"; note_id: string;
  parent_note_id: string | null; sequence: number; about: About; account: Account; saved_at: string;
  closes: { ledger: "follow-ups"; note_id: string }; text: string };
export type EntryThread = { about: About; ledger: "follow-ups"; state: "open" | "closed"; latest_note_id: string;
  notes: number; question: string | null; expectation: string | null; check_by: string | null;
  due: "overdue" | "due" | "later" | "undated"; opening_words: string; last_saved_at: string;
  closed: { note_id: string; saved_at: string } | null };
/** What numbers the entry's versions (event_links.held_versions): the source archive's state, with its fixed problem
 * when it cannot be read, or an imported record's own files. */
export type NumberedBy = { state: "ok" | "missing" | "unreadable" | "imported"; problem: string | null };
export type FollowUpView = {
  view_version: string; item_id: string; held: boolean; current: Current | null; versions: HeldVersion[];
  archive: NumberedBy; records: (NoteRecord | ClosingRecord)[]; thread: EntryThread | null;
  ledger: { state: "valid" | "invalid"; problem: string | null; latest: string | null } };

// ---------------------------------------------------------------- the reader

class Refused extends Error {}
type Rec = Record<string, unknown>;
function need(ok: unknown, where: string, rule: string): asserts ok {
  if (!ok) throw new Refused(`${where}: ${rule}`);
}
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNullText = (value: unknown): value is string | null => value === null || isText(value);
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 0;
const isSha = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
const isDay = (value: unknown): value is string => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(`${value}T00:00:00Z`));
const isMoment = (value: unknown): value is string => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/.test(value)
  && !Number.isNaN(Date.parse(value));
const ITEM_ID = /^[a-z0-9]+(?:-[a-z0-9]+)*:[0-9a-f]{20}$/;

function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
const sameAbout = (value: unknown, itemId: string) => isRec(value) && Object.keys(value).length === 2
  && value.kind === "event" && value.id === itemId;

function currentOf(value: unknown): Current {
  const found = rec(value, ["content_sha256", "version", "versions", "title", "excerpt", "link", "feed_timestamp_raw"],
    "current");
  need(isSha(found.content_sha256) && isCount(found.versions)
    && (found.version === null || (isCount(found.version) && found.version >= 1 && found.version <= found.versions)),
  "current", "does not name its version as n of m");
  need(typeof found.title === "string" && typeof found.excerpt === "string" && typeof found.link === "string"
    && (found.feed_timestamp_raw === null || typeof found.feed_timestamp_raw === "string"), "current",
  "does not hold its title, excerpt, link and timestamp");
  return found as unknown as Current;
}

function heldVersionOf(value: unknown, where: string): HeldVersion {
  need(isRec(value) && isSha(value.content_sha256) && typeof value.title === "string"
    && typeof value.excerpt === "string" && typeof value.link === "string" && isMoment(value.first_seen_at)
    && isRec(value.feed_timestamp) && (value.feed_timestamp.raw === null || typeof value.feed_timestamp.raw === "string"),
  where, "is not a held version of the entry");
  return value as unknown as HeldVersion;
}

const COMMON = ["record_version", "record_kind", "note_id", "parent_note_id", "sequence", "about", "account",
  "saved_at"];
const NOTE_KEYS = [...COMMON, "follows", "text", "question", "expectation", "check_by", "basis", "saved_on", "on_latest",
  "differs", "basis_held"];
const BASIS = ["item_id", "source", "content_sha256", "version", "versions", "location", "title", "link",
  "feed_timestamp_raw"];

function recordOf(value: unknown, where: string, itemId: string, current: Current | null): NoteRecord | ClosingRecord {
  need(isRec(value) && (value.record_kind === "event_note" || value.record_kind === "closing"), `${where}.record_kind`,
    "is not an event note or a closing");
  const note = value.record_kind === "event_note";
  const found = rec(value, note ? NOTE_KEYS : [...COMMON, "closes", "text"], where);
  need(found.record_version === RECORD_VERSION && isSha(found.note_id) && isCount(found.sequence)
    && (found.parent_note_id === null || isSha(found.parent_note_id)), where, "does not name its record");
  need(sameAbout(found.about, itemId), `${where}.about`, "is not about this entry");
  const account = rec(found.account, ["user_id", "username"], `${where}.account`);
  need(isText(account.user_id) && isText(account.username) && isMoment(found.saved_at) && isText(found.text), where,
    "does not hold its account, saving time and words");
  if (!note) {
    const closes = rec(found.closes, ["ledger", "note_id"], `${where}.closes`);
    need(closes.ledger === "follow-ups" && isSha(closes.note_id), `${where}.closes`, "is not a note of this ledger");
    return found as unknown as ClosingRecord;
  }
  need((found.follows === null || isSha(found.follows)) && isNullText(found.question)
    && isNullText(found.expectation) && (found.check_by === null || isDay(found.check_by)), where,
  "does not hold its follows, question, expectation and date");
  const event = rec(rec(found.basis, ["event"], `${where}.basis`).event, BASIS, `${where}.basis.event`);
  need(event.item_id === itemId && isSha(event.content_sha256) && isCount(event.versions)
    && (event.version === null || isCount(event.version)) && typeof event.title === "string"
    && typeof event.link === "string", `${where}.basis.event`, "does not name the entry version it was saved on");
  const on = rec(found.saved_on, ["version", "versions"], `${where}.saved_on`);
  need(on.version === event.version && on.versions === event.versions, `${where}.saved_on`,
    "is not the version its basis names");
  need(typeof found.on_latest === "boolean" && typeof found.basis_held === "boolean" && Array.isArray(found.differs)
    && found.differs.every((field) => DIFFERING.includes(field as Differing)), where,
  "does not say whether it is on the latest version and what differs");
  need(found.on_latest === (current !== null && event.content_sha256 === current.content_sha256), `${where}.on_latest`,
    "does not follow from the versions");
  need(!found.on_latest || (found.differs as unknown[]).length === 0, `${where}.differs`,
    "lists differences on the latest version");
  return found as unknown as NoteRecord;
}

function threadOf(value: unknown, itemId: string, records: (NoteRecord | ClosingRecord)[]): EntryThread {
  const thread = rec(value, ["about", "ledger", "state", "latest_note_id", "notes", "question", "expectation",
    "check_by", "due", "opening_words", "last_saved_at", "closed"], "thread");
  need(sameAbout(thread.about, itemId) && thread.ledger === "follow-ups", "thread", "is not this entry's thread");
  const last = records[records.length - 1];
  const notes = records.filter((one) => one.record_kind === "event_note");
  need(isSha(thread.latest_note_id) && thread.latest_note_id === notes[notes.length - 1]?.note_id, "thread",
    "does not name this entry's latest note");
  need(isCount(thread.notes) && thread.notes >= 1 && thread.notes <= notes.length && isNullText(thread.question)
    && isNullText(thread.expectation) && isText(thread.opening_words), "thread", "does not hold its words");
  need(thread.check_by === null || isDay(thread.check_by), "thread.check_by", "is not a date");
  need(["overdue", "due", "later", "undated"].includes(thread.due as string)
    && (thread.due === "undated") === (thread.check_by === null), "thread.due", "does not follow from its date");
  need(isMoment(thread.last_saved_at), "thread.last_saved_at", "is not a time");
  if (thread.state === "open") {
    need(thread.closed === null && last.record_kind === "event_note", "thread.state",
      "is open although the last record is a closing");
  } else {
    need(thread.state === "closed" && last.record_kind === "closing", "thread.state",
      "is not open or closed as the last record says");
    const closed = rec(thread.closed, ["note_id", "saved_at"], "thread.closed");
    need(closed.note_id === last.note_id && closed.saved_at === last.saved_at, "thread.closed",
      "is not the last record");
  }
  return thread as unknown as EntryThread;
}

/** Why a served follow-up cannot be read, naming the place and rule (never a value), or null when it can. `itemId` is
 * the entry that was asked for. */
export function followUpRefusal(body: unknown, itemId: string): string | null {
  try {
    const found = rec(body, ["view_version", "item_id", "held", "current", "versions", "archive", "records", "thread",
      "ledger"], "reply");
    need(found.view_version === FOLLOW_UP_VIEW_VERSION, "view_version", "is not the version this page reads");
    need(typeof found.item_id === "string" && ITEM_ID.test(found.item_id) && found.item_id === itemId, "item_id",
      "is not the entry that was asked for");
    need(typeof found.held === "boolean" && (found.held === (found.current !== null)), "held",
      "does not follow from the version on screen");
    const current = found.current === null ? null : currentOf(found.current);
    need(Array.isArray(found.versions), "versions", "is not a list");
    found.versions.forEach((one, at) => heldVersionOf(one, `versions[${at}]`));
    need(current === null || current.versions === found.versions.length, "current.versions",
      "is not the number of versions held");
    // An archive that is not read (missing or unreadable) holds no version and numbers none.
    const archive = rec(found.archive, ["state", "problem"], "archive");
    need(["ok", "missing", "unreadable", "imported"].includes(archive.state as string)
      && (archive.state === "unreadable" ? isText(archive.problem) : archive.problem === null)
      && (archive.state === "ok" || archive.state === "imported" || (found.versions.length === 0
        && (current === null || current.version === null))), "archive",
    "is not the state of what numbers the versions, with its problem only when it cannot be read");
    const ledger = rec(found.ledger, ["state", "problem", "latest"], "ledger");
    need(Array.isArray(found.records), "records", "is not a list");
    const records = found.records.map((one, at) => recordOf(one, `records[${at}]`, itemId, current));
    need(records.every((one, at) => at === 0 || one.sequence > records[at - 1].sequence), "records",
      "are not in the order they were saved");
    if (ledger.state === "valid") {
      need(ledger.problem === null && (ledger.latest === null || isSha(ledger.latest)), "ledger",
        "is not a valid ledger with its latest id");
      need(records.length === 0 || ledger.latest !== null, "ledger.latest", "is missing although records are listed");
    } else {
      need(ledger.state === "invalid" && isText(ledger.problem) && ledger.latest === null && records.length === 0
        && found.thread === null, "ledger", "is not an invalid ledger that lists nothing");
    }
    need((found.thread === null) === (records.length === 0), "thread", "does not follow from the records");
    if (found.thread !== null) threadOf(found.thread, itemId, records);
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return "reply: is not shaped as expected";
    throw error;
  }
}

const detailOf = (body: unknown): string | null => (isRec(body) && typeof body.detail === "string" ? body.detail
  : null);
const encoded = (itemId: string) => encodeURIComponent(itemId);

/** One GET: the entry's follow-up, shown only after the reader has accepted it. */
export async function fetchFollowUp(itemId: string, signal?: AbortSignal): Promise<Loaded<FollowUpView>> {
  let response: Response;
  try {
    response = await fetch(`/api/events/inbox/${encoded(itemId)}/follow-up`, { signal,
      headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const message = detailOf(body) ?? `Unexpected response (${response.status}).`;
  if (response.status === 404) return { state: "missing", message };
  if (!response.ok) return { state: "error", message };
  const refusal = followUpRefusal(body, itemId);
  return refusal === null ? { state: "ready", data: body as FollowUpView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}

// ---------------------------------------------------------------- writing a note

export type NoteBody = { parent_note_id: string | null; origin: { item_id: string; content_sha256: string };
  follows: string | null; text: string; question: string | null; expectation: string | null; check_by: string | null };
export type Draft = { text: string; question: string; expectation: string; checkBy: string; follows: string | null };

const orNull = (value: string) => (serverTrim(value) === "" ? null : serverTrim(value));

/** The request for the draft: bound to the version on screen and to the ledger's latest record (the parent). An empty
 * question, expectation or date is null; the owner's words are trimmed as the server stores them, never changed. */
export function noteBody(view: FollowUpView, draft: Draft): NoteBody {
  if (view.current === null) throw new Error("A note needs the entry's version on screen.");
  return { parent_note_id: view.ledger.latest, origin: { item_id: view.item_id,
    content_sha256: view.current.content_sha256 }, follows: draft.follows, text: serverTrim(draft.text),
  question: orNull(draft.question), expectation: orNull(draft.expectation), check_by: orNull(draft.checkBy) };
}

/** What the thread's latest note makes `follows`: that note's id, or null when the entry has no thread. */
export const followsOf = (view: FollowUpView): string | null => view.thread?.latest_note_id ?? null;

/** Whether the closing control is offered: only while the thread is open. */
export const canClose = (view: FollowUpView): boolean => view.thread?.state === "open" && view.ledger.state === "valid";

/** Save one note: one POST with the follow-up header and the account binding. 201 holding the whole sent request
 * (desk.ts `isSent`, the settle read's own rule) is "saved"; a 409 with exactly {detail, latest} and another 4xx are
 * "refused"; a 5xx, a lost reply or one that cannot be read as the sent note is "unconfirmed" and is never sent again
 * from here. */
export async function saveEventNote(itemId: string, body: NoteBody): Promise<SaveResult> {
  let response: Response;
  try {
    response = await fetch(`/api/events/inbox/${encoded(itemId)}/notes`, { method: "POST", body: JSON.stringify(body),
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
    const record = response.status === 201 && isRec(payload) && Object.keys(payload).length === 1
      ? storedNote(payload.record) : null;
    if (record !== null && isSent(record, sentNote(itemId, body))) return { state: "saved", record };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
  }
  return { state: "unconfirmed", message: UNREADABLE };
}

/** The stored event note a 201 holds: exactly the fields follow_ups.py writes. */
function storedNote(value: unknown): StoredRecord & { record_kind: "event_note" } {
  need(isRec(value) && ITEM_ID.test(String((value.about as Rec | undefined)?.id)), "record", "is not about an entry");
  const found = rec(value, [...COMMON, "follows", "text", "question", "expectation", "check_by", "basis"], "record");
  need(found.record_kind === "event_note" && found.record_version === RECORD_VERSION && isSha(found.note_id)
    && (found.parent_note_id === null || isSha(found.parent_note_id)) && isMoment(found.saved_at) && isText(found.text)
    && (found.follows === null || isSha(found.follows)) && isNullText(found.question) && isNullText(found.expectation)
    && (found.check_by === null || isDay(found.check_by)), "record", "is not an event note");
  rec(rec(found.basis, ["event"], "record.basis").event, BASIS, "record.basis.event");
  return found as unknown as StoredRecord & { record_kind: "event_note" };
}

// ---------------------------------------------------------------- what the page says

const FIELD_WORDS: Record<Differing, string> = { title: "the title", excerpt: "the excerpt", link: "the link",
  timestamp: "the feed timestamp" };

/** "Saved on version 1 of 2" (or "on a version no longer numbered" when the archive does not number it). */
export const savedOnLine = (note: NoteRecord): string => (note.saved_on.version === null
  ? "Saved on a version of the entry that the archive does not number"
  : `Saved on version ${note.saved_on.version} of ${note.saved_on.versions}`);

const NUMBER_WHY: Record<NumberedBy["state"], (view: FollowUpView) => string> = {
  unreadable: (view) => `this source's local archive cannot be read (${view.archive.problem}), so this entry's `
    + "versions cannot be counted and earlier ones cannot be shown",
  missing: () => "no local archive of this source's versions is held on this machine, so this entry's versions cannot "
    + "be counted",
  ok: (view) => `the local archive reads, but it does not hold the version on screen (it holds ${view.versions.length} `
    + `${view.versions.length === 1 ? "version" : "versions"} of this entry)`,
  imported: (view) => `the imported record's files do not hold the version on screen (they hold `
    + `${view.versions.length} ${view.versions.length === 1 ? "version" : "versions"} of this entry)`,
};

/** Why the version on screen has no number, and what can be verified all the same (its content SHA-256, which a note
 * saved here binds); null when it is numbered or nothing is on screen. */
export function versionNote(view: FollowUpView): string | null {
  const current = view.current;
  if (current === null || current.version !== null) return null;
  return `No version number: ${NUMBER_WHY[view.archive.state](view)}. What can be verified: the version on screen, by `
    + `its content SHA-256 (${current.content_sha256.slice(0, 12)}…), which a note saved here is bound to.`;
}

const NOT_HELD_WHY: Record<NumberedBy["state"], (view: FollowUpView) => string> = {
  unreadable: (view) => "Why: the inbox does not hold this entry now, and this source's local archive cannot be read "
    + `(${view.archive.problem}), so no earlier version of it can be shown.`,
  missing: () => "Why: the inbox does not hold this entry now, and no local archive of this source's versions is held "
    + "on this machine.",
  ok: () => "Why: the inbox does not hold this entry now, and the local archive can be read but holds no version "
    + "of it.",
  imported: () => "Why: the imported record's files hold no version of this entry.",
};

/** Why no version of the entry is on screen (current is null only when the inbox does not hold it and no archived
 * version of it is read); null when a version is on screen. */
export function notHeldWhy(view: FollowUpView): string | null {
  return view.current === null ? NOT_HELD_WHY[view.archive.state](view) : null;
}

/** What differs between the version a note was saved on and the entry now: "The title and the excerpt differ now.", or
 * null when the note is on the latest version. */
export function differsLine(note: NoteRecord): string | null {
  if (note.on_latest) return null;
  if (note.differs.length === 0) {
    return `This is an earlier version of the entry; its title, ${note.basis_held ? "excerpt, " : ""}link and `
      + "timestamp are unchanged.";
  }
  const words = note.differs.map((field) => FIELD_WORDS[field]);
  const list = words.length === 1 ? words[0] : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
  return `${list.charAt(0).toUpperCase()}${list.slice(1)} ${words.length === 1 ? "differs" : "differ"} now.`;
}

export type Seen = { title: string; excerpt: string | null; link: string; timestamp: string | null };

/** The entry as a note saw it: the archive's version when it is held (with its excerpt), else the note's own record
 * (which holds no excerpt). */
export function seenBy(view: FollowUpView, note: NoteRecord): Seen {
  const held = view.versions.find((one) => one.content_sha256 === note.basis.event.content_sha256);
  return held !== undefined ? { title: held.title, excerpt: held.excerpt, link: held.link,
    timestamp: held.feed_timestamp.raw }
    : { title: note.basis.event.title, excerpt: null, link: note.basis.event.link,
      timestamp: note.basis.event.feed_timestamp_raw };
}

/** The record to look for when the reply to `body` was lost, and the one a 201 must hold: a note about the entry with
 * the whole request (desk.ts `isSent`, `settleFollowUp`). */
export const sentNote = (itemId: string, body: NoteBody): Sent => ({ record_kind: "event_note",
  about: { kind: "event", id: itemId }, parent_note_id: body.parent_note_id,
  origin: { item_id: body.origin.item_id, content_sha256: body.origin.content_sha256 }, follows: body.follows,
  text: body.text, question: body.question, expectation: body.expectation, check_by: body.check_by });

/** design 5.4: the fixed sentence for a note whose version this machine does not hold. */
export const NOT_HELD_NOTE = "This machine does not hold the version this note was saved on; shown from the note's own "
  + "record.";

/** What a note shows of the entry version it was saved on when that version is not held: the facts copied into the
 * note's own record with the fixed sentence, whether or not the entry is held now. Null when the version is held. */
export function notHeldFacts(view: FollowUpView, note: NoteRecord): { sentence: string; facts: Seen } | null {
  return note.basis_held ? null : { sentence: NOT_HELD_NOTE, facts: seenBy(view, note) };
}
