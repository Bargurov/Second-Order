// The Israel overview's reply (second_order/israel_view.py, israel-view-0.1), read fail-closed with exactly its keys, and
// the series the charts draw. A publisher's figure is number text kept as written (never recomputed here); a computed
// figure is {value, shown} and only `shown` is displayed. Three times stay apart: an observation (index month or day),
// a publication (only a held release document's printed date, or CBS's printed schedule as a plan) and a retrieval.
import { need } from "./deskChains.ts";
import { monthWords } from "./release.ts";

export type State = "never_refreshed" | "ok" | "failed" | "unreadable" | "not_connected";
export type Scope = "personal_research_use" | "personal_and_private_demo" | "cbs_open_licence_assumption";
export type Success = { retrieval: number; started_at: string; finished_at: string; outcome: string; detail: string | null;
  counts: { new: number; unchanged: number; changed: number } | null };
export type Figure = { value: string; shown: string };
export type SourceRecord = { key: string; publisher: string; identifier: string; name: string; name_he: string | null;
  unit: string; frequency: string; request_form: string; terms: { title: string; url: string; read_on: string }[];
  basis: string; scope: Scope; credit: string; permission: { state: string; text: string } | null;
  fixing: { quote: string; url: string; read_on: string } | null; target_range: null };
export type Next = { index_month: string; printed_label: string; date: string; time_israel: string; at_utc: string;
  source: { release: string; url: string; read_on: string; heading: string }; kind: string };
export type CpiMonth = { period: string; base_desc: string; value: string; percent: string; percent_year: string;
  version: number; versions: number; first_retrieved_at: string; retrieved_at: string;
  release_document: { number: string; dated: string; url: string; sha256: string } | null };
/** CBS's credit for the month a CPI tile shows: the series and its code, the day it was extracted, and the link to that
 * observation (the general index's held release document of that month, else that version's exact data request). */
export type CpiCredit = { product: string; period: string; extracted_on: string; info_url: string; licence_url: string };
export type CpiPart = { state: State; problem: string | null; last_success: Success | null; months: CpiMonth[];
  credit: CpiCredit | null };
export type Latest = "held" | "outside_latest_answer" | "missing_from_latest_answer";
export type FxDay = { day: string; value: string; version: number; retrieved_at: string; latest: Latest };
export type FxPart = { state: State; problem: string | null; scope: Scope; permission: string; last_success: Success | null;
  days: FxDay[] };
export type Brent = { state: State; problem: string | null; snapshot: { id: string; retrieved_at: string; retrieved_on: string } | null;
  days: { day: string; value: string | null }[]; published_on: null; scope: Scope };
export type CaseFigures = { days: number; dollar: Figure; rate: Figure; shekels: Figure; per_litre: Figure };
export type CaseChange = { shekels: Figure; dollar: Figure; rate: Figure; both: Figure };
export type CaseMonth = { month: string; state: "computed" | "not_computed"; reason: string | null;
  figures: CaseFigures | null; change: CaseChange | null };
export type CaseLatest = CaseMonth & { scope: Scope };
export type Case = { state: "computed" | "not_computed"; reason: string | null; definition: string; cut_off: string | null;
  months: CaseMonth[]; indexed: { months: string[]; dollar: Figure[]; shekels: Figure[]; rate_ratio: Figure[] } | null;
  latest: CaseLatest | null; ratio: { since: string; month: string; value: string; shown: string; scope: Scope } | null;
  scope: Scope };
export type Estimate = { quote: string; publisher: string; document: string; locator: string; sample: string; method: string;
  horizon: string; url: string; read_on: string };
export type Hypothesis = { id: string; title: string; statement: string; consistent: string; contradicting: string; needs: string };
export type CaseContent = { case_version: string; author: string; review: { state: "unreviewed"; reviewed_on: null };
  arithmetic: { text: string }; rule: { text: string; order: string; url: string; read_on: string; later: string };
  estimates: Estimate[]; hypotheses: Hypothesis[] };
