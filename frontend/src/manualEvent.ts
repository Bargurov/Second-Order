// A manual fuels event as the page reads it: GET /api/events/manual/{id}?version=N (second_order/manual_event_view.py,
// manual-event-view-0.1), read fail-closed. The reader names a place and a rule, never a served value, and refuses a
// reply that is not exactly this shape: a wrong view version, a missing or added key (so a key this page does not read,
// a crack figure among them, is refused like any other), and a line that breaks its own rule (a verified line without
// its value, an unverified one with it, a version the reply does not list, a change without its findings). Reading
// requests nothing but the one GET; the page writes only its own note of its place (manualEventReturn.ts) when Analyze
// is opened from it.
import type { Loaded } from "./api.ts";
import { need, Refused } from "./deskChains.ts";
import { clearHomeReturn } from "./homeFeed.ts";
import type { NoteStorage } from "./inboxList.ts";
import { clearEventReturn, EVENT_RETURN_KEY, type EventReturn } from "./manualEventReturn.ts";
import type { EventTimes } from "./deskNews.ts";

export * from "./manualEventReturn.ts";

export const EVENT_VIEW_VERSION = "manual-event-view-0.1";
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

export type MemberView = {
  ref: string; entry_id: string; source: string; content_sha256: string; state: "verified" | "cannot_be_verified";
  problem: string | null; title: string | null; link: string | null;
  published: { state: "stated" | "date_only" | "unstated" } & Record<string, unknown> | null;
  at: string | null; at_basis: "published" | "dated" | "first_seen" | null; note: string | null; stated_later: boolean;
  stated_day: string | null; first_seen_at: string | null; updated_at: string | null; version: number | null;
  versions: number | null; role: "core" | "background";
};
export type QuoteLine = { member: string; quote: string; period: string; state: "verified" | "cannot_be_verified";
  problem: string | null };
/** A price's change since the version before: exact, and each figure as Fuels shows it (`*_shown`). */
export type Computed =
  | { from_value: string; from_shown: string; from_observed: string; change: string; change_shown: string }
  | { week_change: { value: string; word: "build" | "draw" | null } | null; week_change_problem: string | null;
    range: { state: "computed" | "unavailable"; problem: string | null; weeks: unknown[]; low: string | null;
      high: string | null; position: "below" | "within" | "above" | null } | null };
export type MeasuredLine = {
  kind: "price" | "weekly"; series: string; label: string | null; unit: string | null; snapshot: string; observed: string;
  /** The exact value, for comparisons; `shown` is the figure as Fuels shows it, the one the page prints. */
  value: string | null; shown: string | null; retrieved_at: string | null; state: "verified" | "cannot_be_verified";
  problem: string | null; computed: Computed | null;
};
/** A series a change found: cited at a later date or for the first time, or a corrected value with its old and new
 * figures as Fuels shows them. */
export type MeasuredFinding = { kind: "price" | "weekly"; series: string; label: string; unit: string; observed: string;
  first_time: boolean; old: string | null; new: string | null };
/** A core quote no core quote of the version before matches, with its report. */
export type SourceFinding = { member: string; title: string; quote: string };
/** The latest update: its derived reason, its date and its one sentence (the server's words). */
export type Change = { reason: "new_observation" | "corrected_value" | "new_source"; on: string; what: string };
/** What this version changed, one per reason, with its findings beside the sentence. */
export type VersionChange = Change & { findings: (MeasuredFinding | SourceFinding)[] };
export type ManualEventView = {
  view_version: string; provider_called: false; id: string; version: number; latest: number;
  versions: { version: number; published_on: string; reviewed_on: string | null }[];
  sha256: string; published_on: string; reviewed_on: string | null; title: string; domain: string; prepared_by: string;
  research_use: string; members: MemberView[];
  anchor: { member: string; at: string | null; at_basis: string | null; state: "verified" | "cannot_be_verified" };
  reported: QuoteLine[]; measured: MeasuredLine[];
  not_measured: { what: string; series: string | null; why: string }[];
  explanations: { text: string; stated_by: { member: string; quote: string; state: "verified" | "cannot_be_verified";
    problem: string | null }[] }[];
  links: { fuels: string[]; chain: { id: string; version: number }; before_after: null };
  changes: VersionChange[]; update: Change | null; times: EventTimes;
  chain: { id: string; version: number; path: string }; newer_held: string[];
};

type Rec = Record<string, unknown>;
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value !== "";
const textOrNull = (value: unknown): boolean => value === null || isText(value);
const ID = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const SHA = /^[0-9a-f]{64}$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const STATES = ["verified", "cannot_be_verified"];
const REASONS = ["new_observation", "corrected_value", "new_source"];

