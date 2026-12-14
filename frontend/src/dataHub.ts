// The Data Hub's two replies (/api/data and /api/data/series/<id>, data-hub-view-0.1, second_order/data_hub_view.py),
// read fail-closed: a wrong version, a missing key or a wrong type gives {refused: true, where}, naming the place and
// never a value. A restricted series (FRED) is read only if it carries no value, no revision, no command, no
// timeline or vintage problem and no terms-changed flag. Nothing here requests anything; the pages fetch.
import { Refused } from "./deskChains.ts";
import { readCbsPlan } from "./israel.ts";
import type { Loaded } from "./api";
import {
  CITATION_KINDS, CONDITIONS, OBSERVATION_BASES, USE_CLASSES, type Citation, type Family, type Header, type Overview, type OverviewSeries,
  type PeriodItem, type Periods, type Quality, type RefreshCommand, type Refusal, type Revisions, type SeriesPage, type TimelineEntry,
  type UseClassEntry, type VintageView,
} from "./dataHubTypes.ts";

export type * from "./dataHubTypes.ts";
export const DATA_HUB_VIEW_VERSION = "data-hub-view-0.1";

/** The route of one series page; ids hold ":" and ".". */
export const seriesPath = (hubId: string): string => `/data/series/${encodeURIComponent(hubId)}`;
/** The API route a series page reads. */
export const seriesApiPath = (hubId: string): string => `/api/data/series/${encodeURIComponent(hubId)}`;

class Stop extends Error {}
type Rec = Record<string, unknown>;
const stop = (where: string, rule: string): never => { throw new Stop(`${where}: ${rule}`); };
const isRec = (v: unknown): v is Rec => typeof v === "object" && v !== null && !Array.isArray(v);

function rec(v: unknown, where: string): Rec { return isRec(v) ? v : stop(where, "is not an object"); }
function list(v: unknown, where: string): unknown[] { return Array.isArray(v) ? v : stop(where, "is not a list"); }
function str(o: Rec, key: string, where: string): string {
  const v = o[key]; return typeof v === "string" ? v : stop(`${where}.${key}`, "is not text");
}
function strN(o: Rec, key: string, where: string): string | null {
  const v = o[key]; return v === null || typeof v === "string" ? v : stop(`${where}.${key}`, "is not text or null");
}
function num(o: Rec, key: string, where: string): number {
  const v = o[key]; return typeof v === "number" && Number.isFinite(v) ? v : stop(`${where}.${key}`, "is not a number");
}
function numN(o: Rec, key: string, where: string): number | null {
  const v = o[key]; return v === null ? null : num(o, key, where);
}
function bool(o: Rec, key: string, where: string): boolean {
  const v = o[key]; return typeof v === "boolean" ? v : stop(`${where}.${key}`, "is not true or false");
}
function boolN(o: Rec, key: string, where: string): boolean | null {
  const v = o[key]; return v === null ? null : bool(o, key, where);
}
function arr(o: Rec, key: string, where: string): unknown[] { return list(o[key], `${where}.${key}`); }
function strings(o: Rec, key: string, where: string): string[] {
  return arr(o, key, where).map((v, i) => typeof v === "string" ? v : stop(`${where}.${key}[${i}]`, "is not text"));
}
function each<T>(o: Rec, key: string, where: string, read: (item: unknown, at: string) => T): T[] {
  return arr(o, key, where).map((item, i) => read(item, `${where}.${key}[${i}]`));
}
const oneOf = <T extends string>(o: Rec, key: string, where: string, allowed: readonly T[]): T => {
  const v = str(o, key, where);
  return (allowed as readonly string[]).includes(v) ? v as T : stop(`${where}.${key}`, "is not a known value");
};

const useClass = (item: unknown, at: string): UseClassEntry => {
  const o = rec(item, at);
  return { class: oneOf(o, "class", at, USE_CLASSES), basis: str(o, "basis", at) };
};

