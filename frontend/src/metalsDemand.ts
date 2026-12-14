// The copper "What drives demand" part of the metals reply (metals-demand-0.1, second_order/metals_demand.py). Every
// share, part, factor and excess is recomputed here from the stored kt strings in rows, subtotal and total (exact
// BigInt fractions, copperNumbers.ts), by the server's rules, and must equal what the server shows: exact rational
// arithmetic, one decimal ROUND_HALF_EVEN, a non-zero value that rounds to 0.0 shown as "under 0.1" whatever its sign.
// Every row's change from 2025, which the page writes exactly, must be an exact decimal here too, and the texts must hold
// exactly the keys of content/metals/demand.json (metals_demand_text.USE_KEYS), so the page never meets an unread key.
// Each refusal is "demand.<path>: <rule>"; the rule may name the recomputed figure, never the one received.
import { add, div, equal, exactPlaces, halfEven, int, lessThan, mul, ofPlain, sub, sum, type Rat } from "./copperNumbers.ts";
import { isRec, need, Refusal } from "./copperTools.ts";

export const DEMAND_ENGINE = "metals-demand-0.1";
export const UNDER = "under 0.1";
const SCENARIOS = ["cps", "steps", "hd"] as const;
const YEARS = ["2030", "2035", "2040", "2045", "2050"] as const;
const ROWS = ["Solar PV", "Wind", "Other low emissions power generation", "Electric vehicles", "Grid battery storage",
  "Electricity networks", "Hydrogen technologies"] as const;
const SUBTOTAL = "Total energy technologies", OTHER = "Other uses", TOTAL = "Total demand", LEAD = "Electric vehicles";
const USES = [...ROWS, OTHER];
const FIRST_ROW = 8;
const TEXT_USES = ["Electric vehicles", "Other uses", "Electricity networks", "Solar PV", "Wind"];
const STANDARD_TEXT = ["drawing", "sentence", "backing_line", "backs"];
const TEXT_KEYS: Readonly<Record<string, readonly string[]>> = {
  "Electric vehicles": [...STANDARD_TEXT, "key", "steps"],
  "Other uses": ["drawing", "lead", "explanation", "subtotal_clause", "after"],
  "Electricity networks": STANDARD_TEXT, "Solar PV": STANDARD_TEXT, Wind: STANDARD_TEXT,
};
const STEP_KEYS = ["label", "sentence", "backs"];
const KEY_LINES = 4, STEPS = 3;
const PASSAGE_STATES = ["verified", "changed", "missing", "not_found", "unavailable"];
const PASSAGE_KEYS = ["id", "source", "title", "publisher", "edition", "edition_date", "page", "paragraph", "label",
  "note", "quote", "state", "problem"];

export interface DemandRecord {
  label: string; row: number; base: string; columns: Record<string, Record<string, string>>;
}
export interface ColumnFigures {
  rise: string; factor: string | null; parts: Record<string, string> | null; falls: string[]; excess: string;
}
export interface DemandPassage {
  id: string; source: string; title: string | null; publisher: string | null; edition: string | null;
  edition_date: string | null; page: number; paragraph: number; label: string | null; note: string | null;
  quote: string | null; state: string; problem: string | null;
}
export interface CopperDemand {
  figures: {
    mineral: "copper"; unit: "kt"; base_year: "2025";
    rows: DemandRecord[]; subtotal: DemandRecord; total: DemandRecord;
    shares: Record<string, string>; columns: Record<string, Record<string, ColumnFigures>>; base_excess: string;
    range: Record<string, Record<string, { low: [string, string]; high: [string, string] }>>;
    arrows: Record<string, "up" | "down" | "mixed">; order: string[]; smaller: string[];
    checks: { seven_rows: boolean; adds_up: boolean };
  };
  text: Record<string, Record<string, unknown>>;
  passages: Record<string, DemandPassage>;
}
export interface DemandPart {
  engine: string; state: "available" | "withheld"; problem: string | null; copper: CopperDemand | null;
}

