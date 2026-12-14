// The aluminium page's reader: the frontend's last gate. It refuses any reply it cannot fully check, so the page
// never shows an unchecked figure. A refusal names a place and a rule, never a value.
import type { Loaded } from "./api.ts";
import { evaluate, grouped } from "./companyNumbers.ts";
import { AL_DRAWING_IDS } from "./aluminumDrawings.ts";
import { halfEven, lessThan, ofPlain, int, type Rat } from "./copperNumbers.ts";

export const ALUMINUM_VIEW_VERSION = "aluminum-page-0.2";
export type DetailId = "bauxite" | "alumina" | "aluminum" | "electricity" | "stages" | "scrap";
export type Kind = "reported" | "outlook" | "calculation" | "mechanism" | "interpretation";

export interface AluminumSource {
  /** `date` is null for a source that prints none (a workbook, a statistical table). */
  id: string; title: string; publisher: string; form: string | null; date: string | null; url: string; terms: string;
  state: string; detail: string;
}
export interface AluminumRecord {
  id: string; kind: Kind; state: "available" | "withheld"; source: string | null; stage: string;
  reason?: string; statement?: string; value?: string | null; number?: string | null; unit?: string | null;
  period?: string | null; geography?: string | null; definition?: string | null; locator_text?: string | null;
  quote?: string | null; formula?: string; inputs?: Record<string, string>; places?: number;
  ai_draft?: unknown; illustration?: unknown; check_only?: unknown; mechanism?: unknown;
}
/** A detail row. `show: "quote"` asks for its one record in the source's own words (the stages detail's rule); such a
 * row has no figure and no words of its own. */
export interface Row { figure: string | null; records: Record<string, string>; text?: string; show?: "quote" }
export interface AluminumPage {
  page_version: string;
  header: { kicker: string; title: string; lead: string; status: string };
  figure: {
    parts: Record<string, string>;
    stages: { id: string; step: string; product: string; line: string; input: string }[];
    electricity: { label: string; line: string }; scrap: { line: string; label: string };
    case_pin: string; caption: string; rule_control: string;
  };
  details: { id: DetailId; kicker: string; title: string; lead: string; rows: Row[]; caveats: string[] }[];
  case: {
    kicker: string; title: string; columns: string[];
    rows: { label: string; cells: string[]; records: string[] }[]; closing: string;
    timeline_title: string; timeline_teaser: string;
    timeline: { when: string; tags: string[]; records: string[] }[];
    causes_title: string; causes_teaser: string; causes_lead: string; causes: string[];
    fold_words: Record<string, { title: string; teaser: string }>;
    folds: Record<string, string[]>;
  };
  uses: {
    title: string; teaser: string; records: string[];
    /** A short name for each use, parallel to `records`; `figure` is the template each share is shown through. */
    names: string[]; figure: string; basis: string; basis_note: string; basis_detail: string;
    sum: { figure: string; records: Record<string, string> }; after: string;
    substitution_title: string; substitution: string[]; substitution_after: string;
  };
  demand: AluminumDemand;
  lower: { id: string; title: string; teaser: string; records: string[] }[];
}
export interface DemandPlate {
  use: string; share: string; drawing: string; sentence: string; backs: string[]; after: string | null; substitutes: string[];
}
/** The "What drives demand" block: words and record ids only; every figure and quote is read through the records. */
export interface AluminumDemand {
  kicker: string; title: string; intro: string; single_year: string; legend: string; illustration: string; row_named: string;
  tile: { head: string; line: string; labels: string[]; out_of: string; kind: string };
  /** A short name for each source a demand record cites, by source id. */
  sources: Record<string, string>;
  lead: Omit<DemandPlate, "after"> & {
    stamp: string; heading: string; after: string;
    steps: { label: string; sentence: string; passages: string[] }[];
    key: { mark: "ruled" | "ink"; line: string }[]; closed: string;
  };
  others_heading: string; others_order: string;
  plates: DemandPlate[];
  other: { use: string; share: string; stamp: string; drawing: string; sentence: string; tag: string; closed: string };
  closed: string; closed_none: string;
  labels: Record<string, string>; notes: Record<string, string>;
  opened: { steps: string; steps_intro: string; marks: string; key: string; share: string; substitutes: string; reason: string };
  substitutes_after: string; no_substitute: string; unchecked_step: string; unchecked_plate: string;
  not_shown_title: string; not_shown_teaser: string; not_shown: string[]; caption: string;
}
export interface AluminumView {
  view_version: string; provider_called: false; package: string; review: null;
  sources: AluminumSource[]; verified: { sources: number; of: number };
  records: Record<string, AluminumRecord>; page: AluminumPage;
}

