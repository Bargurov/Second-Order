// The historical analogues page's data (/api/analogues/WDISTUS1, analogues-view-0.1, second_order/analogues_view.py),
// read fail-closed: each refusal names its place and rule, never a value. The report inside is the engine's own and is
// shown as served: its words, its cross-check availability and its shared-input counts are not reinterpreted here.
// Saving is one explicit POST (/api/analogues/WDISTUS1/reports) with the analogues header; nothing is retried, and
// nothing here requests anything outside this server. Shown numbers are the server's text; only drawing parses them.
import type { Loaded } from "./api";
import { accountBinding } from "./admin/adminApi.ts";
import { isRec, refuse, Refusal } from "./copperTools.ts";

export const ANALOGUES_VIEW_VERSION = "analogues-view-0.1";
export const ANALOGUES_SERIES = "WDISTUS1";
export const INPUTS_VERSION = "analogue-inputs-0.1";
export const STORE_HEADER = "X-Second-Order-Analogues";
export const FEATURES = ["A", "C4", "C13"] as const;
export const HORIZONS = ["4", "8", "13", "26"] as const;
export const VERDICTS = ["history_too_short", "no_match", "isolated_parallels", "analogue_set",
  "target_not_computable"] as const;
const STATES = ["ready", "long_history_missing", "method_not_frozen", "changed"] as const;
const DIFFERS = ["long_history", "method", "report"] as const;
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

// The page's fixed words, here so that one test reads every one of them (no future, "not a forecast").
export const AFTER_CAPTION = "what followed then: history, not a forecast · now: not yet observed";
export const WINDOW_NOTE = "Weeks -13 to 0 are 14 weeks: the 13 weeks before and the matched week itself (week 0, the "
  + "reference week of the alignment).";
export const GAP_NOTE = "A break in a line is a week without a computable gap. It is never drawn through, and a week "
  + "either path lacks is never counted as within the band.";
export const WORDS = {
  kicker: "Historical analogues", title: "Past episodes that looked like the week ending",
  panel1: "1 · Aligned on the matched week", panel2: "2 · Each episode against now, on one scale",
  panel3: "3 · What followed then, beside every year at this season", panel4: "4 · Where the episodes sit in the whole history",
  panel1Caption: "Gap to the five-year average, in percentage points, from 13 weeks before each matched week to 26 weeks "
    + "after it. The shaded band is the range of every year at this season; the inner band is its middle half.",
  panel3Caption: "Each tick is one year; each dot is one episode; the heavy tick is a median. When the dots spread as "
    + "widely as the ticks, the match adds little beyond the season and the level.",
  panel4Caption: "The gap over the whole history held; teal marks are the episodes' runs.", diamond: "The diamond is now.",
  reconstructed: "reconstructed", heldAtTime: "held at the time",
  notHeld: "not held", nearest: "nearest, outside the bands",
  save: "Save this report", saving: "Saving…",
  saveNote: "Saving writes this report once, as the server computes it now; it is never overwritten.",
  created: "Stored as a new record.", reused: "Already stored: nothing new was written; the first record stands.",
  storedNone: "No report is stored for this week.",
  current: "current", earlier: "earlier",
  earlierNote: "Made under another long history, method or engine; it keeps its own report.",
  storedWithheld: "Stored reports are withheld until the record below verifies; the live report above stands.",
  unavailable: "unavailable", history: "History, not a forecast.",
  noState: "Now: no state is computed for this week, so it has no place on this chart.",
  unconfirmed: "Whether a record was written is not confirmed",
  reread: "The stored list could not be read again",
  newerReport: "The report as computed now differs from the one shown; read the page again to see it. The stored "
    + "list below is labelled against the report as computed now.",
} as const;
export const PAGE_WORDS: readonly string[] = [AFTER_CAPTION, WINDOW_NOTE, GAP_NOTE, ...Object.values(WORDS)];

export type Feature = (typeof FEATURES)[number];
export type Horizon = (typeof HORIZONS)[number];
export type Verdict = (typeof VERDICTS)[number];
export type PathRow = [number, string | null];
export interface StateText {
  S_kb: string; N_kb: string; low_kb: string; high_kb: string; A: string; C4: string; C13: string; C13_stock: string;
  C13_norm: string; position: "below" | "within" | "above";
}
export type Followed = { week: string; held: true; gap: string; gap_change: string; stock_change_kb: string }
  | { week: string; held: false; reason: string };
