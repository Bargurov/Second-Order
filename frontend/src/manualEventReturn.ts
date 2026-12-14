// The manual event page's way back from Analyze, and the one address every link from an event to Fuels uses. A leaf
// module (it imports nothing), so the home's helpers (homeFeed.ts) and the page share them without a cycle.
//
// Analyze opened on the event page leaves this note; Analyze's back link reads it (backFromAnalyze) and the page, when it
// opens, reads it, clears it and focuses the report left from. The home leaves a note of its own; each clears the other's
// (leaveHomeReturn, leaveEventReturn), so at most one waits and the way back is never ambiguous.
import type { NoteStorage } from "./inboxList.ts";

/** What the page held when the reader left it for Analyze: the event, the version asked for in the address (null: the
 * latest, as the address without ?version= shows it) and the report's entry id (null: an empty form was opened). */
export type EventReturn = { v: 1; event: string; version: number | null; member: string | null };

export const EVENT_RETURN_KEY = "second-order:manual-event-return";

/** The event page's address; `?version=` only when a version was asked for. */
export const eventHref = (id: string, version: number | null): string =>
  `/events/event/${id}${version === null ? "" : `?version=${version}`}`;

/** The Fuels page opened from an event, carrying the version on screen so Fuels marks what that version cites and
 * leads back to it. */
export const fuelsHref = (id: string, version: number, anchor: "prices" | "weekly" | "barrel"): string =>
  `/fuels?event=${encodeURIComponent(id)}&version=${version}#${anchor}`;

/** A note as written by leaveEventReturn, or null for anything else (absent, malformed, another shape or version). */
export function parseEventReturn(raw: string | null): EventReturn | null {
  if (!raw) return null;
  let value: unknown;
  try { value = JSON.parse(raw); } catch { return null; }
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const note = value as Record<string, unknown>;
  const ok = note.v === 1 && typeof note.event === "string" && /^[a-z0-9-]+$/.test(note.event)
    && (note.version === null || (Number.isInteger(note.version) && (note.version as number) >= 1))
    && (note.member === null || (typeof note.member === "string" && note.member !== ""));
  return ok ? { v: 1, event: note.event as string, version: note.version as number | null,
    member: note.member as string | null } : null;
}

/** The note, if one is waiting; reading does not remove it (a development double render reads it twice). */
export function readEventReturn(storage: NoteStorage | null): EventReturn | null {
  try { return parseEventReturn(storage?.getItem(EVENT_RETURN_KEY) ?? null); } catch { return null; }
}

/** Remove the note once the page has used it (or the home has written its own). */
export function clearEventReturn(storage: NoteStorage | null): void {
  try { storage?.removeItem(EVENT_RETURN_KEY); } catch { /* Nothing to clear. */ }
}

/** This tab's sessionStorage, or null where the browser refuses it (the way back is then the Events home). */
export function tabStorage(): Storage | null {
  try { return window.sessionStorage; } catch { return null; }
}

/** Analyze's way back: to the event only when a note from the event page waits and names the very report Analyze shows
 * (`entryId`, its ?inbox= id); a note for another report, or none, leaves the Events home. */
export function backFromAnalyze(storage: NoteStorage | null, entryId: string | null):
  { href: string; label: string } {
  const note = readEventReturn(storage);
  return note === null || entryId === null || note.member !== entryId ? { href: "/", label: "← Events" }
    : { href: eventHref(note.event, note.version), label: "← Back to the event" };
}
