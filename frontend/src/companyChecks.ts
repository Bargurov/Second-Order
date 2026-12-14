// A company-research-0.4 reply's cross-checks (second_order/company_valero_view.checks), checked again here, and what a
// record's detail may show of them. The server sends facts.json's cross_checks only when they hold:
// - a pair as [a, b] when both records are available and agree in value (as exact decimals), unit, non_gaap and
//   reference;
// - a within_rounding item {published, formula, inputs, half_step} when every record it names is available and the
//   published figure lies within the range its inputs' printed rounding allows;
// - an item naming a withheld record as {"state": "withheld", "ids": [...]}, so a detail can say why.
// The reader refuses a reply whose checks break any of this, or name a record that is not in the reply. The rounding
// check is re-run as the package's checker runs it (research/valero/tools/check_facts.py, rounding_failure): every
// corner of the half steps, days from the published record's period, the published figure's places counted on its
// printed form without its parentheses. A refusal names its place and records, never a value.
import type { FigureRecord, Published } from "./companyResearch.ts";
import { evaluate, formulaNames, periodDays } from "./companyNumbers.ts";
import { add, equal, int, lessThan, make, ofPlain, sub, type Rat } from "./copperNumbers.ts";

export type Pair = [string, string];
export interface WithheldItem { state: "withheld"; ids: string[] }
export interface RoundingItem { published: string; formula: string; inputs: Record<string, string>;
  half_step: Record<string, string> }
export interface Checks { pairs: (Pair | WithheldItem)[]; within_rounding: (RoundingItem | WithheldItem)[] }

/** What a record's detail may show: a pair that holds, a rounding check re-run here, or why a check is withheld. */
export type CrossCheck =
  | { kind: "pair"; other: string }
  | { kind: "rounding"; item: RoundingItem; days: number | null }
  | { kind: "withheld"; check: "pair" | "rounding"; ids: string[]; withheld: { id: string; problem: string }[] };

type Loose = Record<string, unknown>;
const isRec = (value: unknown): value is Loose => typeof value === "object" && value !== null && !Array.isArray(value);
const sameKeys = (value: Loose, keys: string[]) => Object.keys(value).sort().join(" ") === [...keys].sort().join(" ");
const isFigure = (value: unknown): value is FigureRecord =>
  isRec(value) && (value.kind === "published" || value.kind === "computed");
const ROUNDING_FIELDS = ["published", "formula", "inputs", "half_step"];

/** The fields two records stating the same figure disagree on (value as exact decimals, unit, non_gaap, reference). */
export function pairDifference(left: FigureRecord, right: FigureRecord): string[] {
  const one = ofPlain(left.value);
  const other = ofPlain(right.value);
  const differ: string[] = [];
  if (one === null || other === null || !equal(one, other)) differ.push("value");
  if (left.unit !== right.unit) differ.push("unit");
  for (const field of ["non_gaap", "reference"] as const) {
    if (Boolean(left[field]) !== Boolean(right[field])) differ.push(field);
  }
  return differ;
}

/** Whether the published figure, read as the range its printed places allow, meets the formula's results at every
 * corner of the inputs' half steps, as the package's checker reads it (exact fractions here). */
export function roundingHolds(item: RoundingItem, records: Record<string, unknown>): boolean {
  const target = records[item.published];
  if (!isFigure(target) || target.kind !== "published" || target.state !== "available" || target.display === null) {
    return false;
  }
  const base: Record<string, Rat> = {};
  for (const [name, id] of Object.entries(item.inputs)) {
    const input = records[id];
    const value = isFigure(input) && input.state === "available" ? ofPlain(input.value) : null;
    if (value === null) return false;
    base[name] = value;
  }
  // As the checker: when the formula names days, they are the published record's own period, even over an input.
  if (formulaNames(item.formula)?.has("days")) {
    const days = periodDays(target.period);
    if (days === null) return false;
    base.days = int(days);
  }
  let corners = [base];
  for (const [name, text] of Object.entries(item.half_step)) {
    const step = ofPlain(text);
    if (step === null || !(name in base)) return false;
    corners = corners.flatMap((corner) => [{ ...corner, [name]: sub(corner[name], step) },
      { ...corner, [name]: add(corner[name], step) }]);
  }
  const results = corners.map((corner) => evaluate(item.formula, corner));
  const value = ofPlain(target.value);
  if (value === null || results.some((result) => result === null)) return false;
  // As the checker: the places are counted on the printed figure without its parentheses ("%" is not removed).
  const printed = target.display.replace(/^[()]+|[()]+$/g, "");
  const places = printed.includes(".") ? printed.split(".")[1].length : 0;
  const half = make(5n, 10n ** BigInt(places + 1));
  const sorted = (results as Rat[]).sort((a, b) => (lessThan(a, b) ? -1 : lessThan(b, a) ? 1 : 0));
  return !lessThan(sorted[sorted.length - 1], sub(value, half)) && !lessThan(add(value, half), sorted[0]);
}

function withheldRefusal(item: Loose, where: string, records: Record<string, unknown>, size: number | null):
  string | null {
  if (!sameKeys(item, ["state", "ids"]) || item.state !== "withheld" || !Array.isArray(item.ids)
    || item.ids.length < 2 || (size !== null && item.ids.length !== size)) return `${where}: not a withheld check`;
  if (!item.ids.every((id) => typeof id === "string" && isFigure(records[id]))) {
    return `${where}: names a record that is not in the reply`;
  }
  const withheld = item.ids.some((id) => (records[String(id)] as FigureRecord).state !== "available");
  return withheld ? null : `${where}: sent as withheld though every record it names is shown`;
}