export interface SharedInputs {
  count: number; dates: string[]; by_feature: Record<Feature, string[]>; years_in_common: number[]; checked: number;
  target_checked: number;
}
export interface Episode {
  week: string; label: string; season_year: number; run: { first: string; last: string; weeks: number };
  season_offset_days: number; state: StateText;
  gaps: Record<Feature, { target: string; episode: string; gap: string; band: string; mark: "close" | "within" }>;
  binding: Feature; binding_ratio: string; differences: string[]; subsequent: Record<Horizon, Followed>;
  path: PathRow[]; shared_inputs: SharedInputs; lane: "reconstruction"; line: string; core: boolean;
}
export interface HorizonSummary {
  n: number; values: string[]; not_held: { week: string; reason: string }[]; min?: string; max?: string;
  median?: string;
}
export interface Reference {
  years: number[]; horizons: Record<Horizon, HorizonSummary>; paths: { season_year: number; week: string; path: PathRow[] }[];
}
export interface Approach {
  available: boolean; verdict: Verdict | null; episodes: Record<string, unknown>[]; reason: string | null;
}
export interface CrossCheck {
  sigma: Record<Feature, string>; distance: Approach;
  path: Approach & { candidates_without_full_path: number | null };
  agreement: { season_year: number; band: boolean; distance: boolean | null; path: boolean | null;
    weeks: Record<"band" | "distance" | "path", string | null> }[];
}
export interface Report {
  method: string;
  data: { kind: string; series_id: string; long_id: string; retrieved_on: string; label: string; vintage: string };
  parameters: { bands_pp: Record<Feature, string>; season_days: number; horizons: number[]; path_before: number;
    path_after: number; separation_weeks: number; pool_minimum: number; set_minimum: number; frozen_on: string | null;
    sensitivity: string[];
    cross_check: { distance_cap: string; distance_k: number; path_weeks: number; path_cap_pp: string };
    breaks: { date: string; source: string; note: string }[] };
  engine_of_record: "band"; not_compared: string[];
  target: { week: string; label: string; state?: StateText; path?: PathRow[] };
  lanes: { reconstruction: string; published_at_time: string; lines: string[];
    held_at_time: { week: string; first_value_kb: string; held_at: string; value_now_kb: string | null;
      revised: boolean } | null };
  pool: { years: number[]; count: number; eligible_weeks: number };
  result: { verdict: Verdict; words: string; episodes: Episode[]; qualifying_weeks?: number;
    set_aside: { week: string; label: string; overlaps: string }[];
    summary: Record<Horizon, HorizonSummary> | null; nearest: { week: string; label: string; missed_words: string;
      path: PathRow[] } | null; stability: Stability | null };
  cross_check: CrossCheck | null; references: { season: Reference; level: Reference } | null; lines: string[];
}
export type Stability = { base: number[]; core: number[] } & Record<string, unknown>;
export interface Widened { factor: string; years: number[]; entered: number[]; left: number[]; entered_weeks: string[] }
export interface StoredItem {
  record_id: string; computed_at: string; standing: "current" | "earlier"; differs: (typeof DIFFERS)[number][];
  report: Report;
}
export interface InputDetail {
  version: string; note: string; target: { week: string; dates: string[]; by_feature: Record<Feature, string[]> };
  episodes: { week: string; dates: string[]; by_feature: Record<Feature, string[]>; common_with_target: string[];
    path_through_target_inputs: string[]; path_through_target_path: string[] }[];
}
export interface AnaloguesView {
  view_version: string; series_id: string; state: (typeof STATES)[number]; problem: string | null;
  command: string | null; report: Report | null; gaps: [string, string | null][]; stored: StoredItem[] | null;
  stored_problem: string | null; newer_weeks: number | null; newer_commands: string[]; newer_words: string | null;
  weekly_problem: string | null; input_detail: InputDetail | null; method_sha256: string | null;
}

// ------------------------------------------------------------------------------------------------ checks

function must(condition: unknown, where: string, rule: string): asserts condition {
  if (!condition) refuse(where, rule);
}
const isText = (value: unknown): value is string => typeof value === "string" && value !== "";
const isDate = (value: unknown): value is string => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(`${value}T00:00:00Z`)) && new Date(`${value}T00:00:00Z`).toISOString().slice(-24)
    .startsWith(value);
const isInt = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value);
const SIGNED = /^[+-]\d+\.\d\d$/;
const UNSIGNED = /^\d+\.\d\d$/;
const KB = /^-?\d+$/;
const ID = /^[0-9a-f]{64}$/;
const signed = (value: unknown, where: string) => must(typeof value === "string" && SIGNED.test(value), where,
  "must be a signed number with two decimals");
const unsigned = (value: unknown, where: string) => must(typeof value === "string" && UNSIGNED.test(value), where,
  "must be a number with two decimals");
const text = (value: unknown, where: string) => must(isText(value), where, "must be text");
const textOrNull = (value: unknown, where: string) => must(value === null || isText(value), where, "must be text or null");
const list = (value: unknown, where: string): unknown[] => {
  must(Array.isArray(value), where, "must be a list");
  return value;
};
const record = (value: unknown, where: string): Record<string, unknown> => {
  must(isRec(value), where, "must be an object");
  return value;
};
const texts = (value: unknown, where: string) => list(value, where).forEach((item, i) => text(item, `${where}[${i}]`));
const dates = (value: unknown, where: string) => {
  const items = list(value, where);
  items.forEach((item, i) => must(isDate(item), `${where}[${i}]`, "must be a date"));
  must(items.every((item, i) => i === 0 || (items[i - 1] as string) < (item as string)), where,
    "must be distinct dates in order");
};
const ints = (value: unknown, where: string) => list(value, where).forEach((item, i) => must(isInt(item), `${where}[${i}]`,
  "must be a whole number"));

