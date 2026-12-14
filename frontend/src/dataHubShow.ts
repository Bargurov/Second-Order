// Small display helpers shared by the Data Hub's components. Each time is shown on its own; none is derived from
// another, and a value that is null is simply not shown.
import type { Header, Revisions, VintageView } from "./dataHubTypes.ts";
import { formatDay, formatUtc } from "./format.ts";

// data_hub_cbs._vintage supplies percent_year in observations. The catalog
// describes the underlying index. Its level lives separately in extras.months.
export const observationUnit = (h: Header) =>
  h.family_id === "cbs" ? "CPI change from a year earlier (%)" : h.unit;
export const receiptLabel = (h: Header) =>
  h.family_id === "cbs" ? "Month version first received" : "Received";

const HEX = /^[0-9a-f]{40,}$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const INSTANT = /^\d{4}-\d{2}-\d{2}T/;

/** A vintage id for a line of text: a long hash is cut to eight characters; other ids (CBS versions) are kept. */
export function shortId(id: string): string {
  return HEX.test(id) ? id.slice(0, 8) : id.length > 30 ? `${id.slice(0, 28)}…` : id;
}

/** A retrieval instant, a day or a month, as the page words it; text it cannot read is shown as given. */
export function showTime(value: string): string {
  if (INSTANT.test(value) && !Number.isNaN(Date.parse(value))) return formatUtc(value);
  if (DAY.test(value)) return formatDay(value);
  return value;
}

/** A period as its provider names it: a day as "27 Nov 2026"; a month or a week label is kept as given. */
export const showPeriod = (period: string): string => (DAY.test(period) ? formatDay(period) : period);

/** The time of a period for a chart axis, in UTC milliseconds; a month ("2026-08") is its first day. */
export function periodTime(period: string): number {
  return Date.parse(/^\d{4}-\d{2}$/.test(period) ? `${period}-01` : period);
}

/** A list of periods cut after `limit`, with the count of the rest. */
export function brief(items: string[], limit = 10): string {
  return items.length <= limit ? items.join(", ") : `${items.slice(0, limit).join(", ")} … ${items[items.length - 1]}`
    + ` (${items.length} in all)`;
}

/** "1 period" / "2 periods". */
export const plural = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`;

/** What a vintage is, in the Hub's words. The research store's own term ("store snapshot") is kept for what the store
 * holds (FRED); a weekly API reply is an API file, a price reply a price snapshot. */
export function kindLabel(kind: string, familyId: string): string {
  if (kind === "snapshot") return familyId === "eia-prices" ? "price snapshot" : familyId === "eia-weekly" ? "API file"
    : "store snapshot";
  if (kind === "history_file") return "history file";
  if (kind === "package") return "package";
  if (kind === "cbs_version") return "month version";
  return kind;
}

/** The catalog's command with this series' own id in place of "<id>"; every other placeholder stays. */
export const commandFor = (command: string, sourceId: string): string => command.replaceAll("<id>", sourceId);

/** The Retrieved cell of an overview row: the newest retrieval held, of any outcome (the server's), or a dash when files
 * are held and no time is known; "never" only for a series nothing is recorded for (an H.15 series with no evidence
 * keeps its dash). */
export const retrievedCell = (state: string, newest: string | null): string =>
  newest ? showTime(newest) : state === "never_requested" ? "never" : "—";

/** The card's retrieval phrase; `newestShort` is the already shortened day, or null. */
export const retrievedMeta = (state: string, newestShort: string | null): string =>
  newestShort ? `retrieved ${newestShort}` : state === "never_requested" ? "never retrieved"
    : state === "unverifiable" ? "not verified" : "no usable vintage";

/** The header's count of retrievals: the stored ones and, when any are held, the refused ones; for a reader that counts
 * its own requests (CBS), the requests and the month versions held, worded apart. */
export function retrievalCounts(header: Header, vintages: VintageView[]): string {
  if (header.requests !== null) {
    return `${plural(header.requests, "request")} · ${plural(vintages.length, "month version")}`;
  }
  const refused = vintages.filter((v) => v.state === "refused").length;
  return `${plural(header.vintages, "stored retrieval")}${refused > 0 ? `, ${refused} refused` : ""}`;
}

/** A timeline row's window line: a CBS month version holds one month, which it was not asked for alone. */
export function windowLine(kind: string, window: [string, string] | null): string | null {
  if (window === null) return null;
  return kind === "cbs_version" ? `Month held: ${showPeriod(window[0])}`
    : `Window requested: ${showPeriod(window[0])} to ${showPeriod(window[1])}`;
}

/** What "Compare with" offers: the stored vintages other than the selected one (a refused or unverifiable one holds no
 * value to compare). */
export const compareOptions = (vintages: VintageView[], selectedId: string): VintageView[] =>
  vintages.filter((v) => v.state === "stored" && v.vintage_id !== selectedId);

/** The vintage compared by default: the other one of the revisions pair, only when the shown vintage is in it. */
export const defaultAgainst = (pair: Revisions | null, shownId: string): string =>
  pair === null ? "" : pair.older === shownId ? pair.newer : pair.newer === shownId ? pair.older : "";