const TOP = ["view_version", "provider_called", "id", "version", "latest", "versions", "sha256", "published_on",
  "reviewed_on", "title", "domain", "prepared_by", "research_use", "members", "anchor", "reported", "measured",
  "not_measured", "explanations", "links", "changes", "update", "times", "chain", "newer_held"];
const MEMBER = ["ref", "entry_id", "source", "content_sha256", "state", "problem", "title", "link", "published", "at",
  "at_basis", "note", "stated_later", "stated_day", "first_seen_at", "updated_at", "version", "versions", "role"];
const MEASURED = ["kind", "series", "label", "unit", "snapshot", "observed", "value", "shown", "retrieved_at", "state",
  "problem", "computed"];
const FINDING = ["kind", "series", "label", "unit", "observed", "first_time", "old", "new"];
const NUMBER = /^-?\d+(\.\d+)?$/;
const isNumber = (value: unknown): boolean => typeof value === "string" && NUMBER.test(value);
const isInstant = (value: unknown): boolean => isText(value) && !Number.isNaN(Date.parse(value));
const nullInstant = (value: unknown): boolean => value === null || isInstant(value);
const nullDay = (value: unknown): boolean => value === null || (typeof value === "string" && DAY.test(value));

function exactly(value: unknown, keys: string[], where: string): Rec {
  need(isRec(value), where, "is not an object");
  const names = Object.keys(value);
  for (const key of keys) need(key in value, `${where}.${key}`, "is missing");
  need(names.length === keys.length, where, "holds a key this page does not read");
  return value;
}
const list = (value: unknown, where: string): unknown[] => { need(Array.isArray(value), where, "is not a list"); return value; };

function changeOf(value: unknown, where: string, withFindings: boolean): void {
  const line = exactly(value, ["reason", "on", "what", ...(withFindings ? ["findings"] : [])], where);
  need(REASONS.includes(line.reason as string), `${where}.reason`, "is not a derived reason");
  need(isInstant(line.on), `${where}.on`, "is not a time");
  need(isText(line.what), `${where}.what`, "is empty");
  if (!withFindings) return;
  const findings = list(line.findings, `${where}.findings`);
  need(findings.length >= 1, `${where}.findings`, "is empty");
  findings.forEach((one, at) => {
    const place = `${where}.findings[${at}]`;
    if (line.reason === "new_source") {
      const found = exactly(one, ["member", "title", "quote"], place);
      need(isText(found.member) && isText(found.title) && isText(found.quote), place, "is not a quote of a report");
      return;
    }
    const found = exactly(one, FINDING, place);
    need((found.kind === "price" || found.kind === "weekly") && isText(found.series) && isText(found.label)
      && isText(found.unit) && typeof found.observed === "string" && DAY.test(found.observed)
      && typeof found.first_time === "boolean", place, "is not a series cited on a date");
    const corrected = line.reason === "corrected_value";
    need(corrected ? isNumber(found.old) && isNumber(found.new) && found.first_time === false
      : found.old === null && found.new === null, place, corrected ? "is a corrected value without its old and new figures"
      : "carries figures for a new observation");
  });
}

function memberOf(value: unknown, where: string): MemberView {
  const line = exactly(value, MEMBER, where);
  need(isText(line.ref) && line.ref === `inbox:${String(line.entry_id)}`, `${where}.ref`, "does not name its entry");
  need(isText(line.source) && typeof line.content_sha256 === "string" && SHA.test(line.content_sha256), `${where}.content_sha256`,
    "is not a SHA-256");
  need(line.role === "core" || line.role === "background", `${where}.role`, "is unknown");
  need(STATES.includes(line.state as string), `${where}.state`, "is unknown");
  need(typeof line.stated_later === "boolean", `${where}.stated_later`, "is not a flag");
  if (line.state === "verified") {
    need(isText(line.title) && isText(line.at) && ["published", "dated", "first_seen"].includes(line.at_basis as string)
      && isText(line.first_seen_at), where, "is verified without its title and times");
    need(line.problem === null, `${where}.problem`, "is given for a verified report");
  } else {
    need(isText(line.problem), `${where}.problem`, "is missing for a report that cannot be verified");
    need(line.title === null && line.at === null, where, "shows a title or time for a report that cannot be verified");
  }
  need(textOrNull(line.link) && textOrNull(line.stated_day) && textOrNull(line.note) && textOrNull(line.updated_at),
    where, "has a field that is not text");
  return line as unknown as MemberView;
}

