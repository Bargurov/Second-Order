// The fuels page's freshness line and its stale-data notice (spec 0.5.62). Pure functions over the checked reply
// (fuels.ts) and the page clock: how many UTC calendar days have passed since the retrieval, whether a refresh is due,
// and the words. Display only: nothing here is stored or scored, and nothing here requests anything; prices are
// refreshed only by the operator's command.
import { formatDay } from "./format.ts";
import type { FuelsView } from "./fuels.ts";

/** The operator's refresh command: the one copy the fuels page names. */
export const REFRESH_COMMAND = "python -m second_order fuels refresh";
/** "A week has passed": a refresh is due from the seventh UTC calendar day after the retrieval. The Desk's fuel-prices
 * rule (content/desk/freshness.json, check_after_days 7) reads refresh due only after more than seven days. */
export const REFRESH_DUE_DAYS = 7;
/** How long the copy button reads "Copied". */
export const COPIED_MS = 2000;
export const COPY_TEXT = { button: "Copy command", copied: "Copied", manual: "Select the command and copy it" };

const DAY_MS = 86_400_000;
/** An ISO 8601 instant with an explicit offset, as the refresh writes it (Python's isoformat, seconds optional). */
const INSTANT = /^(\d{4})-(\d{2})-(\d{2})T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/;

/** The instant a timestamp names, or null when it is not an ISO instant with an offset or its date does not exist. */
function instant(text: unknown): Date | null {
  const parts = typeof text === "string" ? INSTANT.exec(text) : null;
  if (!parts) return null;
  const [year, month, day] = parts.slice(1, 4).map(Number);
  const calendar = new Date(Date.UTC(year, month - 1, day));
  const exists = calendar.getUTCFullYear() === year && calendar.getUTCMonth() === month - 1 && calendar.getUTCDate() === day;
  if (!exists) return null;
  const moment = new Date(text as string);
  return Number.isNaN(moment.getTime()) ? null : moment;
}

const utcDay = (moment: Date) => Math.floor(moment.getTime() / DAY_MS);

/** UTC calendar days from the retrieval's date to the page clock's date, the Desk's way of counting; 0 when the
 * retrieval lies in the clock's future (the clock is behind); null for an unreadable timestamp. */
export function daysSince(retrievedAt: string, now: Date): number | null {
  const moment = instant(retrievedAt);
  return moment === null ? null : Math.max(0, utcDay(now) - utcDay(moment));
}

export const isDue = (days: number | null) => days !== null && days >= REFRESH_DUE_DAYS;

const ago = (days: number) => (days === 1 ? "1 day ago" : `${days} days ago`);

/** The notice shown when a refresh is due: what the page shows and how to update it, the command following it. */
export function staleNotice(retrievedAt: string, days: number): { head: string; body: string } {
  return {
    head: "Saved prices:",
    body: `this page shows the figures from the refresh on ${formatDay(retrievedAt)}, ${ago(days)}. It never fetches `
      + "prices itself. To update them, run the refresh command:",
  };
}

export interface FreshnessLine {
  state: "current" | "due";
  days: number;
  /** The prices' observation date (the latest date all three barrel inputs share), or null when there is none. */
  observed: { date: string; text: string } | null;
  /** "Prices as of", or why there is no observation date. */
  lead: string;
  retrieved: { at: string; text: string };
  text: string;
}

/** The line near the numbers: the prices' date and the retrieval day, two separate dates. Null when no snapshot is
 * held (the page's missing panel names the command) or its retrieval time cannot be read. */
export function freshnessLine(view: Pick<FuelsView, "barrel" | "snapshot">, now: Date): FreshnessLine | null {
  const { barrel, snapshot } = view;
  const days = daysSince(snapshot.retrieved_at ?? "", now);
  if (days === null) return null;
  const observed = barrel.date ? { date: barrel.date, text: formatDay(barrel.date) } : null;
  const lead = observed ? "Prices as of" : snapshot.state === "verified" ? "Prices withheld" : "Prices missing";
  const at = new Date(snapshot.retrieved_at as string).toISOString();
  const retrieved = { at, text: formatDay(at) };
  return { state: isDue(days) ? "due" : "current", days, observed, lead, retrieved,
    text: `${observed ? `${lead} ${observed.text}` : lead} · retrieved ${retrieved.text}` };
}
