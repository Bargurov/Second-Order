// The classified company reply (GET /api/companies/valero, second_order/company_valero_view.py), first served at
// company-research-0.3 and now at company-research-0.4: its types and the checks the reader adds to FCX's for it. The
// "03" names stay: they name this family of replies. companyResearch.ts's companyRefusal runs every FCX check on such a
// reply, then these:
// - a figure's classification: "non_gaap" and "reference" are true or left out, "direction" one of the company's words;
//   every unit is one of the package's (companyUnits.ts);
// - no formula combines a company market reference with a company result, directly or through a computed input, and a
//   figure computed from references is flagged as one itself (as company_core._references_apart);
// - the page (company-page-0.4): exactly its parts, known sections, the references table holding only references
//   under its fixed caption, a reference named only there and in the captioned rows of Mechanisms (never in a tile, the
//   summary, the answers, a Numbers table or the three-measures card), the three-measures card in words only with its
//   link to /fuels, links, views and stated dates as the server allows, and no typed number in any page text;
// - the answers (spec
// docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)
// §7-9): their shape as the server
//   checks it, the pointer in words only under its caption, and bars that take USD millions or billions, a driver
//   carrying the company's direction word, and that add up exactly to their total when every record is shown.
// The cross-checks are companyChecks.ts's. A refusal names its place and records, never a value.
import type {
  Block, BusinessSection, Change, FigureRecord, Labelled, NumbersView, Passage, QuestionGroup, RefusedRequest, Row,
  Source, Step, AnyRecord,
} from "./companyResearch.ts";
import type { Checks } from "./companyChecks.ts";
import { periodDays, typedNumber } from "./companyNumbers.ts";
import { isUnit03 } from "./companyUnits.ts";
import { equal, int, mul, neg, ofPlain, sum, type Rat } from "./copperNumbers.ts";

export const COMPANY_VIEW_03 = "company-research-0.4";
export const DIRECTIONS = ["increase", "decrease", "favorable", "unfavorable"] as const;
export type Direction = (typeof DIRECTIONS)[number];
export const REFERENCE_CAPTION = "Valero's published market reference. Not Valero's margin and not this project's crack.";
export const NON_GAAP_BADGE = "Non-GAAP (company definition)";
export const FUELS_LINK = "/fuels";
export const SECTION_KINDS = ["regions", "references", "measures", "deal"] as const;

// ---------------------------------------------------------------- the types

export interface Block03 extends Block { caption?: string; go?: "questions" }
/** A tile; the capital-investments tile has no comparison, so both keys are omitted there (never null). */
export interface Tile03 { id: string; label: string; value: string; compare?: string; compare_label?: string;
  note_label?: string; note?: Block }
export interface Table03 { title: string; columns: string[]; rows: Row[]; view?: string }
export interface Refinery { name: string; region: string; country: string; record: string; state: string;
  passages?: string[] }
export interface BusinessSection03 extends BusinessSection { refineries?: Refinery[] }
export interface Estimate { label: string; record: string; stated: string }
export interface Sections03 {
  regions?: { note?: Block; tables: Table03[] };
  references?: { caption: string; tables: Table03[] };
  measures?: { title: string; link: string; items: { id: string; title: string; blocks: Block[] }[];
    aspects?: Record<string, string>[]; rule?: Block };
  deal?: { title: string; decided: Block[]; estimates: Estimate[]; estimate_notes?: Block[]; computed: Labelled[] };
}
export const TABLE_ROLES = ["line", "subtotal", "group"] as const;
export const BAR_ROLES = ["driver", "part", "open", "rounding", "total"] as const;
export const PART_KINDS = ["heading", "table", "bars", "boxes", "passages", "open"] as const;
export type TableRole = (typeof TABLE_ROLES)[number];
export type BarRole = (typeof BAR_ROLES)[number];
export interface AnswerRow extends Row { role?: TableRole }
export interface AnswerTable { columns: string[]; rows: AnswerRow[] }
export interface BarsRow { label: string; record: string; role: BarRole }
export interface BarsPanel { title: string; lead?: Block03; rows: BarsRow[]; note?: Block03 }
export interface Bars { panels: BarsPanel[] }
export interface Box { title: string; parts: Part[] }
export type Part = Block03 | { heading: string } | { table: AnswerTable } | { bars: Bars } | { boxes: Box[] }
  | { passages: string[] } | { open: Block03 };