const rec = (value: unknown, where: string): Record<string, unknown> => {
  need(isRec(value), where, "is not an object");
  return value as Record<string, unknown>;
};
const keys = (value: Record<string, unknown>, expected: readonly string[], where: string) =>
  need(Object.keys(value).length === expected.length && expected.every((key) => key in value), where,
    `must hold exactly ${expected.join(", ")}`);
const plain = (value: unknown, where: string): Rat => {
  const out = ofPlain(value);
  need(out !== null, where, "is not a plain decimal");
  return out as Rat;
};
const sameList = (a: unknown, b: readonly string[]) =>
  Array.isArray(a) && a.length === b.length && a.every((item, at) => item === b[at]);
const percentOf = (part: Rat, whole: Rat) => mul(div(part, whole), int(100));

/** One decimal, half even, never grouped; "under 0.1" for a non-zero value that rounds to 0.0 (_tenth). */
export function tenth(value: Rat): string {
  const shown = halfEven(value, 1).replace(/,/g, "");
  if (shown === "0.0" || shown === "-0.0") return value.n === 0n ? "0.0" : UNDER;
  return shown;
}
/** An exact value as the server writes it: shortest decimal, no exponent, no trailing zeros (_plain). A value that needs
 * more than 12 decimals is refused at `where`. */
function plainText(value: Rat, where = "demand", rule = "a rise is not an exact decimal"): string {
  const places = exactPlaces(value, 12);
  need(places !== null, where, rule);
  const text = halfEven(value, places as number).replace(/,/g, "");
  return text === "-0" ? "0" : text;
}

/** A row's change between two stored kt figures, exact, written as the server writes a rise ("969", "-237.5", "0"). */
export function changeOf(base: string, end: string): string {
  const b = ofPlain(base), e = ofPlain(end);
  if (b === null || e === null) throw new Refusal("demand: not plain figures");
  return plainText(sub(e, b));
}

/** The sign of the rows' excess over the printed total (-1, 0 or 1), taken from the stored figures, never from the
 * shown excess (which reads "under 0.1" whatever its sign): for 2025 without a column, else for the chosen column. */
export function excessSign(f: CopperDemand["figures"], column?: { scenario: string; year: string }): -1 | 0 | 1 {
  const at = (record: DemandRecord): Rat => {
    const value = ofPlain(column === undefined ? record.base : record.columns[column.scenario][column.year]);
    if (value === null) throw new Refusal("demand: not plain figures");
    return value;
  };
  const excess = sub(sum(f.rows.map(at)), at(f.total));
  return excess.n === 0n ? 0 : excess.n < 0n ? -1 : 1;
}

/** The two bars of the opened rise: widths of the upper bar, and the use as shares of the base and of the rise. */
export function twoTotals(base: string, rise: string, use: string, change: string):
  { solid: string; end: string; useOfBase: string; changeOfRise: string | null; factor: string | null } {
  const b = ofPlain(base), r = ofPlain(rise), u = ofPlain(use), c = ofPlain(change);
  if (b === null || r === null || u === null || c === null || b.n <= 0n) throw new Refusal("demand: not plain figures");
  const useOfBase = tenth(percentOf(u, b));
  if (r.n <= 0n) return { solid: "100.00", end: "0.00", useOfBase, changeOfRise: null, factor: null };
  const whole = add(b, r);
  return {
    solid: halfEven(percentOf(b, whole), 2).replace(/,/g, ""), end: halfEven(percentOf(r, whole), 2).replace(/,/g, ""),
    useOfBase, changeOfRise: tenth(percentOf(c, r)), factor: tenth(div(whole, r)),
  };
}

function checkRecord(value: unknown, where: string, label: string, row: number): Record<string, Record<string, Rat>> & { base: Rat } {
  const item = rec(value, where);
  keys(item, ["label", "row", "base", "columns"], where);
  need(item.label === label, `${where}.label`, `expected ${label}`);
  need(item.row === row, `${where}.row`, `expected ${row}`);
  const columns = rec(item.columns, `${where}.columns`);
  keys(columns, SCENARIOS, `${where}.columns`);
  const out: Record<string, Record<string, Rat>> = {};
  for (const scenario of SCENARIOS) {
    const years = rec(columns[scenario], `${where}.columns.${scenario}`);
    keys(years, YEARS, `${where}.columns.${scenario}`);
    out[scenario] = {};
    for (const year of YEARS) out[scenario][year] = plain(years[year], `${where}.columns.${scenario}.${year}`);
  }
  return Object.assign(out, { base: plain(item.base, `${where}.base`) });
}

