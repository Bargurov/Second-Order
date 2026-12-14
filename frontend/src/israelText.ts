// The Israel overview's words (spec sections 6 and 7): every fixed sentence, and the lines built from a reply that
// israel.ts has read. A figure is the publisher's text (a CBS percentage with a percent sign, a rate as written); a
// computed figure is its rounded text only. The words say what a figure is and where it came from, and never why a
// price moved or where it goes. Nothing here requests anything.
import { formatUtc } from "./format.ts";
import { CREDIT_BEFORE, CREDIT_INFO, CREDIT_LICENCE, CREDIT_MIDDLE, monthWords } from "./release.ts";
import { dayWords, shortMonth, type Case, type CaseContent, type CaseLatest, type CpiCode, type CpiMonth, type CpiPart,
  type Fault, type FxDay, type FxPart, type FxSeriesId, type IsraelView, type Next, type Scope, type Success, type State, CPI_CODES, FX_SERIES,
  DEFINITION } from "./israel.ts";

const MINUS = "−";

export const WORDS = {
  title: "Israel",
  lede: "Prices, the shekel and the cost of energy: figures as each publisher wrote them; computed figures are marked.",
  synthetic: "SYNTHETIC · the figures on this page come from a test world, not from a publisher.",
  faultsHeading: "Parts that could not be read",
  cpiHeading: "Consumer prices",
  cpiSub: "12-month change as CBS publishes it, for the 24 months held. Each panel has its own scale.",
  targetUnrecorded: "The target range is shaded only once its wording is recorded from a Bank of Israel document.",
  cpiAxis: "12-month change, %",
  fxHeading: "The shekel",
  fxAxis: "Shekels per unit",
  caseHeading: "Oil, the shekel and domestic energy costs",
  caseSub: "Four kinds of statement, kept apart: arithmetic computed here, the regulator's rule, published estimates, and "
    + "hypotheses nobody has tested here.",
  caseScope: "Personal research use (uses BoI rates)",
  caseAxis: "Index, first month = 100",
  computedHere: "computed here",
  indexedTitle: "Brent in dollars and in shekels",
  indexedFrom: "first month = 100",
  indexedDefinition: "shekels: the month's average dollar price × the month's average rate",
  notComputed: "The case is not computed.",
  monthsNotComputed: "Months not computed",
  noChange: "No change is shown: the month before is not computed.",
  cutOff: "The case stops at the last day both inputs hold:",
  arithmeticTag: "Arithmetic",
  arithmeticKind: "computed here",
  ruleTag: "Rule",
  ruleKind: "published by the regulator",
  estimatesTag: "Published estimates",
  estimatesKind: "quoted, not computed here",
  estimatesNote: "No figure on this page applies them.",
  hypothesesTag: "Hypotheses",
  hypothesesKind: "drafted by Claude, not reviewed, not tested here",
  consistent: "Consistent with it",
  contradicting: "Contradicting it",
  needs: "Needs",
  sample: "Sample",
  method: "Method",
  horizon: "Horizon",
  notesMissing: "The case's notes are not on this server.",
  uncertaintiesHeading: "What this page cannot tell you",
  sourcesHeading: "Sources and access",
  notConnectedHeading: "Researched, not connected",
  creditHeading: "CBS credit lines",
  columns: ["Series", "Last request", "Publisher's schedule", "Terms and use", "Refresh"],
  cbsHeading: "CBS's own heading over its printed schedule:",
  noCalendar: "No later CPI release is held in CBS's printed schedule on this server.",
  noRelease: "No CBS release document held",
  noSourceRecord: "No source record on this server.",
  missingFromLatest: "Missing from BoI's latest answer; held from an earlier one.",
  // BoI's timing, in this project's words (the quotation stays in the source record), shown only with the held rates it describes.
  // Sampling (the window) is stated once, in the FX strip's note; availability only in the BoI source rows; the page claims no
  // publication time and assigns no window to a given day.
  samplingUsd: "BoI's notes give a sampling window of currently 13:15–15:15, or 10:15–12:15 on Fridays, the eves of holidays and "
    + "certain Jewish holidays; the notes state no time zone. It is when rates are sampled, not when a rate is published or made "
    + "available, and this page assigns no window to a given day.",
  derivedEur: "BoI derives EUR/ILS from its USD/ILS rate and the euro's dollar rate on international markets at the moment the "
    + "USD/ILS rate is set.",
  methodRef: "How BoI sets this rate: see The shekel.",
  boiSchedule: "Foreign-currency business days only. BoI says new rates are normally made available in the afternoon, at no fixed "
    + "time, and it need not publish on any given date.",
  fxSubHeld: "No rate on Saturdays and Sundays, Israeli holidays, Easter, Christmas and New Year's Day, and BoI may also publish no "
    + "rate on other days.",
  // the first uncertainty: always, nothing about BoI; with held rates a clause that refers to the strip and gives no time
  timingGeneral: "Nothing held here states the time of day a Brent value reflects; EIA's notes name no data provider for this series.",
  timingWithRates: "A Brent value and a BoI rate for the same day are not known to be simultaneous: BoI sets its rates as "
    + "described under The shekel and makes them available at no fixed time",
  seeAvailability: " (see Sources and access).",
  plan: "a plan, not a publication time",
  ratioTail: "That is the ratio of the two lines, not the gap between them.",
  hoverHint: "Move the pointer over a chart to read each value.",
} as const;

