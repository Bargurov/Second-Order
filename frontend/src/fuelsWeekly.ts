// The weekly figures' reply (/api/fuels/weekly, fuels-weekly-view-0.3, second_order/fuels_weekly_view.py), read
// fail-closed like the price reader. A value appears only on a verified series. Every change is recomputed here from the
// two figures served, every five-year range and position from the five weeks served, the capacity note from the
// capacity observations it serves for utilization's two weeks (checked against capacity's history wherever its 52
// weeks reach), and each "behind" from the retrieval day of the row's own file (exact fractions, copperNumbers.ts, never
// floats): since 0.2 each series is read from the newest file that requested it, and each row names that file. Each
// refusal names its place and rule, never a value. Nothing here requests anything outside this server.
import type { Loaded } from "./api";
import { equal, lessThan, ofPlain, sub, type Rat } from "./copperNumbers.ts";
import { isRec, refuse, Refusal } from "./copperTools.ts";
import { sparklinePath } from "./fuelsBarrel.ts";

export const FUELS_WEEKLY_VIEW_VERSION = "fuels-weekly-view-0.3";
export const WEEKLY_ROLES = ["utilization", "gross_inputs", "crude_input", "capacity", "gasoline_stocks",
  "finished_gasoline", "blending_components", "distillate_stocks", "distillate_0_15", "distillate_15_500",
  "distillate_over_500"] as const;
const SNAPSHOT_STATES = ["verified", "missing", "changed"] as const;
const SERIES_STATES = ["verified", "missing", "refused", "terms_changed"] as const;
const VISIBLE = ["utilization", "gross_inputs", "gasoline_stocks", "distillate_stocks"];
const RANGE_ROLES = ["gasoline_stocks", "distillate_stocks"];
const INPUT_ROLES = ["utilization", "gross_inputs", "crude_input", "capacity"];
const BEHIND_DAYS = 13;
const HISTORY_WEEKS = 52;
const YEARS_BACK = 5;
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";

export type WeeklyRole = (typeof WEEKLY_ROLES)[number];
export type WeeklyKind = "share" | "rate" | "stock";
export interface WeekValue { week: string; value: string | null }
export interface WeeklyRange {
  state: "computed" | "unavailable"; problem: string | null;
  weeks: { year: number; target: string; week: string; held: boolean; value: string | null }[];
  low: string | null; high: string | null; position: "below" | "within" | "above" | null;
}
export interface CapacityWeek { week: string; held: boolean; value: string | null }
/** The file a row is read from: the newest that requested its series; `alone` when it requested this series alone;
 * `source` "history_file" when it was read from EIA's history file (`--history-file`), else "api". */
export interface RowFile { id: string; retrieved_at: string; retrieved_on: string; alone: boolean;
  source: "api" | "history_file" }
export interface CapacityNote {
  state: "changed" | "unchanged" | "unavailable"; weeks: [CapacityWeek, CapacityWeek]; change: string | null;
  problem: string | null;
}
export interface WeeklySeries {
  series_id: string; role: WeeklyRole; label: string; unit: string; kind: WeeklyKind; visible: boolean;
  has_range: boolean; state: (typeof SERIES_STATES)[number]; problem: string | null; url: string; attribution: string;
  published_on: null; latest: WeekValue | null; latest_problem: string | null; previous: WeekValue | null;
  change: { value: string; word: "build" | "draw" | null } | null; change_problem: string | null;
  behind: { days: number } | null; history: [string, string | null][]; range: WeeklyRange | null;
  capacity: CapacityNote | null; snapshot: RowFile | null;
}
export interface WeeklyView {
  view_version: string; provider_called: false; synthetic?: true; frequency: "weekly"; credit: string; terms: unknown;
  sources: { version: string; sha256: string };
  snapshot: { state: (typeof SNAPSHOT_STATES)[number]; problem: string | null; id: string | null;
    retrieved_at: string | null; retrieved_on: string | null; adapter_version: string | null };
  week_ending: string | null; series: WeeklySeries[];
}

