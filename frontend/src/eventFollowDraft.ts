// The owner's words on a manual event's page that the server did not save (components/EventFollowSection.tsx). Any
// send from the page's note form or its Close… that does not end "saved" (a refusal of any kind, "not_saved",
// "unknown", a 5xx, a lost reply) keeps them in this tab's sessionStorage, under second-order:event-follow-draft:<event
// id>, in a slot of their own kind: a note's and a closing's are kept side by side, each with the words of every field,
// the version and SHA-256 they were written on, the account the page was bound to and the whole request that sent them.
// Words never sent are kept too, with no request (they can never be found saved): Close…'s when a read shows the thread
// no longer open, and a form's or Close…'s on screen when Reload is chosen. A send that ends "saved" drops its own kind
// only. The next load of that event's page takes them (read, then removed): another account's stay as they are and are
// never shown; a kind whose whole request a record holds, by that account (eventFollowUp.isEventSent, the one rule of
// F2), was saved and does not come back; the others go back where they can be saved, on the version now on screen, or
// are shown and kept. Nothing is ever sent without Save. Leaving the page asks for any words on screen that are not the
// kept ones, decided as the page is left. Written as manualEventReturn.ts writes its note: storage that refuses is no
// storage. The words go nowhere but this tab's storage. Pure: the storage and the account are passed in.
import type { Closer } from "./components/CloseFollowUp.tsx";
import { isEventSent, type EventSent } from "./eventFollowUp.ts";
import type { NoteStorage } from "./inboxList.ts";
import { serverTrim } from "./serverText.ts";

export const DRAFT_KEY = "second-order:event-follow-draft:";
export const draftKey = (id: string): string => `${DRAFT_KEY}${id}`;

export type Kind = "note" | "closing";
/** The note form's four fields, as the form holds them ("" for a field left empty). */
export type NoteWords = { text: string; question: string; expectation: string; checkBy: string };
type SentNote = Extract<EventSent, { record_kind: "event_follow_note" }>;
type SentClosing = Extract<EventSent, { record_kind: "closing" }>;
/** One kind's kept words, as the server would store them: the version and SHA-256 they were written on, the account the
 * page was bound to (null without accounts), and the whole request that sent them (null: never sent). */
type Slot<S, W> = { account: string | null; version: number; sha256: string; sent: S | null; words: W };
export type KeptNote = Slot<SentNote, NoteWords>;
export type KeptClosing = Slot<SentClosing, { text: string }>;
/** An event's kept words: a note's, a closing's, or both (never neither). */
export type Kept = { v: 3; event: string; note: KeptNote | null; closing: KeptClosing | null };

const kindOf = (sent: EventSent): Kind => (sent.record_kind === "closing" ? "closing" : "note");

/** The words of a send, as the request carried them, with the version it was written on, the account and the request. */
function partOf(sent: EventSent, account: string | null): KeptNote | KeptClosing {
  const at = { account, version: sent.origin.version, sha256: sent.origin.sha256 };
  return sent.record_kind === "closing" ? { ...at, sent, words: { text: sent.text } }
    : { ...at, sent, words: { text: sent.text, question: sent.question ?? "", expectation: sent.expectation ?? "",
      checkBy: sent.check_by ?? "" } };
}

/** Note words on screen that were never sent, as the server would store them. */
export const unsentNote = (account: string | null, at: { version: number; sha256: string }, words: NoteWords):
  KeptNote => ({ account, version: at.version, sha256: at.sha256, sent: null, words: { text: serverTrim(words.text),
  question: serverTrim(words.question), expectation: serverTrim(words.expectation), checkBy: words.checkBy } });
/** Closing words on screen that were never sent, as the server would store them. */
export const unsentClosing = (account: string | null, at: { version: number; sha256: string }, text: string):
  KeptClosing => ({ account, version: at.version, sha256: at.sha256, sent: null, words: { text: serverTrim(text) } });

type Rec = Record<string, unknown>;
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const exactly = (value: unknown, keys: readonly string[]): value is Rec => isRec(value)
  && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key));