export const STATE_TEXT: Record<State, string> = {
  never_refreshed: "Not retrieved yet on this server.",
  not_connected: "Not connected on this server.",
  failed: "The last request failed; no value has been retrieved on this server.",
  unreadable: "Its records cannot be read, so no value is listed.",
  ok: "",
};
const FAILED_KEPT = "The last request failed; the values shown are from the last successful request.";

const SCOPE_LABELS: Record<Scope, string> = {
  personal_research_use: "Personal research use",
  personal_and_private_demo: "Personal use and private demonstration",
  cbs_open_licence_assumption: "CBS open licence (the owner's reading)",
};
export function scopeLabel(scope: Scope): string {
  const label = SCOPE_LABELS[scope];
  if (label === undefined) throw new Error("not a scope");
  return label;
}

/** The fault the reply holds for a part, if any (its text names the exception class only). */
export const faultFor = (view: { faults: Fault[] }, part: string): Fault | null => view.faults.find((fault) => fault.part === part) ?? null;

/** True when at least one Bank of Israel series has values shown: only then the BoI scope and permission wording belongs. */
export const boiShown = (view: IsraelView): boolean => FX_SERIES.some((series) => view.fx[series].days.length > 0);

/** True when the series has rates shown: its sampling or derivation words belong to it alone. */
const seriesHeld = (view: IsraelView, series: FxSeriesId): boolean => view.fx[series].days.length > 0;

/** True when a BoI source row shows its availability words (rates held and the source record present). */
const availabilityShown = (view: IsraelView): boolean =>
  FX_SERIES.some((series) => seriesHeld(view, series) && view.sources[`boi:${series}`] !== undefined);

/** The case's notes: the fault's own words when they cannot be read, else that they are not on this server. */
export const notesLine = (view: IsraelView): string => faultFor(view, "content")?.text ?? WORDS.notesMissing;

/** The words for a source record that is not on the reply: unreadable on this machine, or absent. */
const noRecord = (view: IsraelView): string => faultFor(view, "sources")?.text ?? WORDS.noSourceRecord;

/** With no source record read because it cannot be read, the credit lines' place says so; none when it is simply absent. */
export const creditNote = (view: IsraelView): string | null =>
  Object.keys(view.sources).length === 0 ? faultFor(view, "sources")?.text ?? null : null;

/** The Bank of Israel's permission text, as the reply carries it (the two rates hold one text). */
export const permissionLine = (fx: Record<FxSeriesId, FxPart>): string => fx.RER_USD_ILS.permission;

