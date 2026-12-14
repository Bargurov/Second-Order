// The Desk's news area (second_order/desk_news.py, desk-view-0.6), read fail-closed like the rest of the reply, and the
// pure helpers the page uses: the filter kept in the address, the first view, the date labels, the older-items line,
// the fault lines and the count of the sources listed only when chosen. A row is a report, or a manual event
// (second_order/desk_events.py) holding the rows of its reports inside it; a filter looks at those reports. Reading
// requests nothing. A refusal names a place and a rule, never a served value.
import type { SourceLine } from "./desk.ts";
import { eventChainMark, need } from "./deskChains.ts";
import { SOURCE_HOSTS } from "./inbox.ts";
import { releaseOf, type Release } from "./release.ts";

export type Role = "official" | "news" | "company";
export type AtBasis = "published" | "dated" | "first_seen" | "listing";
export type Also = { publisher: string; short_name: string; at: string; link: string; basis: string };
export type ItemRegion = {
  code: "us" | "il"; label: string; basis: "publisher_tag" | "series_scope"; tag: string | null; scope: string | null;
  status: "proposed" | "approved" | null; approved_on: string | null; definitions: { url: string; quote: string }[];
};
export type ScopeLine = { source: string; code: "us" | "il"; label: string; scope: string; status: "proposed" | "approved";
  approved_on: string | null; definitions: { url: string; quote: string }[] };
export type Topic = { interest: string; basis: string; terms: unknown[] };
export type NewsItem = {
  id: string; entry_id: string; version_sha256: string; source: string; publisher: string; short_name: string;
  role: Role; kind: string; title: string; link: string; summary: string | null; summary_shortened: boolean;
  at: string; at_basis: AtBasis; undated: boolean; first_seen_at: string; updated_at: string | null;
  topics: Topic[]; display: string; audience: "service";
  default_hidden: boolean; record: "inbox" | "imported" | "publisher" | "release"; analyze: boolean; triage: boolean;
  region: ItemRegion | null; internal_path: string | null; follow: boolean; followed: boolean; chain: boolean;
  also: Also[];
  details: { raw: string | null; element: string | null; note: string | null; stated_later: boolean;
    stated_day: string | null; credit: string | null; credit_visible: boolean; terms_url: string | null; version: number | null;
    versions: number | null; import_label: string | null };
  /** Only on a CBS release row (record "release"): the month's figures, as CBS wrote them (release.ts). */
  release?: Release;
};
/** A report inside a manual event that the event cannot vouch for: not held at its pinned version ("cannot_be_verified",
 * no title), or verified but not listed by the feed ("not_listed", with the title of the version the event pins), with
 * the feed item of that report when the feed lists it. */
export type StateLine = { entry_id: string; role: "core" | "background"; state: "cannot_be_verified" | "not_listed";
  title: string | null; item: NewsItem | null };
/** A report inside a manual event: its own feed item when it verifies, else its state line. */
export type MemberLine = NewsItem | StateLine;
export type EventReason = "new_observation" | "corrected_value" | "new_source";
/** A manual event's three times apart, as the server gives them (manual_event_view._times) to the feed row and the event
 * page alike: its core reports' Published (the first, the last, how many), the latest observation of each kind, the
 * latest retrieval; null where nothing verified gives one. */
export type EventTimes = { published: { first: string | null; last: string | null; count: number };
  observed: { price: string | null; weekly: string | null }; retrieved: string | null };
/** A manual event's row: placed by its date, its own source, its reports inside it, and its latest version's update,
 * times and chain link. It carries no figure. */
export type EventItem = {
  id: string; record: "event"; entry_id: string; source: string; publisher: string; short_name: string; title: string;
  at: string; at_basis: "published"; undated: false; topics: Topic[]; region: null; path: string; version: number;
  versions: number; update: { reason: EventReason; on: string; what: string } | null;
  times: EventTimes;
  chain: { id: string; version: number; path: string }; members: MemberLine[]; background: MemberLine[]; faults: string[];
};
/** A row of the feed or of Older events. */
export type FeedItem = NewsItem | EventItem;
export type Fault = { kind: string; family: string | null; sources: string[]; text: string };
export type Facets = { types: Record<Role, number>; topics: { interest: string; label: string; count: number; older: number }[];
  publishers: { publisher: string; short_name: string; count: number; older: number }[] };
