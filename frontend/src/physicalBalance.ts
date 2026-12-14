import type { Loaded } from "./api";

export const names: Record<string, string> = {
  stocks: "Primary stocks", production: "Net production", imports: "Imports", exports: "Exports",
  supplied: "Product supplied", capacity: "Capacity", utilization: "Refinery utilization",
};
const flows = ["production", "imports", "exports", "supplied"];
const classes = ["measured", "smoothed", "estimated", "residual"];
const positions = ["below", "within", "above"];
const kinds = ["position", "four_week_position", "share", "kept_later", "sign_next", "vs_average", "sum_later", "monthly"];
type Balance = {
  state: "computed"; previous: string; problem: null;
  stock: { level: number; previous_level: number; change: number };
  terms: { role: string; class: string; sign: number; rate: number; contribution: number }[];
  closure_residual: number; closes: boolean; bound: number; implied_change: number;
} | { state: "withheld"; problem: string };
type Flag = { code: "repeated_week" | "skipped_week"; week: string; year: number };
export type WindowInfo = {
  years: number[]; matches: string[][]; problem: string | null;
  excluded: { year: number; reason: string }[]; calendar_flags: Flag[];
};
type Range = { low: number; high: number; average: number; position: string };
type Week = WindowInfo & {
  stock_change: (Range & { value: number; deviation: number; values: number[] }) | null;
  closure_residual: { deviation: number; years_not_closing: number[] } | null;
  shares: { state: "defined" | "withheld"; withheld: { words: string } | null } | null;
  terms: (Range & { role: string; deviation: number; standing: string | null; share_of_difference: number | null })[];
};
export type Check = {
  kind: string; role: string; state: "waiting" | "cannot_check" | "weakens" | "does_not_weaken";
  value?: number | string | null; period?: string; reason?: string; series?: string;
  needs?: { period: string; scheduled: string }[]; weakens_if?: string; positions?: string[];
};
type Reading = {
  id: string; title: string; logic: string; signature: string; outside: string; cannot_tell: string;
  state: "applicable" | "not_applicable"; checks: Check[];
};
export type Vintage = {
  vintage: string; retrieved_at: string; sources: Record<string, string>; balance: Balance;
  published: string | null; release_date: string | null; attribution: Record<string, string>;
  season: {
    week: Week; four_week: WindowInfo & { terms: (Range & { role: string })[] }; later: WindowInfo;
    stock_level_range: { state: "computed"; position: string; low: string; high: string }
      | { state: "unavailable"; problem: string } | null;
  };
  checks: {
    author: string; review: "unreviewed"; prepared_on: string; scheduled: string | null;
    direction: "draw" | "build" | null; mode: "replay" | "prospective" | null; reason: string | null;
    readings: Reading[]; readings_sha256: string; engine_version: string; season_version: string;
  };
};
export type BalancePage = {
  view_version: string; provider_called: false; synthetic: boolean; week: string | null; weeks: string[];
  definition_sha256: string; sources_sha256: string; series: Record<string, string>; missing: string[];
  skipped: { snapshot_id: string; role: string | null; state: string }[];
  revisions: { role: string; week: string; first: string | null; later: string | null }[];
} & ({ state: "selected"; week: string; first_held: Vintage; later: Vintage; problem: null }
   | { state: "withheld"; problem: string; first_held: null; later: null });

const text = (x: unknown): x is string => typeof x === "string" && x.length > 0;
const day = (x: unknown) => text(x) && /^\d{4}-\d{2}-\d{2}$/.test(x) && new Date(x).getUTCDay() === 5;
const time = (x: unknown) => text(x) && Number.isFinite(Date.parse(x)) && /(Z|[+-]\d\d:\d\d)$/.test(x);
const sha = (x: unknown) => text(x) && /^[0-9a-f]{64}$/.test(x);
const num = Number.isFinite;
const near = (a: number, b: number) => Math.abs(a - b) < 1e-7;
const role = (s: string) => Object.hasOwn(names, s);

export function checkBalance(value: unknown): value is Balance {
  const b = value as Balance;
  if (!b) return false;
  if (b.state === "withheld") return text(b.problem);
  return b.state === "computed" && day(b.previous) && b.problem === null && !!b.stock &&
    [b.stock.level, b.stock.previous_level, b.stock.change, b.bound, b.closure_residual, b.implied_change].every(num) &&
    b.bound === 15 && b.closes === (Math.abs(b.closure_residual) <= b.bound) &&
    near(b.stock.level - b.stock.previous_level, b.stock.change) &&
    Array.isArray(b.terms) && b.terms.length === 4 && b.terms.every((t, i) =>
      t?.role === flows[i] && t.class === classes[i] && t.sign === (i < 2 ? 1 : -1) &&
      num(t.rate) && num(t.contribution) && near(t.contribution, t.sign * 7 * t.rate)) &&
    near(b.terms.reduce((s, t) => s + t.contribution, 0), b.implied_change) &&
    near(b.implied_change + b.closure_residual, b.stock.change);
}