export interface Answer { id: string; title: string; answer: Block03; table: AnswerTable; lines: Block03[];
  more: string; detail: { title: string; teaser: string; parts: Part[] } }
export interface Answers { items: Answer[]; pointer: Change & Block03 }
export interface CompanyPage03 {
  company: { name: string; short: string; kicker: string }; question: string; figures_to: string;
  review: { author: string; state: string }; summary: Block[]; summary_more: Block[]; tiles: Tile03[];
  answers: Answers; reading_guide: Block[]; business: BusinessSection03[];
  numbers: { views: NumbersView[]; dated: Table03[]; difference: Block[] };
  mechanisms: { steps: Step[]; limits: Step[] }; questions: QuestionGroup[];
  method: { checks: Block[]; not_doing: Block[] }; sections: Sections03;
}
export interface CompanyView03 {
  displayApprovedOn: string | null;
  view_version: typeof COMPANY_VIEW_03; company: string; provider_called: false; sources: Source[]; verified: number;
  requests: RefusedRequest[]; records: Record<string, AnyRecord>; passages: Record<string, Passage>; checks: Checks;
  page: CompanyPage03;
}

// ---------------------------------------------------------------- the records

type Loose = Record<string, unknown>;
const isRec = (value: unknown): value is Loose => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value !== "";
const isReference = (record: unknown) => isRec(record) && record.reference === true;

/** Why a 0.3 figure's unit or classification cannot be read; null when it can. Names the field, never its text. */
export function classificationRefusal(record: Loose): string | null {
  if (!isUnit03(record.unit)) return "an unknown unit";
  for (const field of ["non_gaap", "reference"]) {
    if (field in record && record[field] !== true) return `${field} is neither true nor left out`;
  }
  if ("direction" in record && !DIRECTIONS.includes(record.direction as Direction)) return "an unknown direction";
  return null;
}

class Refused extends Error {}

/** No formula combines a company market reference with a company result, directly or through a computed input, and a
 * computed figure is flagged a reference exactly when all its figure inputs are references. Every input of every
 * computed record, shown or withheld, must be in the reply. */
export function referenceMixRefusal(records: Loose): string | null {
  const kinds = new Map<string, boolean>();
  const kind = (id: string, trail: string[]): boolean | null => {  // null: not a figure (an assumption)
    const record = records[id];
    if (!isRec(record) || record.kind === "assumption") return null;
    if (kinds.has(id)) return kinds.get(id)!;
    if (record.kind !== "computed") {
      kinds.set(id, isReference(record));
      return kinds.get(id)!;
    }
    if (trail.includes(id)) throw new Refused(`records.${id}: a computed figure depends on itself`);
    const used = new Map<string, boolean>();
    for (const [name, ref] of Object.entries(isRec(record.inputs) ? record.inputs : {})) {
      if (!isRec(records[String(ref)])) {
        throw new Refused(`records.${id}: input ${name} names a record that is not in the reply`);
      }
      const found = kind(String(ref), [...trail, id]);
      if (found !== null) used.set(String(ref), found);
    }
    if (new Set(used.values()).size > 1) {
      const listed = [...used].map(([ref, isRef]) => `${ref} (${isRef ? "reference" : "company result"})`).join(", ");
      throw new Refused(`records.${id}.inputs: a formula never combines a company market reference with a company `
        + `result (${listed})`);
    }
    const derived = used.size > 0 && [...used.values()].every(Boolean);
    if (derived !== isReference(record)) {
      throw new Refused(`records.${id}.reference: a figure computed from company market references is one itself, and `
        + "only such a figure");
    }
    kinds.set(id, derived);
    return derived;
  };
  try {
    for (const id of Object.keys(records)) kind(id, []);
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    throw error;
  }
}