function readState(value: unknown, where: string): void {
  const state = record(value, where);
  for (const name of ["S_kb", "N_kb", "low_kb", "high_kb"]) {
    must(typeof state[name] === "string" && KB.test(state[name] as string), `${where}.${name}`, "must be whole kb");
  }
  for (const name of ["A", "C4", "C13", "C13_stock", "C13_norm"]) signed(state[name], `${where}.${name}`);
  must(["below", "within", "above"].includes(state.position as string), `${where}.position`,
    "must be below, within or above");
}

function readPath(value: unknown, where: string, from: number, to: number): void {
  const rows = list(value, where);
  must(rows.length === to - from + 1, where, `must run from ${from} to ${to}`);
  rows.forEach((row, i) => {
    must(Array.isArray(row) && row.length === 2 && row[0] === from + i, `${where}[${i}]`,
      `must be the week ${from + i} and its gap`);
    if (row[1] !== null) signed(row[1], `${where}[${i}]`);
  });
}

function readSummary(value: unknown, where: string, withMedian: boolean): void {
  const summary = record(value, where);
  for (const h of HORIZONS) {
    const entry = record(summary[h], `${where}.${h}`);
    must(isInt(entry.n), `${where}.${h}.n`, "must be a count");
    const values = list(entry.values, `${where}.${h}.values`);
    must(values.length === entry.n, `${where}.${h}.values`, "must hold n values");
    values.forEach((item, i) => signed(item, `${where}.${h}.values[${i}]`));
    list(entry.not_held, `${where}.${h}.not_held`).forEach((item, i) => {
      const missing = record(item, `${where}.${h}.not_held[${i}]`);
      must(isDate(missing.week), `${where}.${h}.not_held[${i}].week`, "must be a date");
      text(missing.reason, `${where}.${h}.not_held[${i}].reason`);
    });
    for (const name of ["min", "max", ...(withMedian ? ["median"] : [])]) {
      if (values.length) signed(entry[name], `${where}.${h}.${name}`);
      else must(entry[name] === undefined, `${where}.${h}.${name}`, "must be absent when nothing is held");
    }
  }
}

function readEpisode(value: unknown, where: string, before: number, after: number, cored: boolean): void {
  const episode = record(value, where);
  must(isDate(episode.week), `${where}.week`, "must be a date");
  text(episode.label, `${where}.label`);
  must(isInt(episode.season_year), `${where}.season_year`, "must be a year");
  const run = record(episode.run, `${where}.run`);
  must(isDate(run.first) && isDate(run.last) && run.first <= run.last && isInt(run.weeks) && run.weeks >= 1,
    `${where}.run`, "must be a first and last date and a count");
  must(isInt(episode.season_offset_days), `${where}.season_offset_days`, "must be whole days");
  readState(episode.state, `${where}.state`);
  const gaps = record(episode.gaps, `${where}.gaps`);
  for (const name of FEATURES) {
    const gap = record(gaps[name], `${where}.gaps.${name}`);
    for (const key of ["target", "episode", "gap"]) signed(gap[key], `${where}.gaps.${name}.${key}`);
    unsigned(gap.band, `${where}.gaps.${name}.band`);
    must(gap.mark === "close" || gap.mark === "within", `${where}.gaps.${name}.mark`, "must be close or within");
  }
  must(FEATURES.includes(episode.binding as Feature), `${where}.binding`, "must name a feature");
  unsigned(episode.binding_ratio, `${where}.binding_ratio`);
  texts(episode.differences, `${where}.differences`);
  const followed = record(episode.subsequent, `${where}.subsequent`);
  for (const h of HORIZONS) {
    const item = record(followed[h], `${where}.subsequent.${h}`);
    must(isDate(item.week), `${where}.subsequent.${h}.week`, "must be a date");
    if (item.held === true) {
      for (const key of ["gap", "gap_change"]) signed(item[key], `${where}.subsequent.${h}.${key}`);
      must(typeof item.stock_change_kb === "string" && KB.test(item.stock_change_kb), `${where}.subsequent.${h}`,
        "must give the stock change in whole kb");
    } else {
      must(item.held === false, `${where}.subsequent.${h}.held`, "must be true or false");
      text(item.reason, `${where}.subsequent.${h}.reason`);
    }
  }
  readPath(episode.path, `${where}.path`, -before, after);
  const shared = record(episode.shared_inputs, `${where}.shared_inputs`);
  dates(shared.dates, `${where}.shared_inputs.dates`);
  must(shared.count === (shared.dates as unknown[]).length, `${where}.shared_inputs.count`, "must count the dates");
  const byFeature = record(shared.by_feature, `${where}.shared_inputs.by_feature`);
  for (const name of FEATURES) dates(byFeature[name], `${where}.shared_inputs.by_feature.${name}`);
  ints(shared.years_in_common, `${where}.shared_inputs.years_in_common`);
  must(isInt(shared.checked) && isInt(shared.target_checked), `${where}.shared_inputs`, "must give the dates checked");
  must(episode.lane === "reconstruction", `${where}.lane`, "every past state is a reconstruction");
  text(episode.line, `${where}.line`);
  must(cored ? typeof episode.core === "boolean" : episode.core === undefined, `${where}.core`,
    cored ? "must say core or edge" : "must be absent without the stability check");
}

