// thesis-view-0.2 (second_order/thesis_chain_view.py): a thesis-0.2 version's own parts, read fail-closed by the same
// rules as every other part of the reply (thesis.ts passes its checks in as a kit, so this module imports none of its
// code). The supply chain table has exactly 25 cells, stage by stage; a covered or partial cell is an element (its
// state follows from its sources, its content is shown only when available; a partial cell also says what is missing,
// always) and a cell that is not covered shows its reason and nothing else. Two readings, a together statement, dated
// observations, the line saying how far they reach and the contrasts of references are elements too. A reference is
// served as written: a note only beside a recorded check of the original, and a source not used carries its reason
// alone; the observations name the links shown apart from them. Each refusal names its place and rule, never a value.
import type { ElementCheck, Figure, Passage, Statement, ThesisView } from "./thesis.ts";

export const CHAIN_THESIS_VERSION = "thesis-0.2";
export const CHAIN_VIEW_VERSION = "thesis-view-0.2";
export const CHAIN_KEYS = ["chain", "readings", "observations", "references"] as const;
export const STAGES = ["mining", "concentrate", "smelting-refining", "semis", "end-use"] as const;
export const QUESTIONS = ["quantity", "price", "control", "rigidity", "inventories"] as const;
export const TOPICS = ["supply-rigidity", "scarcity-rent", "shutdown-conditions"] as const;
export const USES = ["link", "not_used"] as const;
export const COVERAGES = ["covered", "partial", "not_covered"] as const;
const TOGETHER_ID = "readings-together";
const THROUGH_ID = "observations-through";
const SHA = /^[0-9a-f]{64}$/;
const YEAR = /^\d{4}$/;

export type Stage = (typeof STAGES)[number];
export type Question = (typeof QUESTIONS)[number];
export type Topic = (typeof TOPICS)[number];
export type Coverage = (typeof COVERAGES)[number];
export interface OpenCell { id: string; stage: Stage; question: Question; coverage: "not_covered"; reason: string;
  missing: null }
/** A covered or partial cell: an element. A partial cell's scope says what was measured; `missing` what is not. */
export interface CoveredCell extends ElementCheck { id: string; stage: Stage; question: Question;
  coverage: "covered" | "partial"; reason: null; missing: string | null; statement: Statement | null;
  period: string | null; scope: string | null }
export type ChainCell = OpenCell | CoveredCell;
export interface ChainReading extends ElementCheck { id: string; title: string | null;
  logic: { topic: Topic; text: string }[]; weakened_by: { text: string; refs: string[] }[];
  statement: Statement | null }
export interface ChainStatement extends ElementCheck { id: string; statement: Statement | null }
export interface Observation extends ElementCheck { id: string; as_of: string | null; statement: Statement | null }
export interface Reference { id: string; use: (typeof USES)[number]; publisher: string; title: string; url: string;
  published_on: string | null; cells: string[]; scope: string; reason: string; years: string[]; note: string | null;
  checked: { on: string; what: string; sha256: string } | null; contrast: ChainStatement | null }
export interface ChainParts {
  chain: { plain: string; stages: { id: Stage; label: string }[]; questions: { id: Question; label: string }[];
    coverage_labels: Record<Coverage, string>; use_labels: Record<(typeof USES)[number], string>;
    cells: ChainCell[] };
  readings: { plain: string; logic_label: string; topics: Record<Topic, string>; items: ChainReading[];
    together: ChainStatement };
  observations: { plain: string; items: Observation[]; through: ChainStatement; separate: string[] };
  references: Reference[];
}

/** The three counts, taken from the cells themselves (the reader has already held them to 25, one coverage each). */
export function coverageCounts(cells: readonly { coverage: Coverage }[]): Record<Coverage, number> {
  const counts = { covered: 0, partial: 0, not_covered: 0 };
  for (const cell of cells) counts[cell.coverage] += 1;
  return counts;
}

/** The covered and partial cells whose evidence is not verified on this read (a source missing or changed): their
 * coverage is what the version states; whether it checks out is this read's own result, counted apart. */