function validWindow(w: WindowInfo, width: number) {
  return Array.isArray(w.years) && Array.isArray(w.excluded) && w.years.length + w.excluded.length === 5 &&
    w.years.every(Number.isInteger) && w.excluded.every(e => Number.isInteger(e.year) && text(e.reason)) &&
    new Set([...w.years, ...w.excluded.map(e => e.year)]).size === 5 &&
    Array.isArray(w.matches) && w.matches.length === w.years.length &&
    w.matches.every(m => Array.isArray(m) && m.length === width && m.every(day)) &&
    Array.isArray(w.calendar_flags) && w.calendar_flags.every(f =>
      ["repeated_week", "skipped_week"].includes(f.code) && day(f.week) && w.years.includes(f.year)) &&
    (text(w.problem) || (w.problem === null && w.years.length >= 4));
}

function range(r: Range) {
  return [r.low, r.high, r.average].every(num) && r.low <= r.high && positions.includes(r.position);
}

const position = (r: Range, value: number) => value < r.low ? "below" : value > r.high ? "above" : "within";

function validSeason(s: Vintage["season"], b: Balance) {
  const { week: w, four_week: four, stock_level_range: level } = s;
  if (!validWindow(w, 1) || !validWindow(four, 4) || !validWindow(s.later, 4)) return false;
  if (level !== null && !(level.state === "computed" && positions.includes(level.position) &&
      text(level.low) && text(level.high) && num(Number(level.low)) && num(Number(level.high))) &&
      !(level.state === "unavailable" && text(level.problem))) return false;
  if (!Array.isArray(four.terms) || four.terms.length !== (four.problem ? 0 : 4) ||
      !four.terms.every((t, i) => t.role === flows[i] && range(t)) || !Array.isArray(w.terms)) return false;
  if (w.problem) return w.stock_change === null && w.terms.length === 0 && w.closure_residual === null && w.shares === null;
  const c = w.stock_change;
  const gap = w.closure_residual;
  if (b.state !== "computed" || !c || !gap || !range(c) || !num(c.deviation) || !num(gap.deviation) ||
      c.value !== b.stock.change || !near(c.deviation, c.value - c.average) ||
      !Array.isArray(c.values) || c.values.length !== w.years.length || !c.values.every(num) ||
      c.low !== Math.min(...c.values) || c.high !== Math.max(...c.values) || position(c, c.value) !== c.position ||
      !near(c.values.reduce((total, n) => total + n, 0) / c.values.length, c.average) ||
      !Array.isArray(gap.years_not_closing) || !gap.years_not_closing.every(y => w.years.includes(y))) return false;
  const shown = w.shares?.state === "defined";
  if (shown ? (!b.closes || gap.years_not_closing.length || w.shares?.withheld !== null) :
      (w.shares?.state !== "withheld" || !text(w.shares.withheld?.words))) return false;
  const along = w.terms.map(t => t.deviation * Math.sign(c.deviation));
  const denominator = along.reduce((sum, n) => sum + Math.max(0, n), 0);
  if (shown && (!denominator || Math.abs(c.deviation) <= b.bound * 2)) return false;
  return w.terms.length === 4 && w.terms.every((t, i) =>
    t.role === flows[i] && range(t) && num(t.deviation) && position(t, b.terms[i].rate) === t.position &&
    near(t.deviation, b.terms[i].sign * 7 * (b.terms[i].rate - t.average)) &&
    (shown ? (along[i] < 0 ? t.standing === "offsetting" && t.share_of_difference === null :
      t.standing === (along[i] === 0 ? "no_difference" : "share") && t.share_of_difference !== null &&
      num(t.share_of_difference) && near(t.share_of_difference, along[i] / denominator)) :
      (t.standing === null && t.share_of_difference === null))) &&
    near(w.terms.reduce((sum, t) => sum + t.deviation, gap.deviation), c.deviation);
}

