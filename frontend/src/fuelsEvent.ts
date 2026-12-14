// The Fuels page and the manual event, both ways (spec 2026-11-19-fuels-manual-event-tracking-design.md, sections 1 and
// 7). The events part lists each event with its link. Opened from an event (?event=<id>&version=<n>), the page shows a
// bar back to that version and marks the tiles that show the very observation that version cites. Pure: nothing here
// requests anything, and no figure is computed.
import { formatDay } from "./format.ts";
import { eventUpdated } from "./homeFeed.ts";
import { eventHref } from "./manualEventReturn.ts";
import { requestedVersion } from "./manualEventWords.ts";
import type { EventItem, EventsView } from "./fuelsSituationReader.ts";

export type Cite = EventItem["cites"][number];
/** What one version cites of one series, or that it does not: `cited` only when series, snapshot and date all equal the
 * tile's; `same_date` when it cites the very date the tile shows, but in another snapshot; `other` when it cites the
 * series at another date (`observed` is the cited date). */
export type CitedBy = { state: "cited" | "same_date" | "other" | "none"; observed: string | null };
/** The mark a tile takes (null: none). */
export type TileMark = { state: "cited" | "same_date" | "other"; version: number; observed: string };
/** The event and version the address names, with that version's own cites. */
export type EventLink = { item: EventItem; version: number; cites: Cite[] };

export function citedBy(cites: Cite[], seriesId: string, shownSnapshotId: string | null, latestDate: string | null): CitedBy {
  const own = cites.filter((cite) => cite.series === seriesId);
  if (own.length === 0) return { state: "none", observed: null };
  const same = own.find((cite) => cite.snapshot === shownSnapshotId && cite.observed === latestDate);
  if (same) return { state: "cited", observed: same.observed };
  const sameDate = own.find((cite) => cite.observed === latestDate);
  if (sameDate) return { state: "same_date", observed: sameDate.observed };
  return { state: "other", observed: own.map((cite) => cite.observed).sort().at(-1) as string };
}

/** The event the address names at the version it names; null for an unknown id, an unknown version or no version. */
export function eventLink(events: EventsView, id: string | null, version: string | null): EventLink | null {
  if (id === null || version === null || events.state !== "connected") return null;
  const asked = requestedVersion(`?version=${encodeURIComponent(version)}`);
  if (typeof asked !== "number") return null;
  const item = events.items.find((entry) => entry.id === id);
  const found = item?.cited_by_version.find((entry) => entry.version === asked);
  return item && found ? { item, version: asked, cites: found.cites } : null;
}

/** The mark for one tile from the chosen version's cites; null without an event link or when the version cites nothing
 * of the series. */
export function markFor(link: EventLink | null, seriesId: string, shownSnapshotId: string | null,
                        latestDate: string | null): TileMark | null {
  if (link === null) return null;
  const found = citedBy(link.cites, seriesId, shownSnapshotId, latestDate);
  return found.state === "none" ? null : { state: found.state, version: link.version, observed: found.observed as string };
}

/** The mark's words: "cited by the event"; "Version 1 cites this date in an earlier snapshot" when the tile shows the very
 * date the version cites, from another snapshot; "Version 1 cites 3 Nov 2026, not the observation shown" for another
 * date. */
export const citedMark = (mark: TileMark): string => mark.state === "cited" ? "cited by the event"
  : mark.state === "same_date" ? `Version ${mark.version} cites this date in an earlier snapshot`
    : `Version ${mark.version} cites ${formatDay(mark.observed)}, not the observation shown`;

/** The bar back to the event at the version on screen, by the one event address (manualEventReturn.eventHref). */
export const eventBar = (link: EventLink): { href: string; text: string } => ({
  href: eventHref(link.item.id, link.version), text: `← Back to the event: ${link.item.title} · version ${link.version}`,
});

/** The events part's lines: the event's page, its title and "Manual event · version 2 · Updated 18 Nov 2026 · new
 * observation" (no update, no last part). */
export const eventListing = (events: EventsView): { id: string; href: string; title: string; meta: string }[] =>
  events.items.map((item) => ({ id: item.id, href: item.path, title: item.title,
    meta: ["Manual event", `version ${item.version}`, ...(item.update ? [eventUpdated(item.update)] : [])].join(" · ") }));
