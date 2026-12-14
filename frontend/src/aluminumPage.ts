// The aluminium page's own decisions (pages/AluminumPage.tsx and its components lay them out): the header's status
// line, what a detail row, a timeline step or a fold item shows, when a case cell is withheld, the uses list, a quoted
// sentence, and the figure's three parts. Pure functions over a reply the reader (aluminum.ts) has accepted. Every
// figure comes from a record through figureText; a withheld record gives only its kind, its id, its source's title and
// why it is withheld, never a statement, a quote, a formula or a number. A withheld row drops its own words too (ruling
// R20): words written beside a figure can still say something about it.
import {
  figureText, kindLetter, type AluminumPage, type AluminumRecord, type AluminumSource, type AluminumView, type Row,
} from "./aluminum.ts";
import type { Part } from "./aluminumFigure.ts";
import type { AlDrawingId } from "./aluminumDrawings.ts";

/** Fixed words beside a kind letter or in place of a figure. */
export const AI_DRAFT = "AI draft, awaiting your review";
export const ILLUSTRATION = "Illustration only";
export const CHECK_ONLY = "Check only";
export const WITHHELD = "Withheld";
/** The five kinds, as the detail's legend and the Method fold name them. */
export const KIND_WORDS: readonly (readonly [string, string])[] = [
  ["R", "reported"], ["G", "company outlook"], ["C", "calculation"], ["M", "mechanism"], ["I", "the assistant's reading"]];

/** The header's state: the package's own words, then whether every retained source verified on this read. */
export function statusLine(view: AluminumView): string {
  const { sources, of } = view.verified;
  const status = view.page.header.status;
  return sources === of ? `${status} · sources verified on this read`
    : `${status} · ${sources} of ${of} sources verified on this read; the figures resting on the others are withheld`;
}

export interface RowView {
  withheld: boolean;
  /** The row's template filled from its records; null for a statement-only row and for a withheld one. */
  figure: string | null;
  /** The page's words for the row, else its records' statements; for a withheld row nothing (R20). */
  text: string;
  kinds: string[];
  ids: string[];
  /** Each source's title with the place the record is read from ("…, page 14"), once per place; for a calculation,
   * the places of its inputs. */
  sources: string[];
  /** A calculation's formula with each input named by its record id. */
  formulas: string[];
  labels: string[];
  /** A mechanism's conditions, as the package states them. */
  conditions: string[];
  reasons: string[];
}

const unique = (items: string[]) => [...new Set(items)];
const given = <T>(item: T | null): item is T => item !== null;

function sourceText(record: AluminumRecord, view: AluminumView): string | null {
  if (record.source === null) return null;
  const title = view.sources.find((source) => source.id === record.source)?.title ?? record.source;
  return record.state === "available" && record.locator_text ? `${title}, ${record.locator_text}` : title;
}

/** Where a record is read: its own source's place, or for a calculation, the places of the records it computes from
 * (followed through any calculation among them). The reply carries nothing an assistant's reading rests on, so a
 * reading without a source of its own names none; a withheld record names only its own source's title. */
function placesOf(record: AluminumRecord, view: AluminumView, seen = new Set<string>()): string[] {
  if (seen.has(record.id)) return [];
  seen.add(record.id);
  const own = sourceText(record, view);
  const inputs = record.state === "available" && record.kind === "calculation" && record.inputs
    ? Object.values(record.inputs).map((id) => view.records[id]).filter((input) => input !== undefined) : [];
  return [...(own === null ? [] : [own]), ...inputs.flatMap((input) => placesOf(input, view, seen))];
}

function formulaText(record: AluminumRecord): string | null {
  if (record.kind !== "calculation" || typeof record.formula !== "string" || !record.inputs) return null;
  return `${record.formula} · ${Object.entries(record.inputs).map(([name, id]) => `${name} = ${id}`).join(", ")}`;
}

function conditionsOf(record: AluminumRecord): string[] {
  const mechanism = record.mechanism as { conditions?: unknown } | null | undefined;
  const conditions = typeof mechanism === "object" && mechanism !== null ? mechanism.conditions : null;
  return Array.isArray(conditions) ? conditions.filter((item): item is string => typeof item === "string") : [];
}