export function unverifiedCounts(cells: readonly ChainCell[]): Record<"covered" | "partial", number> {
  const counts = { covered: 0, partial: 0 };
  for (const cell of cells) if (cell.coverage !== "not_covered" && cell.state !== "available") counts[cell.coverage] += 1;
  return counts;
}

type Rec = Record<string, unknown>;
type Shown = (Figure | Passage)[];
interface Shape { frame: readonly string[]; content: readonly string[] }
/** The reader's own checks, bound to the reply being read (thesis.ts). */
export interface Kit {
  need(ok: unknown, where: string, rule: string): asserts ok;
  rec(value: unknown, keys: readonly string[], where: string): Rec;
  text(value: unknown, where: string): string;
  oneOf<T extends string>(value: unknown, options: readonly T[], where: string): T;
  list(value: unknown, where: string, minimum?: number): unknown[];
  names(value: unknown, where: string, minimum?: number): string[];
  day(value: unknown, where: string): string;
  https(value: unknown): boolean;
  statement(value: unknown, where: string): Shown;
  element(value: unknown, section: string, index: number | null, shape: Shape,
          frame: (e: Rec, where: string, shown: boolean) => void, content: (e: Rec, where: string) => Shown): Rec;
  ownId(e: Rec, where: string): string;
  caption(value: unknown, shown: boolean, where: string): void;
  claims: Set<string>;  // The reply's reasons and risks.
}

const SHAPES = {
  cell: { frame: ["id", "stage", "question", "coverage", "reason", "missing"], content: ["statement", "period", "scope"] },
  reading: { frame: ["id", "title", "logic", "weakened_by"], content: ["statement"] },
  statement: { frame: ["id"], content: ["statement"] },
  observation: { frame: ["id"], content: ["as_of", "statement"] },
};

export const cellId = (stage: string, question: string) => `cell-${stage}-${question}`;

/** A statement of one of `statuses`: what it cites, in order (the kit checks the rest). */
function said(k: Kit, value: unknown, where: string, statuses: readonly string[]): Shown {
  const status = k.rec(value, ["status", "text", "cites", "figures", "passages"], where).status;
  k.need(typeof status === "string" && statuses.includes(status), `${where}.status`,
    `expected one of ${statuses.join(", ")}`);
  return k.statement(value, where);
}
/** An id-and-statement element (readings-together, reference-<id>). */
function statementElement(k: Kit, value: unknown, section: string, id: string, statuses: readonly string[]): Rec {
  return k.element(value, section, null, SHAPES.statement, (e, where) => {
    k.need(e.id === id, `${where}.id`, `expected "${id}"`);
    k.ownId(e, where);
  }, (e, where) => said(k, e.statement, `${where}.statement`, statuses));
}
function labelled(k: Kit, value: unknown, ids: readonly string[], where: string): void {
  const items = k.list(value, where);
  k.need(items.length === ids.length, where, `expected ${ids.length} entries`);
  items.forEach((item, i) => {
    const entry = k.rec(item, ["id", "label"], `${where}[${i}]`);
    k.need(entry.id === ids[i], `${where}[${i}].id`, `expected "${ids[i]}"`);
    k.text(entry.label, `${where}[${i}].label`);
  });
}