/** "Tue 15 Dec 2026, 18:30 Israel time": CBS's printed schedule, a plan. */
export function nextReleaseLine(next: Next | null, fault: Fault | null = null): string {
  if (next === null) return fault === null ? WORDS.noCalendar : fault.text;
  return `Next CPI release on CBS's printed schedule: ${dayWords(next.date)}, ${next.time_israel} Israel time (${WORDS.plan}).`;
}
/** CBS's own heading over its schedule, in quotation marks and attributed (its words are CBS's, not this page's). */
export function nextReleaseQuote(next: Next | null): { quote: string; attribution: string; url: string } | null {
  return next === null ? null : { quote: `“${next.source.heading}”`, attribution: `CBS release ${next.source.release}`,
    url: next.source.url };
}

/** "+2.6" or "−1.2" from rounded text; a zero carries no sign. */
export function signedShown(shown: string): string {
  const number = Number(shown);
  const body = shown.replace(/^-/, "");
  return number === 0 ? body.replace(/^-/, "") : number < 0 ? `${MINUS}${body}` : `+${body}`;
}

/** "Shekels per dollar since Oct 2025: +1.3%. That is the ratio of the two lines, not the gap between them." */
export function ratioLine(one: Case): string | null {
  return one.ratio === null ? null
    : `Shekels per dollar since ${shortMonth(one.ratio.since)}: ${signedShown(one.ratio.shown)}%. ${WORDS.ratioTail}`;
}

export const definitionLine = (): string => DEFINITION;

const previous = (month: string): string => {
  const index = Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7)) - 2;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, "0")}`;
};
export type DecompositionRow = { key: "shekels" | "dollar" | "rate" | "both"; label: string; value: string;
  kind: "total" | "part"; size: number };
/** The latest computed month's change as four signed lines: the total in percent, its three parts in percentage points. */
export function decompositionRows(latest: CaseLatest | null): DecompositionRow[] {
  if (latest === null || latest.change === null) return [];
  const { change } = latest;
  const part = (key: "dollar" | "rate" | "both", label: string): DecompositionRow => ({ key, label,
    value: `${signedShown(change[key].shown)} pp`, kind: "part", size: Math.abs(Number(change[key].shown)) });
  return [{ key: "shekels", label: "Brent in shekels", value: `${signedShown(change.shekels.shown)}%`, kind: "total",
    size: Math.abs(Number(change.shekels.shown)) }, part("dollar", "from the dollar price of Brent"),
  part("rate", "from shekels per dollar"), part("both", "from both together")];
};
export const decompositionHeading = (latest: CaseLatest | null): string => latest === null ? ""
  : `Computed here · ${shortMonth(latest.month)} against ${shortMonth(previous(latest.month))}`;
/** "₪304.8 per barrel, ₪1.92 per litre of crude: the month's average dollar price × the month's average rate, over 22 common days." */
export function decompositionNote(latest: CaseLatest | null): string | null {
  if (latest === null || latest.figures === null) return null;
  const { figures } = latest;
  return `₪${figures.shekels.shown} per barrel, ₪${figures.per_litre.shown} per litre of crude: the month's average dollar `
    + `price × the month's average rate, over ${figures.days} common days. Rounded parts may not add to the rounded total.`;
}
/** The arithmetic card: the case content's sentence with the four figures set in; none until a change is held. */
export function arithmeticLine(content: CaseContent, latest: CaseLatest | null): string | null {
  if (latest === null || latest.change === null) return null;
  const { change } = latest;
  return content.arithmetic.text.replace("{shekels}", `${signedShown(change.shekels.shown)}%`)
    .replace("{dollar}", `${signedShown(change.dollar.shown)} points`).replace("{rate}", `${signedShown(change.rate.shown)} points`)
    .replace("{both}", `${signedShown(change.both.shown)} points`);
}

// ---------------------------------------------------------------- the five tiles

export type TileDate = { kind: "observation" | "publication" | "sampling" | "retrieval"; text: string };
export type Tile = { key: string; label: string; state: State; figure: string; sub: string; note: string | null; meta: string[];
  dates: TileDate[]; scope: string | null };
export const CPI_LABELS: Record<CpiCode, string> = { "120010": "CPI general", "140690": "CPI vehicle fuel", "110045": "CPI excl. energy" };
const FX_LABELS: Record<FxSeriesId, string> = { RER_USD_ILS: "USD/ILS", RER_EUR_ILS: "EUR/ILS" };
const EMPTY = "—";

