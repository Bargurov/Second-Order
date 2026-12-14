// The Valero page's own decisions (components/CompanyValero.tsx and ValeroSections.tsx lay them out): its tabs, the
// words for a basis and a source, which tables a Numbers view shows, the bridges and their check
// rows, why a withheld cell is withheld, the difference a recorded line is about (and the differences a published figure
// enters), the Houston card's dates, the figure detail's cross-check lines, and What changed's answers: each row's
// period head, each answer's source line, a driver's sign from the company's word and where each bar is drawn (spec
// docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)
// §4.2, §4.7). Pure functions over the
// company-research-0.4 reply that the reader (companyResearch.ts) has accepted; the checks and the number formatting
// stay the reader's (companyChecks.ts, companyUnits.ts). Nothing here computes a figure: a check row shows its own
// record, shown or withheld, and a bar's place on the scale is drawn from the records' exact values.
import { crossChecks, type Checks, type RoundingItem } from "./companyChecks.ts";
import type { AnyRecord, Block, FigureRecord, Passage, Period, QuestionGroup, Row, Source } from "./companyResearch.ts";
import {
  barValue, type AnswerTable, type BarRole, type Bars, type Estimate, type Table03,
} from "./companySections.ts";
import { add, int, lessThan, make, neg, sub, type Rat } from "./copperNumbers.ts";
import { unitWords03 } from "./companyUnits.ts";
import { formatDay } from "./format.ts";

/** The six tabs of the spec (2026-11-16, section 7.3); Numbers keeps its view in the hash (#numbers:q, :9m, :year). */
export const VALERO_TABS = [
  { id: "overview", label: "Overview" }, { id: "business", label: "Business" }, { id: "numbers", label: "Numbers" },
  { id: "mechanisms", label: "From prices to cash" }, { id: "questions", label: "Open questions" },
  { id: "method", label: "Method & sources" }] as const;
export const VALERO_SUBS = ["numbers"] as const;

/** The words a recorded difference carries on the page, and a published figure's rounding check when it holds. */
export const FOUND_WORDS = "Recorded as found; the documents do not explain it.";
export const ROUNDING_WORDS = "Consistent with the printed rounding of its inputs";

const BASES: Record<string, string> = {
  consolidated: "consolidated", company_definition: "company definition", market_reference: "company market reference",
  attributable_to_stockholders: "attributable to Valero stockholders", noncontrolling_interests: "noncontrolling interests",
};
const SCOPES: Record<string, string> = { joint_venture: "joint venture" };
const NAMES: Record<string, string> = {
  gulf_coast: "U.S. Gulf Coast", mid_continent: "U.S. Mid-Continent", north_atlantic: "North Atlantic",
  west_coast: "U.S. West Coast", renewable_diesel: "Renewable Diesel", corporate_and_other: "Corporate and Other",
  dgd: "DGD", st_charles: "St. Charles", mckee: "McKee",
};
const capital = (word: string) => word.charAt(0).toUpperCase() + word.slice(1);

/** A basis in words: "segment: Refining", "region: U.S. Gulf Coast", "company market reference". */
export function basisWords03(basis: string): string {
  if (basis in BASES) return BASES[basis];
  const [scope, name] = basis.split(":");
  if (name === undefined) return basis.replace(/_/g, " ");
  return `${SCOPES[scope] ?? scope.replace(/_/g, " ")}: ${NAMES[name] ?? name.split("_").map(capital).join(" ")}`;
}

/** A source's short name for a quote's caption, from its own form and date: "Form 10-Q, 28 Oct 2026". */
export function sourceShort(source: Pick<Source, "form" | "date">): string {
  return `${source.form === "news release" ? "News release" : `Form ${source.form}`}, ${formatDay(source.date)}`;
}

/** The tables of one Numbers view (a regions or references table names its view). */
export const tablesFor = (tables: Table03[], view: string): Table03[] => tables.filter((table) => table.view === view);

/** The unit of each column of a region table, whose rows cross measures of different units. */
export function columnUnits(table: Table03, records: Record<string, AnyRecord>): string[] {
  return table.columns.map((_, at) => {
    const id = table.rows.map((row) => row.ids[at]).find((rid) => rid !== null && rid !== undefined);
    const record = id ? records[id] : undefined;
    return record && record.kind !== "assumption" ? unitWords03(record.unit) : "";
  });
}

/** A bridge: a table whose check rows are this project's c-bridge records (spec section 6, Bridges A, B and C). */
export const isBridge = (table: Table03): boolean =>
  table.rows.some((row) => row.ids.some((id) => id !== null && id.startsWith("c-bridge-")));