export type Fault = { part: string; state: string; text: string };
export type CpiCode = "120010" | "140690" | "110045";
export type CpiHistory = {
  state: "ok" | "failed" | "never_refreshed" | "unreadable"; first: string | null; last: string | null;
  held: number; gaps: number; conflicts: number; revised: number; omissions: number;
  compared: number; agree: number; excluded: number; differences: string[];
};
export type FxSeriesId = "RER_USD_ILS" | "RER_EUR_ILS";
export type IsraelView = { view_version: "israel-view-0.1"; provider_called: false; synthetic: boolean;
  history?: Record<CpiCode, CpiHistory>;
  sources: Record<string, SourceRecord>; next_cbs_release: Next | null; cpi: Record<CpiCode, CpiPart>;
  fx: Record<FxSeriesId, FxPart>; brent: Brent; case: Case; content: CaseContent | null; faults: Fault[] };

export const CPI_CODES: readonly CpiCode[] = ["120010", "140690", "110045"];
export const FX_SERIES: readonly FxSeriesId[] = ["RER_USD_ILS", "RER_EUR_ILS"];
export const SOURCE_KEYS = ["cbs:120010", "cbs:140690", "cbs:110045", "boi:RER_USD_ILS", "boi:RER_EUR_ILS", "eia:RBRTE"] as const;
export const SERIES_COLORS = { shekels: "#1a76a0", dollars: "#b4472c" } as const;
export const DEFINITION = "Brent in shekels: the month's average dollar price × the month's average rate, over the days both "
  + "are held.";
export const PLAN = "CBS's printed schedule: a plan, not a publication time";
const LATEST: readonly string[] = ["held", "outside_latest_answer", "missing_from_latest_answer"];
const STATES: readonly string[] = ["never_refreshed", "ok", "failed", "unreadable", "not_connected"];
const SCOPES: readonly string[] = ["personal_research_use", "personal_and_private_demo", "cbs_open_licence_assumption"];
const RESEARCH = "personal_research_use";

type Rec = Record<string, unknown>;
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNumber = (value: unknown): boolean => typeof value === "string" && /^-?\d+(\.\d+)?$/.test(value);
const isFraction = (value: unknown): boolean => typeof value === "string" && /^-?\d+(\.\d+)?(\/\d+)?$/.test(value);
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 0;
const isMonth = (value: unknown): boolean => typeof value === "string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(value);
const isDay = (value: unknown): boolean => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(value));
const isMoment = (value: unknown): boolean => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/.test(value) && !Number.isNaN(Date.parse(value));
const isHttps = (value: unknown): boolean => {
  try {
    const url = new URL(String(value));
    return url.protocol === "https:" && !url.username && !url.password && !url.port;
  } catch {
    return false;
  }
};