export type NewsArea = {
  state: "ready" | "never_refreshed" | "unreadable"; problem: string | null; window_days: number; first_view: number;
  per_publisher: number; recent_days: number; publishers_read: boolean;
  rules: { version: string | null; sha256: string | null; problem: string | null };
  listed_only_when_chosen: string[]; items: FeedItem[]; older: FeedItem[]; facets: Facets; faults: Fault[];
  sources: SourceLine[];
  scopes: ScopeLine[]; regions_problem: string | null; events_problem: string | null;
};
export type NewsFilter = { type: "" | Role; topic: string; publisher: string };
export const NO_NEWS_FILTER: NewsFilter = { type: "", topic: "", publisher: "" };

/** Whether a row is a manual event's. */
export const isEvent = (item: FeedItem): item is EventItem => item.record === "event";
/** Whether a line inside an event is the state line of a report the event cannot vouch for. */
export const isStateLine = (line: MemberLine): line is StateLine => "state" in line;
/** The feed item a line inside an event carries: the report itself, the item on its state line, or null. */
export const lineItem = (line: MemberLine): NewsItem | null => (isStateLine(line) ? line.item : line);
/** The reports a filter looks at (desk_news._rows): the row itself, or each report inside an event that carries an item,
 * core first, then background. */
export const reportsOf = (item: FeedItem): NewsItem[] => (isEvent(item)
  ? [...item.members, ...item.background].map(lineItem).filter((one): one is NewsItem => one !== null) : [item]);
/** Whether a row is listed only when its type or publisher is chosen; an event row never is. */
export const onlyWhenChosen = (item: FeedItem): boolean => !isEvent(item) && item.default_hidden;

// ---------------------------------------------------------------- the reader

type Rec = Record<string, unknown>;
const KEY = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const SHA = /^[0-9a-f]{64}$/;
const MOMENT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/;
const ROLES: readonly string[] = ["official", "news", "company"];
const BASES: readonly string[] = ["published", "dated", "first_seen", "listing"];
const RECORDS: readonly string[] = ["inbox", "imported", "publisher", "release"];
const CODES: readonly string[] = ["us", "il"];
const REGION_BASES: readonly string[] = ["publisher_tag", "series_scope"];
const STATUSES: readonly string[] = ["proposed", "approved"];
const AREA_STATES: readonly string[] = ["ready", "never_refreshed", "unreadable"];
const SOURCE_STATES: readonly string[] = ["never_refreshed", "ok", "failed", "not_requested", "unreadable"];
const EVENT_REASONS: readonly string[] = ["new_observation", "corrected_value", "new_source"];
const LINE_STATES: readonly string[] = ["cannot_be_verified", "not_listed"];
// desk_news.FAULT_ORDER, and the feed families a fault can name; a stories fault names none.
const FAULT_KINDS: readonly string[] = ["not_read", "stale", "not_requested", "failed", "archive", "stories"];
const FAULT_FAMILIES: readonly string[] = ["official-feeds", "publisher-feeds"];
const MAX_SUMMARY = 240;
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNullText = (value: unknown): value is string | null => value === null || isText(value);
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 0;
const isNullCount = (value: unknown) => value === null || isCount(value);
const isMoment = (value: unknown): value is string => typeof value === "string" && MOMENT.test(value)
  && !Number.isNaN(Date.parse(value));
const isNullMoment = (value: unknown) => value === null || isMoment(value);
const isNullDay = (value: unknown) => value === null || (typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(value)));
const isSha = (value: unknown): value is string => typeof value === "string" && SHA.test(value);
const isInboxSource = (source: unknown): source is string => typeof source === "string" && Object.hasOwn(SOURCE_HOSTS, source);

function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
function list(value: unknown, where: string): unknown[] {
  need(Array.isArray(value), where, "is not a list");
  return value;
}
function httpsUrl(value: unknown): URL | null {
  try {
    const url = new URL(String(value));
    return url.protocol === "https:" && !url.username && !url.password && !url.port ? url : null;
  } catch {
    return null;
  }
}

