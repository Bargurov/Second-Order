// The Events home's pure helpers (spec 4.1-4.4, 5.1, 6): the filters kept in the address (region added to the Desk's),
// which rows match and how many show (a manual event's row through the reports inside it, its spec section 7), the
// count lines (a region with no row on show says why, from its sources on this server and its listed rows), the date
// and region words of a row, the words of an event row and its address in Fuels, the note left for the way back from
// Analyze, and the three reads the page makes together. Nothing here requests or writes anything but the reads of
// loadHome. Times are read as UTC, never through the browser's time zone.
import type { Loaded } from "./api.ts";
import { fetchDesk, type DeskView, type SourceLine } from "./desk.ts";
import {
  filterFromQuery, firstView, hasTopic, isDefault, isEvent, NO_NEWS_FILTER, onlyWhenChosen, reportsOf,
  type EventItem, type EventReason, type EventTimes, type FeedItem, type NewsArea, type NewsFilter, type NewsItem,
} from "./deskNews.ts";
import { fetchInbox, fetchProcessing, type InboxView, type ProcessingIndex } from "./inbox.ts";
import { formatDay, formatUtc } from "./format.ts";
import { parseTriage, strings, type NoteStorage, type TriageReturn } from "./inboxList.ts";
import { clearEventReturn, fuelsHref } from "./manualEventReturn.ts";
import { isAnalyzePath } from "./routes.ts";

export type Region = "" | "us" | "il";
export type HomeFilter = NewsFilter & { region: Region };
export const NO_HOME_FILTER: HomeFilter = { ...NO_NEWS_FILTER, region: "" };

const REGIONS: readonly string[] = ["us", "il"];

// ---------------------------------------------------------------- the filter, kept in the address

/** The filter an address holds. A region, type, topic or source this area does not offer reads as "" (the default). A
 * source or topic is offered when the facets list it, whether its rows lie in the feed or only under Older events. */
export function homeFilterFromQuery(search: string, area: NewsArea): HomeFilter {
  const region = new URLSearchParams(search).get("region") ?? "";
  return { ...filterFromQuery(search, area), region: REGIONS.includes(region) ? region as Region : "" };
}

/** The address query of a filter, in the order region, type, topic, source; "" for the default. */
export function homeQueryOf(filter: HomeFilter): string {
  const query = new URLSearchParams();
  for (const key of ["region", "type", "topic", "publisher"] as const) if (filter[key] !== "") query.set(key, filter[key]);
  const text = query.toString();
  return text === "" ? "" : `?${text}`;
}

/** Whether no filter is chosen (All regions, and no type, topic or source). */
export const isHomeDefault = (filter: HomeFilter): boolean => filter.region === "" && isDefault(filter);

/** A menu choice with its numbers: "VOA (3)", or "Bank of Canada (0 · 2 older)" when rows lie under Older events. */
export const facetLabel = (name: string, facet: { count: number; older: number }): string => (facet.older === 0
  ? `${name} (${facet.count})` : `${name} (${facet.count} · ${facet.older} older)`);

// ---------------------------------------------------------------- which rows

export type HomeMatch = { match: boolean; viaAlso: string | null; viaMember: string | null };
const NO_MATCH: HomeMatch = { match: false, viaAlso: null, viaMember: null };

/** Whether a report is kept by a filter's type, topic and source: the source its own or one under "Also reported by"
 * (`viaAlso` names that one when only it matches). */
function reportMatch(item: NewsItem, filter: NewsFilter): { match: boolean; viaAlso: string | null } {
  const leads = filter.publisher === "" || item.publisher === filter.publisher;
  const member = leads ? undefined : item.also.find((one) => one.publisher === filter.publisher);
  const match = (leads || member !== undefined) && (filter.type === "" || item.role === filter.type)
    && hasTopic(item, filter.topic);
  return { match, viaAlso: match && member !== undefined ? member.short_name : null };
}

/** Whether a row is kept by a filter. The source matches the leader or a member of "Also reported by", and when only the
 * member does, `viaAlso` names it; the region is the leader's own; type and topic are the leader's. A manual event's row
 * states no region; under a type, topic or source it is kept when one report inside it (core or background, verified or
 * not, through its item) meets them all as a row would, and `viaMember` names that report's entry, the line that shows
 * the match. */