function checkFigures(value: unknown, where: string) {
  const f = rec(value, where);
  keys(f, ["mineral", "unit", "base_year", "rows", "subtotal", "total", "shares", "columns", "base_excess", "range",
    "arrows", "order", "smaller", "checks"], where);
  need(f.mineral === "copper", `${where}.mineral`, "expected copper");
  need(f.unit === "kt", `${where}.unit`, "expected kt");
  need(f.base_year === "2025", `${where}.base_year`, "expected 2025");
  need(Array.isArray(f.rows) && f.rows.length === USES.length, `${where}.rows`, "expected the eight rows");
  const rows = (f.rows as unknown[]).map((item, at) =>
    checkRecord(item, `${where}.rows[${at}]`, USES[at], at < ROWS.length ? FIRST_ROW + at : FIRST_ROW + at + 1));
  const subtotal = checkRecord(f.subtotal, `${where}.subtotal`, SUBTOTAL, FIRST_ROW + ROWS.length);
  const total = checkRecord(f.total, `${where}.total`, TOTAL, FIRST_ROW + ROWS.length + 2);
  need(total.base.n > 0n, `${where}.total.base`, "the 2025 total must be positive");
  const base = total.base;
  const baseOf = (label: string) => rows[USES.indexOf(label)].base;
  const cell = (label: string, scenario: string, year: string) => rows[USES.indexOf(label)][scenario][year];
  const records: [Record<string, Record<string, Rat>> & { base: Rat }, string][] = [
    ...rows.map((record, at): [typeof record, string] => [record, `${where}.rows[${at}]`]),
    [subtotal, `${where}.subtotal`], [total, `${where}.total`]];

  const shares = rec(f.shares, `${where}.shares`);
  keys(shares, USES, `${where}.shares`);
  for (const label of USES) {
    const expected = tenth(percentOf(baseOf(label), base));
    need(shares[label] === expected, `${where}.shares.${label}`, `expected ${expected}`);
  }

  const columns = rec(f.columns, `${where}.columns`);
  keys(columns, SCENARIOS, `${where}.columns`);
  for (const scenario of SCENARIOS) {
    const byYear = rec(columns[scenario], `${where}.columns.${scenario}`);
    keys(byYear, YEARS, `${where}.columns.${scenario}`);
    for (const year of YEARS) {
      const at = `${where}.columns.${scenario}.${year}`;
      const entry = rec(byYear[year], at);
      keys(entry, ["rise", "factor", "parts", "falls", "excess"], at);
      // Every record's change from 2025 is written exactly on the page (changeOf), so it must be exact here; the
      // total's change is the rise.
      for (const [record, place] of records) {
        plainText(sub(record[scenario][year], record.base), `${place}.columns.${scenario}.${year}`,
          "its change from 2025 is not an exact decimal of 12 places or fewer");
      }
      const rise = sub(total[scenario][year], base);
      need(entry.rise === plainText(rise), `${at}.rise`, `expected ${plainText(rise)}`);
      const falls = USES.filter((label) => lessThan(cell(label, scenario, year), baseOf(label)));
      need(sameList(entry.falls, falls), `${at}.falls`, `expected ${falls.length ? falls.join(", ") : "none"}`);
      const excess = sub(sum(USES.map((label) => cell(label, scenario, year))), total[scenario][year]);
      const shownExcess = excess.n === 0n ? "0.0" : tenth(excess);
      need(entry.excess === shownExcess, `${at}.excess`, `expected ${shownExcess}`);
      if (rise.n > 0n) {
        const factor = tenth(div(add(base, rise), rise));
        need(entry.factor === factor, `${at}.factor`, `expected ${factor}`);
        const parts = rec(entry.parts, `${at}.parts`);
        keys(parts, USES, `${at}.parts`);
        for (const label of USES) {
          const expected = tenth(percentOf(sub(cell(label, scenario, year), baseOf(label)), rise));
          need(parts[label] === expected, `${at}.parts.${label}`, `expected ${expected}`);
        }
      } else {
        need(entry.factor === null, `${at}.factor`, "expected none, the total does not rise");
        need(entry.parts === null, `${at}.parts`, "expected none, the total does not rise");
      }
    }
  }

  const baseExcess = sub(sum(USES.map(baseOf)), base);
  const shownBase = baseExcess.n === 0n ? "0.0" : tenth(baseExcess);
  need(f.base_excess === shownBase, `${where}.base_excess`, `expected ${shownBase}`);

  const range = rec(f.range, `${where}.range`);
  keys(range, USES, `${where}.range`);
  const arrows = rec(f.arrows, `${where}.arrows`);
  keys(arrows, USES, `${where}.arrows`);
  for (const label of USES) {
    const byYear = rec(range[label], `${where}.range.${label}`);
    keys(byYear, YEARS, `${where}.range.${label}`);
    for (const year of YEARS) {
      const at = `${where}.range.${label}.${year}`;
      const entry = rec(byYear[year], at);
      keys(entry, ["low", "high"], at);
      const values = SCENARIOS.map((scenario) => cell(label, scenario, year));
      const extreme = (side: "low" | "high") => values.reduce((best, now) =>
        (side === "low" ? lessThan(now, best) : lessThan(best, now)) ? now : best);
      for (const side of ["low", "high"] as const) {
        const want = extreme(side);
        const held = SCENARIOS.filter((scenario) => equal(cell(label, scenario, year), want));
        const pair = entry[side];
        need(Array.isArray(pair) && pair.length === 2 && held.includes(pair[0]), `${at}.${side}`,
          `expected the scenario holding the ${side} value`);
        const stored = (rows[USES.indexOf(label)] as unknown as Record<string, Record<string, Rat>>)[(pair as string[])[0]][year];
        need(equal(plain((pair as string[])[1], `${at}.${side}`), stored) && equal(stored, want), `${at}.${side}`,
          `expected the ${side} value of the three scenarios`);
      }
    }
    const every = SCENARIOS.flatMap((scenario) => YEARS.map((year) => cell(label, scenario, year)));
    const expected = every.every((x) => lessThan(baseOf(label), x)) ? "up"
      : every.every((x) => lessThan(x, baseOf(label))) ? "down" : "mixed";
    need(arrows[label] === expected, `${where}.arrows.${label}`, `expected ${expected}`);
  }

  // The order rule: main uses are a 2025 share of 1% or more, or a Stated Policies 2030 part of 5% or more.
  const riseSteps = sub(total.steps["2030"], base);
  const byShare = (labels: string[]) => labels.map((label, at) => ({ label, at }))
    .sort((a, b) => (lessThan(baseOf(b.label), baseOf(a.label)) ? -1 : lessThan(baseOf(a.label), baseOf(b.label)) ? 1 : a.at - b.at))
    .map((item) => item.label);
  const main = USES.filter((label) => label === LEAD || label === OTHER
    || !lessThan(percentOf(baseOf(label), base), int(1))
    || (riseSteps.n > 0n && !lessThan(percentOf(sub(cell(label, "steps", "2030"), baseOf(label)), riseSteps), int(5))));
  const order = [LEAD, OTHER, ...byShare(main.filter((label) => label !== LEAD && label !== OTHER))];
  const smaller = byShare(USES.filter((label) => !main.includes(label)));
  need(sameList(f.order, order), `${where}.order`, `expected ${order.join(", ")}`);
  need(sameList(f.smaller, smaller), `${where}.smaller`, `expected ${smaller.join(", ")}`);

  const checks = rec(f.checks, `${where}.checks`);
  keys(checks, ["seven_rows", "adds_up"], `${where}.checks`);
  need(checks.seven_rows === true, `${where}.checks.seven_rows`, "expected true");
  const adds = equal(add(subtotal.base, baseOf(OTHER)), base);
  need(checks.adds_up === adds, `${where}.checks.adds_up`, `expected ${adds}`);
}