const KIND_OF: Record<WeeklyRole, WeeklyKind> = Object.fromEntries(WEEKLY_ROLES.map((role) => [role,
  role === "utilization" ? "share" : INPUT_ROLES.includes(role) ? "rate" : "stock"])) as Record<WeeklyRole, WeeklyKind>;
const UNIT_OF: Record<WeeklyRole, string> = Object.fromEntries(WEEKLY_ROLES.map((role) => [role,
  role === "utilization" ? "percent" : role === "capacity" ? "kb_per_calendar_day"
    : KIND_OF[role] === "rate" ? "kb_per_day" : "kb"])) as Record<WeeklyRole, string>;

function must(condition: unknown, where: string, rule: string): asserts condition {
  if (!condition) refuse(where, rule);
}
const isText = (value: unknown): value is string => typeof value === "string" && value !== "";
const isDate = (value: unknown): value is string => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(`${value}T00:00:00Z`)) && new Date(`${value}T00:00:00Z`).toISOString().startsWith(value);

// ------------------------------------------------------------------------------------------------ calendar

const DAY_MS = 86_400_000;
const dayNumber = (iso: string) => Math.round(Date.parse(`${iso}T00:00:00Z`) / DAY_MS);
const isoOf = (day: number) => new Date(day * DAY_MS).toISOString().slice(0, 10);
const plusDays = (iso: string, days: number) => isoOf(dayNumber(iso) + days);

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
  "November", "December"];