const NOTE_FIELDS = ["text", "question", "expectation", "checkBy"] as const;
const isSha = (value: unknown): boolean => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
const nullOr = (value: unknown, ok: (one: unknown) => boolean): boolean => value === null || ok(value);
const isText = (value: unknown): boolean => typeof value === "string";
const isDay = (value: unknown): boolean => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
const SENT_KEYS: Record<Kind, readonly string[]> = {
  note: ["record_kind", "event_id", "request_id", "origin", "parent_note_id", "follows", "text", "question",
    "expectation", "check_by"],
  closing: ["record_kind", "event_id", "request_id", "origin", "parent_note_id", "closes", "text"] };

const sameWords = (a: Rec, b: Rec): boolean => Object.keys(a).length === Object.keys(b).length
  && Object.keys(a).every((key) => a[key] === b[key]);

/** A kept request: an EventSent of the slot's kind, about this event, its origin the slot's version, its words the
 * slot's. */
function isSent(value: unknown, kind: Kind, event: string, slot: Rec): boolean {
  if (!exactly(value, SENT_KEYS[kind]) || !exactly(value.origin, ["id", "version", "sha256"])) return false;
  const origin = value.origin;
  if (value.event_id !== event || origin.id !== event || origin.version !== slot.version
    || origin.sha256 !== slot.sha256 || typeof value.request_id !== "string" || !/^[0-9a-f]{32}$/.test(value.request_id)
    || !nullOr(value.parent_note_id, isSha) || !isText(value.text)) return false;
  const fits = kind === "closing" ? value.record_kind === "closing" && isSha(value.closes)
    : value.record_kind === "event_follow_note" && nullOr(value.follows, isSha) && nullOr(value.question, isText)
      && nullOr(value.expectation, isText) && nullOr(value.check_by, isDay);
  return fits && sameWords(partOf(value as EventSent, null).words, slot.words as Rec);
}

function isPart(value: unknown, kind: Kind, event: string): boolean {
  if (!exactly(value, ["account", "version", "sha256", "sent", "words"])) return false;
  const fields: readonly string[] = kind === "note" ? NOTE_FIELDS : ["text"];
  const words = value.words;
  return (value.account === null || (typeof value.account === "string" && value.account !== ""))
    && Number.isInteger(value.version) && (value.version as number) >= 1 && isSha(value.sha256)
    && exactly(words, fields) && fields.every((field) => typeof words[field] === "string")
    && fields.some((field) => words[field] !== "")
    && (kind === "closing" || /^(\d{4}-\d{2}-\d{2})?$/.test(words.checkBy as string))
    && (value.sent === null || isSent(value.sent, kind, event, value));
}

/** Kept words as this module writes them for the event `id`, or null for anything else (absent, malformed, another
 * event's, another shape, the earlier v:2 among them, or neither kind). */
export function parseKept(raw: string | null, id: string): Kept | null {
  if (!raw) return null;
  let value: unknown;
  try { value = JSON.parse(raw); } catch { return null; }
  if (!exactly(value, ["v", "event", "note", "closing"]) || value.v !== 3 || value.event !== id) return null;
  if (value.note === null && value.closing === null) return null;
  const ok = (value.note === null || isPart(value.note, "note", id))
    && (value.closing === null || isPart(value.closing, "closing", id));
  return ok ? value as Kept : null;
}

function dropAll(storage: NoteStorage | null, id: string): void {
  try { storage?.removeItem(draftKey(id)); } catch { /* Nothing kept. */ }
}

/** Write `kept` (the key goes when it holds neither kind); false when the storage refuses. */
function write(storage: NoteStorage | null, kept: Kept): boolean {
  try {
    if (kept.note === null && kept.closing === null) storage?.removeItem(draftKey(kept.event));
    else storage?.setItem(draftKey(kept.event), JSON.stringify(kept));
    return true;
  } catch {
    return false;
  }
}

/** The event's kept words, left in place. */
export function peekKept(storage: NoteStorage | null, id: string): Kept | null {
  try { return parseKept(storage?.getItem(draftKey(id)) ?? null, id); } catch { return null; }
}

/** The event's kept words, removed as they are read; a malformed value is removed too. */
export function takeKept(storage: NoteStorage | null, id: string): Kept | null {
  let raw: string | null;
  try { raw = storage?.getItem(draftKey(id)) ?? null; } catch { return null; }
  if (raw !== null) dropAll(storage, id);
  return parseKept(raw, id);
}