/** A check row: every figure in it is computed by this project (a bridge's subtotal, the regions added). */
export function isCheckRow(row: Row, records: Record<string, AnyRecord>): boolean {
  const ids = row.ids.filter((id): id is string => id !== null);
  return ids.length > 0 && ids.every((id) => records[id]?.kind === "computed");
}

/** Why a figure is withheld, in the server's words; null when it is shown (or not a figure of the reply). */
export function whyWithheld(id: string, records: Record<string, AnyRecord>): string | null {
  const record = records[id];
  return record && record.kind !== "assumption" && record.state !== "available"
    ? record.problem ?? "Not shown: it rests on a source that is not verified on this machine." : null;
}

/** The record a "Differences recorded" line is about: the last record it names (a withheld line keeps its refs). */
export const differenceOf = (block: Block): string | null => block.refs[block.refs.length - 1] ?? null;

/** The differences recorded that a published figure enters: each record a "Differences recorded" line is about whose
 * own inputs name the figure, read from the reply (the figure's detail links to each). Empty for any other figure. */
export function differencesUsing(reply: { records: Record<string, AnyRecord>; page: { questions: QuestionGroup[] } },
  id: string): string[] {
  if (reply.records[id]?.kind !== "published") return [];
  const lines = reply.page.questions.find((group) => group.id === "differences")?.items ?? [];
  const about = [...new Set(lines.map(differenceOf).filter((rid): rid is string => rid !== null))];
  return about.filter((rid) => {
    const record = reply.records[rid];
    return record?.kind === "computed" && Object.values(record.inputs).includes(id);
  });
}

/** The source the decided part quotes, whose date the decision badge gives; null when it quotes none. */
export function decisionSource(blocks: Block[], passages: Record<string, Passage>): string | null {
  const id = blocks.flatMap((block) => block.passages)[0];
  return id && passages[id] ? passages[id].source : null;
}

/** The company's plan figures grouped by the date it stated them, in order: each group carries its badge. */
export function estimateGroups(estimates: Estimate[]): { stated: string; items: Estimate[] }[] {
  const groups: { stated: string; items: Estimate[] }[] = [];
  for (const item of estimates) {
    const group = groups.find((found) => found.stated === item.stated);
    if (group) group.items.push(item);
    else groups.push({ stated: item.stated, items: [item] });
  }
  return groups;
}

export type CheckLine =
  | { kind: "pair"; other: string }
  | { kind: "rounding"; words: typeof ROUNDING_WORDS; formula: string; inputs: Record<string, string>; days: number | null }
  | { kind: "withheld"; words: string; reasons: string[] };

/** The figure detail's cross-checks (companyChecks.crossChecks): the record it pairs with, the rounding words on a
 * published per-barrel figure whose check holds, or why a check is withheld; never a confirmation of a withheld one. */
export function checkLines(reply: { records: Record<string, unknown>; checks: Checks }, id: string): CheckLine[] {
  return crossChecks(reply, id).map((check): CheckLine => {
    if (check.kind === "pair") return check;
    if (check.kind === "rounding") {
      const item: RoundingItem = check.item;
      return { kind: "rounding", words: ROUNDING_WORDS, formula: item.formula, inputs: item.inputs, days: check.days };
    }
    return { kind: "withheld", words: check.check === "pair" ? "The check against the record it pairs with is not shown"
      : "The check against the printed rounding of its inputs is not shown",
      reasons: [...new Set(check.withheld.map((item) => item.problem))] };
  });
}

// ---------------------------------------------------------------- What changed: the answers (spec 2026-12-03)

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const month = (iso: string) => MONTHS[Number(iso.slice(5, 7)) - 1];
/** A period label without its year: "Q3 2026" gives "Q3", "9M 2026" gives "9M". */
const labelShort = (period: Period) => period.label.replace(/\s*\b(?:19|20)\d{2}\b/, "").trim();

/** An answer row's head: its period label without the year, then its months ("Q3 · Jul–Sep", "9M · Jan–Sep"). */
export function periodShort(period: Period): string {
  if (!period.start) return labelShort(period);
  const [from, to] = [month(period.start), month(period.end)];
  return `${labelShort(period)} · ${from === to ? from : `${from}–${to}`}`;
}

/** A source page in words: the printed page ("page 47"), or the release's own words for it ("table page 15"). */
export function pageWords(printed: string | undefined, page: number): string {
  if (!printed) return `page ${page}`;
  return /^\d+$/.test(printed) ? `page ${printed}` : printed.toLowerCase();
}

