// The news-first Event Inbox's list rules: how many rows show (pages of eight), what the counter says, when the inbox
// was last refreshed, the date a row shows, and the one line that names sources at fault. Times are read from the
// server's own UTC digits, never through the browser's time zone. Nothing here requests or writes anything.
import { processingLabel, type InboxItem, type InboxSource, type ProcessingRow } from "./inbox.ts";

/** Rows shown at first, and added by each "Show more". */
export const PAGE = 8;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const UTC_STAMP = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::\d{2}(?:\.\d{1,6})?)?\+00:00$/;

/** The rows to show after one more "Show more": eight more, never past the total. */
export function nextShown(shown: number, total: number): number {
  return Math.min(Math.max(shown, PAGE) + PAGE, total);
}

/** "Showing 8 of 47", "Showing all 5", or nothing when nothing matches. */
export function countLine(shown: number, total: number): string {
  if (total === 0) return "";
  return shown >= total ? `Showing all ${total}` : `Showing ${shown} of ${total}`;
}

function day(stamp: string | null): { date: string; time: string } | null {
  const match = stamp ? UTC_STAMP.exec(stamp) : null;
  if (!match) return null;
  const month = MONTHS[Number(match[2]) - 1];
  return month ? { date: `${Number(match[3])} ${month} ${match[1]}`, time: `${match[4]}:${match[5]}` } : null;
}

/** "17 Nov 2026, 09:42 UTC" from the server's UTC stamp; null for anything else. */
export function shortStamp(stamp: string | null): string | null {
  const parts = day(stamp);
  return parts ? `${parts.date}, ${parts.time} UTC` : null;
}

/** When the inbox was last refreshed: the latest attempt any source records; null when none was made. */
export function lastRefreshed(sources: InboxSource[]): string | null {
  const stamps = sources.map((source) => source.last_attempt?.started_at ?? null).filter((stamp) => shortStamp(stamp));
  return stamps.length ? shortStamp(stamps.sort().at(-1)!) : null;
}

/** The feed's own UTC day for a row; "timestamp unclear" when the feed gives one the server could not read as an instant
 * (a placeholder time, a contradictory zone), shown in full on the Event overview; "no feed date" when it gives none. */
export function rowDate(item: InboxItem): string {
  const date = day(item.feed_timestamp.instant_utc)?.date;
  if (date) return date;
  return (item.feed_timestamp.raw ?? "").trim() ? "timestamp unclear" : "no feed date";
}

const AT_FAULT = new Set(["failed", "not_requested", "unreadable"]);

/** The one line naming sources at fault after the latest refresh: the source itself when one, a count when several. */
export function faultLine(sources: InboxSource[]): { count: number; text: string } | null {
  const faults = sources.filter((source) => AT_FAULT.has(source.state));
  if (faults.length === 0) return null;
  if (faults.length > 1) {
    return { count: faults.length, text: `${faults.length} sources had a problem at the latest refresh; their entries ` +
      "may be out of date or not shown." };
  }
  const [source] = faults;
  const when = shortStamp(source.last_attempt?.started_at ?? null);
  const at = when ? ` (${when})` : "";
  const text = source.state === "unreadable"
    ? `${source.label}: its local record cannot be read, so its entries are not shown.`
    : source.state === "failed"
      ? `${source.label}: the latest refresh failed${at}; its entries may be out of date.`
      : `${source.label}: not requested at the latest refresh${at}; its entries may be out of date.`;
  return { count: 1, text };
}

/** The publisher's short name a row shows: the part of the source's label before its colon ("BLS"). */
export function shortSource(label: string): string {
  const cut = label.indexOf(":");
  return cut > 0 ? label.slice(0, cut) : label;
}

/** The processing tag a row shows: whatever the local records hold (a prepared triage included), none without a record. */
export function rowProcessing(row: ProcessingRow | undefined): { label: string; tone: "none" | "done" | "warn" } | null {
  const shown = processingLabel(row);
  return shown.label === "Not processed" ? null : shown;
}