function quality(item: unknown, at: string): Quality | null {
  if (item === null) return null;
  const o = rec(item, at);
  const count = (key: string) => {
    const n = num(o, key, at);
    return Number.isSafeInteger(n) && n >= 0 ? n : stop(`${at}.${key}`, "invalid count");
  };
  const result = {
    missing: count("missing"), latest_missing: strN(o, "latest_missing", at),
    revised: count("revised"), latest_revised: strN(o, "latest_revised", at),
    last_value: strN(o, "last_value", at), limit_days: o.limit_days === null ? null : count("limit_days"),
    stale: boolN(o, "stale", at),
  };
  if ((result.missing === 0) !== (result.latest_missing === null)
      || (result.revised === 0) !== (result.latest_revised === null)
      || (result.stale === null) !== (result.limit_days === null || result.last_value === null))
    stop(at, "inconsistent quality checks");
  return result;
}

function overviewSeries(item: unknown, at: string): OverviewSeries {
  const o = rec(item, at);
  return {
    hub_id: str(o, "hub_id", at), source_id: str(o, "source_id", at), label: str(o, "label", at),
    unit: str(o, "unit", at), frequency: str(o, "frequency", at), first: strN(o, "first", at),
    last: strN(o, "last", at), newest_retrieved_at: strN(o, "newest_retrieved_at", at),
    vintages: num(o, "vintages", at), state: str(o, "state", at), sentence: str(o, "sentence", at),
    ...("quality" in o ? { quality: quality(o.quality, `${at}.quality`) } : {}),
  };
}

function family(item: unknown, at: string): Family {
  const o = rec(item, at);
  const series = each(o, "series", at, overviewSeries);
  if (o.restriction !== null && series.some(row => row.quality)) stop(`${at}.quality`, "restricted series");
  return {
    id: str(o, "id", at), title: str(o, "title", at), use_classes: each(o, "use_classes", at, useClass),
    restriction: strN(o, "restriction", at), terms_ref: str(o, "terms_ref", at), problem: strN(o, "problem", at),
    desk_family_empty: boolN(o, "desk_family_empty", at), desk_family_note: strN(o, "desk_family_note", at),
    series,
  };
}

function window(o: Rec, at: string): [string, string] | null {
  const v = o.window;
  if (v === null) return null;
  const w = list(v, `${at}.window`);
  if (w.length !== 2 || typeof w[0] !== "string" || typeof w[1] !== "string") stop(`${at}.window`, "is not two dates");
  return [w[0] as string, w[1] as string];
}

function vintageFields(o: Rec, at: string) {
  return {
    vintage_id: str(o, "vintage_id", at), kind: str(o, "kind", at), source: strN(o, "source", at),
    label: str(o, "label", at), window: window(o, at), state: str(o, "state", at),
    record_changed: bool(o, "record_changed", at), terms_changed: bool(o, "terms_changed", at),
    published: strN(o, "published", at),
    published_basis: strN(o, "published_basis", at), server_last_modified: strN(o, "server_last_modified", at),
    provider_prepared: strN(o, "provider_prepared", at), retrieved_at: str(o, "retrieved_at", at),
    server_last_modified_note: strN(o, "server_last_modified_note", at),
    provider_prepared_note: strN(o, "provider_prepared_note", at),
  };
}
const vintage = (item: unknown, at: string): VintageView => {
  const o = rec(item, at);
  return { ...vintageFields(o, at), problem: strN(o, "problem", at), count: numN(o, "count", at) };
};
const timelineEntry = (item: unknown, at: string): TimelineEntry => {
  const o = rec(item, at);
  return { ...vintageFields(o, at), problem: strN(o, "problem", at) };
};

function header(item: unknown, at: string): Header {
  const o = rec(item, at);
  const r = o.refusal;
  const refusal = r === null ? null : (() => {
    const x = rec(r, `${at}.refusal`);
    return { vintage_id: str(x, "vintage_id", `${at}.refusal`), retrieved_at: str(x, "retrieved_at", `${at}.refusal`),
      problem: str(x, "problem", `${at}.refusal`), record_changed: bool(x, "record_changed", `${at}.refusal`) };
  })();
  return {
    hub_id: str(o, "hub_id", at), source_id: str(o, "source_id", at), observable_id: strN(o, "observable_id", at),
    label: str(o, "label", at), unit: str(o, "unit", at), frequency: str(o, "frequency", at),
    family_id: str(o, "family_id", at), family_title: str(o, "family_title", at), state: str(o, "state", at),
    sentence: str(o, "sentence", at), problem: strN(o, "problem", at), refusal,
    requests: numN(o, "requests", at), first: strN(o, "first", at),
    last: strN(o, "last", at), count: num(o, "count", at), nulls: numN(o, "nulls", at),
    newest_retrieved_at: strN(o, "newest_retrieved_at", at), vintages: num(o, "vintages", at),
  };
}

