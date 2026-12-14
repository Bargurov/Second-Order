// The units of a company-research-0.4 reply and how each reads. The list is the set of `unit` values in the research
// package (research/valero/facts.json); tests/companyValero.test.ts reads that file, so a unit added to the package
// without a display here fails it. The reader refuses a 0.4 reply holding any other unit. FCX's 0.2 units stay in
// companyResearch.ts (figureText, cellText, unitWords), unchanged, with their raw-text fallback.
import type { FigureRecord } from "./companyResearch.ts";
import { MINUS, magnitude } from "./companyNumbers.ts";

/** How a unit reads: in a sentence, a dollar sign before the number and `after` behind it; `words` on a tile's unit
 * line or a table's unit column. */
export interface UnitDisplay { dollar: boolean; after: string; words: string }

const money = (after: string, words: string): UnitDisplay => ({ dollar: true, after, words });
const plain = (after: string, words: string): UnitDisplay => ({ dollar: false, after, words });

export const UNITS_03: Readonly<Record<string, UnitDisplay>> = {
  "USD millions": money(" million", "US$ million"),
  "USD billions": money(" billion", "US$ billion"),
  "USD per share": money(" per share", "US$ per share"),
  "USD per barrel": money("/bbl", "US$ per barrel"),
  "USD per MMBtu": money("/MMBtu", "US$ per MMBtu"),
  "USD per gallon": money("/gal", "US$ per gallon"),
  "USD per RIN": money("/RIN", "US$ per RIN"),
  "USD per metric ton": money("/metric ton", "US$ per metric ton"),
  "USD per pound": money("/lb", "US$ per pound"),
  "USD per bushel": money("/bu", "US$ per bushel"),
  "percent": plain("%", "percent"),
  "count": plain("", "number"),
  "shares": plain(" shares", "shares"),
  "millions of shares": plain(" million shares", "million shares"),
  "thousand barrels per day": plain(" kbpd", "thousand barrels per day"),
  "million barrels per day": plain(" million barrels per day", "million barrels per day"),
  "barrels per day": plain(" barrels per day", "barrels per day"),
  "thousand barrels": plain(" thousand barrels", "thousand barrels"),
  "billion gallons per year": plain(" billion gallons per year", "billion gallons per year"),
  "million gallons per year": plain(" million gallons per year", "million gallons per year"),
  "million gallons per day": plain(" million gallons per day", "million gallons per day"),
  "thousand gallons per day": plain(" thousand gallons per day", "thousand gallons per day"),
  "million bushels per year": plain(" million bushels per year", "million bushels per year"),
  "thousand bushels": plain(" thousand bushels", "thousand bushels"),
  "tons per year": plain(" tons per year", "tons per year"),
  "acres": plain(" acres", "acres"),
  "year": plain("", "year"),
};

export const isUnit03 = (unit: unknown): boolean => typeof unit === "string" && Object.hasOwn(UNITS_03, unit);
// The reader refuses an unknown unit; the fallback only keeps a stray call from throwing.
const displayOf = (unit: string): UnitDisplay => (isUnit03(unit) ? UNITS_03[unit] : plain(` ${unit}`, unit));

/** A figure in a sentence: "2,972 kbpd", "$39.24/bbl", "$8,782 million", "4%", "+$1,395 million". */
export function figureText03(record: FigureRecord, mode: "signed" | "size" | null = null): string {
  const { text, negative } = magnitude(record);
  const sign = mode === "size" ? "" : negative ? MINUS : mode === "signed" && text !== "0" ? "+" : "";
  const unit = displayOf(record.unit);
  return `${sign}${unit.dollar ? "$" : ""}${text}${unit.after}`;
}

/** A figure in a table cell, without its unit words (the row names the unit): "8,782", "(420)", "$39.24", "+8.2%". As
 * FCX's cellText: a published figure unsigned is shown as printed, a per-unit dollar figure with its dollar sign. */
export function cellText03(record: FigureRecord, signed = false): string {
  const { text, negative } = magnitude(record);
  const dollar = record.unit.startsWith("USD per") ? "$" : "";
  if (record.kind === "published" && !signed) return `${negative ? "" : dollar}${record.display ?? ""}`;
  const sign = negative ? MINUS : signed && text !== "0" ? "+" : "";
  return `${sign}${dollar}${text}${record.unit === "percent" ? "%" : ""}`;
}

/** Unit words for a tile's unit line or a table's unit column: "thousand barrels per day", "US$ per barrel". */
export const unitWords03 = (unit: string): string => displayOf(unit).words;