function definitionsOf(value: unknown, where: string): void {
  list(value, where).forEach((one, at) => {
    const definition = rec(one, ["url", "quote"], `${where}[${at}]`);
    need(httpsUrl(definition.url) !== null && isText(definition.quote), `${where}[${at}]`, "is not a definition link");
  });
}

/** Whether a scope's status and date agree: approved with the owner's date (YYYY-MM-DD), proposed with none. */
const statusAgrees = (status: unknown, approvedOn: unknown): boolean => STATUSES.includes(status as string)
  && (status === "approved") === (approvedOn !== null) && isNullDay(approvedOn);

function regionOf(value: unknown, where: string): void {
  if (value === null) return;
  const region = rec(value, ["code", "label", "basis", "tag", "scope", "status", "approved_on", "definitions"], where);
  need(CODES.includes(region.code as string) && isText(region.label) && REGION_BASES.includes(region.basis as string)
    && isNullText(region.tag) && isNullText(region.scope) && (region.status === null || STATUSES.includes(region.status as string))
    && isNullText(region.approved_on), where, "is not an explicit region");
  // A series scope names its scope and its status, an approved one its date; a publisher's tag names its spelling and
  // carries nothing of a scope.
  need(region.basis === "series_scope"
    ? isText(region.scope) && region.tag === null && statusAgrees(region.status, region.approved_on)
    : isText(region.tag) && region.scope === null && region.status === null && region.approved_on === null,
  where, "does not agree with its basis");
  definitionsOf(region.definitions, `${where}.definitions`);
}

function topicsOf(value: unknown, where: string): void {
  list(value, where).forEach((topic, at) => {
    const one = rec(topic, ["interest", "basis", "terms"], `${where}[${at}]`);
    need(isText(one.interest) && isText(one.basis) && Array.isArray(one.terms), `${where}[${at}]`, "is not a topic");
  });
}