function measuredOf(value: unknown, where: string): void {
  const line = exactly(value, MEASURED, where);
  need(line.kind === "price" || line.kind === "weekly", `${where}.kind`, "is unknown");
  need(isText(line.series) && typeof line.snapshot === "string" && SHA.test(line.snapshot), where, "does not name a series "
    + "and a snapshot");
  need(typeof line.observed === "string" && DAY.test(line.observed), `${where}.observed`, "is not a date");
  need(STATES.includes(line.state as string), `${where}.state`, "is unknown");
  if (line.state === "verified") {
    need(isNumber(line.value) && isNumber(line.shown) && isText(line.retrieved_at) && isText(line.unit)
      && isText(line.label), where, "is verified without its value, its figure as shown, unit and retrieval");
    need(line.problem === null, `${where}.problem`, "is given for a verified line");
  } else {
    need(line.value === null && line.shown === null && line.retrieved_at === null && line.computed === null, where,
      "shows a value for a line that cannot be verified");
    need(isText(line.problem), `${where}.problem`, "is missing for a line that cannot be verified");
  }
  const computed = line.computed;
  if (computed === null) return;
  need(isRec(computed), `${where}.computed`, "is not an object");
  if (line.kind === "price") {
    exactly(computed, ["from_value", "from_shown", "from_observed", "change", "change_shown"], `${where}.computed`);
    need(isNumber(computed.from_value) && isNumber(computed.from_shown) && isNumber(computed.change)
      && isNumber(computed.change_shown) && typeof computed.from_observed === "string" && DAY.test(computed.from_observed),
    `${where}.computed`, "is not a price change");
  } else {
    exactly(computed, ["week_change", "week_change_problem", "range"], `${where}.computed`);
    const change = computed.week_change;
    need(change === null || (isRec(change) && isText(change.value) && (change.word === null || change.word === "build"
      || change.word === "draw")), `${where}.computed.week_change`, "is not a change");
    need(textOrNull(computed.week_change_problem), `${where}.computed.week_change_problem`, "is not text");
    const range = computed.range;
    need(range === null || (isRec(range) && (range.state === "computed" || range.state === "unavailable")),
      `${where}.computed.range`, "is not a range");
    if (isRec(range) && range.state === "computed") {
      need(isText(range.low) && isText(range.high) && ["below", "within", "above"].includes(range.position as string),
        `${where}.computed.range`, "has no low, high and position");
    }
  }
}

/** Why a reply is not a manual-event-view-0.1 this page reads (a place and a rule), or null. `expected` is the event and
 * version the address names (null: the latest): the reply must be that event, and that version when one was named. */