function cpiTile(code: CpiCode, part: CpiPart, releases: Fault | null): Tile {
  const month: CpiMonth | undefined = part.months.at(-1);
  const base = { key: `cpi:${code}`, label: CPI_LABELS[code], state: part.state, scope: null };
  if (month === undefined) return { ...base, figure: EMPTY, sub: STATE_TEXT[part.state], note: null, meta: [`CBS ${code}`], dates: [] };
  const document = month.release_document;
  return { ...base, figure: `${month.percent_year}%`,
    sub: `12-month change · index month ${monthWords(month.period)} · monthly ${month.percent}% · base ${month.base_desc}`,
    note: part.state === "failed" ? FAILED_KEPT : part.state === "ok" ? null : STATE_TEXT[part.state],
    meta: [`CBS ${code}`, ...(code === "140690" ? ["includes EV charging and lubricants"] : [])],
    dates: [{ kind: "observation", text: `Index month ${monthWords(month.period)}` },
      { kind: "publication", text: document === null ? (releases === null ? WORDS.noRelease : releases.text)
        : `CBS release dated ${dayWordsLong(document.dated)} (${document.number})` },
      { kind: "retrieval", text: `Retrieved ${formatUtc(month.retrieved_at)}` }] };
}
const dayWordsLong = (day: string): string => dayWords(day).slice(4);

function fxTile(series: FxSeriesId, part: FxPart): Tile {
  const day: FxDay | undefined = part.days.at(-1);
  const base = { key: `fx:${series}`, label: FX_LABELS[series] };
  if (day === undefined) return { ...base, state: part.state, figure: EMPTY, sub: STATE_TEXT[part.state], note: null,
    meta: [`Bank of Israel ${series}`], dates: [], scope: null };
  return { ...base, state: part.state, figure: day.value,
    sub: `Representative rate · ${dayWords(day.day)}`,
    note: [part.state === "failed" ? FAILED_KEPT : part.state === "ok" ? null : STATE_TEXT[part.state],
      day.latest === "missing_from_latest_answer" ? WORDS.missingFromLatest : null].filter((one) => one !== null && one !== "")
      .join(" ") || null,
    meta: [`Bank of Israel ${series}`],
    dates: [{ kind: "observation", text: `Rate day ${dayWords(day.day)}` },
      { kind: "sampling", text: WORDS.methodRef },
      { kind: "retrieval", text: `Retrieved ${formatUtc(day.retrieved_at)}` }], scope: scopeLabel(part.scope) };
}

/** The five tiles: three CPI series, then the two rates. A tile with nothing held says why, in the state's words. */
export const tileLines = (view: IsraelView): Tile[] => [
  ...CPI_CODES.map((code) => cpiTile(code, view.cpi[code], faultFor(view, "releases"))),
  ...FX_SERIES.map((series) => fxTile(series, view.fx[series]))];

// ---------------------------------------------------------------- sources and credit

function requestWords(state: State, last: Success | null): string {
  if (state === "not_connected" || state === "never_refreshed") return STATE_TEXT[state];
  if (last === null) return STATE_TEXT[state];
  const counts = last.counts === null ? "" : ` · ${last.counts.new} new${last.counts.changed > 0 ? `, ${last.counts.changed} changed` : ""}`;
  const done = `${formatUtc(last.finished_at).replace(/^(.*), (\d\d:\d\d) UTC$/, "$1, $2 UTC")} · ${last.outcome}${counts}`;
  return state === "ok" ? done : `${state === "failed" ? "Last request failed; last success " : "Records cannot be read; last success "}${done}`;
}

export type SourceRow = { key: string; series: string; name: string; lastRequest: string; schedule: string; terms: string;
  scope: string | null; refresh: string };
const CBS_SCHEDULE = "Monthly, on CBS's printed schedule (a plan, not a publication time)";
const CBS_REFRESH = "python -m second_order cbs refresh --series all";
const NAMES: Record<string, string> = { "cbs:120010": "CPI general", "cbs:140690": "vehicle fuel", "cbs:110045": "excluding energy",
  "fx:RER_USD_ILS": "US dollar", "fx:RER_EUR_ILS": "euro", brent: "Brent spot" };