function itemOf(value: unknown, where: string, hidden: readonly string[]): void {
  // A release row (a CBS month) holds a `release` block; no other row may carry the key.
  const released = isRec(value) && value.record === "release";
  const row = rec(value, ["id", "entry_id", "version_sha256", "source", "publisher", "short_name", "role", "kind",
    "title", "link", "summary", "summary_shortened", "at", "at_basis", "undated", "first_seen_at", "updated_at", "topics",
    "display", "audience", "default_hidden", "record", "analyze", "triage", "region", "internal_path", "follow", "followed", "chain", "also", "details",
    ...(released ? ["release"] : [])], where);
  need(isText(row.id) && isText(row.entry_id) && isSha(row.version_sha256) && isText(row.source)
    && KEY.test(row.source) && isText(row.publisher) && isText(row.short_name) && isText(row.kind)
    && typeof row.title === "string" && isText(row.display), where, "does not name its entry");
  need(ROLES.includes(row.role as string), `${where}.role`, "is not official, news or company");
  const url = httpsUrl(row.link);
  need(url !== null && (!isInboxSource(row.source) || url.hostname === SOURCE_HOSTS[row.source]), `${where}.link`,
    "is not an https address on its publisher's host");
  // Counted in characters (code points), as the server cuts it: an emoji is one character, not two UTF-16 units.
  need(row.summary === null || (isText(row.summary) && [...row.summary].length <= MAX_SUMMARY),
    `${where}.summary`, "is not null or text of at most 240 characters");
  need(typeof row.summary_shortened === "boolean", `${where}.summary_shortened`, "is not true or false");
  need(isMoment(row.at) && isMoment(row.first_seen_at) && isNullMoment(row.updated_at), where, "holds a time that is not one");
  need(BASES.includes(row.at_basis as string), `${where}.at_basis`, "is not published, dated, first_seen or listing");
  need(typeof row.undated === "boolean", `${where}.undated`, "is not true or false");
  need(RECORDS.includes(row.record as string) && typeof row.analyze === "boolean" && typeof row.triage === "boolean",
    `${where}.record`, "is not an inbox, imported or publisher record with its actions");
  // A release offers no action but Open source and Details, and its licence credit lives in its release block.
  need(!released || (!row.analyze && !row.triage && row.internal_path === null && row.follow === false
    && row.followed === false && row.also instanceof Array && row.also.length === 0), `${where}.record`,
  "offers an action a release cannot have");
  if (released) releaseOf(row.release, `${where}.release`);
  regionOf(row.region, `${where}.region`);
  topicsOf(row.topics, `${where}.topics`);
  need(row.audience === "service", `${where}.audience`, "is not the service audience");
  need(typeof row.default_hidden === "boolean" && (!row.default_hidden || hidden.includes(row.source)),
    `${where}.default_hidden`, "hides a source that the list does not name");
  need(row.internal_path === null || (row.record !== "publisher" && typeof row.internal_path === "string"
    && row.internal_path.startsWith("/events/inbox/") && !/[\s\\]/.test(row.internal_path)),
  `${where}.internal_path`, "is not an Inbox page of an Inbox or imported record");
  // The actions follow the record: a publisher report is analysed, triaged and opened nowhere; an import is not triaged.
  need((row.record !== "publisher" || (!row.analyze && !row.triage && row.internal_path === null))
    && (row.record !== "imported" || !row.triage), `${where}.record`, "offers an action its record kind cannot have");
  need(typeof row.follow === "boolean" && typeof row.followed === "boolean"
    && (!row.follow || (row.internal_path !== null && !row.followed)), `${where}.follow`,
  "offers a follow-up where none can start");
  eventChainMark(row.chain, `${where}.chain`);
  list(row.also, `${where}.also`).forEach((also, at) => {
    const one = rec(also, ["publisher", "short_name", "at", "link", "basis"], `${where}.also[${at}]`);
    need(isText(one.publisher) && isText(one.short_name) && isMoment(one.at) && httpsUrl(one.link) !== null
      && isText(one.basis), `${where}.also[${at}]`, "is not a report of the same story");
  });
  const details = rec(row.details, ["raw", "element", "note", "stated_later", "stated_day", "credit", "credit_visible", "terms_url",
    "version", "versions", "import_label"], `${where}.details`);
  need(isNullText(details.raw) && isNullText(details.element) && isNullText(details.note) && isNullText(details.credit)
    && isNullDay(details.stated_day) && typeof details.credit_visible === "boolean" && (details.terms_url === null || httpsUrl(details.terms_url) !== null)
    && isNullCount(details.version) && isNullCount(details.versions) && isNullText(details.import_label),
    `${where}.details`, "holds a field of the wrong kind");
  // A later stated time is a stated one that the first sighting replaced: never without a stamp or on another basis.
  need(!released || (details.credit === null && details.credit_visible === false), `${where}.details`,
    "carries a credit on a release row, whose credit is in its release block");
  need(typeof details.stated_later === "boolean" && (!details.stated_later
    || (row.at_basis === "first_seen" && details.raw !== null)) && (details.stated_day === null || details.stated_later), `${where}.details.stated_later`,
  "is not true or false, or is true for an item not placed by its first sighting");
}

/** A report inside an event: its feed item, read as on its own row, or the state line of one the event cannot vouch
 * for, in the list of its role, with that very report's item or, when the feed does not list it, none. */
function lineOf(value: unknown, where: string, role: "core" | "background", hidden: readonly string[]): void {
  if (!(isRec(value) && Object.hasOwn(value, "state"))) {
    itemOf(value, where, hidden);
    return;
  }
  const line = rec(value, ["entry_id", "role", "state", "title", "item"], where);
  need(isText(line.entry_id) && line.role === role && LINE_STATES.includes(line.state as string)
    && (line.state !== "not_listed" || line.item === null), where,
  "is not the line of a report the event cannot vouch for, in the list of its role");
  need(line.state === "not_listed" ? isText(line.title) : line.title === null, `${where}.title`,
    "is not the pinned title of a report the feed does not list, or null");
  if (line.item === null) return;
  itemOf(line.item, `${where}.item`, hidden);
  need((line.item as Rec).entry_id === line.entry_id, where, "carries another report's item");
}

const EVENT_KEYS = ["id", "record", "entry_id", "source", "publisher", "short_name", "title", "at", "at_basis", "undated",
  "topics", "region", "path", "version", "versions", "update", "times", "chain", "members", "background", "faults"];

/** A manual event's row (desk_events._event): one event named alike by its id, source and page, placed by a date, with
 * its version, its derived update, its three times, its chain page and its reports. */
