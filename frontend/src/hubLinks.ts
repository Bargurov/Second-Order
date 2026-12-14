import { seriesPath, type Citation, type SeriesPage } from "./dataHub.ts";

const EIA = /^eia:[A-Z0-9_]+$/;
const SHA = /^[a-f0-9]{64}$/;

function calendarDay(day: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(day) && Number.isFinite(Date.parse(day))
    && new Date(day).toISOString().slice(0, 10) === day;
}

export function observationAt(rows: SeriesPage["observations"], day: string) {
  const found = rows.filter(row => row.period === day);
  return found.length === 1 ? found[0].value : null;
}

export function eventSourcePath(series: string, snapshot: string, observed?: string): string | null {
  const id = `eia:${series}`;
  if (!EIA.test(id) || !SHA.test(snapshot) || (observed !== undefined && !calendarDay(observed))) return null;
  return `${seriesPath(id)}?vintage=${snapshot}` + (observed ? "&observed=" + observed : "");
}

/** Only an address without a query may open the default vintage. Null means refuse the address. */
export function requestedSnapshot(hubId: string, search: string): string | null | undefined {
  if (!search) return undefined;
  const params = new URLSearchParams(search);
  const id = params.get("vintage");
  const day = params.get("observed");
  if (day !== null && !calendarDay(day)) return null;
  return EIA.test(hubId) && params.size === (day ? 2 : 1) && id && SHA.test(id) ? id : null;
}

export function matchesSource(page: SeriesPage, hubId: string, snapshot: string): boolean {
  const selected = page.selected;
  if (page.hub_id !== hubId || page.header.hub_id !== hubId || `eia:${page.header.source_id}` !== hubId
    || page.restriction !== null || page.header.state === "unverifiable" || page.observations_basis !== "selected_vintage"
    || selected?.vintage_id !== snapshot || selected.state !== "stored" || selected.terms_changed) return false;
  const listed = page.vintages.filter(v => v.vintage_id === snapshot);
  return listed.length === 1 && listed[0].state === "stored" && !listed[0].terms_changed
    && listed[0].retrieved_at === selected.retrieved_at;
}

export function casePath(citation: Citation): string | null {
  const { kind, record, version } = citation;
  if (kind !== "manual_event" || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(record)
    || !version || !/^[1-9][0-9]{0,3}$/.test(version)) return null;
  return `/events/event/${record}?case=1&version=${version}`;
}