function cells(k: Kit, chain: Rec): Rec[] {
  const values = k.list(chain.cells, "chain.cells");
  k.need(values.length === 25, "chain.cells", "expected 25 cells");
  const covered: Rec[] = [];
  STAGES.flatMap((stage) => QUESTIONS.map((question) => [stage, question] as const)).forEach(([stage, question], i) => {
    const value = values[i];
    const id = cellId(stage, question);
    const placed = (e: Rec, where: string) => {
      k.need(e.id === id && e.stage === stage && e.question === question, where,
        "is not the cell of its place: 25 cells, stage by stage");
      k.ownId(e, where);
    };
    if ((value as Rec | null)?.coverage === "not_covered") {
      const cell = k.rec(value, SHAPES.cell.frame, `chain.cells[${i}]`);
      placed(cell, `chain.cells[${id}]`);
      k.text(cell.reason, `chain.cells[${id}].reason`);
      k.need(cell.missing === null, `chain.cells[${id}].missing`, "a cell that is not covered shows its reason only");
      return;
    }
    covered.push(k.element(value, "chain.cells", i, SHAPES.cell, (e, where) => {
      placed(e, where);
      const partial = e.coverage === "partial";
      k.need((partial || e.coverage === "covered") && e.reason === null && (partial || e.missing === null), where,
        "a covered cell gives no reason and misses nothing; a partial cell gives no reason");
      if (partial) k.text(e.missing, `${where}.missing`);  // Frame: shown even while the cell is withheld.
    }, (e, where) => {
      k.text(e.period, `${where}.period`);
      k.text(e.scope, `${where}.scope`);
      return said(k, e.statement, `${where}.statement`, ["stated", "interpretation"]);
    }));
  });
  return covered;
}

function readings(k: Kit, v: Rec): Rec[] {
  const r = k.rec(v.readings, ["plain", "logic_label", "topics", "items", "together"], "readings");
  k.text(r.plain, "readings.plain");
  k.text(r.logic_label, "readings.logic_label");
  const topics = k.rec(r.topics, TOPICS, "readings.topics");
  TOPICS.forEach((topic) => k.text(topics[topic], `readings.topics.${topic}`));
  const named = new Set([...k.claims, ...k.list(v.conditions, "conditions").map((item) => (item as Rec).id)]);
  const seen = new Set<string>();
  const items = k.list(r.items, "readings.items");
  k.need(items.length === 2, "readings.items", "expected two readings, side by side");
  const shown = items.map((value, index) => k.element(value, "readings.items", index, SHAPES.reading, (e, where, open) => {
    k.ownId(e, where);
    k.caption(e.title, open, `${where}.title`);
    const own = k.list(e.logic, `${where}.logic`, 1).map((item, i) => {
      const logic = k.rec(item, ["topic", "text"], `${where}.logic[${i}]`);
      k.text(logic.text, `${where}.logic[${i}].text`);
      return k.oneOf(logic.topic, TOPICS, `${where}.logic[${i}].topic`);
    });
    k.need(new Set(own).size === own.length, `${where}.logic`, "names one topic twice");
    own.forEach((topic) => seen.add(topic));
    k.list(e.weakened_by, `${where}.weakened_by`, 1).forEach((item, i) => {
      const weakener = k.rec(item, ["text", "refs"], `${where}.weakened_by[${i}]`);
      k.text(weakener.text, `${where}.weakened_by[${i}].text`);
      k.need(k.names(weakener.refs, `${where}.weakened_by[${i}].refs`).every((ref) => named.has(ref)),
        `${where}.weakened_by[${i}].refs`, "expected ids of this version's reasons, risks or conditions");
    });
  }, (e, where) => said(k, e.statement, `${where}.statement`, ["interpretation"])));
  k.need(TOPICS.every((topic) => seen.has(topic)), "readings.items", "the economic logic leaves out a topic");
  return [...shown, statementElement(k, r.together, "readings.together", TOGETHER_ID, ["interpretation"])];
}

function observations(k: Kit, v: Rec): Rec[] {
  const o = k.rec(v.observations, ["plain", "items", "through", "separate"], "observations");
  k.text(o.plain, "observations.plain");
  const items = k.list(o.items, "observations.items", 1).map((value, index) => k.element(value, "observations.items",
    index, SHAPES.observation, (e, where) => { k.ownId(e, where); }, (e, where) => {
      k.text(e.as_of, `${where}.as_of`);
      return said(k, e.statement, `${where}.statement`, ["stated"]);
    }));
  // The links shown apart: distinct ids of references used as links (read from the raw list; references() checks it).
  const links = new Set((Array.isArray(v.references) ? v.references : [])
    .filter((item) => (item as Rec | null)?.use === "link").map((item) => (item as Rec).id));
  const separate = k.names(o.separate, "observations.separate");
  k.need(separate.every((id) => links.has(id)) && new Set(separate).size === separate.length, "observations.separate",
    "expected distinct ids of this version's references used as links");
  return [...items, statementElement(k, o.through, "observations.through", THROUGH_ID, ["interpretation"])];
}