function eventOf(value: unknown, where: string, hidden: readonly string[]): void {
  const event = rec(value, EVENT_KEYS, where);
  const key = typeof event.id === "string" && event.id.startsWith("event:") ? event.id.slice("event:".length) : "";
  need(KEY.test(key) && event.record === "event" && event.entry_id === event.id && event.source === `manual-event:${key}`
    && event.path === `/events/event/${key}` && isText(event.publisher) && isText(event.short_name) && isText(event.title)
    && isMoment(event.at) && event.at_basis === "published" && event.undated === false && event.region === null, where,
  "does not name one manual event placed by a date");
  topicsOf(event.topics, `${where}.topics`);
  need(isCount(event.version) && isCount(event.versions) && event.version >= 1 && event.version <= event.versions,
    `${where}.version`, "is not one of the event's versions");
  if (event.update !== null) {
    const update = rec(event.update, ["reason", "on", "what"], `${where}.update`);
    need(EVENT_REASONS.includes(update.reason as string) && isMoment(update.on) && isText(update.what), `${where}.update`,
      "is not a derived reason with its date and words");
  }
  const times = rec(event.times, ["published", "observed", "retrieved"], `${where}.times`);
  const published = rec(times.published, ["first", "last", "count"], `${where}.times`);
  const observed = rec(times.observed, ["price", "weekly"], `${where}.times`);
  need(isNullMoment(published.first) && isNullMoment(published.last) && isCount(published.count)
    && (published.first === null) === (published.count === 0) && isNullDay(observed.price)
    && isNullDay(observed.weekly) && isNullMoment(times.retrieved), `${where}.times`, "holds a time that is not one");
  const chain = rec(event.chain, ["id", "version", "path"], `${where}.chain`);
  need(isText(chain.id) && KEY.test(chain.id) && isCount(chain.version) && chain.version >= 1
    && chain.path === `/events/chains/${chain.id}`, `${where}.chain`, "is not the page of the chain it names");
  list(event.members, `${where}.members`).forEach((line, at) => lineOf(line, `${where}.members[${at}]`, "core", hidden));
  list(event.background, `${where}.background`).forEach((line, at) => lineOf(line, `${where}.background[${at}]`,
    "background", hidden));
  need(list(event.faults, `${where}.faults`).every(isText), `${where}.faults`, "is not a list of fault lines");
}

/** A row of the feed or Older events: a manual event's, or a report's. */
function rowOf(value: unknown, where: string, hidden: readonly string[]): void {
  if (isRec(value) && value.record === "event") eventOf(value, where, hidden);
  else itemOf(value, where, hidden);
}