function rows(o: Rec, key: string, at: string): unknown[][] {
  return arr(o, key, at).map((row, i) => list(row, `${at}.${key}[${i}]`));
}
function revisions(v: unknown, at: string): Revisions | null {
  if (v === null) return null;
  const o = rec(v, at);
  return {
    older: str(o, "older", at), newer: str(o, "newer", at), common: num(o, "common", at),
    changed: rows(o, "changed", at), null_to_value: rows(o, "null_to_value", at),
    value_to_null: rows(o, "value_to_null", at), only_newer: strings(o, "only_newer", at),
    only_older: strings(o, "only_older", at),
  };
}

function periods(v: unknown, at: string): Periods | null {
  if (v === null) return null;
  const o = rec(v, at);
  const c = rec(o.counts, `${at}.counts`);
  const counts = Object.fromEntries(CONDITIONS.map((k) => [k, num(c, k, `${at}.counts`)])) as Periods["counts"];
  const items = each(o, "items", at, (item, here): PeriodItem => {
    const p = rec(item, here);
    const d = p.detail;
    return { period: strN(p, "period", here), condition: oneOf(p, "condition", here, CONDITIONS),
      detail: d === null ? null : rec(d, `${here}.detail`) };
  });
  return { counts, items };
}

function refreshCommand(item: unknown, at: string): RefreshCommand {
  const o = rec(item, at);
  return { command: str(o, "command", at), cost: str(o, "cost", at), key: str(o, "key", at),
    requests: str(o, "requests", at), then_changes: str(o, "then_changes", at), writes: str(o, "writes", at) };
}
function citation(item: unknown, at: string): Citation {
  const o = rec(item, at);
  const kind = oneOf(o, "kind", at, CITATION_KINDS);
  // Manual events use an integer index. Other records carry their own version text.
  const version = kind === "manual_event" && typeof o.version === "number" && Number.isInteger(o.version)
    && o.version >= 1 && o.version <= 9999 ? String(o.version) : strN(o, "version", at);
  return { kind, record: str(o, "record", at), note: strN(o, "note", at),
    version, vintage_id: strN(o, "vintage_id", at) };
}

function firstHeld(v: unknown): Record<string, string> {
  const o = rec(v, "first_held");
  for (const [k, t] of Object.entries(o)) if (typeof t !== "string") stop(`first_held.${k}`, "is not text");
  return o as Record<string, string>;
}

function version(o: Rec) {
  if (o.view_version !== DATA_HUB_VIEW_VERSION) stop("view_version", `expected ${DATA_HUB_VIEW_VERSION}`);
}
const refusal = (e: unknown): Refusal => {
  if (e instanceof Stop || e instanceof Refused) return { refused: true, where: e.message };
  throw e;
};

export function readOverview(raw: unknown): Overview | Refusal {
  try {
    const o = rec(raw, "reply");
    version(o);
    const c = o.catalog;
    const catalog = c === null ? null : (() => {
      const x = rec(c, "catalog");
      return { version: str(x, "version", "catalog"), sha256: str(x, "sha256", "catalog") };
    })();
    return { view_version: DATA_HUB_VIEW_VERSION, catalog, read_at: str(o, "read_at", "reply"),
      families: each(o, "families", "reply", family), problems: strings(o, "problems", "reply") };
  } catch (e) { return refusal(e); }
}