/** The record's own word for its effect ("favorable", "decrease", ...), never one derived from a sign; else null. */
export const directionText = (record: FigureRecord): Direction | null => record.direction ?? null;
/** The badge text of a figure the company defines as non-GAAP; else null. */
export const nonGaapText = (record: FigureRecord): string | null => (record.non_gaap === true ? NON_GAAP_BADGE : null);

// ---------------------------------------------------------------- the page

const PAGE_PARTS = ["company", "question", "figures_to", "review", "summary", "summary_more", "tiles", "answers",
  "reading_guide", "business", "numbers", "mechanisms", "questions", "method", "sections"];
/** The page's own words (company_page.TEXT_KEYS and company_valero_view.TEXT_KEYS), checked for typed numbers. */
const TEXT_KEYS = new Set(["text", "title", "label", "teaser", "question", "measure", "per", "period_text",
  "effect_on", "conditions", "caption", "compare_label", "heading", "kicker", "name", "short", "place", "what",
  "reported", "note_label", "region", "country", "state", "crack", "references", "margin", "more"]);
const LINKS = ["stated", "conditional", "not_measured"];
const REF_KEYS = ["record", "value", "compare"];

/** Why a 0.3 page cannot be shown (beyond FCX's page rules, already run), naming the place; null when it can. */
export function page03Refusal(page: unknown, records: Loose): string | null {
  if (!isRec(page)) return "page: not a page";
  const parts = Object.keys(page);
  const odd = parts.find((key) => !PAGE_PARTS.includes(key)) ?? PAGE_PARTS.find((key) => !parts.includes(key));
  if (odd) return `page.${odd}: not exactly the parts of a company-page-0.4 page`;
  const sections = page.sections;
  if (!isRec(sections)) return "page.sections: expected the typed sections";
  const unknown = Object.keys(sections).find((key) => !(SECTION_KINDS as readonly string[]).includes(key));
  if (unknown) return `page.sections.${unknown}: an unknown section; expected one of ${SECTION_KINDS.join(", ")}`;
  if ("references" in sections && (!isRec(sections.references) || sections.references.caption !== REFERENCE_CAPTION)) {
    return "page.sections.references.caption: not the fixed reference caption";
  }
  if ("measures" in sections && (!isRec(sections.measures) || sections.measures.link !== FUELS_LINK)) {
    return "page.sections.measures.link: expected the fuels page";
  }
  const tiles = Array.isArray(page.tiles) ? page.tiles : [];
  for (const [at, tile] of tiles.entries()) {
    if (!isRec(tile) || ("compare" in tile) !== ("compare_label" in tile) || ("compare" in tile && !isText(tile.compare))) {
      return `page.tiles[${at}]: a comparison and its label come together, or neither`;
    }
  }
  const numbers = isRec(page.numbers) && Array.isArray(page.numbers.views) ? page.numbers.views : [];
  const views = numbers.map((view) => (isRec(view) ? String(view.id) : ""));
  return pageWalk(page, records, views) ?? answersRefusal(page.answers, records);
}