/** The entries without a readable feed time (the server gave no instant), in the list's order. */
export function withoutFeedTime(items: InboxItem[]): InboxItem[] {
  return items.filter((item) => !item.feed_timestamp.instant_utc);
}

/** One line counting the entries without a readable feed time, which the server lists after every dated entry, while
 * at least one of them lies past the rows shown; empty otherwise. */
export function undatedNote(items: InboxItem[], shown: number): string {
  if (withoutFeedTime(items.slice(shown)).length === 0) return "";
  const count = withoutFeedTime(items).length;
  return count === 1 ? "1 entry without a readable feed time is listed after the dated ones."
    : `${count} entries without a readable feed time are listed after the dated ones.`;
}

/** The counter while the list is narrowed to entries without a readable feed time. */
export function undatedCount(shown: number, total: number): string {
  const line = countLine(shown, total);
  return line ? `${line} without a readable feed time` : "";
}

/** The triage results open when the reader left: their entries, response mode and re-request ticks, and the result
 * row whose Analyze this event was chosen (null when Analyze came from elsewhere). Restoring them is a read. */
export type TriageReturn = { ids: string[]; mode: "simulated" | "paid"; reprocess: string[]; focus: string | null };

/** Where the reader was in the Event Inbox when they went to Analyze an event: the filters, "Show only these", the
 * rows shown, the selection for triage, the entry they chose (null for the empty form) and any open triage results. */
export type InboxReturn = { topic: string; source: string; undated: boolean; shown: number; selected: string[];
  anchor: string | null; triage: TriageReturn | null };

export const strings = (value: unknown): value is string[] => Array.isArray(value) && value.every((id) => typeof id === "string");

export function parseTriage(value: unknown): TriageReturn | null | undefined {
  if (value === null) return null;
  if (typeof value !== "object" || Array.isArray(value)) return undefined;
  const triage = value as Record<string, unknown>;
  return (triage.mode === "simulated" || triage.mode === "paid") && strings(triage.ids) && triage.ids.length > 0 &&
    strings(triage.reprocess) && (triage.focus === null || typeof triage.focus === "string")
    ? { ids: triage.ids, mode: triage.mode, reprocess: triage.reprocess, focus: triage.focus as string | null } : undefined;
}

export type NoteStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;
const RETURN_KEY = "second-order:event-inbox-return";

/** A return note as written by leaveReturn, or null for anything else (absent, malformed or another shape). */
export function parseReturn(raw: string | null): InboxReturn | null {
  if (!raw) return null;
  let value: unknown;
  try { value = JSON.parse(raw); } catch { return null; }
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const note = value as Record<string, unknown>;
  const triage = parseTriage(note.triage);
  const ok = typeof note.topic === "string" && typeof note.source === "string" && typeof note.undated === "boolean" &&
    Number.isInteger(note.shown) && (note.shown as number) >= 1 && strings(note.selected) &&
    (note.anchor === null || typeof note.anchor === "string") && triage !== undefined;
  return ok ? { topic: note.topic as string, source: note.source as string, undated: note.undated as boolean,
    shown: note.shown as number, selected: note.selected as string[], anchor: note.anchor as string | null,
    triage: triage ?? null } : null;
}

/** Leave the note for the way back; a storage that is blocked or full leaves none, and the inbox starts afresh. */
export function leaveReturn(storage: NoteStorage | null, value: InboxReturn): void {
  try { storage?.setItem(RETURN_KEY, JSON.stringify(value)); } catch { /* No note: the inbox starts from its defaults. */ }
}

/** The note, if one is waiting; reading does not remove it (a development double render reads it twice). */
export function readReturn(storage: NoteStorage | null): InboxReturn | null {
  try { return parseReturn(storage?.getItem(RETURN_KEY) ?? null); } catch { return null; }
}

/** Remove the note once the inbox has used it, so only the visit that follows Analyze an event is restored from it. */
export function clearReturn(storage: NoteStorage | null): void {
  try { storage?.removeItem(RETURN_KEY); } catch { /* Nothing to clear. */ }
}