/** What one row shows: a detail row, or (through listView) a timeline step or a fold item. */
export function rowView(row: Row, view: AluminumView): RowView {
  const ids = Object.values(row.records);
  const records = ids.map((id) => view.records[id]);
  const kinds = unique(records.map((record) => kindLetter(record.kind)));
  const sources = unique(records.flatMap((record) => placesOf(record, view)));
  // An interpretation is always the assistant's, so its label stays when the record is withheld (and carries no flag).
  const reading = records.some((record) => record.kind === "interpretation" || record.ai_draft) ? AI_DRAFT : null;
  const withheld = records.filter((record) => record.state !== "available");
  // A withheld row keeps no words of its own (R20): its kind, its AI-draft label, its record ids, its sources' titles
  // and why it is withheld.
  if (withheld.length > 0) {
    return { withheld: true, figure: null, text: "", kinds, ids, sources, formulas: [],
      labels: reading === null ? [] : [reading], conditions: [],
      reasons: unique(withheld.map((record) => record.reason ?? WITHHELD)) };
  }
  const calculations = records.filter((record) => record.kind === "calculation");
  const formulas = calculations.map((record) => {
    const text = formulaText(record);
    return text === null ? null : calculations.length > 1 ? `${record.id}: ${text}` : text;
  }).filter(given);
  const labels = [
    reading,
    records.some((record) => record.illustration) ? ILLUSTRATION : null,
    records.some((record) => record.check_only) ? CHECK_ONLY : null,
  ].filter(given);
  return {
    withheld: false, figure: row.figure === null ? null : figureText(row.figure, row.records, view.records),
    text: row.text ?? records.map((record) => record.statement ?? "").filter((text) => text !== "").join(" "),
    kinds, ids, sources, formulas, labels, conditions: records.flatMap(conditionsOf), reasons: [],
  };
}

/** A list of records shown as one statement-only row: a timeline step, or one item of a fold. */
export function listView(ids: string[], view: AluminumView): RowView {
  return rowView({ figure: null, records: Object.fromEntries(ids.map((id, at) => [`r${at}`, id])) }, view);
}

export interface CaseCells { cells: string[] | null; reasons: string[]; ids: string[] }

/** One row of the case card: its two cells in the page's words, or none when a record they rest on is withheld. */
export function caseCell(row: AluminumPage["case"]["rows"][number], view: AluminumView): CaseCells {
  const withheld = row.records.map((id) => view.records[id]).filter((record) => record.state !== "available");
  return withheld.length > 0
    ? { cells: null, reasons: unique(withheld.map((record) => record.reason ?? WITHHELD)), ids: row.records }
    : { cells: row.cells, reasons: [], ids: row.records };
}

export interface UseItem { id: string; name: string; figure: string | null; reason: string | null }

/** The bulleted uses: each use's short name and its share through the uses' template, or why it is withheld. */
export function useItems(view: AluminumView): UseItem[] {
  const { uses } = view.page;
  return uses.records.map((id, at) => {
    const record = view.records[id];
    return { id, name: uses.names[at], figure: figureText(uses.figure, { a: id }, view.records),
      reason: record.state === "available" ? null : record.reason ?? WITHHELD };
  });
}

/** The place the uses are read from ("…: Aluminum, page 1"), from the use records themselves: page words carry no
 * page number. */
export function usesSources(view: AluminumView): string[] {
  return unique(view.page.uses.records.map((id) => view.records[id]).filter((record) => record !== undefined)
    .map((record) => sourceText(record, view)).filter(given));
}

/** A source's line in the Method fold: its id, publisher, form and date, leaving out any it does not have, so no line
 * ends in a separator. */
export function sourceMeta(source: AluminumSource): string {
  return [source.id, source.publisher, source.form, source.date]
    .filter((part): part is string => typeof part === "string" && part.trim() !== "").join(" · ");
}

/** The uses' sum line from its record, or why it is withheld. */
export function usesSum(view: AluminumView): { text: string | null; reasons: string[] } {
  const { sum } = view.page.uses;
  const withheld = Object.values(sum.records).map((id) => view.records[id]).filter((record) => record.state !== "available");
  return { text: figureText(sum.figure, sum.records, view.records),
    reasons: unique(withheld.map((record) => record.reason ?? WITHHELD)) };
}

/** `quote` is only ever the source's own words; `summary` is the package's statement, shown as plain text when the
 * source gives no verbatim words (R23), never as a quote; a withheld record has neither, only its reason. */
export interface QuoteView { id: string; quote: string | null; summary: string | null; source: string | null; reason: string | null }

/** A sentence in the source's own words (a substitution, or Century's statement of a cause), the package's summary when
 * the source gives no verbatim words, or why it is withheld. */
export function quoteView(id: string, view: AluminumView): QuoteView {
  const record = view.records[id];
  if (record.state !== "available") {
    return { id, quote: null, summary: null, source: sourceText(record, view), reason: record.reason ?? WITHHELD };
  }
  const quote = typeof record.quote === "string" && record.quote !== "" ? record.quote : null;
  return { id, quote, summary: quote === null ? record.statement ?? null : null, source: sourceText(record, view), reason: null };
}

/** A detail row marked `show: "quote"` shows its one record in the source's own words (the stages detail's rule, in
 * USGS's words rather than the package's paraphrase); any other row, null. */
export function rowQuote(row: Row, view: AluminumView): QuoteView | null {
  const [id] = Object.values(row.records);
  return row.show === "quote" && id !== undefined ? quoteView(id, view) : null;
}