export function homeMatch(item: FeedItem, filter: HomeFilter): HomeMatch {
  if (filter.region !== "" && item.region?.code !== filter.region) return NO_MATCH;
  if (!isEvent(item)) return { ...reportMatch(item, filter), viaMember: null };
  if (isDefault(filter)) return { match: true, viaAlso: null, viaMember: null };
  for (const report of reportsOf(item)) {
    const found = reportMatch(report, filter);
    if (found.match) return { match: true, viaAlso: found.viaAlso, viaMember: report.entry_id };
  }
  return NO_MATCH;
}

/** The rows a view lists, in order; the default view leaves out the sources listed only when chosen. */
export const homeListed = <T extends FeedItem>(items: T[], filter: HomeFilter): T[] => items
  .filter((one) => homeMatch(one, filter).match && (!isHomeDefault(filter) || !onlyWhenChosen(one)));

/** The Event Inbox entries a row shows: its own, or each report inside an event that carries an item. */
export const entryIds = (item: FeedItem): string[] => reportsOf(item).map((one) => one.entry_id);

/** The rows a region filter leaves out of the view All regions would list under the other filters (so the default
 * view's hidden sources are not counted): those not in the region. */
export function regionHidden(items: FeedItem[], filter: HomeFilter): number {
  if (filter.region === "") return 0;
  return homeListed(items, { ...filter, region: "" }).filter((one) => !homeMatch(one, filter).match).length;
}

/** What a chosen region's count line needs to say why no row is on show: the region's sources on this server (the Desk's
 * source lines whose key a series scope gives to the region; a scope naming a source this server does not read is not
 * one) and how many rows attributed to it the Desk lists, in the feed and under Older events, before the type, topic and
 * source filters. A record the Desk no longer lists (a CBS month past both lists, say) may still be held on this
 * machine, so the home says "listed", never "held". */
export type RegionFacts = { sources: SourceLine[]; listed: number };

export function regionFacts(area: NewsArea, region: Region): RegionFacts {
  if (region === "") return { sources: [], listed: 0 };
  const scoped = new Set(area.scopes.filter((one) => one.code === region).map((one) => one.source));
  const only: HomeFilter = { ...NO_HOME_FILTER, region };
  return { sources: area.sources.filter((one) => scoped.has(one.key)),
    listed: homeListed(area.items, only).length + homeListed(area.older, only).length };
}

/** Whether a chosen region has no source on this server and no listed row: only then is it "not connected", and its
 * count line says so in full, so the feed adds no empty line of its own. */
export const regionUnconnected = (filter: HomeFilter, facts: RegionFacts): boolean =>
  filter.region !== "" && facts.sources.length === 0 && facts.listed === 0;

/** The rows on show. The default view opens on its first view, built from the dated rows only: at most `first_view` of
 * them and at most `per_publisher` of one publisher, even when that is fewer than `first_view` (spec 4.2; Ruling 9).
 * When the cap holds no dated row back, the rows without a readable publication date fill that view up to
 * `first_view`, the cap kept, so a window of undated rows alone does not open empty (Ruling 14); an undated row never
 * comes before a held-back dated one. Showing more then appends the held-back dated rows in order, then the remaining
 * undated rows (6.1). `shown` is the number of rows on show, never fewer than the first view; null is the view's opening
 * rows. A chosen filter lists its rows in order, opening on `first_view` of them. */
export function rowsShown(listed: FeedItem[], filter: HomeFilter, area: NewsArea, shown: number | null): FeedItem[] {
  if (!isHomeDefault(filter)) return listed.slice(0, shown ?? area.first_view);
  const dated = listed.filter((one) => !one.undated);
  const undated = listed.filter((one) => one.undated);
  const datedFirst = firstView(dated, NO_NEWS_FILTER, area).shown;
  const heldBack = dated.filter((one) => !datedFirst.includes(one));
  // The first view already obeys the cap, so running it again over itself and the undated rows keeps it as the head.
  const first = heldBack.length === 0 ? firstView([...datedFirst, ...undated], NO_NEWS_FILTER, area).shown : datedFirst;
  const rest = [...heldBack, ...undated.filter((one) => !first.includes(one))];
  return [...first, ...rest].slice(0, Math.max(shown ?? 0, first.length));
}

/** The line over the rows while an undated one lies past those shown (all counted), "" when every one is on show. */
export function undatedLine(listed: FeedItem[], rows: FeedItem[]): string {
  const undated = listed.filter((one) => one.undated);
  if (undated.every((one) => rows.includes(one))) return "";
  return undated.length === 1 ? "1 report without a readable publication date is listed after the dated ones."
    : `${undated.length} reports without a readable publication date are listed after the dated ones.`;
}

/** The counter while the list is narrowed to rows without a readable publication date. */
export const undatedCounter = (shown: number, total: number): string =>
  `Showing ${shown} of ${total} without a readable publication date`;