const KINDS = ["reported", "outlook", "calculation", "mechanism", "interpretation"];
const LETTERS: Record<Kind, "R" | "G" | "C" | "M" | "I"> = { reported: "R", outlook: "G", calculation: "C", mechanism: "M", interpretation: "I" };
export const kindLetter = (kind: Kind) => LETTERS[kind];

const BASE = ["id", "kind", "state", "source", "statement", "value", "number", "unit", "period", "geography", "stage",
  "definition", "locator_text", "quote"];
const AVAILABLE_KEYS = new Set([...BASE, "formula", "inputs", "places", "ai_draft", "illustration", "check_only", "mechanism"]);
const WITHHELD_KEYS = new Set(["id", "kind", "state", "source", "stage", "reason"]);
const TOP_KEYS = ["view_version", "provider_called", "package", "review", "sources", "verified", "records", "page"];

const isRec = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const isList = (v: unknown): v is string[] => Array.isArray(v) && v.every((x) => typeof x === "string");

/** The first rule a reply breaks, as "place: rule", or null when it may be read. */
export function aluminumRefusal(body: unknown): string | null {
  if (!isRec(body)) return "reply: not an object";
  if (Object.keys(body).length !== TOP_KEYS.length || !TOP_KEYS.every((k) => k in body)) return "reply: top-level keys are not the ones this version reads";
  if (body.view_version !== ALUMINUM_VIEW_VERSION) return "view_version: not the version this page reads";
  if (body.provider_called !== false) return "provider_called: must be false";
  if (body.review !== null) return "review: a review state this version does not read";
  const { sources, verified, records, page } = body;
  if (!Array.isArray(sources) || !sources.every(isRec)) return "sources: not a list of sources";
  const state = new Map<string, unknown>(sources.map((s) => [String(s.id), s.state]));
  if (!isRec(verified) || verified.of !== sources.length) return "verified: the count of sources does not match";
  if (verified.sources !== sources.filter((s) => s.state === "verified").length) return "verified: the count of verified sources does not match";
  if (!isRec(records) || !isRec(page)) return "records: not a map of records";
  const all = records as Record<string, Record<string, unknown>>;
  for (const [key, r] of Object.entries(all)) {
    const place = `records.${key}`;
    if (!isRec(r) || r.id !== key) return `${place}: id does not match its key`;
    if (typeof r.kind !== "string" || !KINDS.includes(r.kind)) return `${place}: unknown kind`;
    if (r.state !== "available" && r.state !== "withheld") return `${place}: unknown state`;
    const allowed = r.state === "withheld" ? WITHHELD_KEYS : AVAILABLE_KEYS;
    if (Object.keys(r).some((k) => !allowed.has(k))) return `${place}: a key this record may not carry`;
    if (r.state === "withheld") {
      if ([...WITHHELD_KEYS].some((k) => !(k in r))) return `${place}: a withheld record lacks a key`;
      continue;
    }
    if (BASE.some((k) => !(k in r))) return `${place}: an available record lacks a key`;
    if (r.source !== null && (typeof r.source !== "string" || state.get(r.source) !== "verified")) return `${place}: source is not a listed, verified source`;
    if (r.number !== null && ofPlain(r.number) === null) return `${place}: number is not a plain decimal`;
    if (r.kind === "calculation") {
      const bad = calculationRefusal(r, all);
      if (bad) return `${place}: ${bad}`;
    } else if ("formula" in r || "inputs" in r || "places" in r) return `${place}: only a calculation carries a formula`;
  }
  return pageRefusal(page, all, sources.map((s) => String(s.id)));
}