function pageWalk(page: Loose, records: Loose, views: string[]): string | null {
  // A reference may be named only in the references table and in a captioned block of Mechanisms; the references table
  // and the three-measures card have rules of their own. `block` is the block naming the record, if a block names it.
  const placed = (id: string, where: string, part: string, block: Loose | null): string | null => {
    const reference = isReference(records[id]);
    if (part === "sections.measures") return `${where}: names ${id}; the three-measures card holds words only`;
    if (part === "sections.references" && !reference) {
      return `${where}: ${id} is not a company market reference; the references table holds only references`;
    }
    if (!reference) return null;
    if (part !== "sections.references" && !(part === "mechanisms" && block !== null)) {
      return `${where}: names the company market reference ${id}; a reference appears only in the references table `
        + "and the captioned rows of Mechanisms, never in a tile, the summary, the answers, a Numbers table or the "
        + "three-measures card";
    }
    if (block !== null && block.caption !== REFERENCE_CAPTION) {
      return `${where}: names the company market reference ${id} without its caption`;
    }
    return null;
  };
  const walk = (node: unknown, where: string, part: string): string | null => {
    if (Array.isArray(node)) {
      for (const [at, item] of node.entries()) {
        const problem = walk(item, `${where}[${at}]`, part);
        if (problem) return problem;
      }
      return null;
    }
    if (!isRec(node)) return null;
    const block = "segments" in node ? node : null;
    const refs = block && Array.isArray(node.refs) ? node.refs : [];
    const named: [string, string][] = block ? refs.map((id) => [String(id), where])
      : REF_KEYS.filter((key) => typeof node[key] === "string").map((key) => [String(node[key]), `${where}.${key}`]);
    if (Array.isArray(node.ids)) {
      named.push(...node.ids.filter((id) => id !== null).map((id): [string, string] => [String(id), where]));
    }
    for (const [id, here] of named) {
      const problem = placed(id, here, part, block);
      if (problem) return problem;
    }
    for (const [key, value] of Object.entries(node)) {
      const here = `${where}.${key}`;
      if (key === "segments" || (block && ["state", "problem", "kind", "refs", "passages"].includes(key))) continue;
      if (key === "link" && here !== "page.sections.measures.link" && !LINKS.includes(String(value))) {
        return `${here}: expected one of ${LINKS.join(", ")}; only the three-measures card links to ${FUELS_LINK}`;
      }
      if (key === "view" && !views.includes(String(value))) return `${here}: not one of the Numbers views`;
      if (key === "stated" && periodDays({ start: value, end: value }) === null) {
        return `${here}: expected the date the company stated it, as YYYY-MM-DD`;
      }
      if (TEXT_KEYS.has(key) && typeof value === "string" && typedNumber(value)) {
        return `${here}: a number is typed in the text`;
      }
      const problem = walk(value, here, part);
      if (problem) return problem;
    }
    return null;
  };
  for (const [key, value] of Object.entries(page)) {
    const problem = key === "sections" && isRec(value)
      ? Object.entries(value).map(([kind, section]) => walk(section, `page.sections.${kind}`, `sections.${kind}`))
        .find((found) => found !== null) ?? null
      : walk(value, `page.${key}`, key);
    if (problem) return problem;
  }
  return null;
}

// ---------------------------------------------------------------- the answers (spec 2026-12-03 §7-9)

const ANSWER_KEYS = ["id", "title", "answer", "table", "lines", "more", "detail"];
const BAR_UNITS = ["USD millions", "USD billions"];
const DOWN: Direction[] = ["unfavorable", "decrease"];

const exactly = (node: unknown, keys: string[]): boolean =>
  isRec(node) && Object.keys(node).length === keys.length && keys.every((key) => key in node);
const isBlock = (node: unknown): node is Loose => isRec(node) && "segments" in node && "kind" in node;
const listed = (words: readonly string[]) => words.join(", ");

/** A bars row's value in USD millions, exact: USD billions count × 1,000, and a driver takes the sign of the company's
 * word (favorable or increase add, unfavorable or decrease take away); any other role its own sign. Null when the record
 * is withheld, is in another unit, or is a driver without the company's word. */
export function barValue(record: FigureRecord, role: BarRole): Rat | null {
  if (record.state !== "available" || !BAR_UNITS.includes(record.unit)) return null;
  const plain = ofPlain(record.value);
  if (plain === null) return null;
  const millions = record.unit === "USD billions" ? mul(int(1000), plain) : plain;
  if (role !== "driver") return millions;
  if (!record.direction) return null;
  const size = millions.n < 0n ? neg(millions) : millions;  // the company prints a driver's size; its word gives the sign
  return DOWN.includes(record.direction) ? neg(size) : size;
}