function readStability(value: unknown, where: string, factors: string[]): void {
  const stability = record(value, where);
  ints(stability.base, `${where}.base`);
  ints(stability.core, `${where}.core`);
  for (const factor of factors) {
    const entry = record(stability[`x${factor}`], `${where}.x${factor}`);
    for (const name of ["years", "entered", "left"]) ints(entry[name], `${where}.x${factor}.${name}`);
    texts(entry.entered_weeks, `${where}.x${factor}.entered_weeks`);
  }
}

/** The wider bands of the stability check (factors above 1), with what entered. */
export const widened = (report: Report): Widened[] => !report.result.stability ? [] : report.parameters.sensitivity
  .filter((factor) => Number(factor) > 1)
  .map((factor) => ({ factor, ...(report.result.stability![`x${factor}`] as Omit<Widened, "factor">) }));

function readApproach(value: unknown, where: string): void {
  const approach = record(value, where);
  if (approach.available === true) {
    must(VERDICTS.includes(approach.verdict as Verdict) && approach.reason === null, where,
      "an available cross-check has a verdict and no reason");
    list(approach.episodes, `${where}.episodes`);
  } else {
    must(approach.available === false && approach.verdict === null && isText(approach.reason)
      && Array.isArray(approach.episodes) && approach.episodes.length === 0, where,
    "an unavailable cross-check has its reason, no verdict and no episode");
  }
}

function readCrossCheck(value: unknown, where: string): void {
  const cross = record(value, where);
  const sigma = record(cross.sigma, `${where}.sigma`);
  for (const name of FEATURES) unsigned(sigma[name], `${where}.sigma.${name}`);
  readApproach(cross.distance, `${where}.distance`);
  readApproach(cross.path, `${where}.path`);
  const path = cross.path as Record<string, unknown>;
  must(path.available ? isInt(path.candidates_without_full_path) : path.candidates_without_full_path === null,
    `${where}.path.candidates_without_full_path`, "must be a count when available, null otherwise");
  list(cross.agreement, `${where}.agreement`).forEach((item, i) => {
    const row = record(item, `${where}.agreement[${i}]`);
    must(isInt(row.season_year) && typeof row.band === "boolean", `${where}.agreement[${i}]`, "must name a season");
    for (const name of ["distance", "path"] as const) {
      const available = (cross[name] as Record<string, unknown>).available;
      must(available ? typeof row[name] === "boolean" : row[name] === null, `${where}.agreement[${i}].${name}`,
        "must be true or false, or null when the cross-check is unavailable");
    }
    const weeks = record(row.weeks, `${where}.agreement[${i}].weeks`);
    for (const name of ["band", "distance", "path"]) textOrNull(weeks[name], `${where}.agreement[${i}].weeks.${name}`);
  });
}

function readReference(value: unknown, where: string, before: number, after: number): void {
  const reference = record(value, where);
  ints(reference.years, `${where}.years`);
  readSummary(reference.horizons, `${where}.horizons`, true);
  list(reference.paths, `${where}.paths`).forEach((item, i) => {
    const row = record(item, `${where}.paths[${i}]`);
    must(isInt(row.season_year) && isDate(row.week), `${where}.paths[${i}]`, "must be a year and a week");
    readPath(row.path, `${where}.paths[${i}].path`, -before, after);
  });
}