const REGION_NAME: Record<string, string> = { us: "the U.S.", il: "Israel" };
const REGION_SOURCE: Record<string, string> = { us: "U.S.", il: "Israeli" };
/** A region's source whose latest request did not succeed, in words after its label; "ok" has none. */
const SOURCE_WORDS: Partial<Record<SourceLine["state"], string>> = {
  never_refreshed: "has never been requested on this machine", not_requested: "was not requested at its last attempt",
  failed: "failed at its last request", unreadable: "cannot be read" };

/** "the topic filter", "the type and topic filters": the filters chosen besides the region. */
function otherFilters(filter: HomeFilter): string {
  const names = ([["type", "type"], ["topic", "topic"], ["publisher", "source"]] as const)
    .filter(([key]) => filter[key] !== "").map(([, name]) => name);
  if (names.length === 0) return "these filters";
  return names.length === 1 ? `the ${names[0]} filter` : `the ${names.slice(0, -1).join(", ")} and ${names.at(-1)} filters`;
}

/** The count line: "Showing 3 of 3 attributed to the U.S. · 12 more in other regions or without a stated region". Under
 * any chosen filter it ends with the rows Older events lists under it. A region chosen while the regions file cannot be
 * read says nothing can be attributed. A region whose feed lists no row says why when given its facts (regionFacts):
 * "not connected" only with no source on this server and no listed row; else "No row attributed to Israel is listed in
 * the feed or under Older events", or "None of the 2 rows attributed to Israel match the topic filter", or the usual
 * line with the rows under Older events and those the other filters hide; then each of its sources whose latest request
 * did not succeed. */
export function homeCountLine(filter: HomeFilter, shown: number, total: number, hidden: number, older: number,
  regionsUnreadable = false, region: RegionFacts | null = null): string {
  if (filter.region !== "" && regionsUnreadable) return "Regions cannot be attributed: the regions file cannot be read.";
  const name = REGION_NAME[filter.region];
  const empty = filter.region !== "" && total === 0 ? region : null;  // The region's facts when its feed lists no row.
  if (empty !== null && regionUnconnected(filter, empty)) {
    const sentence = `No ${REGION_SOURCE[filter.region]} source is connected yet, so no record is attributed to ${name}`;
    return name.endsWith(".") ? sentence : `${sentence}.`;  // "the U.S." already ends the sentence.
  }
  let line = `Showing ${shown} of ${total}`;
  if (filter.region !== "") line += ` attributed to ${name}`;
  if (filter.region !== "" && hidden > 0) line += ` · ${hidden} more in other regions or without a stated region`;
  if (!isHomeDefault(filter) && older > 0) line += ` · ${older} under Older events`;
  if (empty === null) return line;
  const filtered = Math.max(empty.listed - older, 0);  // The region's listed rows the other filters hide.
  if (older === 0) {
    line = filtered === 0 ? `No row attributed to ${name} is listed in the feed or under Older events`
      : filtered === 1 ? `The one row attributed to ${name} does not match ${otherFilters(filter)}`
        : `None of the ${filtered} rows attributed to ${name} match ${otherFilters(filter)}`;
  } else if (filtered > 0) line += ` · ${filtered} attributed to ${name} hidden by ${otherFilters(filter)}`;
  const states = empty.sources.flatMap((one) => (SOURCE_WORDS[one.state] === undefined ? []
    : [`${one.label} ${SOURCE_WORDS[one.state]}`]));
  return [line, ...states].join(" · ");
}

/** Where a row of the anchor lies now: the way back opens Older events when it has moved there. An event's row is found
 * by its own id ("event:<id>"), never by a report inside it. */
export function anchorPlace(anchor: string | null, items: FeedItem[], older: FeedItem[]): "feed" | "older" | null {
  if (anchor === null) return null;
  const holds = (rows: FeedItem[]) => rows.some((one) => one.id === anchor || one.entry_id === anchor);
  return holds(items) ? "feed" : holds(older) ? "older" : null;
}

/** Whether the app is about to open an empty Analyze an event form (the top bar's link): a departure the home notes on
 * its own. A row's Analyze (?inbox=) and a draft (?draft=) are not: the row writes its note before it leaves. */
export function opensEmptyAnalyze(to: URL): boolean {
  return isAnalyzePath(to.pathname) && !to.searchParams.has("inbox") && !to.searchParams.has("draft");
}

// ---------------------------------------------------------------- words of a row