/** Reads the news area of a Desk reply; throws a refusal naming the place and rule. */
export function newsOf(value: unknown): void {
  const news = rec(value, ["state", "problem", "window_days", "first_view", "per_publisher", "recent_days",
    "publishers_read", "rules", "listed_only_when_chosen", "items", "older", "facets", "faults", "sources", "scopes", "regions_problem",
    "events_problem"], "news");
  need(AREA_STATES.includes(news.state as string), "news.state", "is not an area state");
  need(isNullText(news.regions_problem), "news.regions_problem", "is not null or text");
  need(isNullText(news.events_problem), "news.events_problem", "is not null or text");
  list(news.scopes, "news.scopes").forEach((entry, at) => {
    const where = `news.scopes[${at}]`;
    const scope = rec(entry, ["source", "code", "label", "scope", "status", "approved_on", "definitions"], where);
    need(isText(scope.source) && KEY.test(scope.source) && CODES.includes(scope.code as string) && isText(scope.label)
      && isText(scope.scope) && statusAgrees(scope.status, scope.approved_on), where,
    "is not a series scope, approved with its date or proposed without one");
    definitionsOf(scope.definitions, `${where}.definitions`);
  });
  need(news.state === "unreadable" ? isText(news.problem) : news.problem === null, "news.problem",
    "does not follow from the area's state");
  need(isCount(news.window_days) && isCount(news.first_view) && isCount(news.per_publisher) && isCount(news.recent_days)
    && typeof news.publishers_read === "boolean", "news", "does not state its window and its limits");
  const rules = rec(news.rules, ["version", "sha256", "problem"], "news.rules");
  need(isNullText(rules.version) && (rules.sha256 === null || isSha(rules.sha256)) && isNullText(rules.problem),
    "news.rules", "does not name the rules it applied");
  const hidden = list(news.listed_only_when_chosen, "news.listed_only_when_chosen");
  need(hidden.every((key) => typeof key === "string" && KEY.test(key)), "news.listed_only_when_chosen",
    "is not a list of source keys");
  const items = list(news.items, "news.items");
  const older = list(news.older, "news.older");
  need(news.state === "ready" || (items.length === 0 && older.length === 0), "news.items",
    "lists entries in an area without any");
  items.forEach((item, at) => rowOf(item, `news.items[${at}]`, hidden as string[]));
  older.forEach((item, at) => rowOf(item, `news.older[${at}]`, hidden as string[]));
  const facets = rec(news.facets, ["types", "topics", "publishers"], "news.facets");
  const types = rec(facets.types, ["official", "news", "company"], "news.facets.types");
  need(ROLES.every((role) => isCount(types[role])), "news.facets.types", "does not count each type");
  list(facets.topics, "news.facets.topics").forEach((topic, at) => {
    const one = rec(topic, ["interest", "label", "count", "older"], `news.facets.topics[${at}]`);
    need(isText(one.interest) && isText(one.label) && isCount(one.count) && isCount(one.older), `news.facets.topics[${at}]`, "is not a topic");
  });
  list(facets.publishers, "news.facets.publishers").forEach((publisher, at) => {
    const one = rec(publisher, ["publisher", "short_name", "count", "older"], `news.facets.publishers[${at}]`);
    need(isText(one.publisher) && isText(one.short_name) && isCount(one.count) && isCount(one.older), `news.facets.publishers[${at}]`,
      "is not a publisher");
  });
  list(news.faults, "news.faults").forEach((fault, at) => {
    const one = rec(fault, ["kind", "family", "sources", "text"], `news.faults[${at}]`);
    need(FAULT_KINDS.includes(one.kind as string) && (one.family === null || FAULT_FAMILIES.includes(one.family as string))
      && isText(one.text) && Array.isArray(one.sources)
      && one.sources.every((key) => typeof key === "string" && KEY.test(key)), `news.faults[${at}]`, "is not a fault line");
  });
  list(news.sources, "news.sources").forEach((entry, at) => {
    const where = `news.sources[${at}]`;
    const source = rec(entry, ["key", "label", "state", "requested_at", "new", "changed", "reason"], where);
    need(typeof source.key === "string" && KEY.test(source.key) && isText(source.label)
      && SOURCE_STATES.includes(source.state as string), where, "is not a source in a state");
    need(isNullMoment(source.requested_at) && isNullCount(source.new) && isNullCount(source.changed)
      && isNullText(source.reason), where, "holds a field of the wrong kind");
  });
}

// ---------------------------------------------------------------- the filter, kept in the address

/** The filter an address holds; a value this area does not offer becomes "" (the default). */
export function filterFromQuery(search: string, area: NewsArea): NewsFilter {
  const query = new URLSearchParams(search);
  const type = query.get("type") ?? "";
  const topic = query.get("topic") ?? "";
  const publisher = query.get("publisher") ?? "";
  return {
    type: ROLES.includes(type) ? type as Role : "",
    topic: topic === "other" || area.facets.topics.some((one) => one.interest === topic) ? topic : "",
    publisher: area.facets.publishers.some((one) => one.publisher === publisher) ? publisher : "",
  };
}

/** The address query of a filter ("?type=official&topic=energy"), "" for the default. */
export function queryOf(filter: NewsFilter): string {
  const query = new URLSearchParams();
  if (filter.type !== "") query.set("type", filter.type);
  if (filter.topic !== "") query.set("topic", filter.topic);
  if (filter.publisher !== "") query.set("publisher", filter.publisher);
  const text = query.toString();
  return text === "" ? "" : `?${text}`;
}

/** Whether no filter is chosen (the default view). */
export const isDefault = (filter: NewsFilter) => filter.type === "" && filter.topic === "" && filter.publisher === "";

