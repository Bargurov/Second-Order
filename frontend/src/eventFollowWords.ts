// The words and small pure rules of a manual event's follow-up section (components/EventFollowSection.tsx) and of its
// event rows in My tracking: what the section offers (F1), its state lines, a record's version line and the note form's
// three forms. Nothing here reads or writes anything, and no line repeats the owner's own words.
import { basisLine, canWriteEvent, type EventFollowView, type EventLine } from "./eventFollowUp.ts";
import { formatDay } from "./format.ts";
import type { ManualEventView } from "./manualEvent.ts";
import { updateWords } from "./manualEventWords.ts";

/** event_follow_ups.CHANGED: the server's sentence when the event's latest version is not the one on screen. */
export const CHANGED = "The event has another latest version than the one on screen; reload to see it";
export const NOT_FOLLOWING = "You do not follow this event.";
export const LATEST_ONLY = "Notes and closings are saved on the latest version.";

/** What the section offers beside the records:
 * - "write": the note form, Reopen… and Close…, only when the page shows the latest version and the follow-up read's
 *   event is that very version and file (canWriteEvent, F1);
 * - "older": the page shows an earlier version (?version=k): LATEST_ONLY and the way to the latest;
 * - "changed": the event has another latest version than the page's: CHANGED and Reload;
 * - "none": the ledger cannot be verified or the event cannot be read: its sentence alone. */
export type Offer = "write" | "older" | "changed" | "none";

export function followOffer(view: EventFollowView, page: ManualEventView): Offer {
  if (page.version !== page.latest) return "older";
  if (view.ledger.state !== "valid" || view.event === null) return "none";
  return canWriteEvent(view, page) ? "write" : "changed";
}

/** The latest version as the newer of the two reads knows it: the follow-up read's, else the page's. */
export const latestVersion = (view: EventFollowView, page: ManualEventView): number => view.event?.version
  ?? page.latest;

const notesWord = (count: number): string => `${count} ${count === 1 ? "note" : "notes"}`;

/** "You follow this event since 20 Nov 2026 · 2 notes": an open thread, since the first note about the event; null
 * otherwise. */
export function followingLine(view: EventFollowView): string | null {
  const first = view.records.find((record) => record.record_kind === "event_follow_note");
  if (view.thread?.state !== "open" || first === undefined) return null;
  return `You follow this event since ${formatDay(first.saved_at)} · ${notesWord(view.thread.notes)}`;
}

/** A closed thread's line: "Updated after you closed it: Updated 18 Nov 2026 · new observation" when a verified update
 * came after the closing (the line UPDATED), else "Closed 20 Nov 2026. A note saved here opens it again."; null for an
 * open thread. */
export function closedLine(thread: EventLine): string | null {
  if (thread.state !== "closed" || thread.closed === null) return null;
  if (thread.line === "updated_after_closing" && thread.update !== null) {
    return `Updated after you closed it: ${updateWords(thread.update as Parameters<typeof updateWords>[0])}`;
  }
  return `Closed ${formatDay(thread.closed.saved_at)}. A note saved here opens it again.`;
}

/** The thread's basis in words, under its records: basisLine for an open thread under "Basis changed", and for any
 * thread whose event can be read but whose record's version is no longer as it was (R11: "Version k is not as it was
 * when your record named it", a closed thread's too); null otherwise. */
export function basisNote(thread: EventLine): string | null {
  const rewritten = thread.event !== null && !thread.basis_verifies;
  return rewritten || (thread.state === "open" && thread.line === "basis_changed") ? basisLine(thread) : null;
}

type Version = { version: number; sha256: string };
/** Why an opened Close… on an event may send nothing, or null when it may:
 * - the screen offers no write (`enabled` false): nothing to send and nothing to open again; the section says why;
 * - the row now shows another version, or another file of the same version, than the one Close… was opened on: the
 *   owner opens it again on the version shown (`again`), the words kept. A closing is never moved to another version
 *   without that. */
export type CloseHold = { why: string | null; again: boolean } | null;

export function closeHold(opened: Version, drawn: Version, enabled: boolean): CloseHold {
  if (!enabled) return { why: null, again: false };
  if (opened.version === drawn.version && opened.sha256 === drawn.sha256) return null;
  const why = opened.version === drawn.version
    ? `Version ${drawn.version} is not as it was when this closing was opened. Nothing is sent until you choose Close… `
      + "again; your words are kept."
    : `This closing was opened on version ${opened.version}; the event's latest version is now ${drawn.version}. `
      + `Nothing is sent until you choose Close… again, on version ${drawn.version}; your words are kept.`;
  return { why, again: true };
}

/** "Saved on version 1" for a note, "Closed on version 1" for a closing: the version the record named. */
export const recordVersionLine = (kind: "note" | "closing", version: number): string =>
  `${kind === "closing" ? "Closed" : "Saved"} on version ${version}`;

/** The note form's three forms: a first note opens the thread (Follow…), a note on an open thread (Add a note…), and a
 * note on a closed thread reopens it (Reopen…, or Add a note… when no update came after the closing). */
export type FormKind = "follow" | "add" | "reopen";
export const formKind = (view: EventFollowView): FormKind => (view.thread === null ? "follow"
  : view.thread.state === "closed" ? "reopen" : "add");
export const FORM_WORDS: Record<FormKind, { heading: string; save: string }> = {
  follow: { heading: "Follow with a note", save: "Save the note" },
  add: { heading: "Add a note", save: "Save the note" },
  reopen: { heading: "Reopen with a note", save: "Save the note and reopen" },
};

/** "Saved once, on version 2, with this server's time.": the version captured when the form was opened. */
export const savedOnceLine = (version: number): string => `Saved once, on version ${version}, with this server's time.`;

/** Today as the server dates a check-by (its UTC date), for the date field's minimum when the server's own day is not
 * known. */
export const todayUtc = (now: Date): string => now.toISOString().slice(0, 10);

/** The arrival an address asks for: "#reopen" opens the note form on a closed thread, "#follow" brings the section
 * into view. */
export const arrivalOf = (hash: string): "reopen" | "follow" | null => (hash === "#reopen" ? "reopen"
  : hash === "#follow" ? "follow" : null);

/** A plain Reload's address: the page itself without its fragment (the same address with a fragment only scrolls). */
export const reloadHref = (location: { pathname: string; search: string }): string =>
  `${location.pathname}${location.search}`;