/** The date line of a row, with First seen apart where it is what places the row (section 6): the publisher's stated
 * time (an instant, a date only, a listing date, or why there is none) and, for a row placed by its first sighting, when
 * this project first saw it. */
export function dateParts(item: NewsItem): { published: string; firstSeen: string | null } {
  const seen = `First seen ${formatUtc(item.first_seen_at)}`;
  if (item.undated) {
    return { published: (item.details.raw ?? "").trim() === "" ? "Publication date not stated" : "Publication date unclear",
      firstSeen: seen };
  }
  // The day the server read from the feed's text; the raw text itself is never parsed here.
  if (item.details.stated_later) {
    return { published: item.details.stated_day === null ? "Publication date unclear"
      : `Published ${formatDay(item.details.stated_day)} (stated; later than first seen)`, firstSeen: seen };
  }
  if (item.at_basis === "dated") return { published: `Published ${formatDay(item.at)} (date only)`, firstSeen: null };
  if (item.at_basis === "listing") return { published: `Listed ${formatDay(item.at)}`, firstSeen: null };
  return { published: `Published ${formatUtc(item.at)}`, firstSeen: null };
}

/** The credit a report shows on its face, on its own row and inside an event alike: the one its publisher's licence asks
 * for with the use, or an Event Inbox source's own (the server's credit_visible); null when it goes in Details only. */
export const faceCredit = (item: NewsItem): string | null => (item.details.credit_visible ? item.details.credit : null);

/** The region a row shows: its label, and "proposed series scope" while its scope is not approved (any status but
 * "approved" keeps the words); "No stated region" without an explicit attribution. */
export function regionWords(item: NewsItem): { tag: string; note: string | null } {
  const region = item.region;
  if (region === null) return { tag: "No stated region", note: null };
  return { tag: region.label, note: region.basis === "series_scope" && region.status !== "approved"
    ? "proposed series scope" : null };
}

/** A record's version in Details (spec 6.2), "version 2 of 2, seen 17 Nov 2026, 09:05 UTC": when the version shown was
 * first seen (updated_at, set from the second version on), in UTC; null when no version is numbered. */
export function versionLine(item: NewsItem): string | null {
  const { version, versions } = item.details;
  if (version === null || versions === null) return null;
  return `version ${version} of ${versions}${item.updated_at === null ? "" : `, seen ${formatUtc(item.updated_at)}`}`;
}

// ---------------------------------------------------------------- words of an event row

const REASON_WORDS: Record<EventReason, string> = { new_observation: "new observation", corrected_value: "corrected value",
  new_source: "new source" };
const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;

/** The line under the "Manual event" tag: "Fuels · 4 reports · 2 background" (no background, no last part). */
export function eventMeta(item: EventItem): string {
  return ["Fuels", plural(item.members.length, "report"), ...(item.background.length > 0
    ? [`${item.background.length} background`] : [])].join(" · ");
}

/** The Updated mark, "Updated 18 Nov 2026 · new observation": the derived reason and its day (spec 6). */
export const eventUpdated = (update: NonNullable<EventItem["update"]>): string =>
  `Updated ${formatDay(update.on)} · ${REASON_WORDS[update.reason]}`;

/** "5 Oct to 5 Nov 2026", the year on both sides across a year end, one date for one day; dates only, in UTC. */
function daySpan(first: string, last: string): string {
  const [from, to] = [formatDay(first), formatDay(last)];
  if (from === to) return to;
  return from.slice(-4) === to.slice(-4) ? `${from.slice(0, -5)} to ${to}` : `${from} to ${to}`;
}

/** The three times apart (spec 5, 7), in words, from the server's times (manual_event_view._times), the one rule of the
 * feed row and the event page: the core reports' Published ("Reports published 5 Oct to 5 Nov 2026", "Report" for one),
 * the latest observation of each kind, the latest retrieval; a time the server does not hold (nothing verified) is
 * null, and so is left off. */
export function eventTimes(times: EventTimes): { published: string | null; observed: string | null; retrieved: string | null } {
  const { published, observed, retrieved } = times;
  const first = published.first ?? published.last;
  const last = published.last ?? published.first;
  const kinds = [...(observed.price === null ? [] : [`${formatDay(observed.price)} (prices)`]),
    ...(observed.weekly === null ? [] : [`week ending ${formatDay(observed.weekly)}`])];
  return {
    published: first === null || last === null ? null
      : `${published.count === 1 ? "Report" : "Reports"} published ${daySpan(first, last)}`,
    observed: kinds.length === 0 ? null : `Latest observation ${kinds.join(" · ")}`,
    retrieved: retrieved === null ? null : `Retrieved ${formatDay(retrieved)}`,
  };
}