function checkPassages(value: unknown, where: string) {
  const passages = rec(value, where);
  for (const [id, item] of Object.entries(passages)) {
    const at = `${where}.${id}`;
    const entry = rec(item, at);
    keys(entry, PASSAGE_KEYS, at);
    need(entry.id === id, `${at}.id`, "does not name its entry");
    for (const key of ["source"]) need(typeof entry[key] === "string", `${at}.${key}`, "is not text");
    for (const key of ["title", "publisher", "edition", "edition_date", "label", "note", "quote", "problem"])
      need(entry[key] === null || typeof entry[key] === "string", `${at}.${key}`, "is neither text nor empty");
    for (const key of ["page", "paragraph"]) need(Number.isInteger(entry[key]), `${at}.${key}`, "is not a whole number");
    need(PASSAGE_STATES.includes(entry.state as string), `${at}.state`, "is not one of the five states");
    need(entry.state === "verified" || entry.quote === null, `${at}.quote`, "is shown only for a verified passage");
  }
}

/** The texts: exactly the five uses of the content file, each with exactly its keys; texts are strings, `backs` name
 * passages the reply holds, the key has four lines and the steps are three, each with exactly its keys. */
function checkText(value: unknown, passages: Record<string, unknown>, where: string) {
  const text = rec(value, where);
  keys(text, TEXT_USES, where);
  const words = (item: unknown, at: string) => need(typeof item === "string", at, "is not text");
  const backs = (item: unknown, at: string) => need(Array.isArray(item) && item.length > 0 &&
    item.every((id) => typeof id === "string" && Object.hasOwn(passages, id)), at, "does not name passages in the reply");
  for (const use of TEXT_USES) {
    const at = `${where}.${use}`;
    const entry = rec(text[use], at);
    keys(entry, TEXT_KEYS[use], at);
    for (const key of TEXT_KEYS[use]) {
      if (key === "backs") backs(entry.backs, `${at}.backs`);
      else if (key === "key") {
        need(Array.isArray(entry.key) && entry.key.length === KEY_LINES && entry.key.every((line) => typeof line === "string"),
          `${at}.key`, "is not four lines of text");
      } else if (key === "steps") {
        need(Array.isArray(entry.steps) && entry.steps.length === STEPS, `${at}.steps`, "are not three");
        (entry.steps as unknown[]).forEach((item, number) => {
          const place = `${at}.steps[${number}]`;
          const step = rec(item, place);
          keys(step, STEP_KEYS, place);
          words(step.label, `${place}.label`);
          words(step.sentence, `${place}.sentence`);
          backs(step.backs, `${place}.backs`);
        });
      } else words(entry[key], `${at}.${key}`);
    }
  }
}

/** The first rule the demand part breaks as "demand.<path>: <rule>", or null when it reads. */
export function demandRefusal(part: unknown): string | null {
  try {
    const demand = rec(part, "demand");
    keys(demand, ["engine", "state", "problem", "copper"], "demand");
    need(demand.engine === DEMAND_ENGINE, "demand.engine", `expected ${DEMAND_ENGINE}`);
    need(demand.state === "available" || demand.state === "withheld", "demand.state", "is neither available nor withheld");
    if (demand.state === "withheld") {
      need(typeof demand.problem === "string" && demand.problem !== "", "demand.problem", "needs a reason");
      need(demand.copper === null, "demand.copper", "a withheld part holds no figures");
      return null;
    }
    need(demand.problem === null, "demand.problem", "must be empty when available");
    const copper = rec(demand.copper, "demand.copper");
    keys(copper, ["figures", "text", "passages"], "demand.copper");
    checkFigures(copper.figures, "demand.copper.figures");
    checkPassages(copper.passages, "demand.copper.passages");
    checkText(copper.text, copper.passages as Record<string, unknown>, "demand.copper.text");
    return null;
  } catch (error) {
    if (error instanceof Refusal) return error.message;
    throw error;
  }
}