function validCheck(c: Check) {
  if (!kinds.includes(c.kind) || !role(c.role)) return false;
  if (c.kind === "monthly" && !text(c.series)) return false;
  if (c.kind.endsWith("position") && (!Array.isArray(c.positions) || !c.positions.every(p => positions.includes(p)))) return false;
  if (c.state === "waiting") return Array.isArray(c.needs) && c.needs.length && c.needs.every(n => day(n.period) && time(n.scheduled));
  if (c.state === "cannot_check") return text(c.reason) && (c.period === undefined || day(c.period));
  return ["weakens", "does_not_weaken"].includes(c.state) &&
    (c.kind.endsWith("position") ? text(c.value) && positions.includes(c.value) : num(c.value) || (c.kind === "share" && c.value === null));
}

function validVintage(v: Vintage, week: string) {
  const c = v.checks;
  return text(v.vintage) && time(v.retrieved_at) && ["stocks", ...flows].every(r => sha(v.sources[r]) && text(v.attribution[r])) &&
    (v.published === null || (text(v.published) && v.published === v.release_date)) &&
    (v.release_date === null || (text(v.release_date) && Number.isFinite(Date.parse(v.release_date)))) &&
    checkBalance(v.balance) && validSeason(v.season, v.balance) &&
    (v.balance.state === "withheld" || Date.parse(week) - Date.parse(v.balance.previous) === 7 * 86400000) &&
    text(c.author) && c.review === "unreviewed" && text(c.prepared_on) && sha(c.readings_sha256) &&
    text(c.engine_version) && text(c.season_version) && [null, "draw", "build"].includes(c.direction) &&
    (c.scheduled === null ? c.mode === null : time(c.scheduled) && ["prospective", "replay"].includes(c.mode ?? "")) &&
    (c.reason === null || text(c.reason)) && Array.isArray(c.readings) && c.readings.every(r =>
      [r.id, r.title, r.logic, r.signature, r.outside, r.cannot_tell].every(text) && Array.isArray(r.checks) &&
      (r.state === "not_applicable" ? !r.checks.length : r.state === "applicable" && r.checks.length && r.checks.every(validCheck)));
}

export function readBalance(value: unknown): BalancePage | null {
  try {
    const p = value as BalancePage;
    if (p.view_version !== "physical-balance-view-0.1" || p.provider_called !== false || typeof p.synthetic !== "boolean" ||
        !sha(p.definition_sha256) || !sha(p.sources_sha256) || !Array.isArray(p.weeks) || !p.weeks.every(day) ||
        !["stocks", ...flows].every(r => text(p.series[r])) || !Array.isArray(p.missing) || !p.missing.every(text) ||
        !Array.isArray(p.skipped) || !p.skipped.every(s => sha(s.snapshot_id) && (s.role === null || role(s.role)) && text(s.state)) ||
        !Array.isArray(p.revisions) || !p.revisions.every(r => day(r.week) && role(r.role) && [r.first, r.later].every(v => v === null || text(v)))) return null;
    if (p.state === "withheld") return (p.week === null || day(p.week)) && text(p.problem) &&
      p.first_held === null && p.later === null ? p : null;
    return p.state === "selected" && day(p.week) && p.weeks.includes(p.week) && p.problem === null &&
      validVintage(p.first_held, p.week) && validVintage(p.later, p.week) &&
      Date.parse(p.first_held.retrieved_at) <= Date.parse(p.later.retrieved_at) ? p : null;
  } catch { return null; }
}

export async function fetchBalance(week: string | null, signal: AbortSignal): Promise<Loaded<BalancePage>> {
  try {
    const query = week === null ? "" : "?week=" + encodeURIComponent(week);
    const res = await fetch("/api/fuels/balance" + query, { signal, headers: { Accept: "application/json" } });
    if (res.status === 422) return { state: "error", message: "Choose a Friday in YYYY-MM-DD format." };
    const data = res.ok ? readBalance(await res.json()) : null;
    if (data && (week === null || data.week === week)) return { state: "ready", data };
  } catch (e) { if (signal.aborted) throw e; }
  return { state: "error", message: "The local balance could not be verified." };
}

export function waterfall(values: number[]) {
  const levels = [0];
  for (const v of values) levels.push(levels[levels.length - 1] + v);
  const low = Math.min(...levels);
  const span = Math.max(...levels) - low || 1;
  const at = (n: number) => (n - low) * 100 / span;
  const bars = [...values, levels[levels.length - 1]].map((n, i) => {
    const left = i === values.length ? 0 : levels[i];
    return { start: at(Math.min(left, left + n)), width: Math.abs(n) * 100 / span, end: at(left + n) };
  });
  return { bars, zero: at(0) };
}

export function windowNotice(f: Flag) {
  return f.week + (f.code === "repeated_week" ? " appears twice in the matched weeks." : " is skipped in the matched weeks.");
}