/** "30 October 2026", the form the server's reasons use (second_order/fuels_weekly_range.py, _long_date). */
export const longDay = (iso: string): string =>
  `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;

export const isFriday = (iso: string): boolean => isDate(iso) && new Date(`${iso}T00:00:00Z`).getUTCDay() === 5;

function nearestFriday(target: string): string {
  const weekday = (new Date(`${target}T00:00:00Z`).getUTCDay() + 6) % 7; // Monday is 0, as in Python.
  const offset = ((((4 - weekday + 3) % 7) + 7) % 7) - 3;
  return plusDays(target, offset);
}

/** The five equivalent weeks of the five years before `latest`: the Friday nearest the same calendar day, a 29 February
 * falling on 28 February in a year without one (the same rule as second_order/fuels_weekly_range.py). */
export function referenceWeeks(latest: string): { year: number; target: string; week: string }[] {
  const [year, month, day] = latest.split("-").map(Number);
  const pad = (n: number) => String(n).padStart(2, "0");
  const out = [];
  for (let back = 1; back <= YEARS_BACK; back += 1) {
    const y = year - back;
    const leap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
    const target = `${y}-${pad(month)}-${pad(month === 2 && day === 29 && !leap ? 28 : day)}`;
    out.push({ year: y, target, week: nearestFriday(target) });
  }
  return out;
}

// ------------------------------------------------------------------------------------------------ the line

/** The rows as held, with a break marker [week, null] between two rows more than seven days apart (the marker's week
 * is seven days after the earlier row). It never adds a value: a missing week is a gap in the line, not a point. */
export function weeklyLineBreaks(history: [string, string | null][]): [string, string | null][] {
  const out: [string, string | null][] = [];
  history.forEach((row, index) => {
    if (index > 0 && dayNumber(row[0]) - dayNumber(history[index - 1][0]) > 7) {
      out.push([plusDays(history[index - 1][0], 7), null]);
    }
    out.push(row);
  });
  return out;
}

export const weeklyLinePath = (history: [string, string | null][], width: number, height: number): string =>
  sparklinePath(weeklyLineBreaks(history), width, height);

// ------------------------------------------------------------------------------------------------ reading

function exact(value: unknown, where: string): Rat {
  const parsed = ofPlain(value);
  return parsed === null ? refuse(where, "is not a plain decimal") : parsed;
}
const exactOrNull = (value: unknown, where: string): Rat | null => (value === null ? null : exact(value, where));
const sameValue = (a: Rat | null, b: Rat | null) => (a === null || b === null ? a === b : equal(a, b));
const oneOf = (list: readonly string[], value: unknown) => typeof value === "string" && list.includes(value);

function historyOf(row: WeeklySeries, where: string): Map<string, Rat | null> {
  must(Array.isArray(row.history), `${where}.history`, "is not a list");
  const out = new Map<string, Rat | null>();
  let last = "";
  for (const point of row.history) {
    must(Array.isArray(point) && point.length === 2 && isDate(point[0]), `${where}.history`, "holds a malformed point");
    must(isFriday(point[0]), `${where}.history`, "holds a week that is not a Friday");
    must(point[0] > last, `${where}.history`, "does not ascend by week");
    last = point[0];
    out.set(point[0], exactOrNull(point[1], `${where}.history`));
  }
  return out;
}

function checkWeek(item: unknown, history: Map<string, Rat | null>, where: string): { week: string; value: Rat | null } {
  must(isRec(item) && isDate(item.week) && "value" in item, where, "is not a week and a value");
  must(isFriday(item.week), `${where}.week`, "is not a Friday");
  const value = exactOrNull(item.value, `${where}.value`);
  must(history.has(item.week) && sameValue(history.get(item.week) as Rat | null, value), `${where}.value`,
    "is not the history's value for that week");
  return { week: item.week, value };
}

function checkEmpty(row: WeeklySeries, where: string) {
  must(isText(row.problem), `${where}.problem`, "is missing although the series is not verified");
  for (const field of ["latest", "previous", "change", "behind", "range", "capacity", "latest_problem", "change_problem"] as const) {
    must(row[field] === null, `${where}.${field}`, "shows a value although the series is not verified");
  }
  must(Array.isArray(row.history) && row.history.length === 0, `${where}.history`, "has rows although the series is not verified");
}

function checkChange(row: WeeklySeries, history: Map<string, Rat | null>, latest: { week: string; value: Rat | null },
  where: string) {
  const previousWeek = plusDays(latest.week, -7);
  if (latest.value === null) {
    must(isText(row.latest_problem), `${where}.latest_problem`, "is missing although EIA gave no value for the latest week");
    must(row.change === null && row.change_problem === null, `${where}.change`, "is shown without a latest value");
    must(row.previous === null || isRec(row.previous), `${where}.previous`, "is not a week");
  } else {
    must(row.latest_problem === null, `${where}.latest_problem`, "is set although the latest week has a value");
  }
  if (row.previous === null) {
    must(!history.has(previousWeek), `${where}.previous`, "is missing although the week seven days earlier is held");
  } else {
    must(isRec(row.previous) && row.previous.week === previousWeek, `${where}.previous.week`,
      "is not seven days before the latest week");
    checkWeek(row.previous, history, `${where}.previous`);
  }
  if (latest.value === null) return;
  const before = row.previous === null ? null : history.get(previousWeek) as Rat | null;
  if (before === null) {
    must(row.change === null, `${where}.change`, "is shown without the earlier week's value");
    must(isText(row.change_problem), `${where}.change_problem`, "does not say why the change is withheld");
    return;
  }
  must(row.change_problem === null, `${where}.change_problem`, "is set although the change can be computed");
  const change = row.change;
  must(isRec(change), `${where}.change`, "is missing although both weeks have values");
  const difference = sub(latest.value, before);
  must(equal(exact(change.value, `${where}.change.value`), difference), `${where}.change`,
    "is not the latest figure minus the earlier one");
  const word = row.kind !== "stock" || difference.n === 0n ? null : difference.n > 0n ? "build" : "draw";
  must(change.word === word, `${where}.change.word`, "does not follow the sign of the change");
}

function checkRange(row: WeeklySeries, latest: { week: string; value: Rat | null },
  where: string) {
  const range = row.range;
  if (!row.has_range || latest.value === null) {
    must(range === null, `${where}.range`, row.has_range ? "is shown without a latest value" : "is shown on a series without one");
    return;
  }
  must(isRec(range) && oneOf(["computed", "unavailable"], range.state) && Array.isArray(range.weeks), `${where}.range`,
    "is missing or malformed");
  const expected = referenceWeeks(latest.week);
  must(range.weeks.length === expected.length && range.weeks.every((item, index) => isRec(item)
    && item.year === expected[index].year && item.target === expected[index].target
    && item.week === expected[index].week), `${where}.range.weeks`, "are not the equivalent weeks of the five years before");
  // The five weeks lie beyond the 52-week history, so only their own consistency can be read here.
  const levels: Rat[] = [];
  let gap = false;
  for (const item of range.weeks) {
    must(typeof item.held === "boolean", `${where}.range.weeks`, "has a week without a held flag");
    const value = exactOrNull(item.value, `${where}.range.weeks`);
    must(item.held || value === null, `${where}.range.weeks`, "holds a level for a week that is not held");
    if (value === null) gap = true; else levels.push(value);
  }
  if (gap) {
    must(range.state === "unavailable" && isText(range.problem) && range.low === null && range.high === null
      && range.position === null, `${where}.range`, "is not withheld although a selected week is not held or is null");
    return;
  }
  must(range.state === "computed" && range.problem === null, `${where}.range.state`,
    "is withheld although all five weeks are held");
  const low = levels.reduce((a, b) => (lessThan(b, a) ? b : a));
  const high = levels.reduce((a, b) => (lessThan(a, b) ? b : a));
  must(equal(exact(range.low, `${where}.range.low`), low), `${where}.range.low`, "is not the minimum of its five weeks");
  must(equal(exact(range.high, `${where}.range.high`), high), `${where}.range.high`, "is not the maximum of its five weeks");
  const position = lessThan(latest.value, low) ? "below" : lessThan(high, latest.value) ? "above" : "within";
  must(range.position === position, `${where}.range.position`, "does not follow the latest figure and the range");
}

const CAPACITY_UNAVAILABLE = "The capacity comparison is not available: ";
const UTILIZATION_NO_CHANGE = "utilization has no change for the week. ";

/** One of the note's two capacity observations. Inside capacity's 52 weeks it must be capacity's own row for that week;
 * after capacity's latest week, or when capacity is not verified, nothing is held; before the 52 weeks the history served
 * cannot show the week, so only its own consistency is read here (as with the range's five weeks). */
function checkCapacityWeek(item: unknown, week: string, history: Map<string, Rat | null> | null,
  where: string): { week: string; held: boolean; value: Rat | null } {
  must(isRec(item) && item.week === week, `${where}.week`,
    "is not utilization's latest week or the one seven days before it");
  must(typeof item.held === "boolean" && "value" in item, where, "is not a week, a held flag and a value");
  const value = exactOrNull(item.value, `${where}.value`);
  must(item.held || value === null, `${where}.value`, "is given for a week that is not held");
  const last = history === null ? undefined : [...history.keys()].pop();
  if (history === null || last === undefined) {
    must(!item.held, `${where}.held`, "is held although the capacity series is not verified");
  } else if (week > last) {
    must(!item.held, `${where}.held`, "is held after capacity's latest week");
  } else if (dayNumber(last) - dayNumber(week) < HISTORY_WEEKS * 7) {
    must(item.held === history.has(week) && (!item.held || sameValue(history.get(week) as Rat | null, value)), where,
      "is not capacity's own figure for that week");
  }
  return { week, held: item.held, value };
}

function checkCapacity(row: WeeklySeries, capacity: WeeklySeries | undefined, latest: { week: string } | null,
  where: string) {
  const note = row.capacity;
  if (row.role !== "utilization" || latest === null) {
    must(note === null, `${where}.capacity`, "is shown outside a verified utilization series");
    return;
  }
  must(isRec(note) && oneOf(["changed", "unchanged", "unavailable"], note.state), `${where}.capacity`,
    "is missing or has an unknown state");
  const weeks = [plusDays(latest.week, -7), latest.week];
  must(Array.isArray(note.weeks) && note.weeks.length === 2, `${where}.capacity.weeks`,
    "are not utilization's latest week and the one seven days before it");
  const history = capacity?.state === "verified" ? historyOf(capacity, "capacity") : null;
  const observed = weeks.map((week, index) => checkCapacityWeek(note.weeks[index], week, history,
    `${where}.capacity.weeks[${index}]`));
  if (row.change === null) {
    must(note.state === "unavailable" && note.change === null && isText(note.problem)
      && note.problem.startsWith(`${CAPACITY_UNAVAILABLE}${UTILIZATION_NO_CHANGE}`), `${where}.capacity.state`,
    "is not withheld although utilization has no change for the week");
    return;
  }
  const missing = observed.find((item) => !item.held || item.value === null);
  if (missing !== undefined) {
    must(note.state === "unavailable" && note.change === null, `${where}.capacity.state`,
      "is not withheld although capacity is not held or is null on one of the weeks");
    const reason = missing.held ? `EIA gave no value for the week ending ${longDay(missing.week)}.`
      : `No figure is held for the week ending ${longDay(missing.week)}.`;
    must(note.problem === `${CAPACITY_UNAVAILABLE}${reason}`, `${where}.capacity.problem`,
      "does not name the first capacity week that is not held or has no value, and which of the two it is");
    return;
  }
  const difference = sub(observed[1].value as Rat, observed[0].value as Rat);
  must(note.problem === null && note.state === (difference.n === 0n ? "unchanged" : "changed"),
    `${where}.capacity.state`, "does not follow capacity's two values");
  must(difference.n === 0n ? note.change === null : note.change !== null && equal(exact(note.change, `${where}.capacity.change`), difference),
    `${where}.capacity.change`, "is not capacity's change over the week");
}

function checkFile(file: unknown, where: string): void {
  if (file === null) return;
  must(isRec(file) && Object.keys(file).length === 5 && typeof file.id === "string" && /^[0-9a-f]{64}$/.test(file.id)
    && isText(file.retrieved_at) && isDate(file.retrieved_on) && typeof file.alone === "boolean"
    && (file.source === "api" || file.source === "history_file"), `${where}.snapshot`,
  "is not a file's id, retrieval time, retrieval day, alone and source");
}

function checkSeries(row: unknown, where: string): WeeklySeries {
  must(isRec(row), where, "is not a series");
  const view = row as unknown as WeeklySeries;
  must(oneOf(WEEKLY_ROLES, view.role), where, "has an unknown role");
  where = `${view.role}`;
  must(view.kind === KIND_OF[view.role], `${where}.kind`, "does not match the role");
  must(view.unit === UNIT_OF[view.role], `${where}.unit`, "does not match the role");
  must(view.visible === VISIBLE.includes(view.role), `${where}.visible`, "does not match the role");
  must(view.has_range === RANGE_ROLES.includes(view.role), `${where}.has_range`, "does not match the role");
  must(oneOf(SERIES_STATES, view.state), `${where}.state`, "is unknown");
  must(isText(view.series_id) && isText(view.label) && isText(view.url) && isText(view.attribution), where,
    "lacks its identity fields");
  must(view.published_on === null, `${where}.published_on`, "is given although EIA gives no publication date");
  checkFile(view.snapshot, where);
  if (view.state !== "verified") {
    checkEmpty(view, where);
    return view;
  }
  must(view.problem === null, `${where}.problem`, "is set on a verified series");
  must(view.snapshot !== null, `${where}.snapshot`, "is missing on a verified series");
  return view;
}

function checkVerified(row: WeeklySeries, capacity: WeeklySeries | undefined) {
  const where = row.role;
  const retrievedOn = (row.snapshot as RowFile).retrieved_on;  // the row's own file (checkSeries)
  const history = historyOf(row, where);
  must(history.size > 0 && history.size <= HISTORY_WEEKS + 1, `${where}.history`, "is empty or longer than a year of weeks");
  const latest = checkWeek(row.latest, history, `${where}.latest`);
  must(latest.week === [...history.keys()].pop(), `${where}.latest.week`, "is not the last week held");
  must(dayNumber(latest.week) - dayNumber([...history.keys()][0]) < HISTORY_WEEKS * 7, `${where}.history`,
    "reaches back more than 52 weeks");
  checkChange(row, history, latest, where);
  const days = dayNumber(retrievedOn) - dayNumber(latest.week);
  const behind = days > BEHIND_DAYS ? { days } : null;
  const got = row.behind;
  must(behind === null ? got === null : isRec(got) && Object.keys(got).length === 1 && got.days === behind.days,
    `${where}.behind`, "does not follow the latest week and the retrieval day");
  checkRange(row, latest, where);
  checkCapacity(row, capacity, latest, where);
}

/** The dates line's retrieval day: the one most verified rows' files share (the later day on a tie), so a one-series
 * file (fuels refresh --weekly-only --series) leaves the line on the other figures' day; without a verified row, the
 * newest file's day (snapshot.retrieved_on), as before 0.2. */
export function retrievedDay(view: WeeklyView): string | null {
  const days = view.series.filter((row) => row.state === "verified" && row.snapshot !== null)
    .map((row) => (row.snapshot as RowFile).retrieved_on);
  if (days.length === 0) return view.snapshot.retrieved_on;
  const count = (day: string) => days.filter((other) => other === day).length;
  return days.reduce((best, day) => (count(day) > count(best) || (count(day) === count(best) && day > best) ? day : best));
}

export function weeklyRefusal(body: unknown): string | null {
  try {
    must(isRec(body), "reply", "is not an object");
    const view = body as unknown as WeeklyView;
    must(view.view_version === FUELS_WEEKLY_VIEW_VERSION, "view_version", `expected ${FUELS_WEEKLY_VIEW_VERSION}`);
    must(view.provider_called === false, "provider_called", "a read never calls a provider");
    must(!("synthetic" in view) || view.synthetic === true, "synthetic", "is present but not true");
    must(view.frequency === "weekly", "frequency", "is not weekly");
    must(isRec(view.snapshot) && oneOf(SNAPSHOT_STATES, view.snapshot.state), "snapshot.state", "is unknown");
    must(Array.isArray(view.series) && view.series.length === WEEKLY_ROLES.length, "series", "is not the eleven series");
    const rows = view.series.map((row, index) => checkSeries(row, `series[${index}]`));
    must(new Set(rows.map((row) => row.role)).size === rows.length, "series", "repeats a role");
    const verified = rows.filter((row) => row.state === "verified");
    if (view.snapshot.state !== "verified") {
      must(verified.length === 0, "series", "is verified although the snapshot is not");
      for (const row of rows) must(row.snapshot === null, `${row.role}.snapshot`, "names a file although the snapshot is not verified");
    }
    if (verified.length > 0) {
      const retrievedOn = view.snapshot.retrieved_on;
      must(isDate(retrievedOn), "snapshot.retrieved_on", "is missing although a series is verified");
      const capacity = rows.find((row) => row.role === "capacity");
      for (const row of rows) {
        if (row.state === "verified") checkVerified(row, capacity);
      }
    }
    const weeks = rows.filter((row) => row.visible && row.latest !== null).map((row) => (row.latest as WeekValue).week);
    const shared = weeks.reduce<string | null>((best, week) => {
      const count = (w: string) => weeks.filter((x) => x === w).length;
      return best === null || count(week) > count(best) || (count(week) === count(best) && week > best) ? week : best;
    }, null);
    must(view.week_ending === shared, "week_ending", "is not the latest week most visible series share");
    return null;
  } catch (error) {
    if (error instanceof Refusal) return error.message;
    throw error;
  }
}

export async function fetchFuelsWeekly(signal: AbortSignal): Promise<Loaded<WeeklyView>> {
  let response: Response;
  try {
    response = await fetch("/api/fuels/weekly", { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = isRec(body) && typeof body.detail === "string" ? body.detail : `Unexpected response (${response.status}).`;
    return { state: response.status === 503 ? "not-prepared" : "error", message };
  }
  const refusal = weeklyRefusal(body);
  return refusal === null ? { state: "ready", data: body as WeeklyView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}