function calculationRefusal(r: Record<string, unknown>, all: Record<string, Record<string, unknown>>): string | null {
  const { formula, inputs, places } = r;
  if (typeof formula !== "string" || !isRec(inputs) || !Number.isInteger(places) || (places as number) < 0) return "a calculation without formula, inputs and places";
  if (typeof r.number !== "string") return "a calculation without a number";
  const values: Record<string, Rat> = {};
  for (const [name, id] of Object.entries(inputs)) {
    const input = typeof id === "string" ? all[id] : undefined;
    const value = input && input.state === "available" ? ofPlain(input.number) : null;
    if (value === null) return `input ${name} is not an available record with a number`;
    values[name] = value;
  }
  const result = evaluate(formula, values);
  if (result === null) return "the formula cannot be evaluated";
  // halfEven groups its integer part with commas; the server writes a number plain, so only the commas go.
  return halfEven(result, places as number).replace(/,/g, "") === r.number ? null : "the number does not recompute";
}

function pageRefusal(page: Record<string, unknown>, all: Record<string, unknown>, sourceIds: string[]): string | null {
  const known = (place: string, ids: string[]): string | null =>
    ids.every((id) => id in all) ? null : `${place}: a record id the reply does not carry`;
  const list = (place: string, ids: unknown): string | null =>
    isList(ids) ? known(place, ids) : `${place}: not a list of record ids`;
  const map = (place: string, ids: unknown): string | null =>
    isRec(ids) && isList(Object.values(ids)) ? known(place, Object.values(ids) as string[]) : `${place}: not a map of record ids`;
  const each = (place: string, items: unknown, check: (item: Record<string, unknown>) => string | null): string | null => {
    if (!Array.isArray(items)) return `${place}: not a list`;
    for (const item of items) {
      if (!isRec(item)) return `${place}: an entry that is not an object`;
      const bad = check(item);
      if (bad) return bad;
    }
    return null;
  };
  const { figure, case: c, uses: u } = page;
  if (!isRec(figure) || !isRec(c) || !isRec(u)) return "page: not the shape this version reads";
  const bad = map("page.figure.parts", figure.parts);
  if (bad) return bad;
  for (const id of Object.values(figure.parts as Record<string, string>)) {
    const r = all[id] as Record<string, unknown>;
    const n = r.state === "available" ? ofPlain(r.number) : null;
    if (r.state === "available" && (n === null || !lessThan(int(0), n))) return "page.figure.parts: an available part whose number is not positive";
  }
  const folds = isRec(c.folds) ? Object.entries(c.folds) : null;
  const shows = (row: Record<string, unknown>): string | null => !("show" in row) || (row.show === "quote" && row.figure === null
    && !("text" in row) && isRec(row.records) && Object.keys(row.records).length === 1) ? null
    : "page.details.rows.show: only \"quote\", on a row with no figure, no words of its own and one record";
  return each("page.details", page.details, (d) => each("page.details.rows", d.rows,
    (row) => map("page.details", row.records) ?? shows(row)))
    ?? each("page.case.rows", c.rows, (row) => list("page.case.rows", row.records))
    ?? each("page.case.timeline", c.timeline, (t) => list("page.case.timeline", t.records))
    ?? list("page.case.causes", c.causes)
    ?? (folds === null ? "page.case.folds: not a map of lists" : folds.map(([k, v]) => list(`page.case.folds.${k}`, v)).find((x) => x !== null) ?? null)
    ?? list("page.uses.records", u.records)
    ?? (isList(u.names) && Array.isArray(u.records) && u.names.length === u.records.length ? null
      : "page.uses.names: not one name for each use record")
    ?? (typeof u.figure === "string" ? null : "page.uses.figure: not a template")
    ?? (isRec(u.sum) ? map("page.uses.sum", u.sum.records) : "page.uses.sum: not an object")
    ?? list("page.uses.substitution", u.substitution)
    ?? demandRefusal(page.demand, all, u as { records: string[]; names: string[] }, sourceIds)
    ?? each("page.lower", page.lower, (l) => list("page.lower", l.records));
}