function exact(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
const list = (value: unknown, where: string): unknown[] => {
  need(Array.isArray(value), where, "is not a list");
  return value;
};
const textOr = (value: unknown, where: string) => need(value === null || isText(value), where, "is not text or none");
const stateOf = (value: unknown, where: string) => need(typeof value === "string" && STATES.includes(value), where, "is not a known state");
const scopeOf = (value: unknown, where: string, only?: Scope) =>
  need(typeof value === "string" && SCOPES.includes(value) && (only === undefined || value === only), where, "is not the scope it has");

function successOf(value: unknown, where: string): void {
  if (value === null) return;
  const one = exact(value, ["retrieval", "started_at", "finished_at", "outcome", "detail", "counts"], where);
  need(isCount(one.retrieval) && isMoment(one.started_at) && isMoment(one.finished_at) && isText(one.outcome), where,
    "is not a retrieval");
  textOr(one.detail, `${where}.detail`);
  if (one.counts !== null) {
    const counts = exact(one.counts, ["new", "unchanged", "changed"], `${where}.counts`);
    need(isCount(counts.new) && isCount(counts.unchanged) && isCount(counts.changed), `${where}.counts`, "does not count");
  }
}
function figureOf(value: unknown, where: string): void {
  const one = exact(value, ["value", "shown"], where);
  need(isFraction(one.value) && isNumber(one.shown), where, "is not a figure with its text");
}
const figures = (value: unknown, where: string, length?: number) => {
  const items = list(value, where);
  need(length === undefined || items.length === length, where, "does not hold one figure per month");
  items.forEach((one, at) => figureOf(one, `${where}[${at}]`));
};
const ascending = (items: string[], where: string) =>
  need(items.every((one, at) => at === 0 || items[at - 1] < one), where, "is not in ascending order");

function sourceOf(value: unknown, key: string, where: string): void {
  const record = exact(value, ["key", "publisher", "identifier", "name", "name_he", "unit", "frequency", "request_form", "terms",
    "basis", "scope", "credit", "permission", "fixing", "target_range"], where);
  need(record.key === key, `${where}.key`, "is not its own key");
  need(isText(record.publisher) && isText(record.identifier) && isText(record.name) && isText(record.unit)
    && isText(record.frequency) && isText(record.request_form) && isText(record.basis) && isText(record.credit), where,
  "does not name its series");
  textOr(record.name_he, `${where}.name_he`);
  scopeOf(record.scope, `${where}.scope`);
  list(record.terms, `${where}.terms`).forEach((one, at) => {
    const term = exact(one, ["title", "url", "read_on"], `${where}.terms[${at}]`);
    need(isText(term.title) && isHttps(term.url) && isDay(term.read_on), `${where}.terms[${at}]`, "is not a read term");
  });
  if (record.permission !== null) {
    const permission = exact(record.permission, ["state", "text"], `${where}.permission`);
    need(isText(permission.state) && isText(permission.text), `${where}.permission`, "is not a permission");
  }
  if (record.fixing !== null) {
    const fixing = exact(record.fixing, ["quote", "url", "read_on"], `${where}.fixing`);
    need(isText(fixing.quote) && isHttps(fixing.url) && isDay(fixing.read_on), `${where}.fixing`, "is not a recorded quotation");
  }
  // As the producer (israel_sources): no target range until a verified record and a contract for it exist.
  need(record.target_range === null, `${where}.target_range`, "is not none: no target range is recorded");
}

/** The exact data request of one CBS series, as the producer requests it (one to 24 months, no other parameter). */
const isCbsRequest = (value: unknown, code: CpiCode): boolean => typeof value === "string" && new RegExp(
  `^https://api\\.cbs\\.gov\\.il/index/data/price\\?id=${code}&format=json&download=false&lang=en&coef=false&last=([1-9]|1\\d|2[0-4])$`)
  .test(value);
const slashDay = (moment: string): string => {
  const date = new Date(moment);
  const two = (value: number) => String(value).padStart(2, "0");
  return `${two(date.getUTCDate())}/${two(date.getUTCMonth() + 1)}/${date.getUTCFullYear()}`;
};

function creditOf(value: unknown, code: CpiCode, shown: CpiMonth | undefined, where: string): void {
  need((value === null) === (shown === undefined), where, "is not one credit for the month shown");
  if (value === null || shown === undefined) return;
  const credit = exact(value, ["product", "period", "extracted_on", "info_url", "licence_url"], where);
  need(isText(credit.product) && (credit.product as string).endsWith(` (קוד ${code})`), `${where}.product`,
    "does not name this series by its code");
  need(credit.period === shown.period, `${where}.period`, "is not the month shown");
  need(credit.extracted_on === slashDay(shown.retrieved_at), `${where}.extracted_on`, "is not the day the month shown was retrieved");
  need(isHttps(credit.licence_url), `${where}.licence_url`, "is not a link");
  const document = code === "120010" ? shown.release_document : null;
  need(isHttps(credit.info_url) && (document === null ? isCbsRequest(credit.info_url, code) : credit.info_url === document.url),
    `${where}.info_url`, "is neither the month's release document nor this series' exact data request");
}

function cpiOf(value: unknown, code: CpiCode, where: string): void {
  const part = exact(value, ["state", "problem", "last_success", "months", "credit"], where);
  stateOf(part.state, `${where}.state`);
  textOr(part.problem, `${where}.problem`);
  successOf(part.last_success, `${where}.last_success`);
  const months = list(part.months, `${where}.months`);
  months.forEach((one, at) => {
    const place = `${where}.months[${at}]`;
    const month = exact(one, ["period", "base_desc", "value", "percent", "percent_year", "version", "versions",
      "first_retrieved_at", "retrieved_at", "release_document"], place);
    need(isMonth(month.period) && isText(month.base_desc), place, "is not an index month on a base");
    need(isNumber(month.value) && isNumber(month.percent) && isNumber(month.percent_year), place, "holds a figure that is not number text");
    need(isCount(month.version) && isCount(month.versions) && month.version >= 1 && month.version <= month.versions, place,
      "is not a version of the versions held");
    need(isMoment(month.first_retrieved_at) && isMoment(month.retrieved_at), place, "holds a time that is not one");
    if (month.release_document !== null) {
      const document = exact(month.release_document, ["number", "dated", "url", "sha256"], `${place}.release_document`);
      need(typeof document.number === "string" && /^\d{1,4}\/\d{4}$/.test(document.number) && isDay(document.dated)
        && isHttps(document.url) && typeof document.sha256 === "string" && /^[0-9a-f]{64}$/.test(document.sha256),
      `${place}.release_document`, "is not a release document");
    }
  });
  ascending(months.map((one) => (one as CpiMonth).period), `${where}.months`);
  creditOf(part.credit, code, months.at(-1) as CpiMonth | undefined, `${where}.credit`);
}

function fxOf(value: unknown, where: string): void {
  const part = exact(value, ["state", "problem", "scope", "permission", "last_success", "days"], where);
  stateOf(part.state, `${where}.state`);
  textOr(part.problem, `${where}.problem`);
  scopeOf(part.scope, `${where}.scope`, RESEARCH);
  need(isText(part.permission), `${where}.permission`, "is not the permission text");
  successOf(part.last_success, `${where}.last_success`);
  const days = list(part.days, `${where}.days`);
  days.forEach((one, at) => {
    const place = `${where}.days[${at}]`;
    const day = exact(one, ["day", "value", "version", "retrieved_at", "latest"], place);
    need(isDay(day.day) && isNumber(day.value) && isCount(day.version) && isMoment(day.retrieved_at) && typeof day.latest === "string"
      && LATEST.includes(day.latest), place,
      "is not a day's rate");
  });
  ascending(days.map((one) => (one as FxDay).day), `${where}.days`);
}

function brentOf(value: unknown): void {
  const part = exact(value, ["state", "problem", "snapshot", "days", "published_on", "scope"], "brent");
  stateOf(part.state, "brent.state");
  textOr(part.problem, "brent.problem");
  scopeOf(part.scope, "brent.scope", "personal_and_private_demo");
  need(part.published_on === null, "brent.published_on", "is not none: EIA's value carries no publication time");
  if (part.snapshot !== null) {
    const snapshot = exact(part.snapshot, ["id", "retrieved_at", "retrieved_on"], "brent.snapshot");
    need(typeof snapshot.id === "string" && /^[0-9a-f]{64}$/.test(snapshot.id) && isMoment(snapshot.retrieved_at)
      && isDay(snapshot.retrieved_on), "brent.snapshot", "is not a snapshot");
  }
  list(part.days, "brent.days").forEach((one, at) => {
    const day = exact(one, ["day", "value"], `brent.days[${at}]`);
    need(isDay(day.day) && (day.value === null || isNumber(day.value)), `brent.days[${at}]`, "is not a day's price or a day with none");
  });
}

function monthOf(value: unknown, where: string, withScope: boolean): void {
  const month = exact(value, withScope ? ["month", "state", "reason", "figures", "change", "scope"]
    : ["month", "state", "reason", "figures", "change"], where);
  need(isMonth(month.month) && (month.state === "computed" || month.state === "not_computed"), where, "is not a month with its state");
  textOr(month.reason, `${where}.reason`);
  if (withScope) scopeOf(month.scope, `${where}.scope`, RESEARCH);
  if (month.figures !== null) {
    const one = exact(month.figures, ["days", "dollar", "rate", "shekels", "per_litre"], `${where}.figures`);
    need(isCount(one.days) && one.days >= 1, `${where}.figures.days`, "is not a day count");
    for (const key of ["dollar", "rate", "shekels", "per_litre"]) figureOf(one[key], `${where}.figures.${key}`);
  }
  if (month.change !== null) {
    const change = exact(month.change, ["shekels", "dollar", "rate", "both"], `${where}.change`);
    for (const key of ["shekels", "dollar", "rate", "both"]) figureOf(change[key], `${where}.change.${key}`);
  }
  need((month.state === "computed") === (month.figures !== null), where, "does not hold figures exactly when it is computed");
}

function caseOf(value: unknown): void {
  const one = exact(value, ["state", "reason", "definition", "cut_off", "months", "indexed", "latest", "ratio", "scope"], "case");
  need(one.state === "computed" || one.state === "not_computed", "case.state", "is not a known state");
  textOr(one.reason, "case.reason");
  need(one.definition === DEFINITION, "case.definition", "is not the product of the month's averages");
  need(one.cut_off === null || isDay(one.cut_off), "case.cut_off", "is not a day");
  scopeOf(one.scope, "case.scope", RESEARCH);
  list(one.months, "case.months").forEach((month, at) => monthOf(month, `case.months[${at}]`, false));
  const computed = one.state === "computed";
  need(computed === (one.indexed !== null) && computed === (one.latest !== null) && computed === (one.ratio !== null),
    "case", "does not hold its lines and its ratio exactly when it is computed");
  if (one.indexed !== null) {
    const lines = exact(one.indexed, ["months", "dollar", "shekels", "rate_ratio"], "case.indexed");
    const months = list(lines.months, "case.indexed.months");
    need(months.length > 0 && months.every(isMonth), "case.indexed.months", "is not a list of months");
    ascending(months as string[], "case.indexed.months");
    for (const key of ["dollar", "shekels", "rate_ratio"]) figures(lines[key], `case.indexed.${key}`, months.length);
  }
  if (one.latest !== null) monthOf(one.latest, "case.latest", true);
  if (one.ratio !== null) {
    const ratio = exact(one.ratio, ["since", "month", "value", "shown", "scope"], "case.ratio");
    need(isMonth(ratio.since) && isMonth(ratio.month) && isFraction(ratio.value) && isNumber(ratio.shown), "case.ratio",
      "is not the ratio of the lines");
    scopeOf(ratio.scope, "case.ratio.scope", RESEARCH);
  }
}

function contentOf(value: unknown): void {
  if (value === null) return;
  const one = exact(value, ["case_version", "author", "review", "arithmetic", "rule", "estimates", "hypotheses"], "content");
  need(isText(one.case_version) && isText(one.author), "content", "does not name its version and its author");
  const review = exact(one.review, ["state", "reviewed_on"], "content.review");
  need(review.state === "unreviewed" && review.reviewed_on === null, "content.review", "is not the unreviewed draft it is labelled");
  const arithmetic = exact(one.arithmetic, ["text"], "content.arithmetic");
  need(typeof arithmetic.text === "string" && ["{shekels}", "{dollar}", "{rate}", "{both}"].every((hole) => (arithmetic.text as string).includes(hole)),
    "content.arithmetic", "does not hold its four places");
  const rule = exact(one.rule, ["text", "order", "url", "read_on", "later"], "content.rule");
  need(isText(rule.text) && isText(rule.order) && isHttps(rule.url) && isDay(rule.read_on) && isText(rule.later), "content.rule",
    "is not the regulator's rule with its source");
  list(one.estimates, "content.estimates").forEach((item, at) => {
    const place = `content.estimates[${at}]`;
    const estimate = exact(item, ["quote", "publisher", "document", "locator", "sample", "method", "horizon", "url", "read_on"], place);
    need(["quote", "publisher", "document", "locator", "sample", "method", "horizon"].every((key) => isText(estimate[key]))
      && isHttps(estimate.url) && isDay(estimate.read_on), place, "is not a quoted estimate");
  });
  list(one.hypotheses, "content.hypotheses").forEach((item, at) => {
    const place = `content.hypotheses[${at}]`;
    const hypothesis = exact(item, ["id", "title", "statement", "consistent", "contradicting", "needs"], place);
    need(["id", "title", "statement", "consistent", "contradicting", "needs"].every((key) => isText(hypothesis[key])), place,
      "is not a drafted hypothesis");
  });
}

/** Both views use the same printed calendar. The monitor also supplies a fixed plan label. */
export function readCbsPlan(raw: unknown, where: string, withKind = false): Omit<Next, "kind"> | null {
  if (raw === null) return null;
  const next = exact(raw, ["index_month", "printed_label", "date", "time_israel", "at_utc", "source", ...(withKind ? ["kind"] : [])],
    where);
  need(isMonth(next.index_month) && isText(next.printed_label) && isDay(next.date) && typeof next.time_israel === "string"
    && /^\d{2}:\d{2}$/.test(next.time_israel) && isMoment(next.at_utc), where, "is not a calendar row");
  if (withKind) need(next.kind === PLAN, where + ".kind", "does not say it is a plan");
  const source = exact(next.source, ["release", "url", "read_on", "heading"], where + ".source");
  need(typeof source.release === "string" && /^\d{1,4}\/\d{4}$/.test(source.release) && isHttps(source.url) && isDay(source.read_on)
    && isText(source.heading), where + ".source", "is not a release document's heading");
  return raw as Omit<Next, "kind">;
}

function readHistory(value: unknown): void {
  const history = exact(value, CPI_CODES, "israel.history");
  const counts = ["held", "gaps", "conflicts", "revised", "omissions", "compared", "agree", "excluded"];
  for (const code of CPI_CODES) {
    const at = `israel.history[${code}]`;
    const raw = exact(history[code], ["state", "first", "last", "differences", ...counts], at);
    need(counts.every(k => isCount(raw[k]) && Number.isSafeInteger(raw[k])), at, "invalid count");
    const h = raw as CpiHistory;
    need(["ok", "failed", "never_refreshed", "unreadable"].includes(h.state), at, "unknown history state");
    need(h.held === 0 || h.state === "ok" || h.state === "failed", at, "unverified history");
    const index = (s: string) => Number(s.slice(0, 4)) * 12 + Number(s.slice(5));
    need(h.held === 0 ? h.first === null && h.last === null && h.gaps === 0
      : h.first !== null && h.last !== null && isMonth(h.first) && isMonth(h.last)
        && index(h.last) - index(h.first) + 1 === h.held + h.gaps, at, "invalid history span");
    need(h.conflicts + h.revised <= h.held && h.omissions <= h.held && h.compared + h.excluded <= h.held
      && h.compared + h.conflicts <= h.held, at, "inconsistent history counts");
    const differences = list(h.differences, at);
    need(differences.length + h.agree === h.compared && differences.every(m => typeof m === "string" && isMonth(m)
      && h.first !== null && h.last !== null && m >= h.first && m <= h.last), at, "invalid monitor comparison");
    ascending(h.differences, at);
  }
}

/** Reads the reply of GET /api/israel; throws a Refused naming the place and the rule on any unknown or missing key, a
 * value of the wrong kind or a scope that is not the one the part has. Never echoes a served value. */
export function readIsrael(raw: unknown): IsraelView {
  const reply = exact(raw, ["view_version", "provider_called", "synthetic", "sources", "next_cbs_release", "cpi", "fx", "brent",
    "case", "content", "faults", ...(isRec(raw) && Object.hasOwn(raw, "history") ? ["history"] : [])], "israel");
  need(reply.view_version === "israel-view-0.1", "israel.view_version", "is not the version this page reads");
  need(reply.provider_called === false, "israel.provider_called", "says a provider was called");
  need(typeof reply.synthetic === "boolean", "israel.synthetic", "is not true or false");
  if ("history" in reply) {
    need(!reply.synthetic, "israel.history", "unexpected live history in synthetic view");
    readHistory(reply.history);
  }
  need(isRec(reply.sources), "israel.sources", "is not a record");
  const keys = Object.keys(reply.sources);
  need(keys.length === 0 || (keys.length === SOURCE_KEYS.length && SOURCE_KEYS.every((key) => keys.includes(key))), "israel.sources",
    "holds neither the six source records nor none");
  keys.forEach((key) => sourceOf((reply.sources as Rec)[key], key, `israel.sources[${key}]`));
  readCbsPlan(reply.next_cbs_release, "israel.next_cbs_release", true);
  const cpi = exact(reply.cpi, CPI_CODES, "israel.cpi");
  CPI_CODES.forEach((code) => cpiOf(cpi[code], code, `israel.cpi[${code}]`));
  const terms = new Set(keys.flatMap((key) => ((reply.sources as Rec)[key] as SourceRecord).terms.map((term) => term.url)));
  CPI_CODES.forEach((code) => need(!terms.has((cpi[code] as CpiPart).credit?.info_url ?? ""), `israel.cpi[${code}].credit.info_url`,
    "is a terms page, not the observation"));
  const fx = exact(reply.fx, FX_SERIES, "israel.fx");
  FX_SERIES.forEach((series) => fxOf(fx[series], `israel.fx[${series}]`));
  need((fx.RER_USD_ILS as FxPart).permission === (fx.RER_EUR_ILS as FxPart).permission, "israel.fx", "gives two permission texts");
  brentOf(reply.brent);
  caseOf(reply.case);
  contentOf(reply.content);
  list(reply.faults, "israel.faults").forEach((one, at) => {
    const fault = exact(one, ["part", "state", "text"], `israel.faults[${at}]`);
    need(isText(fault.part) && isText(fault.state) && isText(fault.text), `israel.faults[${at}]`, "is not a fault line");
  });
  return reply as unknown as IsraelView;
}

// ---------------------------------------------------------------- the series the charts draw

export type ChartPoint = { time: number; value: number; text: string; when: string };
export type ChartSeries = { key: string; label: string; color: string; points: ChartPoint[] };
const MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const monthStart = (month: string) => Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5, 7)) - 1, 1);
/** "Oct 2026" for "2026-10". */
export const shortMonth = (month: string): string => `${MONTH_SHORT[Number(month.slice(5, 7)) - 1]} ${month.slice(0, 4)}`;
/** "Tue 15 Dec 2026" for "2026-12-15". */
export function dayWords(day: string): string {
  const date = new Date(`${day}T00:00:00Z`);
  return `${WEEKDAY[date.getUTCDay()]} ${date.getUTCDate()} ${MONTH_SHORT[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

/** A CPI panel: CBS's 12-month change for each held month, as CBS wrote it. */
export function cpiSeries(part: CpiPart): ChartSeries {
  return { key: "cpi", label: "12-month change", color: "#1d4b5b", points: part.months.map((month) => ({
    time: monthStart(month.period), value: Number(month.percent_year), text: `${month.percent_year}%`,
    when: monthWords(month.period) })) };
}

/** A rate's last 12 months of days, each as the Bank of Israel wrote it. */
export function fxSeries(part: FxPart): ChartSeries {
  const last = part.days.at(-1);
  const first = last === undefined ? "" : `${Number(last.day.slice(0, 4)) - 1}${last.day.slice(4)}`;
  return { key: "fx", label: "Representative rate", color: SERIES_COLORS.shekels, points: part.days
    .filter((day) => day.day >= first).map((day) => ({ time: Date.parse(`${day.day}T00:00:00Z`), value: Number(day.value),
      text: day.value, when: dayWords(day.day) })) };
}

/** The indexed chart: Brent in dollars, then Brent in shekels, from the first computed month; none when not computed. */
export function caseSeries(one: Case): ChartSeries[] {
  const lines = one.indexed;
  if (lines === null) return [];
  const build = (key: string, label: string, color: string, values: Figure[]): ChartSeries => ({ key, label, color,
    points: lines.months.map((month, at) => ({ time: monthStart(month), value: Number(values[at].shown), text: values[at].shown,
      when: monthWords(month) })) });
  return [build("dollars", "Brent in dollars (EIA RBRTE)", SERIES_COLORS.dollars, lines.dollar),
    build("shekels", "Brent in shekels (× BoI USD/ILS)", SERIES_COLORS.shekels, lines.shekels)];
}

/** The index of the time nearest to `time` (the earlier on a tie). */
export function nearestIndex(times: number[], time: number): number {
  let best = 0;
  times.forEach((one, at) => {
    if (Math.abs(one - time) < Math.abs(times[best] - time)) best = at;
  });
  return best;
}