/** The rule's three parts for the figure: each record's number, or null when it is withheld. */
export function partNumbers(view: AluminumView): Record<Part, string | null> {
  const number = (id: string) => {
    const record = view.records[id];
    return record && record.state === "available" && typeof record.number === "string" ? record.number : null;
  };
  const { parts } = view.page.figure;
  return { bauxite: number(parts.bauxite), alumina: number(parts.alumina), aluminum: number(parts.aluminum) };
}

export interface PassageView extends QuoteView { label: string | null; note: string | null }
export interface ShareView { text: string | null; reasons: string[]; year: string | null; source: string | null; quote: PassageView }
export interface PlateView {
  use: string; drawing: AlDrawingId; sentence: string; backing: string | null; after: string | null; unchecked: boolean;
  passages: PassageView[]; share: ShareView; substitutes: PassageView[]; closed: string;
}
export interface LeadView extends PlateView {
  stamp: string; heading: string;
  steps: { label: string; sentence: string; passages: PassageView[]; unchecked: boolean }[];
  key: { mark: "ruled" | "ink"; line: string }[];
}
export interface DemandView { lead: LeadView; plates: PlateView[]; other: PlateView & { stamp: string; tag: string } }

/** "Backed by JRC (page 13), Alcoa, 10-K for 2025 (page 15) and DOE (page 18).": one entry per source in the order the
 * ids first reach it, its pages from the records' locators; null when there are none or any is withheld. */
export function backingLine(ids: string[], view: AluminumView): string | null {
  if (ids.length === 0 || ids.some((id) => view.records[id].state !== "available")) return null;
  const bySource = new Map<string, string[]>();
  for (const id of ids) {
    const record = view.records[id];
    const key = record.source ?? "";
    const pages = bySource.get(key) ?? [];
    const page = /^page\s+(.+)$/.exec(record.locator_text ?? "")?.[1];
    if (page !== undefined && !pages.includes(page)) pages.push(page);
    bySource.set(key, pages);
  }
  const entries = [...bySource].map(([source, pages]) => {
    const name = view.page.demand.sources[source] ?? source;
    return pages.length === 0 ? name : `${name} (${pages.length === 1 ? "page" : "pages"} ${pages.join(", ")})`;
  });
  const joined = entries.length > 1 ? `${entries.slice(0, -1).join(", ")} and ${entries[entries.length - 1]}` : entries[0] ?? "";
  return `Backed by ${joined}.`;
}

function passageView(id: string, view: AluminumView): PassageView {
  const { labels, notes } = view.page.demand;
  return { ...quoteView(id, view), label: labels[id] ?? null, note: notes[id] ?? null };
}

function shareView(id: string, view: AluminumView): ShareView {
  const record = view.records[id];
  const text = figureText("{a}%", { a: id }, view.records);
  const available = record.state === "available" && text !== null;
  const source = view.sources.find((s) => s.id === record.source);
  return {
    text: available ? text : null,
    reasons: record.state === "available" ? [] : [record.reason ?? WITHHELD],
    year: available ? record.period ?? null : null,
    source: available && source !== undefined ? `${source.title}, ${record.locator_text}` : null,
    quote: passageView(id, view),
  };
}

const anyWithheld = (ids: string[], view: AluminumView): boolean => ids.some((id) => view.records[id].state !== "available");

function plateView(p: { use: string; share: string; drawing: string; sentence: string; backs: string[]; after: string | null;
  substitutes: string[] }, closed: string, view: AluminumView): PlateView {
  return {
    use: p.use, drawing: p.drawing as AlDrawingId, sentence: p.sentence, backing: backingLine(p.backs, view), after: p.after,
    unchecked: anyWithheld(p.backs, view), passages: p.backs.map((id) => passageView(id, view)), share: shareView(p.share, view),
    substitutes: p.substitutes.map((id) => passageView(id, view)), closed,
  };
}

/** The "What drives demand" block as the page lays it out: the lead with its steps and key, the plates in USGS's order,
 * and Other. Every figure is a share read through its record; nothing is computed. */
export function demandView(view: AluminumView): DemandView {
  const d = view.page.demand;
  const lead = plateView({ ...d.lead, substitutes: d.lead.substitutes }, d.lead.closed, view);
  return {
    lead: {
      ...lead, stamp: d.lead.stamp, heading: d.lead.heading, key: d.lead.key,
      steps: d.lead.steps.map((s) => ({ label: s.label, sentence: s.sentence, passages: s.passages.map((id) => passageView(id, view)),
        unchecked: anyWithheld(s.passages, view) })),
    },
    plates: d.plates.map((p) => plateView(p, p.substitutes.length === 0 ? d.closed_none : d.closed, view)),
    other: { ...plateView({ ...d.other, backs: [], after: null, substitutes: [] }, d.other.closed, view), stamp: d.other.stamp, tag: d.other.tag },
  };
}