const same = (a: unknown, b: string[]): boolean => isList(a) && a.length === b.length && a.every((k) => b.includes(k)) ;
const exactKeys = (o: Record<string, unknown>, keys: string[]): boolean => same(Object.keys(o), keys);
const words = (v: unknown): boolean => typeof v === "string" && v !== "";

const PLATE_KEYS = ["use", "share", "drawing", "sentence", "backs", "after", "substitutes"];
const LEAD_KEYS = ["use", "share", "stamp", "heading", "drawing", "sentence", "backs", "after", "steps", "key", "substitutes", "closed"];
const OTHER_KEYS = ["use", "share", "stamp", "drawing", "sentence", "tag", "closed"];
const OPENED_KEYS = ["steps", "steps_intro", "marks", "key", "share", "substitutes", "reason"];
const DEMAND_KEYS = ["kicker", "title", "intro", "single_year", "legend", "illustration", "row_named", "tile", "sources", "lead",
  "others_heading", "others_order", "plates", "other", "closed", "closed_none", "labels", "notes", "opened", "substitutes_after",
  "no_substitute", "unchecked_step", "unchecked_plate", "not_shown_title", "not_shown_teaser", "not_shown", "caption"];
const DEMAND_WORDS = ["kicker", "title", "intro", "single_year", "legend", "illustration", "row_named", "others_heading", "others_order",
  "closed", "closed_none", "substitutes_after", "no_substitute", "unchecked_step", "unchecked_plate", "not_shown_title",
  "not_shown_teaser", "caption"];

/** The demand block: exact keys, only record ids the reply carries, a drawing the module names, a short name for every
 * source a cited record has, and the shares being the use records exactly, in order. */