/** One row per series: its last request, the publisher's schedule, the terms and scope, the command that refreshes it. */
export function sourceRows(view: IsraelView): SourceRow[] {
  const record = (key: string) => view.sources[key];
  const termsOf = (key: string): string => record(key) === undefined ? noRecord(view) : record(key).terms[0]?.title ?? "Terms";
  const scopeOfRecord = (key: string): string | null => record(key) === undefined ? null : scopeLabel(record(key).scope);
  const cbs = CPI_CODES.map((code): SourceRow => {
    const part = view.cpi[code];
    const key = `cbs:${code}`;
    return { key, series: `CBS ${code}`, name: NAMES[key], lastRequest: requestWords(part.state, part.last_success),
      schedule: CBS_SCHEDULE, terms: termsOf(key), scope: scopeOfRecord(key), refresh: CBS_REFRESH };
  });
  const boi = FX_SERIES.map((series): SourceRow => {
    const part = view.fx[series];
    const key = `boi:${series}`;
    const held = part.days.length > 0 && record(key) !== undefined;
    return { key: `fx:${series}`, series: `BoI ${series}`, name: NAMES[`fx:${series}`],
      lastRequest: requestWords(part.state, part.last_success),
      schedule: held ? WORDS.boiSchedule : EMPTY,
      terms: held ? `${termsOf(key)} · BoI's terms require written consent to copy or publish` : termsOf(key),
      scope: held ? scopeOfRecord(key) : null, refresh: "python -m second_order boi refresh --series all" };
  });
  const { brent } = view;
  const days = [...brent.days].reverse().find((one) => one.value !== null);
  const snapshot = brent.snapshot;
  const held = snapshot !== null && brent.state === "ok" && days !== undefined
    ? `Snapshot of ${dayWordsLong(snapshot.retrieved_on)} · values to ${dayWordsLong(days.day)}`
    : snapshot !== null && (brent.state === "failed" || brent.state === "unreadable")
      ? `Snapshot of ${dayWordsLong(snapshot.retrieved_on)} is held; no value from it can be used.`
      : STATE_TEXT[brent.state] || "No Brent value is read.";
  return [...cbs, ...boi, { key: "brent", series: "EIA RBRTE", name: NAMES.brent, lastRequest: held,
    schedule: "Daily values, retrieved with the fuels refresh", terms: termsOf("eia:RBRTE"), scope: scopeOfRecord("eia:RBRTE"),
    refresh: "python -m second_order fuels refresh" }];
}

export type CreditLine = { key: string; before: string; info: string; middle: string; licence: string; infoUrl: string;
  licenceUrl: string };
/** CBS's credit line for each CPI series that shows a month, in Events' words (release.ts): the series and its code, the
 * day that month was extracted, the link to that observation (the general index's held release document, else the exact
 * data request) and the licence. The API guide is a term of the source row, never the credit's link. */
export function creditLines(view: IsraelView): CreditLine[] {
  return CPI_CODES.flatMap((code) => {
    const credit = view.cpi[code].credit;
    return credit === null ? [] : [{ key: `cbs:${code}`, before: CREDIT_BEFORE(credit.product, credit.extracted_on),
      info: CREDIT_INFO, middle: CREDIT_MIDDLE, licence: CREDIT_LICENCE, infoUrl: credit.info_url, licenceUrl: credit.licence_url }];
  });
}

// ---------------------------------------------------------------- the fixed lists

/** The FX strip's words on how the rates are set (the one place the sampling window is stated), each only with its series held. */
export const fxStripNote = (view: IsraelView): string | null => {
  const parts = [seriesHeld(view, "RER_USD_ILS") ? WORDS.samplingUsd : null, seriesHeld(view, "RER_EUR_ILS") ? WORDS.derivedEur : null]
    .filter((part) => part !== null);
  return parts.length === 0 ? null : parts.join(" ");
};