export function manualEventRefusal(body: unknown, expected?: { id: string; version: number | null }): string | null {
  try {
    const view = exactly(body, TOP, "reply");
    need(view.view_version === EVENT_VIEW_VERSION, "view_version", `expected ${EVENT_VIEW_VERSION}`);
    need(view.provider_called === false, "provider_called", "a read never calls a provider");
    need(isText(view.id) && ID.test(view.id), "id", "is not an event id");
    need(Number.isInteger(view.latest) && (view.latest as number) >= 1, "latest", "is not a version number");
    need(Number.isInteger(view.version) && (view.version as number) >= 1 && (view.version as number) <= (view.latest as number),
      "version", "is not one of the event's versions");
    if (expected !== undefined) {
      need(view.id === expected.id, "id", "is not the event the address names");
      need(expected.version === null || view.version === expected.version, "version", "is not the version the address names");
    }
    const versions = list(view.versions, "versions");
    need(versions.length === view.latest, "versions", "does not list every version");
    versions.forEach((one, at) => {
      const line = exactly(one, ["version", "published_on", "reviewed_on"], `versions[${at}]`);
      need(line.version === at + 1 && typeof line.published_on === "string" && DAY.test(line.published_on)
        && (line.reviewed_on === null || (typeof line.reviewed_on === "string" && DAY.test(line.reviewed_on))),
      `versions[${at}]`, "is not the next version with its days");
    });
    need(typeof view.sha256 === "string" && SHA.test(view.sha256), "sha256", "is not a SHA-256");
    need(typeof view.published_on === "string" && DAY.test(view.published_on) && textOrNull(view.reviewed_on), "published_on",
      "is not a day");
    need(isText(view.title) && isText(view.domain) && isText(view.prepared_by) && view.research_use === "excluded", "title",
      "the event is not an excluded, titled record");
    const members = list(view.members, "members").map((one, at) => memberOf(one, `members[${at}]`));
    need(members.length >= 1 && new Set(members.map((one) => one.ref)).size === members.length, "members",
      "is empty or repeats a report");
    const refs = new Set(members.map((one) => one.ref));
    const anchor = exactly(view.anchor, ["member", "at", "at_basis", "state"], "anchor");
    need(refs.has(anchor.member as string), "anchor.member", "is not one of the members");
    need(STATES.includes(anchor.state as string), "anchor.state", "is unknown");
    for (const [name, quotes] of [["reported", list(view.reported, "reported")]] as const) {
      quotes.forEach((one, at) => {
        const line = exactly(one, ["member", "quote", "period", "state", "problem"], `${name}[${at}]`);
        need(refs.has(line.member as string) && isText(line.quote) && isText(line.period) && STATES.includes(line.state as string),
          `${name}[${at}]`, "is not a quote of a member");
      });
    }
    list(view.measured, "measured").forEach((one, at) => measuredOf(one, `measured[${at}]`));
    list(view.not_measured, "not_measured").forEach((one, at) => {
      const line = exactly(one, ["what", "series", "why"], `not_measured[${at}]`);
      need(isText(line.what) && isText(line.why) && textOrNull(line.series), `not_measured[${at}]`, "is not a statement");
    });
    list(view.explanations, "explanations").forEach((one, at) => {
      const line = exactly(one, ["text", "stated_by"], `explanations[${at}]`);
      need(isText(line.text), `explanations[${at}].text`, "is empty");
      list(line.stated_by, `explanations[${at}].stated_by`).forEach((stated, place) => {
        const found = exactly(stated, ["member", "quote", "state", "problem"], `explanations[${at}].stated_by[${place}]`);
        need(refs.has(found.member as string) && isText(found.quote) && STATES.includes(found.state as string),
          `explanations[${at}].stated_by[${place}]`, "is not a quote of a member");
      });
    });
    const links = exactly(view.links, ["fuels", "chain", "before_after"], "links");
    const chain = exactly(links.chain, ["id", "version"], "links.chain");
    need(isText(chain.id) && ID.test(chain.id) && Number.isInteger(chain.version), "links.chain", "is not a chain link");
    need(links.before_after === null, "links.before_after", "is not built");
    need(list(links.fuels, "links.fuels").every((anchorName) => ["#prices", "#weekly", "#barrel"].includes(anchorName as string)),
      "links.fuels", "names an unknown part of Fuels");
    list(view.changes, "changes").forEach((one, at) => changeOf(one, `changes[${at}]`, true));
    if (view.update !== null) changeOf(view.update, "update", false);
    const times = exactly(view.times, ["published", "observed", "retrieved"], "times");
    const published = exactly(times.published, ["first", "last", "count"], "times.published");
    const observed = exactly(times.observed, ["price", "weekly"], "times.observed");
    need(nullInstant(published.first) && nullInstant(published.last) && Number.isInteger(published.count)
      && (published.count as number) >= 0 && (published.first === null) === (published.count === 0)
      && nullDay(observed.price) && nullDay(observed.weekly) && nullInstant(times.retrieved), "times",
    "holds a time that is not one");
    const served = exactly(view.chain, ["id", "version", "path"], "chain");
    need(served.id === chain.id && served.version === chain.version && served.path === `/events/chains/${chain.id}`,
      "chain", "is not the page of the chain the version links");
    need(list(view.newer_held, "newer_held").every(isText), "newer_held", "holds a line that is not text");
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    throw error;
  }
}

/** The one GET: version null asks for the latest. A 404 is "missing" with the server's reason, any refusal an error. */
export async function fetchManualEvent(id: string, version: number | null, signal?: AbortSignal):
  Promise<Loaded<ManualEventView>> {
  const path = `/api/events/manual/${encodeURIComponent(id)}${version === null ? "" : `?version=${version}`}`;
  let response: Response;
  try {
    response = await fetch(path, { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const detail = isRec(body) && typeof body.detail === "string" ? body.detail : null;
  if (response.status === 404) return { state: "missing", message: detail ?? "Not found" };
  if (!response.ok) return { state: "error", message: detail ?? `Unexpected response (${response.status}).` };
  const refusal = manualEventRefusal(body, { id, version });
  return refusal === null ? { state: "ready", data: body as ManualEventView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}

/** Leave the page's note for Analyze; the home's note is cleared, so only one waits. A blocked or full storage leaves
 * none and Analyze's way back is then the Events home. */
export function leaveEventReturn(storage: NoteStorage | null, value: EventReturn): void {
  clearHomeReturn(storage);
  try { storage?.setItem(EVENT_RETURN_KEY, JSON.stringify(value)); } catch { clearEventReturn(storage); }
}