function tableRefusal(table: unknown, where: string): string | null {
  if (!isRec(table) || !Array.isArray(table.columns) || !Array.isArray(table.rows)) return `${where}: expected columns and rows`;
  for (const [at, row] of table.rows.entries()) {
    const here = `${where}.rows[${at}]`;
    if (!isRec(row) || !Array.isArray(row.ids) || row.ids.length !== table.columns.length) {
      return `${here}: expected ids, one for each column`;
    }
    if ("role" in row && !(TABLE_ROLES as readonly unknown[]).includes(row.role)) {
      return `${here}.role: expected one of ${listed(TABLE_ROLES)}`;
    }
    if (row.role === "group" && row.ids.some((id) => id !== null)) return `${here}.ids: a group row names no record`;
  }
  return null;
}

function barsRefusal(bars: unknown, where: string, records: Loose): string | null {
  if (!isRec(bars) || !Array.isArray(bars.panels) || bars.panels.length === 0) return `${where}: expected panels`;
  const rows: [string, Loose][] = [];
  for (const [at, panel] of bars.panels.entries()) {
    const here = `${where}.panels[${at}]`;
    if (!isRec(panel) || !isText(panel.title) || !Array.isArray(panel.rows)) return `${here}: expected a title and rows`;
    for (const [number, row] of panel.rows.entries()) {
      const place = `${here}.rows[${number}]`;
      if (!exactly(row, ["label", "record", "role"])) return `${place}: expected exactly label, record and role`;
      if (!(BAR_ROLES as readonly unknown[]).includes((row as Loose).role)) {
        return `${place}.role: expected one of ${listed(BAR_ROLES)}`;
      }
      rows.push([place, row as Loose]);
    }
    const roles = panel.rows.map((row) => (row as Loose).role);
    if (roles.filter((role) => role === "total").length !== 1 || roles[roles.length - 1] !== "total") {
      return `${here}: expected exactly one total, as its last row`;
    }
  }
  for (const [place, row] of rows) {
    const record = records[String(row.record)];
    if (!isRec(record) || record.kind === "assumption" || !BAR_UNITS.includes(String(record.unit))) {
      return `${place}: bars take USD millions or USD billions`;
    }
    if (row.role === "driver" && !DIRECTIONS.includes(record.direction as Direction)) {
      return `${place}: a driver needs the company's direction word`;
    }
  }
  // The bars are drawn only when every record of the part is shown; then each panel adds up exactly.
  if (rows.some(([, row]) => (records[String(row.record)] as Loose).state !== "available")) return null;
  for (const [at, panel] of (bars.panels as Loose[]).entries()) {
    const values = (panel.rows as Loose[]).map((row) =>
      barValue(records[String(row.record)] as unknown as FigureRecord, row.role as BarRole));
    if (values.some((value) => value === null)) return `${where}.panels[${at}]: a bar has no exact value`;
    const parts = sum(values.slice(0, -1) as Rat[]);
    if (!equal(parts, values[values.length - 1] as Rat)) return `${where}.panels[${at}]: the bars do not add up to the total`;
  }
  return null;
}

function partsRefusal(parts: unknown, where: string, records: Loose, boxed: boolean): string | null {
  if (!Array.isArray(parts)) return `${where}: expected a list of parts`;
  for (const [at, part] of parts.entries()) {
    const here = `${where}[${at}]`;
    if (isBlock(part)) continue;
    const kinds = isRec(part) ? Object.keys(part).filter((key) => (PART_KINDS as readonly string[]).includes(key)) : [];
    if (!isRec(part) || Object.keys(part).length !== 1 || kinds.length !== 1) {
      return `${here}: expected a text block or exactly one of ${listed(PART_KINDS)}`;
    }
    const problem = partRefusal(kinds[0], part, here, records, boxed);
    if (problem) return problem;
  }
  return null;
}