function references(k: Kit, v: Rec): Rec[] {
  const keys = new Set(STAGES.flatMap((stage) => QUESTIONS.map((question) => `${stage}.${question}`)));
  const contrasts: Rec[] = [];
  k.list(v.references, "references").forEach((value, index) => {
    const item = k.rec(value, ["id", "use", "publisher", "title", "url", "published_on", "cells", "scope", "reason",
      "years", "note", "checked", "contrast"], `references[${index}]`);
    const id = k.text(item.id, `references[${index}].id`);
    const where = `references[${id}]`;
    const use = k.oneOf(item.use, USES, `${where}.use`);
    for (const key of ["publisher", "title", "scope", "reason"]) k.text(item[key], `${where}.${key}`);
    k.need(k.https(item.url), `${where}.url`, "expected an https address without credentials or a port");
    if (item.published_on !== null) k.day(item.published_on, `${where}.published_on`);
    k.need(k.names(item.cells, `${where}.cells`, 1).every((cell) => keys.has(cell)), `${where}.cells`,
      "expected cells written stage.question");
    k.need(k.names(item.years, `${where}.years`).every((year) => YEAR.test(year)), `${where}.years`,
      "expected four-digit years");
    if (item.checked !== null) {
      const checked = k.rec(item.checked, ["on", "what", "sha256"], `${where}.checked`);
      k.day(checked.on, `${where}.checked.on`);
      k.text(checked.what, `${where}.checked.what`);
      k.need(typeof checked.sha256 === "string" && SHA.test(checked.sha256), `${where}.checked.sha256`,
        "expected a SHA-256");
    }
    if (item.note !== null) k.text(item.note, `${where}.note`);
    k.need(item.note === null || (use === "link" && item.checked !== null), `${where}.note`,
      "a note needs a link whose original was checked");
    k.need(use === "link" || (item.checked === null && item.contrast === null), where,
      "a source not used carries its reason only");
    if (item.contrast !== null) {
      contrasts.push(statementElement(k, item.contrast, `${where}.contrast`, `reference-${id}`,
        ["stated", "interpretation"]));
    }
  });
  return contrasts;
}

/** Check a thesis-view-0.2 reply's own parts; returns their elements in reply order, for the counts. */
export function checkChain(v: Rec, k: Kit): Rec[] {
  const chain = k.rec(v.chain, ["plain", "stages", "questions", "coverage_labels", "use_labels", "cells"], "chain");
  k.text(chain.plain, "chain.plain");
  labelled(k, chain.stages, STAGES, "chain.stages");
  labelled(k, chain.questions, QUESTIONS, "chain.questions");
  for (const [key, ids] of [["coverage_labels", COVERAGES], ["use_labels", USES]] as const) {
    const labels = k.rec(chain[key], ids, `chain.${key}`);
    ids.forEach((id) => k.text(labels[id], `chain.${key}.${id}`));
  }
  return [...cells(k, chain), ...readings(k, v), ...observations(k, v), ...references(k, v)];
}

/** A thesis-0.2 reply's own parts, or null for a thesis-0.1 reply. */
export const chainOf = (view: ThesisView): ChainParts | null =>
  view.thesis_version === CHAIN_THESIS_VERSION ? view as unknown as ChainParts : null;

/** Its parts' elements in reply order (none for thesis-0.1), as the counts tally them. */
export function chainElements(view: ThesisView): ElementCheck[] {
  const parts = chainOf(view);
  if (parts === null) return [];
  return [...parts.chain.cells.filter((cell): cell is CoveredCell => cell.coverage !== "not_covered"),
    ...parts.readings.items, parts.readings.together, ...parts.observations.items, parts.observations.through,
    ...parts.references.flatMap((item) => (item.contrast ? [item.contrast] : []))];
}
