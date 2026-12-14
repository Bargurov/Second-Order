// Exact numbers for the company pages' reader (companyResearch.ts and the company-research-0.4 modules), as the
// server's company_numbers.py: printed figures read as fractions, formulas evaluated exactly, the days of a period from
// its own dates, and the digits a page text may hold. Pure functions: they refuse nothing themselves; the reader turns
// a null into a refusal with its place. companyResearch.ts re-exports what the FCX page has always imported from it.
import type { FigureRecord } from "./companyResearch.ts";
import { add, div, int, mul, neg, ofPlain, sub, type Rat } from "./copperNumbers.ts";

const PRINTED = /^(?:\d{1,3}(?:,\d{3})*|\d+)(?:\.\d+)?$/;
/** Digits a page text may hold: years and the names of SEC forms (the server's rule). */
const ALLOWED_DIGITS = /\b(?:19|20)\d{2}\b|\b(?:10-K|10-Q|8-K)\b/g;
export const typedNumber = (text: string) => /\d/.test(text.replace(ALLOWED_DIGITS, ""));

/** A figure as the records print it: "7,546", "(1,061)", "20%", "0.43%" or "—" (zero), as a fraction; else null. */
export function printedRat(display: string): Rat | null {
  if (display === "—") return int(0);
  const negative = display.startsWith("(") && display.endsWith(")");
  const inner = negative ? display.slice(1, -1) : display;
  const body = inner.endsWith("%") ? inner.slice(0, -1) : inner;
  if (!PRINTED.test(body)) return null;
  const value = ofPlain(body.replace(/,/g, ""));
  return value === null ? null : negative ? neg(value) : value;
}

// ---------------------------------------------------------------- exact formulas

type Token = { kind: "num" | "name" | "op"; text: string };
function tokens(formula: string): Token[] | null {
  const out: Token[] = [];
  const pattern = /\s*(?:(\d+(?:\.\d+)?)|([a-z_][a-z0-9_]*)|([-+*/()]))/y;
  let at = 0;
  while (at < formula.length) {
    if (/^\s+$/.test(formula.slice(at))) break;
    pattern.lastIndex = at;
    const match = pattern.exec(formula);
    if (!match) return null;
    out.push(match[1] ? { kind: "num", text: match[1] } : match[2] ? { kind: "name", text: match[2] }
      : { kind: "op", text: match[3] });
    at = pattern.lastIndex;
  }
  return out;
}

/** The input names a formula uses, or null when it does not read as a formula. */
export function formulaNames(formula: string): Set<string> | null {
  const list = tokens(formula);
  return list === null ? null : new Set(list.filter((token) => token.kind === "name").map((token) => token.text));
}

/** + - * / and parentheses over named inputs and numbers, as exact fractions; null for anything else. */
export function evaluate(formula: string, values: Record<string, Rat>): Rat | null {
  const list = tokens(formula);
  if (list === null) return null;
  let at = 0;
  const peek = () => list[at]?.text;
  const fail = Symbol("fail");
  const primary = (): Rat => {
    const token = list[at++];
    if (!token) throw fail;
    if (token.kind === "num") return ofPlain(token.text) ?? (() => { throw fail; })();
    if (token.kind === "name") { if (!(token.text in values)) throw fail; return values[token.text]; }
    if (token.text === "-") return neg(primary());
    if (token.text === "(") { const inner = sum(); if (list[at++]?.text !== ")") throw fail; return inner; }
    throw fail;
  };
  const product = (): Rat => {
    let left = primary();
    while (peek() === "*" || peek() === "/") {
      const op = list[at++].text;
      const right = primary();
      if (op === "/" && right.n === 0n) throw fail;
      left = op === "*" ? mul(left, right) : div(left, right);
    }
    return left;
  };
  const sum = (): Rat => {
    let left = product();
    while (peek() === "+" || peek() === "-") {
      const op = list[at++].text;
      const right = product();
      left = op === "+" ? add(left, right) : sub(left, right);
    }
    return left;
  };
  try {
    const result = sum();
    return at === list.length ? result : null;
  } catch (error) {
    if (error === fail) return null;
    throw error;
  }
}

// ---------------------------------------------------------------- the days of a period

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;
function dayNumber(text: unknown): number | null {
  const match = typeof text === "string" ? ISO_DATE.exec(text) : null;
  if (!match) return null;
  const [year, month, day] = [Number(match[1]), Number(match[2]), Number(match[3])];
  const time = Date.UTC(year, month - 1, day);
  const back = new Date(time);
  if (back.getUTCFullYear() !== year || back.getUTCMonth() !== month - 1 || back.getUTCDate() !== day) return null;
  return time / 86_400_000;
}

/** The days of a period from its own dates, end − start + 1 inclusive (never typed); null without both dates. */
export function periodDays(period: { start?: unknown; end?: unknown }): number | null {
  const start = dayNumber(period.start);
  const end = dayNumber(period.end);
  return start === null || end === null || end < start ? null : end - start + 1;
}

// ---------------------------------------------------------------- how a figure's number reads

export const MINUS = "−";
export const grouped = (digits: string) => digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");

/** The figure's magnitude as shown and its sign: a published figure as printed, a computed one at its own digits. */
export function magnitude(record: FigureRecord): { text: string; negative: boolean } {
  if (record.kind === "published") {
    const display = record.display ?? "";
    const negative = display.startsWith("(") && display.endsWith(")");  // the records print a negative in parentheses
    return { text: (negative ? display.slice(1, -1) : display).replace(/%$/, ""), negative };
  }
  const value = record.value ?? "";
  const negative = value.startsWith("-");
  const [whole, fraction] = value.replace(/^-/, "").split(".");
  return { text: grouped(whole) + (fraction ? `.${fraction}` : ""), negative };
}