function partRefusal(kind: string, part: Loose, here: string, records: Loose, boxed: boolean): string | null {
  switch (kind) {
    case "heading": return isText(part.heading) ? null : `${here}.heading: expected words`;
    case "table": return tableRefusal(part.table, `${here}.table`);
    case "bars": return barsRefusal(part.bars, `${here}.bars`, records);
    case "boxes": return boxesRefusal(part.boxes, here, records, boxed);
    case "passages": return Array.isArray(part.passages) && part.passages.length > 0 ? null
      : `${here}.passages: expected passage ids`;
    default: return isBlock(part.open) && part.open.kind === "note" && part.open.go === "questions" ? null
      : `${here}.open: expected a note that goes to Open questions`;
  }
}

function boxesRefusal(boxes: unknown, where: string, records: Loose, boxed: boolean): string | null {
  if (boxed) return `${where}: boxes do not nest`;
  if (!Array.isArray(boxes) || boxes.length === 0) return `${where}.boxes: expected boxes`;
  for (const [at, box] of boxes.entries()) {
    if (!exactly(box, ["title", "parts"])) return `${where}.boxes[${at}]: expected exactly title and parts`;
    const problem = partsRefusal((box as Loose).parts, `${where}.boxes[${at}].parts`, records, true);
    if (problem) return problem;
  }
  return null;
}

function goRefusal(node: unknown, where: string): string | null {
  if (Array.isArray(node)) {
    for (const [at, item] of node.entries()) {
      const problem = goRefusal(item, `${where}[${at}]`);
      if (problem) return problem;
    }
    return null;
  }
  if (!isRec(node)) return null;
  if ("go" in node && node.go !== "questions") return `${where}.go: expected questions`;
  for (const [key, value] of Object.entries(node)) {
    const problem = goRefusal(value, `${where}.${key}`);
    if (problem) return problem;
  }
  return null;
}

/** Why the answers cannot be shown, naming the place, never a value; null when they can (the server's shape, the
 * pointer in words under its caption, and bars that are drawn only as they add up). */
export function answersRefusal(answers: unknown, records: Loose): string | null {
  const where = "page.answers";
  if (!exactly(answers, ["items", "pointer"])) return `${where}: expected exactly items and pointer`;
  const { items, pointer } = answers as Loose;
  if (!Array.isArray(items) || items.length === 0) return `${where}.items: expected the answers`;
  for (const [at, item] of items.entries()) {
    const here = `${where}.items[${at}]`;
    if (!exactly(item, ANSWER_KEYS)) return `${here}: expected exactly id, title, answer, table, lines, more and detail`;
    const answer = item as Loose;
    if (!isBlock(answer.answer)) return `${here}.answer: expected a text block`;
    const table = tableRefusal(answer.table, `${here}.table`);
    if (table) return table;
    if (!Array.isArray(answer.lines) || !answer.lines.every(isBlock)) return `${here}.lines: expected text blocks`;
    if (!exactly(answer.detail, ["title", "teaser", "parts"])) {
      return `${here}.detail: expected exactly title, teaser and parts`;
    }
    const parts = partsRefusal((answer.detail as Loose).parts, `${here}.detail.parts`, records, false);
    if (parts) return parts;
  }
  if (!isBlock(pointer)) return `${where}.pointer: expected a text block`;
  if (pointer.caption !== REFERENCE_CAPTION) return `${where}.pointer.caption: not the fixed reference caption`;
  const details = Array.isArray(pointer.detail) ? pointer.detail : [];
  if ([pointer, ...details].some((block) => !isRec(block) || !Array.isArray(block.refs) || block.refs.length > 0)) {
    return `${where}.pointer: names a record; the pointer holds words only`;
  }
  return goRefusal(answers, where);
}