/** Put kept words back as they are (the ones a load shows but cannot put back); a storage that refuses keeps none. */
export function putKept(storage: NoteStorage | null, kept: Kept): void {
  if (!write(storage, kept)) dropAll(storage, kept.event);
}

/** Change one kind's slot, leaving the other kind's words as they are. When that cannot be written, older words of that
 * kind are removed so they never come back instead (and, should even that fail, the key). */
function setKind(storage: NoteStorage | null, id: string, kind: Kind, part: KeptNote | KeptClosing | null): void {
  const now: Kept = peekKept(storage, id) ?? { v: 3, event: id, note: null, closing: null };
  if (part === null && now[kind] === null) return;
  if (write(storage, { ...now, [kind]: part }) || now[kind] === null) return;
  if (part === null || !write(storage, { ...now, [kind]: null })) dropAll(storage, id);
}

/** Keep the words of a send in its kind's slot, with the account the page is bound to (null without accounts). */
export const keepSent = (storage: NoteStorage | null, sent: EventSent, account: string | null): void =>
  setKind(storage, sent.event_id, kindOf(sent), partOf(sent, account));

/** Drop one kind's kept words; the other kind's stay. */
export const dropKind = (storage: NoteStorage | null, id: string, kind: Kind): void =>
  setKind(storage, id, kind, null);

/** Keep words shown on the page in `kind`'s slot. `part` is those words as never sent. When the slot already holds
 * these very words, by this account, it stays as it is (with the request that sent them, if any); else `earlier`, the
 * slot a load put back, when it holds them; else `part`. Returns the slot meant to be kept now. */
export function keepShown<P extends KeptNote | KeptClosing>(storage: NoteStorage | null, id: string, kind: Kind,
  part: P, earlier: P | null = null): P {
  const same = (one: P | null): one is P => one !== null && one.account === part.account
    && sameWords(one.words, part.words);
  const now = (peekKept(storage, id)?.[kind] ?? null) as P | null;
  if (same(now)) return now;
  const kept = same(earlier) ? earlier : part;
  setKind(storage, id, kind, kept);
  return kept;
}

/** Whether a record of the read is the kept words' whole sent request, by their account (none compared without
 * accounts, as a 201 is not): F2's one rule, isEventSent. Words never sent are never saved. */
export function wasSaved(part: KeptNote | KeptClosing, records: readonly unknown[]): boolean {
  const sent = part.sent;
  const account = part.account === null ? null : { user_id: part.account };
  return sent !== null && records.some((record) => isEventSent(record, sent, account));
}

type Ends = { state: string };
/** A save's send and its settling read, each keeping the sent words in their kind's slot unless it ends "saved"
 * (`clears`, the save's own rule that the record is the whole request), which drops that kind only. The outcome, or an
 * error, is passed on unchanged: nothing is sent again. `account`: the account the page is bound to, or null. */
export function keepingSends<B, O extends Ends, P extends Ends>(storage: NoteStorage | null, sends: {
  send: (body: B) => Promise<O>; sentOf: (body: B) => EventSent; settle: (sent: EventSent) => Promise<P>;
  clears: (outcome: O | P, sent: EventSent) => boolean }, account: string | null): {
  send: (body: B) => Promise<O>; settle: (sent: EventSent) => Promise<P> } {
  async function ends<T extends O | P>(sent: EventSent, run: () => Promise<T>): Promise<T> {
    let outcome: T;
    try {
      outcome = await run();
    } catch (error) {
      keepSent(storage, sent, account);
      throw error;
    }
    if (outcome.state === "saved" && sends.clears(outcome, sent)) dropKind(storage, sent.event_id, kindOf(sent));
    else keepSent(storage, sent, account);
    return outcome;
  }
  return { send: (body) => ends(sends.sentOf(body), () => sends.send(body)),
    settle: (sent) => ends(sent, () => sends.settle(sent)) };
}

/** The event page's Close…: the same closer, its send and settling read keeping the words (eventCloser's sentOf is an
 * EventSent). My tracking's Close… keeps nothing. */