export function readSeries(raw: unknown): SeriesPage | Refusal {
  try {
    const o = rec(raw, "reply");
    version(o);
    const about = rec(o.about, "about");
    const restriction = strN(o, "restriction", "reply");
    const sel = o.selected;
    const observation = (item: unknown, at: string) => {
      const x = rec(item, at);
      return { period: str(x, "period", at), value: strN(x, "value", at) };
    };
    const page: SeriesPage = {
      view_version: DATA_HUB_VIEW_VERSION, hub_id: str(o, "hub_id", "reply"), header: header(o.header, "header"),
      about: { file: str(about, "file", "about"), key: str(about, "key", "about"), label: str(about, "label", "about") },
      use_classes: each(o, "use_classes", "reply", useClass), restriction,
      vintages: each(o, "vintages", "reply", vintage), selected: sel === null ? null : vintage(sel, "selected"),
      observations: each(o, "observations", "reply", observation),
      observations_basis: oneOf(o, "observations_basis", "reply", OBSERVATION_BASES),
      compared_observations: each(o, "compared_observations", "reply", observation),
      first_held: firstHeld(o.first_held), timeline: each(o, "timeline", "reply", timelineEntry),
      revisions: revisions(o.revisions, "revisions"), periods: periods(o.periods, "periods"),
      refresh: each(o, "refresh", "reply", refreshCommand), uses: strings(o, "uses", "reply"),
      plumbing: strings(o, "plumbing", "reply"), citations: each(o, "citations", "reply", citation),
    };
    if (page.header.family_id === "cbs") page.next_release = readCbsPlan(o.next_release, "next_release");
    if (page.hub_id !== page.header.hub_id) stop("hub_id", "differs from header.hub_id");
    if (restriction !== null) { // fail closed: a restricted series shows coverage only
      if (page.observations.length > 0) stop("observations", "a restricted series carries a value");
      if (page.compared_observations.length > 0) stop("compared_observations", "a restricted series carries a value");
      if (page.revisions !== null) stop("revisions", "a restricted series carries a revision");
      if (page.refresh.length > 0) stop("refresh", "a restricted series carries a command");
      if (page.periods !== null) stop("periods", "a restricted series carries period values");
      if (Object.keys(page.first_held).length > 0) stop("first_held", "a restricted series carries first-held times");
      const told = page.timeline.findIndex((entry) => entry.problem !== null);
      if (told >= 0) stop(`timeline[${told}].problem`, "a restricted series carries a problem");
      const vintageProblem = page.vintages.findIndex((v) => v.problem !== null);
      if (vintageProblem >= 0) stop(`vintages[${vintageProblem}].problem`, "a restricted series carries a problem");
      const vintageTerms = page.vintages.findIndex((v) => v.terms_changed);
      if (vintageTerms >= 0) stop(`vintages[${vintageTerms}].terms_changed`, "a restricted series carries a terms flag");
      const timelineTerms = page.timeline.findIndex((entry) => entry.terms_changed);
      if (timelineTerms >= 0) stop(`timeline[${timelineTerms}].terms_changed`, "a restricted series carries a terms flag");
    }
    return page;
  } catch (e) { return refusal(e); }
}

const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

/** One GET of a Hub route, read fail-closed: a refused reply is an error naming the place, never a value. */
async function getHub<T>(path: string, signal: AbortSignal,
                         read: (raw: unknown) => T | Refusal): Promise<Loaded<T>> {
  let response: Response;
  try {
    response = await fetch(path, { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = isRec(body) && typeof body.detail === "string" ? body.detail : null;
    return { state: response.status === 404 ? "missing" : "error",
      message: detail ?? `Unexpected response (${response.status}).` };
  }
  const read_ = read(body);
  if (isRec(read_) && read_.refused === true) {
    return { state: "error", message: `The Data Hub's reply was refused at ${String(read_.where)}.` };
  }
  return { state: "ready", data: read_ as T };
}

export const fetchDataOverview = (signal: AbortSignal): Promise<Loaded<Overview>> =>
  getHub("/api/data?quality=1", signal, readOverview);

/** One series, optionally at a chosen vintage and compared with another (the query names, as the route reads them). */
export function fetchDataSeries(hubId: string, vintage?: string, against?: string) {
  const query = new URLSearchParams();
  if (vintage) query.set("vintage", vintage);
  if (against) query.set("against", against);
  const text = query.toString();
  return (signal: AbortSignal): Promise<Loaded<SeriesPage>> =>
    getHub(`${seriesApiPath(hubId)}${text ? `?${text}` : ""}`, signal, readSeries);
}