function pairRefusal(item: unknown, where: string, records: Record<string, unknown>): string | null {
  if (isRec(item)) return withheldRefusal(item, where, records, 2);
  if (!Array.isArray(item) || item.length !== 2 || item[0] === item[1] || !item.every((id) => typeof id === "string")) {
    return `${where}: expected two different figure ids`;
  }
  const [left, right] = item.map((id) => records[id]);
  if (!isFigure(left) || !isFigure(right)) return `${where}: names a record that is not in the reply`;
  if (left.state !== "available" || right.state !== "available") {
    return `${where}: sent as holding though it names a withheld record`;
  }
  const differ = pairDifference(left, right);
  return differ.length === 0 ? null : `${where}: ${item[0]} and ${item[1]} state the same figure but differ in ${
    differ.join(", ")}; a cross-check is sent only when it holds`;
}

function roundingRefusal(item: unknown, where: string, records: Record<string, unknown>): string | null {
  if (isRec(item) && "state" in item) return withheldRefusal(item, where, records, null);
  if (!isRec(item) || !sameKeys(item, ROUNDING_FIELDS)) {
    return `${where}: expected published, formula, inputs and half_step`;
  }
  const { published, formula, inputs, half_step: steps } = item;
  if (typeof published !== "string" || !isRec(inputs) || Object.keys(inputs).length === 0 || !isRec(steps)
    || typeof formula !== "string") return `${where}: not a rounding check`;
  const ids = [published, ...Object.values(inputs)];
  if (!ids.every((id) => typeof id === "string" && isFigure(records[id]))) {
    return `${where}: names a record that is not in the reply`;
  }
  if ((records[published] as FigureRecord).kind !== "published") return `${where}.published: not a published figure`;
  const stepOk = (name: string, text: unknown) => name in inputs && ofPlain(text) !== null && !String(text).startsWith("-");
  if (!Object.entries(steps).every(([name, text]) => stepOk(name, text))) {
    return `${where}.half_step: expected a half step for named inputs`;
  }
  const names = formulaNames(formula);
  if (names === null || ![...names].every((name) => name in inputs || name === "days")) {
    return `${where}.formula: expected a formula over its inputs`;
  }
  if (ids.some((id) => (records[String(id)] as FigureRecord).state !== "available")) {
    return `${where}: sent as holding though it names a withheld record`;
  }
  return roundingHolds(item as unknown as RoundingItem, records) ? null : `${where}: ${published} lies outside the range `
    + "its inputs' printed rounding allows; a cross-check is sent only when it holds";
}

/** Why a reply's checks cannot be shown, naming the place; null when every check passes. */
export function checksRefusal(checks: unknown, records: Record<string, unknown>): string | null {
  if (!isRec(checks) || !sameKeys(checks, ["pairs", "within_rounding"]) || !Array.isArray(checks.pairs)
    || !Array.isArray(checks.within_rounding)) return "checks: expected pairs and within_rounding";
  for (const [at, item] of checks.pairs.entries()) {
    const problem = pairRefusal(item, `checks.pairs[${at}]`, records);
    if (problem) return problem;
  }
  for (const [at, item] of checks.within_rounding.entries()) {
    const problem = roundingRefusal(item, `checks.within_rounding[${at}]`, records);
    if (problem) return problem;
  }
  return null;
}

/** The withheld records an item names, with why each is withheld; null when one is not in the reply or none is
 * withheld (then the item says nothing: never a confirmation). */
function withheldOf(ids: string[], records: Record<string, unknown>): { id: string; problem: string }[] | null {
  if (!ids.every((id) => isFigure(records[id]))) return null;
  const found = ids.map((id) => records[id] as FigureRecord).filter((record) => record.state !== "available")
    .map((record) => ({ id: record.id, problem: record.problem ?? "Not shown." }));
  return found.length > 0 ? found : null;
}

/** A record's cross-checks for its detail: each pair it is in that holds (both available and agreeing), each rounding
 * check of the published figure it is, re-run here, and each check that names a withheld record, with the reason. */
export function crossChecks(reply: { records: Record<string, unknown>; checks: Checks }, id: string): CrossCheck[] {
  const { records, checks } = reply;
  const out: CrossCheck[] = [];
  for (const item of checks.pairs) {
    if (Array.isArray(item)) {
      if (!item.includes(id)) continue;
      const [left, right] = item.map((name) => records[name]);
      if (isFigure(left) && isFigure(right) && left.state === "available" && right.state === "available"
        && pairDifference(left, right).length === 0) out.push({ kind: "pair", other: item[0] === id ? item[1] : item[0] });
    } else if (item.ids.includes(id)) {
      const withheld = withheldOf(item.ids, records);
      if (withheld) out.push({ kind: "withheld", check: "pair", ids: item.ids, withheld });
    }
  }
  for (const item of checks.within_rounding) {
    if ("state" in item) {
      const withheld = item.ids[0] === id ? withheldOf(item.ids, records) : null;  // ids[0] is the published figure
      if (withheld) out.push({ kind: "withheld", check: "rounding", ids: item.ids, withheld });
    } else if (item.published === id && roundingHolds(item, records)) {
      const days = formulaNames(item.formula)?.has("days") ? periodDays((records[id] as Published).period) : null;
      out.push({ kind: "rounding", item, days });
    }
  }
  return out;
}