/** The FX strip's sentence under its heading: only with held rates; without them the strip shows its heading and each state. */
export const fxSubLine = (view: IsraelView): string | null =>
  boiShown(view) ? `Representative rates, shekels per unit, for the last 12 months. ${WORDS.fxSubHeld}` : null;

/** What the page cannot tell, always shown (spec section 7). A clause about BoI's rates belongs only with held BoI rates. */
export const uncertainties = (view: IsraelView): { title: string; text: string }[] => {
  const rates = boiShown(view);
  return [
    { title: "Timing", text: rates ? `${WORDS.timingGeneral} ${WORDS.timingWithRates}${availabilityShown(view) ? WORDS.seeAvailability : "."}`
      : WORDS.timingGeneral },
    { title: "Calendars", text: rates
      ? "No representative rate on Saturdays and Sundays, Israeli holidays, Easter, Christmas and New Year's Day, and BoI may also "
        + "publish no rate on other days. EIA has days with no value; only days both inputs hold enter a month."
      : "EIA has days with no value; only days both inputs hold enter a month." },
    { title: "Proxy", text: "Brent is crude oil. Israel's regulated price uses Mediterranean petrol quotations (paid data, not "
      + "held); refining margins move on their own. Brent in shekels is not the import cost of fuel." },
    { title: "Definition", text: "A month's shekel figure is the average dollar price times the average rate; the regulator uses "
      + "one day's rate." },
    { title: "The vehicle-fuel item", text: "It includes EV charging and lubricants. Its weight is 26.46 per 1,000 in the CPI basket "
      + "in force from January 2025, and CBS refreshes the weights every second year. CBS publishes no single energy weight: 1,000 minus "
      + "the ex-energy index's weight of 948.32 per 1,000 gives an implied 51.68 per 1,000, and the four energy items add to "
      + "53.99 per 1,000 (same basket). By CBS's definition, charges that go with energy, for example installing gas or the "
      + "fixed payment for electricity, stay in the ex-energy index. So the page derives no energy index of its own." },
    { title: "Publication time", text: "CBS's API states none; CPI months are placed by their retrieval; printed schedules are plans." },
    { title: "Revisions", text: "CPI values are not revised (seasonally adjusted figures are, and are not used); a value that "
      + "changes at the source shows as changed." + (rates ? " BoI reserves discretion to change its rates, or how they are set or "
      + "released, without notice, and describes no correction procedure." : "") },
    { title: "Estimates", text: "Published pass-through estimates vary by sample, method and sign." },
    { title: "Use", text: `CBS: the licence reading is an assumption. ${rates ? "BoI: personal research use, the owner's reading of "
      + "terms that require written consent for publication. " : ""}EIA Brent: personal use and private demonstration. A computed `
      + "figure carries the narrowest scope of its inputs." },
    { title: "Freshness", text: "Each figure shows its own retrieval; the case stops at the last day both inputs hold." },
  ];
};

const RESEARCHED = "Researched 13 Dec 2026 · not connected";
export type NotConnectedRow = { title: string; publisher: string; identifiers: string[]; note: string; status: string };
export const NOT_CONNECTED: NotConnectedRow[] = [
  { title: "Policy rate and decisions", publisher: "Bank of Israel", identifiers: ["MNT_RIB_BOI_D"],
    note: "Usually eight decisions a year, on the dates of BoI's published calendar", status: RESEARCHED },
  { title: "Regulated 95-octane price and its components", publisher: "Ministry of Energy",
    identifiers: ["the ministry's monthly notice"], note: "Monthly notice, in force from 00:00 on the 1st", status: RESEARCHED },
  { title: "Imports, exports, fuel imports", publisher: "CBS series databank", identifiers: ["80", "19", "82"],
    note: "Monthly, about 13 days after the month", status: RESEARCHED },
  { title: "Unemployment and employment", publisher: "CBS Labour Force Survey", identifiers: ["41097", "41327"],
    note: "Labour Force Survey series", status: RESEARCHED },
  { title: "Wages and employee jobs", publisher: "CBS, from National Insurance reports", identifiers: ["613346", "613232"],
    note: "Series built from National Insurance reports", status: RESEARCHED },
];