export function keepingCloser(storage: NoteStorage | null, closer: Closer, account: string | null): Closer {
  const kept = keepingSends(storage, { send: closer.send, sentOf: (body) => closer.sentOf(body) as EventSent,
    settle: closer.settle, clears: closer.clears }, account);
  return { ...closer, send: kept.send, settle: (sent) => kept.settle(sent as EventSent) };
}

const sameNote = (kept: NoteWords, shown: NoteWords): boolean => kept.text === serverTrim(shown.text)
  && kept.question === serverTrim(shown.question) && kept.expectation === serverTrim(shown.expectation)
  && kept.checkBy === shown.checkBy;

/** Whether leaving the page would lose words: the note's on screen (the form's, or those shown read-only) or
 * Close…'s, when they hold anything and are not the kept words of their kind, compared as the server stores them.
 * Asked as the page is left, against what the storage holds then. */
export function unkept(kept: Kept | null, screen: { note: NoteWords | null; closing: string | null }): boolean {
  const { note, closing } = screen;
  const noteHeld = note !== null && NOTE_FIELDS.some((field) => serverTrim(note[field]) !== "");
  const closingHeld = closing !== null && serverTrim(closing) !== "";
  return (noteHeld && !(kept?.note && sameNote(kept.note.words, note)))
    || (closingHeld && kept?.closing?.words.text !== serverTrim(closing));
}

/** Whether a kind's kept words go back where they would be saved: a note into the note form (Reopen with a note on a
 * closed thread), a closing into Close… on a thread still open; only on a page that can write. */
export const putBack = (kind: Kind, writable: boolean, open: boolean): boolean => writable
  && (kind === "note" || open);

export type Back<P> = { part: P; put: boolean } | null;
export type Plan = { note: Back<KeptNote>; closing: Back<KeptClosing>; saved: Kind[]; keep: Kept | null };

/** One kind's place in a load's plan (restorePlan). */
function placeOf<P extends KeptNote | KeptClosing>(kind: Kind, part: P | null, records: readonly unknown[],
  bound: string | null, writable: boolean, open: boolean): { back: Back<P>; saved: boolean; keep: P | null } {
  if (part === null) return { back: null, saved: false, keep: null };
  if (part.account !== bound) return { back: null, saved: false, keep: part };
  if (wasSaved(part, records)) return { back: null, saved: true, keep: null };
  const put = putBack(kind, writable, open);
  return { back: { part, put }, saved: false, keep: put ? null : part };
}

/** What a load does with the words it took (F2: nothing is ever sent again). Words kept for another account than the
 * one the page is bound to now (`bound`; null without accounts) stay as they are and are not shown. A kind is `saved`
 * only when a record of the read is its whole sent request by that account (isEventSent; without accounts there is
 * one account, and the account is not compared, as a 201 is not): it does not come back. A request id found on a record
 * that is not the request sent is not saved. The others go back where they can be saved (`put`) or are shown; those
 * shown, and another account's, are kept again (`keep`) for the next load. */
export function restorePlan(kept: Kept, records: readonly unknown[], bound: string | null, writable: boolean,
  open: boolean): Plan {
  const note = placeOf("note", kept.note, records, bound, writable, open);
  const closing = placeOf("closing", kept.closing, records, bound, writable, open);
  const saved: Kind[] = [...(note.saved ? ["note" as const] : []), ...(closing.saved ? ["closing" as const] : [])];
  const keep: Kept | null = note.keep === null && closing.keep === null ? null
    : { v: 3, event: kept.event, note: note.keep, closing: closing.keep };
  return { note: note.back, closing: closing.back, saved, keep };
}

export const restoredLine = (kind: Kind, version: number): string => `Your unsaved words from version ${version} `
  + `are back. Nothing is saved until you choose ${kind === "note" ? "Save" : "Yes, close it"}.`;
export const keptLine = (version: number): string =>
  `Your unsaved words from version ${version} are kept in this tab until this page can save them.`;
/** Words a load found saved, by their whole request. */
export const savedLine = (kinds: Kind[]): string => (kinds.length === 2 ? "Your note and your closing were saved."
  : `Your ${kinds[0]} was saved.`);
/** Why kept closing words cannot go back into Close… on a page that can write. */
export const NOT_OPEN = "A closing is saved only on an open thread.";
/** The event page's leave-page question, for a note's words and Close…'s alike. */
export const LEAVE_WORDS = "Discard your unsaved words?";