/** Whether an item holds a topic; "other" is the items with no topic, "" any. An event holds a topic when a report inside
 * it does, and "other" when one of them has none (desk_news._topic_counts). */
export const hasTopic = (item: FeedItem, topic: string): boolean => topic === "" || (isEvent(item)
  ? reportsOf(item).some((one) => hasTopic(one, topic))
  : topic === "other" ? item.topics.length === 0 : item.topics.some((one) => one.interest === topic));

/** Whether a report is kept by a filter's type, topic and publisher, its own (never one under "Also reported by"). */
const keeps = (one: NewsItem, filter: NewsFilter): boolean => (filter.type === "" || one.role === filter.type)
  && hasTopic(one, filter.topic) && (filter.publisher === "" || one.publisher === filter.publisher);

/** The items a filter keeps, in their order; topic "other" keeps the items with no topic. An event is kept when one
 * report inside it meets every choice. */
export function applyFilter(items: FeedItem[], filter: NewsFilter): FeedItem[] {
  return items.filter((one) => isDefault(filter) || reportsOf(one).some((report) => keeps(report, filter)));
}

/** The items a view holds: those the filter keeps, and in the default view not the sources listed only when chosen. */
export const inView = (items: FeedItem[], filter: NewsFilter): FeedItem[] => applyFilter(items, filter)
  .filter((one) => !isDefault(filter) || !onlyWhenChosen(one));

/** The type switch's counts: each choice counts what choosing it lists, the topic and publisher kept. So "All" in the
 * default view leaves out the sources listed only when chosen (the line under the list counts those), and agrees with
 * the count beside Latest; a chosen type, topic or publisher counts the filtered set. */
export function typeCounts(items: FeedItem[], filter: NewsFilter): Record<"" | Role, number> {
  const count = (type: "" | Role) => inView(items, { ...filter, type }).length;
  return { "": count(""), official: count("official"), news: count("news"), company: count("company") };
}

/** The first view: unfiltered, without the sources listed only when chosen and at most `per_publisher` of a publisher;
 * filtered, the first of the filtered list. An event row is its own source (spec 7): it counts toward no publisher's
 * rows, nor another event's. `more` is the rest of that list, in the same order. */
export function firstView<T extends FeedItem>(items: T[], filter: NewsFilter, area: NewsArea): { shown: T[]; more: T[] } {
  const pool = inView(items, filter) as T[];
  const taken = new Map<string, number>();
  const shown: T[] = [];
  for (const one of pool) {
    if (shown.length >= area.first_view) break;
    const source = isEvent(one) ? one.source : one.publisher;
    const count = taken.get(source) ?? 0;
    if (isDefault(filter) && count >= area.per_publisher) continue;
    taken.set(source, count + 1);
    shown.push(one);
  }
  return { shown, more: pool.filter((one) => !shown.includes(one)) };
}

// ---------------------------------------------------------------- dates

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const HOURS_48 = 48 * 3600 * 1000;
function dayOf(when: string, now: string, always = false): string {
  const day = new Date(when);
  const text = `${day.getUTCDate()} ${MONTHS[day.getUTCMonth()]}`;
  return always || day.getUTCFullYear() !== new Date(now).getUTCFullYear() ? `${text} ${day.getUTCFullYear()}` : text;
}

/** "12 Nov" (with the year when it is not this year's); a published time within 48 hours adds " · 17:45 UTC"; a dated
 * entry never shows its placeholder time; an entry without a date says when it was found, and one whose stated time is
 * later than its first sighting says so instead of "date not stated". */
export function dateLabel(item: NewsItem, now: string): string {
  if (item.at_basis === "first_seen") return item.details.stated_later
    ? `found ${dayOf(item.first_seen_at, now)} · stated time later`
    : `date not stated · found ${dayOf(item.first_seen_at, now)}`;
  const day = dayOf(item.at, now);
  const age = new Date(now).getTime() - new Date(item.at).getTime();
  if (item.at_basis !== "published" || age > HOURS_48) return day;
  return `${day} · ${new Date(item.at).toISOString().slice(11, 16)} UTC`;
}

/** "12 Nov", with the year when it is not this year's. */
export const dayLabel = (when: string, now: string): string => dayOf(when, now);