export interface SourceLine { basis: string; nonGaap: boolean; rows: { period: string; source: string; page: string }[] }

/** An answer's source line, from each row's levels (shown or withheld, a figure keeps what identifies it): the basis in
 * words, whether the company defines the measure as non-GAAP, and each row's period, source and page. */
export function answerSource(table: AnswerTable, view: { records: Record<string, AnyRecord>; sources: Source[] }):
  SourceLine {
  const levels = table.rows.flatMap((row) => row.ids.slice(0, 2))
    .map((id) => (id ? view.records[id] : undefined)).filter((r): r is FigureRecord => !!r && r.kind !== "assumption");
  const rows = table.rows.map((row) => {
    const first = row.ids[0] ? view.records[row.ids[0]] : undefined;
    if (!first || first.kind !== "published") return { period: "", source: "", page: "" };
    const source = view.sources.find((item) => item.id === first.source);
    return { period: labelShort(first.period), source: source ? sourceShort(source) : first.source,
      page: pageWords(first.printed_page, first.page) };
  });
  return { basis: levels.length ? basisWords03(levels[0].basis) : "", nonGaap: levels.some((r) => r.non_gaap === true),
    rows };
}

/** The sign a figure is read with: a driver's from the company's word (favorable or increase "+", unfavorable or
 * decrease "−"), any other figure's from its own value ("" for zero or a withheld value). */
export function signedByDirection(record: FigureRecord): "+" | "−" | "" {
  if (record.direction === "unfavorable" || record.direction === "decrease") return "−";
  if (record.direction === "favorable" || record.direction === "increase") return "+";
  const value = record.value === null ? NaN : Number(record.value);
  return value < 0 ? "−" : value > 0 ? "+" : "";
}

/** Why a bars part is not drawn: each distinct reason its withheld rows carry, in row order (spec §4.7: every withheld
 * row's reason is said); empty when every row is shown. */
export function barsReasons(bars: Bars, records: Record<string, AnyRecord>): string[] {
  const reasons = bars.panels.flatMap((panel) => panel.rows).map((row) => whyWithheld(row.record, records))
    .filter((why): why is string => why !== null);
  return [...new Set(reasons)];
}

export interface BarLook { record: string; role: BarRole; left: number; width: number; adds: boolean }

const ZERO = int(0);
const minRat = (a: Rat, b: Rat) => (lessThan(a, b) ? a : b);
const maxRat = (a: Rat, b: Rat) => (lessThan(a, b) ? b : a);
const absRat = (a: Rat) => (a.n < 0n ? neg(a) : a);
/** A non-negative share of the scale in percent, exact, rounded half up to two places. */
function percentOf(part: Rat, scale: Rat): number {
  const hundredths = make(part.n * scale.d * 10000n, part.d * scale.n);  // the share in hundredths of a percent
  return Number((hundredths.n * 2n + hundredths.d) / (2n * hundredths.d)) / 100;
}

/** Where each bar of a bars part is drawn, in percent of one scale shared by all its panels: from the least to the
 * greatest of zero, every running sum and every total. Each row but the total runs from the running sum before it to the
 * one after; the total runs from zero. Null when any record of the part is withheld: then no bar is drawn. */
export function barLayout(bars: Bars, records: Record<string, AnyRecord>): BarLook[][] | null {
  const spans: { record: string; role: BarRole; from: Rat; to: Rat; adds: boolean }[][] = [];
  for (const panel of bars.panels) {
    let running = ZERO;
    const rows = [];
    for (const row of panel.rows) {
      const record = records[row.record];
      if (!record || record.kind === "assumption" || record.state !== "available") return null;
      const value = barValue(record, row.role);
      if (value === null) return null;
      const from = row.role === "total" ? ZERO : running;
      const to = add(from, value);
      if (row.role !== "total") running = to;
      rows.push({ record: row.record, role: row.role, from, to, adds: !lessThan(value, ZERO) });
    }
    spans.push(rows);
  }
  const ends = spans.flat().flatMap((row) => [row.from, row.to]);
  const low = ends.reduce(minRat, ZERO);
  const scale = sub(ends.reduce(maxRat, ZERO), low);
  if (scale.n === 0n) return null;
  return spans.map((rows) => rows.map((row) => ({
    record: row.record, role: row.role, adds: row.adds,
    left: percentOf(sub(minRat(row.from, row.to), low), scale), width: percentOf(absRat(sub(row.to, row.from)), scale),
  })));
}