/** The engine's report, checked where the page reads it. */
export function readReport(value: unknown, where = "report"): Report {
  const report = record(value, where);
  text(report.method, `${where}.method`);
  const data = record(report.data, `${where}.data`);
  for (const name of ["kind", "series_id", "long_id", "retrieved_on", "label", "vintage"]) {
    text(data[name], `${where}.data.${name}`);
  }
  const parameters = record(report.parameters, `${where}.parameters`);
  const bands = record(parameters.bands_pp, `${where}.parameters.bands_pp`);
  for (const name of FEATURES) unsigned(bands[name], `${where}.parameters.bands_pp.${name}`);
  for (const name of ["season_days", "path_before", "path_after", "separation_weeks", "pool_minimum", "set_minimum"]) {
    must(isInt(parameters[name]) && (parameters[name] as number) > 0, `${where}.parameters.${name}`,
      "must be a positive whole number");
  }
  must(JSON.stringify(parameters.horizons) === JSON.stringify(HORIZONS.map(Number)), `${where}.parameters.horizons`,
    "must be 4, 8, 13 and 26 weeks");
  const cross = record(parameters.cross_check, `${where}.parameters.cross_check`);
  unsigned(cross.distance_cap, `${where}.parameters.cross_check.distance_cap`);
  unsigned(cross.path_cap_pp, `${where}.parameters.cross_check.path_cap_pp`);
  must(isInt(cross.distance_k) && isInt(cross.path_weeks), `${where}.parameters.cross_check`, "must give k and weeks");
  list(parameters.breaks, `${where}.parameters.breaks`);
  list(parameters.sensitivity, `${where}.parameters.sensitivity`).forEach((item, i) =>
    unsigned(item, `${where}.parameters.sensitivity[${i}]`));
  must(report.engine_of_record === "band", `${where}.engine_of_record`, "must be the band rule");
  texts(report.not_compared, `${where}.not_compared`);
  const before = parameters.path_before as number;
  const after = parameters.path_after as number;

  const target = record(report.target, `${where}.target`);
  must(isDate(target.week), `${where}.target.week`, "must be a date");
  text(target.label, `${where}.target.label`);
  const result = record(report.result, `${where}.result`);
  must(VERDICTS.includes(result.verdict as Verdict), `${where}.result.verdict`, "must be a known verdict");
  text(result.words, `${where}.result.words`);
  const computable = result.verdict !== "target_not_computable";
  if (computable) {
    readState(target.state, `${where}.target.state`);
    readPath(target.path, `${where}.target.path`, -before, 0);
  } else {
    must(target.state === undefined && target.path === undefined, `${where}.target`, "must hold no state");
  }

  const lanes = record(report.lanes, `${where}.lanes`);
  text(lanes.reconstruction, `${where}.lanes.reconstruction`);
  text(lanes.published_at_time, `${where}.lanes.published_at_time`);
  texts(lanes.lines, `${where}.lanes.lines`);
  if (lanes.held_at_time !== null) {
    const held = record(lanes.held_at_time, `${where}.lanes.held_at_time`);
    must(held.week === target.week, `${where}.lanes.held_at_time.week`, "must be the target week");
    must(typeof held.first_value_kb === "string" && KB.test(held.first_value_kb), `${where}.lanes.held_at_time`,
      "must give the first value in whole kb");
    must(held.value_now_kb === null || (typeof held.value_now_kb === "string" && KB.test(held.value_now_kb)),
      `${where}.lanes.held_at_time.value_now_kb`, "must be whole kb or null");
    text(held.held_at, `${where}.lanes.held_at_time.held_at`);
    must(held.revised === (held.first_value_kb !== held.value_now_kb), `${where}.lanes.held_at_time.revised`,
      "must say whether the first value differs from the value now");
  }
  const pool = record(report.pool, `${where}.pool`);
  ints(pool.years, `${where}.pool.years`);
  must(isInt(pool.count) && pool.count === (pool.years as unknown[]).length && isInt(pool.eligible_weeks),
    `${where}.pool`, "must count its years");

  const cored = ["analogue_set", "isolated_parallels"].includes(result.verdict as string);
  const episodes = list(result.episodes, `${where}.result.episodes`);
  episodes.forEach((item, i) => readEpisode(item, `${where}.result.episodes[${i}]`, before, after, cored));
  must(episodes.every((item, i) => i === 0 || (episodes[i - 1] as Episode).week < (item as Episode).week),
    `${where}.result.episodes`, "the episodes must be in date order");
  must(cored === episodes.length > 0, `${where}.result.episodes`, "must hold episodes exactly when the verdict finds some");
  list(result.set_aside, `${where}.result.set_aside`);
  if (computable) {
    if (result.verdict === "analogue_set") readSummary(result.summary, `${where}.result.summary`, true);
    else must(result.summary === null, `${where}.result.summary`, "only an analogue set has a summary");
    must(cored ? isRec(result.stability) : result.stability === null, `${where}.result.stability`,
      "must be present exactly with episodes");
    if (cored) readStability(result.stability, `${where}.result.stability`, parameters.sensitivity as string[]);
    if (result.verdict === "no_match") {
      const nearest = record(result.nearest, `${where}.result.nearest`);
      must(isDate(nearest.week), `${where}.result.nearest.week`, "must be a date");
      text(nearest.label, `${where}.result.nearest.label`);
      text(nearest.missed_words, `${where}.result.nearest.missed_words`);
      readPath(nearest.path, `${where}.result.nearest.path`, -before, after);
    } else {
      must(result.nearest === null, `${where}.result.nearest`, "only no match names the nearest week");
    }
    readCrossCheck(report.cross_check, `${where}.cross_check`);
    const references = record(report.references, `${where}.references`);
    readReference(references.season, `${where}.references.season`, before, after);
    readReference(references.level, `${where}.references.level`, before, after);
  } else {
    must(report.cross_check === null && report.references === null, `${where}`, "must compare nothing");
  }
  texts(report.lines, `${where}.lines`);
  return report as unknown as Report;
}