/** "found 16 Nov": the day this machine first saw the item. */
export const foundLabel = (item: NewsItem, now: string): string => `found ${dayOf(item.first_seen_at, now)}`;

/** "Updated 16 Nov": the day the item's current version was first seen, or null when it is the first version. */
export const updatedLabel = (item: NewsItem, now: string): string | null => (item.updated_at === null ? null
  : `Updated ${dayOf(item.updated_at, now)}`);

/** The closed line over the older items: "26 older releases arrived with recent refreshes · published 16 Dec 2025 – 1 Nov
 * 2026"; "older matching releases" when a filter is chosen. */
export function olderLine(older: FeedItem[], matching = false): string {
  if (older.length === 0) return "";
  const times = older.map((one) => new Date(one.at).getTime());
  const first = dayOf(new Date(Math.min(...times)).toISOString(), "", true);
  const last = dayOf(new Date(Math.max(...times)).toISOString(), "", true);
  const span = first === last ? first : `${first} – ${last}`;
  const what = `older ${matching ? "matching " : ""}${older.length === 1 ? "release" : "releases"}`;
  return `${older.length} ${what} arrived with recent refreshes · published ${span}`;
}

// ---------------------------------------------------------------- words on the page

/** The type tag's word for each registry role. */
export const TYPE_WORDS: Record<Role, string> = { official: "Official", news: "News", company: "Company" };

/** "statistical release" from "Statistical release"; a word that starts with two capitals (an acronym) keeps its case. */
export const lowerFirst = (text: string): string => (/^[A-Z][a-z]/.test(text)
  ? text.charAt(0).toLowerCase() + text.slice(1) : text);

const joined = (names: string[]): string => (names.length <= 1 ? names.join("")
  : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`);

export const MAX_FAULT_LINES = 3;
export type FaultLine = { kind: string; text: string };

/** The lines above the list (spec 4.5): the served faults in their order, then the list rules' problem, the regions
 * file's problem and the manual events' problem (an event refused or not placed, its reports on their own rows), one
 * more line each; at most MAX_FAULT_LINES, the rest counted. */
export function faultLines(area: NewsArea): { lines: FaultLine[]; more: number } {
  const all: FaultLine[] = area.faults.map((fault) => ({ kind: fault.kind, text: fault.text }));
  if (area.rules.problem !== null) all.push({ kind: "rules", text: area.rules.problem });
  if (area.regions_problem !== null) all.push({ kind: "regions", text: area.regions_problem });
  if (area.events_problem !== null) all.push({ kind: "events", text: area.events_problem });
  return { lines: all.slice(0, MAX_FAULT_LINES), more: Math.max(0, all.length - MAX_FAULT_LINES) };
}

/** The window's items from sources listed only when chosen, counted for the default view with their publishers, or null
 * when there are none. */
export function hiddenLine(items: FeedItem[]): { count: number; text: string } | null {
  const hidden = items.filter((one): one is NewsItem => onlyWhenChosen(one));
  if (hidden.length === 0) return null;
  const names = [...new Set(hidden.map((one) => one.short_name))];
  const one = hidden.length === 1;
  return { count: hidden.length, text: `${hidden.length} ${one ? "item" : "items"} from ${joined(names)} `
    + `${one ? "is" : "are"} listed only when ${names.length === 1 ? "its" : "their"} type or publisher is chosen.` };
}

export type LatestBody = { kind: "problem"; text: string } | { kind: "never_refreshed" } | { kind: "window_empty" }
  | { kind: "filtered_empty" } | { kind: "list"; count: number };

/** What Latest shows under its heading (spec 4.6): the area's own fixed sentence when the news cannot be read (My
 * tracking and the sources fold are read apart and still render), the never-refreshed sentence, the empty-window
 * sentence, the no-match sentence for a chosen filter, or the list with the count its view holds. */
export function latestBody(area: NewsArea, filter: NewsFilter): LatestBody {
  if (area.state === "unreadable") return { kind: "problem", text: area.problem ?? "" };
  if (area.state === "never_refreshed") return { kind: "never_refreshed" };
  if (area.items.length === 0) return { kind: "window_empty" };
  const count = inView(area.items, filter).length;
  return count === 0 && !isDefault(filter) ? { kind: "filtered_empty" } : { kind: "list", count };
}