/** The button that opens the rest of an event's reports: "Show 2 more reports and 2 background". */
export function eventMore(more: number, background: number): string {
  const parts = [...(more > 0 ? [`${more} more ${more === 1 ? "report" : "reports"}`] : []),
    ...(background > 0 ? [`${background} background`] : [])];
  return `Show ${parts.join(" and ")}`;
}

/** In Fuels from the row: the event's prices with the version the row shows (its latest), so Fuels marks what that
 * version cites (spec 7, "Fuels, both ways"). */
export const inFuelsHref = (item: EventItem): string => fuelsHref(item.id.slice("event:".length), item.version, "prices");

// ---------------------------------------------------------------- the way back from Analyze

/** What the home held when the reader left it for Analyze an event or an overview: the filters (the address query,
 * "" or "?region=us…", so a way back by a link to / keeps them too), the narrowed undated view, the rows shown (null:
 * the view's opening rows), Older events, the selection, the row chosen, the report inside it when that row is a manual
 * event's ("event:<id>" and the report's entry id), and any open triage results. Its own key and shape, so the Event
 * Inbox's earlier note and the home's version 1 are ignored. */
export type HomeReturn = { v: 2; query: string; undated: boolean; shown: number | null; olderOpen: boolean;
  olderShown: number; selected: string[]; anchor: string | null; member: string | null; triage: TriageReturn | null };

export const HOME_RETURN_KEY = "second-order:events-home-return";

/** A note as written by leaveHomeReturn, or null for anything else (absent, malformed, another shape or version). */
export function parseHomeReturn(raw: string | null): HomeReturn | null {
  if (!raw) return null;
  let value: unknown;
  try { value = JSON.parse(raw); } catch { return null; }
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const note = value as Record<string, unknown>;
  const triage = parseTriage(note.triage);
  const ok = note.v === 2 && typeof note.query === "string" && (note.query === "" || note.query.startsWith("?"))
    && typeof note.undated === "boolean"
    && (note.shown === null || (Number.isInteger(note.shown) && (note.shown as number) >= 1))
    && typeof note.olderOpen === "boolean" && Number.isInteger(note.olderShown) && (note.olderShown as number) >= 0
    && strings(note.selected) && (note.anchor === null || typeof note.anchor === "string") && triage !== undefined
    // A report is named only inside an event's row.
    && (note.member === null || (typeof note.member === "string" && note.member !== ""
      && typeof note.anchor === "string" && note.anchor.startsWith("event:")));
  return ok ? { v: 2, query: note.query as string, undated: note.undated as boolean, shown: note.shown as number | null,
    olderOpen: note.olderOpen as boolean, olderShown: note.olderShown as number, selected: note.selected as string[],
    anchor: note.anchor as string | null, member: note.member as string | null, triage: triage ?? null } : null;
}

/** Leave the note; a storage that is blocked or full leaves none, and the home starts from its defaults. The event
 * page's own note is cleared, so only one note waits and Analyze's way back is unambiguous. */
export function leaveHomeReturn(storage: NoteStorage | null, value: HomeReturn): void {
  clearEventReturn(storage);
  try { storage?.setItem(HOME_RETURN_KEY, JSON.stringify(value)); } catch { /* No note: the home starts afresh. */ }
}

/** The note, if one is waiting; reading does not remove it (a development double render reads it twice). */
export function readHomeReturn(storage: NoteStorage | null): HomeReturn | null {
  try { return parseHomeReturn(storage?.getItem(HOME_RETURN_KEY) ?? null); } catch { return null; }
}

/** Remove the note once the home has used it, so only the visit that follows Analyze is restored from it. */
export function clearHomeReturn(storage: NoteStorage | null): void {
  try { storage?.removeItem(HOME_RETURN_KEY); } catch { /* Nothing to clear. */ }
}

// ---------------------------------------------------------------- the reads

export type HomeReads = { desk: Loaded<DeskView>; inbox: Loaded<InboxView>; processing: Loaded<ProcessingIndex> };

/** The three GET reads the page shows, made together: the Desk, the Inbox and what the local records hold per entry. A
 * refresh is followed by the same call, so an entry it added can be selected and opened at once. */
export async function loadHome(read = { fetchDesk, fetchInbox, fetchProcessing }, signal?: AbortSignal): Promise<HomeReads> {
  const [desk, inbox, processing] = await Promise.all([read.fetchDesk(signal), read.fetchInbox(signal),
    read.fetchProcessing(signal)]);
  return { desk, inbox, processing };
}