function readStored(value: unknown, where: string): void {
  const item = record(value, where);
  must(typeof item.record_id === "string" && ID.test(item.record_id), `${where}.record_id`, "must be a record id");
  text(item.computed_at, `${where}.computed_at`);
  const differs = list(item.differs, `${where}.differs`);
  must(differs.every((name, i) => DIFFERS.includes(name as never)
    && (i === 0 || DIFFERS.indexOf(differs[i - 1] as never) < DIFFERS.indexOf(name as never))), `${where}.differs`,
  "must name the long history, the method or the report, in that order");
  must(item.standing === (differs.length ? "earlier" : "current"), `${where}.standing`,
    "must be current exactly when nothing differs");
  readReport(item.report, `${where}.report`);
}

function readInputs(value: unknown, where: string, report: Report): void {
  const detail = record(value, where);
  must(detail.version === INPUTS_VERSION, `${where}.version`, `must be ${INPUTS_VERSION}`);
  text(detail.note, `${where}.note`);
  const target = record(detail.target, `${where}.target`);
  must(target.week === report.target.week, `${where}.target.week`, "must be the report's target");
  dates(target.dates, `${where}.target.dates`);
  const episodes = list(detail.episodes, `${where}.episodes`);
  must(JSON.stringify(episodes.map((item) => isRec(item) && item.week))
    === JSON.stringify(report.result.episodes.map((episode) => episode.week)), `${where}.episodes`,
  "must list the report's episodes");
  episodes.forEach((item, i) => {
    const episode = record(item, `${where}.episodes[${i}]`);
    for (const name of ["dates", "common_with_target", "path_through_target_inputs", "path_through_target_path"]) {
      dates(episode[name], `${where}.episodes[${i}].${name}`);
    }
    must(JSON.stringify(episode.common_with_target) === JSON.stringify(report.result.episodes[i].shared_inputs.dates),
      `${where}.episodes[${i}].common_with_target`, "must be the report's shared input dates");
  });
}

/** The page's view, checked; throws Refusal naming the place and the rule. */
export function readAnalogues(body: unknown): AnaloguesView {
  const view = record(body, "view");
  must(view.view_version === ANALOGUES_VIEW_VERSION, "view_version", `must be ${ANALOGUES_VIEW_VERSION}`);
  must(view.series_id === ANALOGUES_SERIES, "series_id", `must be ${ANALOGUES_SERIES}`);
  must(STATES.includes(view.state as never), "state", "must be a known state");
  if (view.state !== "ready") {
    text(view.problem, "problem");
    must(view.state === "changed" ? view.command === null : isText(view.command), "command",
      view.state === "changed" ? "must be null" : "must give the command for the missing step");
    must(view.report === null && view.stored === null && view.input_detail === null, "report",
      "no report runs in this state");
    return view as unknown as AnaloguesView;
  }
  must(view.problem === null && view.command === null, "problem", "must be null when ready");
  const report = readReport(view.report);
  const gaps = list(view.gaps, "gaps");
  gaps.forEach((row, i) => {
    must(Array.isArray(row) && row.length === 2 && isDate(row[0]), `gaps[${i}]`, "must be a week and its gap");
    if (row[1] !== null) signed(row[1], `gaps[${i}]`);
    must(i === 0 || (gaps[i - 1] as string[])[0] < row[0], `gaps[${i}]`, "must follow the week before");
  });
  if (view.stored === null) text(view.stored_problem, "stored_problem");
  else {
    must(view.stored_problem === null, "stored_problem", "must be null when the stored list is shown");
    list(view.stored, "stored").forEach((item, i) => readStored(item, `stored[${i}]`));
  }
  must(view.newer_weeks === null || (isInt(view.newer_weeks) && view.newer_weeks >= 0), "newer_weeks",
    "must be a count or null");
  texts(view.newer_commands, "newer_commands");
  textOrNull(view.newer_words, "newer_words");
  must((view.newer_words === null) === ((view.newer_commands as unknown[]).length === 0), "newer_words",
    "must come with the commands that extend the long history");
  textOrNull(view.weekly_problem, "weekly_problem");
  must(view.method_sha256 === null || (typeof view.method_sha256 === "string" && ID.test(view.method_sha256)),
    "method_sha256", "must be a SHA-256 or null");
  readInputs(view.input_detail, "input_detail", report);
  return view as unknown as AnaloguesView;
}

export function analoguesRefusal(body: unknown): string | null {
  try {
    readAnalogues(body);
    return null;
  } catch (error) {
    if (error instanceof Refusal) return error.message;
    throw error;
  }
}