function demandRefusal(d: unknown, all: Record<string, unknown>, u: { records: string[]; names: string[] }, sourceIds: string[]): string | null {
  const uses = u.records;
  const shape = "page.demand: not the shape this version reads";
  if (!isRec(d)) return shape;
  if (!exactKeys(d, DEMAND_KEYS)) return "page.demand: keys are not the ones this version reads";
  const { tile, sources, lead, plates, other, labels, notes, opened } = d;
  if (!DEMAND_WORDS.every((k) => words(d[k])) || !isList(d.not_shown) || !d.not_shown.every(words)) return shape;
  if (!isRec(tile) || !exactKeys(tile, ["head", "line", "labels", "out_of", "kind"]) || !isList(tile.labels)
    || !["head", "line", "out_of", "kind"].every((k) => words(tile[k])) || !tile.labels.every(words)) return `${shape} (tile)`;
  // The tile sets its four values (year, out of, source, kind) against the labels by position.
  if (tile.labels.length !== 4) return "page.demand.tile.labels: not the four labels the tile's rows take";
  if (!isRec(sources) || !Object.values(sources).every(words)) return "page.demand.sources: not a map of short names";
  if (!Object.keys(sources).every((k) => sourceIds.includes(k))) return "page.demand.sources: a source id the reply does not carry";
  if (!isRec(opened) || !exactKeys(opened, OPENED_KEYS) || !OPENED_KEYS.every((k) => words(opened[k]))) return `${shape} (opened)`;
  if (!isRec(lead) || !exactKeys(lead, LEAD_KEYS) || !Array.isArray(plates) || !plates.every(isRec) || !isRec(other)
    || !exactKeys(other, OTHER_KEYS)) return shape;
  if (!plates.every((p) => exactKeys(p, PLATE_KEYS))) return `${shape} (plates)`;
  if (!isRec(labels) || !isRec(notes) || !Object.values(labels).every(words) || !Object.values(notes).every(words)) return `${shape} (labels)`;
  if (!Array.isArray(lead.steps) || !lead.steps.every((s) => isRec(s) && exactKeys(s, ["label", "sentence", "passages"]) && words(s.label) && words(s.sentence))) return `${shape} (steps)`;
  if (!Array.isArray(lead.key) || !lead.key.every((k) => isRec(k) && exactKeys(k, ["mark", "line"])
    && (k.mark === "ruled" || k.mark === "ink") && words(k.line))) return `${shape} (key)`;
  // The shares are the use records, in USGS's order.
  const shares = [lead.share, ...plates.map((p) => p.share), other.share];
  if (shares.length !== uses.length || !shares.every((id, i) => id === uses[i])) return "page.demand: the plates are not the uses in USGS's order";
  const named = [lead.use, ...plates.map((p) => p.use), other.use];
  if (named.length !== u.names.length || !named.every((n, i) => n === u.names[i])) return "page.demand: the plates are not the uses in USGS's order";
  // Every record id the block names exists.
  const cited: string[] = [...shares as string[], ...Object.keys(labels), ...Object.keys(notes)];
  const lists: unknown[] = [lead.backs, lead.substitutes, ...(lead.steps as Record<string, unknown>[]).map((s) => s.passages),
    ...plates.flatMap((p) => [p.backs, p.substitutes])];
  for (const l of lists) {
    if (!isList(l)) return `${shape} (a list of record ids)`;
    cited.push(...l);
  }
  if (!cited.every((id) => Object.hasOwn(all, id))) return "page.demand: a record id the reply does not carry";
  // Every drawing is one the module names; every cited record's source has a short name.
  const drawings: unknown[] = [lead.drawing, ...plates.map((p) => p.drawing), other.drawing];
  if (!drawings.every((x) => (AL_DRAWING_IDS as readonly unknown[]).includes(x))) return "page.demand: a drawing the page does not know";
  for (const id of cited) {
    const source = (all[id] as Record<string, unknown>).source;
    if (typeof source === "string" && !Object.hasOwn(sources, source)) return "page.demand.sources: a cited record's source has no short name";
  }
  const textual = [lead.use, lead.stamp, lead.heading, lead.sentence, lead.after, lead.closed, other.use, other.stamp, other.sentence,
    other.tag, other.closed, ...plates.flatMap((p) => [p.use, p.sentence]), ...plates.map((p) => p.after).filter((x) => x !== null)];
  return textual.every(words) ? null : `${shape} (words)`;
}

/** A template's placeholders filled from records: a number with thousands separators in its integer part, else the
 * printed value; null when any record is withheld, missing, or has neither. */
export function figureText(template: string, keys: Record<string, string>, records: Record<string, AluminumRecord>): string | null {
  let failed = false;
  const text = template.replace(/\{(\w+)\}/g, (_, name: string) => {
    const record = records[keys[name]];
    if (!record || record.state !== "available") { failed = true; return ""; }
    if (typeof record.number === "string") {
      const [whole, ...rest] = record.number.replace(/^-/, "").split(".");
      return `${record.number.startsWith("-") ? "-" : ""}${[grouped(whole), ...rest].join(".")}`;
    }
    if (typeof record.value === "string" && record.value !== "") return record.value;
    failed = true;
    return "";
  });
  return failed ? null : text;
}

const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

/** GET /api/metals/aluminum: a 503 is "not-prepared"; a reply the reader refuses is an error naming the rule. */
export async function fetchAluminum(signal: AbortSignal): Promise<Loaded<AluminumView>> {
  let response: Response;
  try {
    response = await fetch("/api/metals/aluminum", { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = isRec(body) && typeof body.detail === "string" ? body.detail : `Unexpected response (${response.status}).`;
    return { state: response.status === 503 ? "not-prepared" : "error", message };
  }
  const refusal = aluminumRefusal(body);
  if (refusal) return { state: "error", message: `The reply was refused: ${refusal}.` };
  return { state: "ready", data: body as AluminumView };
}
