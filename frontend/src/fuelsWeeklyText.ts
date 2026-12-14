// The weekly section's fixed wording (spec section 7). Plain strings and small pure functions; no value is read here.
import { ofPlain } from "./copperNumbers.ts";
import { formatDay } from "./format.ts";
import type { WeeklySeries } from "./fuelsWeekly.ts";

const MINUS = "−";

export const KIND_TEXT = {
  share: "Share of operable capacity in use",
  rate: "Average per day over the week",
  stock: "Level at the week's end",
} as const;

/** The line a stock tile adds under its kind; the gasoline total names what it holds and what it leaves out. */
export const KIND_LINE: Record<string, string> = {
  gasoline_stocks: "Total motor gasoline: finished motor gasoline plus gasoline blending components; fuel ethanol is not in it.",
  distillate_stocks: "All sulfur grades.",
};

const UNIT_TEXT = { share: "pts", rate: "kb/d", stock: "kb" } as const;

/** The signed change in its unit: "+0.8 pts", "+145 kb/d", "−1,250 kb"; a zero carries no sign and keeps the
 * places EIA sent ("0.0 pts", "0 kb"). A value that is not plain decimal text is returned unshown. */
export function changeText(kind: keyof typeof UNIT_TEXT, value: string): string {
  const exact = ofPlain(value);
  if (exact === null) return "";
  const negative = value.startsWith("-");
  const [whole, fraction] = value.replace(/^-/, "").split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (fraction === undefined ? "" : `.${fraction}`);
  const sign = exact.n === 0n ? "" : negative ? MINUS : "+";
  return `${sign}${grouped} ${UNIT_TEXT[kind]}`;
}

/** "build" for a rise, "draw" for a fall, nothing for a zero or a figure that is not a stock; a direction only. */
export function stockWord(word: "build" | "draw" | null): string {
  return word === "build" || word === "draw" ? word : "";
}

export const POSITION_TEXT = { below: "below the range", within: "within the range", above: "above the range" } as const;
export const positionText = (position: keyof typeof POSITION_TEXT): string => POSITION_TEXT[position];

export const DATES_TEXT = "publication date not known";
export const RANGE_NOTE = "computed here from EIA's weekly figures by this project's matching of weeks; "
  + "not a reconstruction of EIA's chart";
export const DISTILLATE_NAME = "diesel fuels and fuel oils";

export const ON_ITS_OWN = "on its own";
export const FROM_HISTORY_FILE = "from EIA's history file";

/** The line under a tile read from a file retrieved on another day than the dates line's (`day`): "Retrieved 19 Nov
 * 2026, on its own." when that file requested this series alone (fuels refresh --weekly-only --series), else "Retrieved
 * 19 Nov 2026."; null for a tile of the line's day or with no file. A tile read from EIA's history file
 * (`--history-file`) always says so, on the line's day too: "Retrieved 19 Nov 2026 from EIA's history file, on its
 * own." */
export function tileRetrieved(row: WeeklySeries, day: string | null): string | null {
  if (row.snapshot === null) return null;
  if (row.snapshot.source === "history_file") {
    return `Retrieved ${formatDay(row.snapshot.retrieved_on)} ${FROM_HISTORY_FILE}, ${ON_ITS_OWN}.`;
  }
  if (row.snapshot.retrieved_on === day) return null;
  return `Retrieved ${formatDay(row.snapshot.retrieved_on)}${row.snapshot.alone ? `, ${ON_ITS_OWN}` : ""}.`;
}

/** The parts of the section's dates line. The week part exists only when a week is known; the publication-date text and
 * the retrieval day do not depend on it ("" only when the snapshot carries no retrieval day at all). */
export function datesParts(weekEnding: string | null, retrievedOn: string | null):
  { week: string | null; dates: string; retrieved: string } {
  return { week: weekEnding === null ? null : `Fri ${formatDay(weekEnding)}`, dates: DATES_TEXT,
    retrieved: retrievedOn === null ? "" : formatDay(retrievedOn) };
}