// ------------------------------------------------------------------------------------------------ route

/** /fuels/analogues and its ?week=YYYY-MM-DD; "not-found" for a week that is not a calendar date; null elsewhere. */
export function analoguesLocation(pathname: string, search: string):
  { page: "fuels-analogues"; week: string | null } | "not-found" | null {
  if (!/^\/fuels\/analogues\/?$/.test(pathname)) return null;
  const weeks = new URLSearchParams(search).getAll("week");
  if (weeks.length === 0) return { page: "fuels-analogues", week: null };
  return weeks.length === 1 && isDate(weeks[0]) ? { page: "fuels-analogues", week: weeks[0] } : "not-found";
}

// ------------------------------------------------------------------------------------------------ requests

const detailOf = (body: unknown): string | null =>
  isRec(body) && typeof body.detail === "string" ? body.detail : null;

/** GET the view. 200 and 409 carry a view (409: no report runs); 404 and 422 a reason in words. */
export async function fetchAnalogues(week: string | null, signal?: AbortSignal): Promise<Loaded<AnaloguesView>> {
  const url = `/api/analogues/${ANALOGUES_SERIES}${week === null ? "" : `?week=${encodeURIComponent(week)}`}`;
  let response: Response;
  try {
    response = await fetch(url, { signal, headers: { Accept: "application/json", ...accountBinding() } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  if (response.status === 200 || response.status === 409) {
    try {
      const view = readAnalogues(body);
      const blocked = view.state === "method_not_frozen" || view.state === "changed";
      if (blocked !== (response.status === 409)) {
        return { state: "error", message: "The reply's status and its state disagree; nothing is shown." };
      }
      return { state: "ready", data: view };
    } catch (error) {
      if (error instanceof Refusal) return { state: "error", message: `The reply could not be read: ${error.message}` };
      throw error;
    }
  }
  const message = detailOf(body) ?? `Unexpected response (${response.status})`;
  if (response.status === 404 || response.status === 422) return { state: "missing", message };
  if (response.status === 503) return { state: "not-prepared", message };
  return { state: "error", message };
}

export type StoreResult =
  | { state: "created"; record_id: string; computed_at: string }
  | { state: "reused"; record_id: string; computed_at: string }
  | { state: "conflict" | "invalid" | "refused" | "unconfirmed"; message: string };

/** POST once: the server computes and stores its own report for the week. Nothing is retried. */
export async function storeReport(week: string): Promise<StoreResult> {
  let response: Response;
  try {
    response = await fetch(`/api/analogues/${ANALOGUES_SERIES}/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json", [STORE_HEADER]: "1", ...accountBinding() },
      body: JSON.stringify({ store_report: true, week }),
    });
  } catch {
    return { state: "unconfirmed", message: "No reply arrived from the local server; nothing is retried." };
  }
  const body: unknown = await response.json().catch(() => null);
  if (response.status === 201 || response.status === 200) {
    const created = response.status === 201;
    if (isRec(body) && body.created === created && typeof body.record_id === "string" && ID.test(body.record_id)
      && isText(body.computed_at)) {
      return { state: created ? "created" : "reused", record_id: body.record_id, computed_at: body.computed_at };
    }
    return { state: "unconfirmed", message: "The server answered, but its reply could not be read; nothing is retried." };
  }
  const message = detailOf(body) ?? `Unexpected response (${response.status})`;
  if (response.status === 409) return { state: "conflict", message };
  if ([401, 403, 428].includes(response.status)) return { state: "refused", message };
  if ([400, 404, 413, 415, 422].includes(response.status)) return { state: "invalid", message };
  return { state: "unconfirmed", message: `The server answered with an error: ${message}.` };
}

// ------------------------------------------------------------------------------------------------ drawing helpers

export const numberOf = (value: string | null): number | null => (value === null ? null : Number(value));

/** The weeks a path lacks. */
export const missingWeeks = (path: PathRow[]): number[] => path.filter(([, value]) => value === null).map(([k]) => k);

/** A path split at every week without a gap: a gap stays a gap, never drawn through. */
export function segments(path: PathRow[]): [number, number][][] {
  const out: [number, number][][] = [];
  let current: [number, number][] = [];
  for (const [k, value] of path) {
    if (value === null) {
      if (current.length) out.push(current);
      current = [];
    } else current.push([k, Number(value)]);
  }
  if (current.length) out.push(current);
  return out;
}

/** Per week, the range (or the middle half, by rank) of the values the paths hold there. */
export function envelope(paths: PathRow[][], inner = false): [number, number, number][] {
  const byWeek = new Map<number, number[]>();
  for (const path of paths) {
    for (const [k, value] of path) if (value !== null) byWeek.set(k, [...(byWeek.get(k) ?? []), Number(value)]);
  }
  return [...byWeek.entries()].sort((a, b) => a[0] - b[0]).map(([k, values]) => {
    const sorted = [...values].sort((a, b) => a - b);
    if (!inner) return [k, sorted[0], sorted[sorted.length - 1]];
    const top = Math.floor((3 * sorted.length) / 4) - (sorted.length % 4 === 0 ? 1 : 0);
    return [k, sorted[Math.floor(sorted.length / 4)], sorted[Math.max(top, 0)]];
  });
}

export function niceTicks(low: number, high: number, count = 6): number[] {
  const raw = Math.max(high - low, 1e-9) / count;
  const step = [0.5, 1, 2, 2.5, 5, 10, 20, 25, 50].find((s) => s >= raw) ?? 50;
  const ticks: number[] = [];
  for (let value = step * Math.floor(low / step); value <= high + 1e-9; value += step) {
    if (value >= low - 1e-9) ticks.push(Math.round(value * 1e6) / 1e6);
  }
  return ticks;
}

export const scale = (d0: number, d1: number, r0: number, r1: number) =>
  (value: number) => r0 + ((value - d0) * (r1 - r0)) / (d1 - d0);

/** The y-range of the event-time panel: every path drawn, and 0. */
export function yDomain(report: Report): [number, number] {
  const values: number[] = [];
  const add = (path: PathRow[] | undefined) => path?.forEach(([, v]) => { if (v !== null) values.push(Number(v)); });
  report.references?.season.paths.forEach((row) => add(row.path));
  report.result.episodes.forEach((episode) => add(episode.path));
  add(report.target.path);
  add(report.result.nearest?.path);
  if (!values.length) return [-10, 10];
  const low = Math.min(...values, 0);
  const high = Math.max(...values, 0);
  const pad = (high - low) * 0.06 + 0.5;
  return [low - pad, high + pad];
}

/** The season band, as runs of consecutive weeks that some year holds: a week no year holds breaks the band. */
export function envelopeRuns(paths: PathRow[][], inner = false): [number, number, number][][] {
  const runs: [number, number, number][][] = [];
  for (const row of envelope(paths, inner)) {
    const last = runs.at(-1)?.at(-1);
    if (last && row[0] === last[0] + 1) runs.at(-1)!.push(row);
    else runs.push([row]);
  }
  return runs;
}

const DAY_MS = 86_400_000;
export const dayNumber = (iso: string) => Math.round(Date.parse(`${iso}T00:00:00Z`) / DAY_MS);
const isoOf = (day: number) => new Date(day * DAY_MS).toISOString().slice(0, 10);

/** The whole history as drawable pieces [day number, gap]: broken at a week without a gap and at a Friday the long
 * history does not list (an absent week has no row, so consecutive rows more than 7 days apart break the line). */
export function calendarSegments(gaps: [string, string | null][]): [number, number][][] {
  const out: [number, number][][] = [];
  let current: [number, number][] = [];
  let previous: number | null = null;
  for (const [iso, value] of gaps) {
    const day = dayNumber(iso);
    if (value === null || (previous !== null && day - previous > 7)) {
      if (current.length) out.push(current);
      current = [];
    }
    if (value !== null) current.push([day, Number(value)]);
    previous = day;
  }
  if (current.length) out.push(current);
  return out;
}

/** The Fridays between the first and last row that the history does not list. */
export function absentWeeks(gaps: [string, string | null][]): string[] {
  const out: string[] = [];
  for (let i = 1; i < gaps.length; i++) {
    for (let day = dayNumber(gaps[i - 1][0]) + 7; day < dayNumber(gaps[i][0]); day += 7) out.push(isoOf(day));
  }
  return out;
}

/** What the calendar panel spans, or null when there is nothing to draw (fewer than two weeks, or no gap at all). */
export function calendarDomain(gaps: [string, string | null][]):
  { first: string; last: string; low: number; high: number } | null {
  const values = gaps.flatMap(([, value]) => (value === null ? [] : [Number(value)]));
  if (gaps.length < 2 || !values.length) return null;
  return { first: gaps[0][0], last: gaps[gaps.length - 1][0], low: Math.min(...values, 0), high: Math.max(...values, 0) };
}

/** The words shown after a save. An answer that is not confirmed never says that nothing was stored. */
export function saveWords(saved: StoreResult): string {
  if (saved.state === "created") {
    return `${WORDS.created} Record ${saved.record_id.slice(0, 12)}, computed ${saved.computed_at}.`;
  }
  if (saved.state === "reused") {
    return `${WORDS.reused} Record ${saved.record_id.slice(0, 12)}, first computed ${saved.computed_at}.`;
  }
  if (saved.state === "conflict") return `Not stored: ${saved.message} The live report above stands; nothing was written.`;
  if (saved.state === "unconfirmed") {
    return `${WORDS.unconfirmed}: ${saved.message} The stored list below is read again to show what is held.`;
  }
  return `Not stored: ${saved.message}`;
}
