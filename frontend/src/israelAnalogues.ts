import { need } from "./deskChains.ts";

type Observation = {
  month: string; headline: number; momentum: number; entering: number; leaving: number; rounding: number;
  path: (number | null)[];
};
export type SeasonalChange = { month: string; change: number };
export type Horizon = {
  change: number; scheduled: number; new: number; rounding: number; rate: number; season?: SeasonalChange[];
};
export type Episode = Observation & {
  binding: "H" | "M"; shared: string[]; forward: Record<"3" | "6" | "12", Horizon>;
};
export type Annual = { n: number; low: number; high: number; median: number };
export type Era = {
  first: string; eligible: number; pool: number; blocks: number; qualified: number;
  episodes: Episode[]; aside: { month: string; overlaps: string }[];
  verdict: "history_too_short" | "no_match" | "isolated_parallels" | "analogue_set";
  summary: Annual | null; references: { all: Annual; level: Annual | null } | null;
  checks: { path: string[] | null; distance: string[] | null; skipped: number; core: string[]; wider: string[] };
};
export type Comparison = {
  state: "ready"; lane: "reconstruction"; latest: string; retrieved: string; published: string | null;
  method: string; inputs: string; chain: number;
  printing: { checked: number; agree: number; differences: string[] };
  credit: { info: string; licence: string; date: string; product: string };
  target: Observation; bands: { H: number; M: number }; primary: Era; sensitivity: Era | null;
};
type Response = Comparison | { state: "unavailable"; message: string };

const month = (s: string) => /^\d{4}-(0[1-9]|1[012])$/.test(s);
const index = (s: string) => Number(s.slice(0, 4)) * 12 + Number(s.slice(5)) - 1;
const count = (n: number) => Number.isInteger(n) && n >= 0;
const list = (v: string[]) => Array.isArray(v) && v.every(x => typeof x === "string");
const digest = (v: string) => /^[0-9a-f]{64}$/.test(v);
const check = (ok: boolean) => need(ok, "Israel inflation", "invalid reconstruction");

function observation(row: Observation, target: string) {
  check(month(row.month) && row.month <= target &&
    [row.headline, row.momentum, row.entering, row.leaving, row.rounding].every(Number.isFinite));
  check(row.path.length === 25 && row.path[12] === row.headline && row.path.every((v, i) =>
    v === null || (Number.isFinite(v) && index(row.month) + i - 12 <= index(target))));
}

function annual(a: Annual) {
  check(count(a.n) && a.n >= 5 && [a.low, a.high, a.median].every(Number.isFinite) &&
    a.low <= a.median && a.median <= a.high);
}

function era(data: Era, first: string, target: string) {
  check(data.first === first && [data.pool, data.blocks, data.eligible, data.qualified, data.checks.skipped].every(count));
  check(Array.isArray(data.aside) && data.aside.every(x => month(x.month) && month(x.overlaps)));
  check([data.checks.path, data.checks.distance].every(v => v === null || list(v)) &&
    list(data.checks.core) && list(data.checks.wider));
  let previous = index(first) - 12;
  for (const e of data.episodes) {
    observation(e, target);
    check(index(e.month) >= index(first) + 15 && index(e.month) >= previous + 12 &&
      index(e.month) + 12 <= index(target) && list(e.shared) && ["H", "M"].includes(e.binding));
    previous = index(e.month);
    for (const h of ["3", "6", "12"] as const) {
      const v = e.forward[h];
      check([v.change, v.scheduled, v.new, v.rounding, v.rate].every(Number.isFinite));
      if (h !== "12") check(Array.isArray(v.season) && v.season.every(s =>
        month(s.month) && s.month >= first && s.month !== e.month && s.month.slice(5) === e.month.slice(5) &&
        index(s.month) + Number(h) <= index(target) && Number.isFinite(s.change)));
    }
  }
  const n = data.episodes.length;
  check(data.pool >= 10 || n === 0);
  check(data.verdict === (data.pool < 10 ? "history_too_short" :
    n === 0 ? "no_match" : n < 5 ? "isolated_parallels" : "analogue_set"));
  if (data.verdict === "analogue_set") {
    check(data.summary?.n === n && data.references?.all.n === data.eligible);
    annual(data.summary!);
    annual(data.references!.all);
    if (data.references!.level) annual(data.references!.level);
  } else check(data.summary === null && data.references === null);
}

export function readComparison(raw: unknown): Response {
  const r = raw as Response;
  if (r.state === "unavailable") {
    check(typeof r.message === "string");
    return r;
  }
  check(r.state === "ready" && r.lane === "reconstruction" && month(r.latest) && digest(r.inputs) && digest(r.method));
  check(count(r.chain) && typeof r.retrieved === "string" && (r.published === null || typeof r.published === "string"));
  check(count(r.printing.checked) && count(r.printing.agree) && list(r.printing.differences) &&
    r.printing.differences.every(month) && r.printing.checked === r.printing.agree + r.printing.differences.length);
  check(new URL(r.credit.info).origin === "https://api.cbs.gov.il" &&
    new URL(r.credit.licence).origin === "https://www.cbs.gov.il" &&
    typeof r.credit.product === "string" && typeof r.credit.date === "string");
  check([r.bands.H, r.bands.M].every(b => Number.isFinite(b) && b > 0));
  check(r.target.month >= "2000-05" && r.target.month <= r.latest);
  observation(r.target, r.target.month);
  era(r.primary, "1999-01", r.target.month);
  if (r.sensitivity !== null) era(r.sensitivity, "2003-01", r.target.month);
  return r;
}

export function replayMonths(latest: string) {
  const months: string[] = [];
  for (let n = index(latest); n >= index("2000-05"); n--)
    months.push(String(Math.floor(n / 12)) + "-" + String(n % 12 + 1).padStart(2, "0"));
  return months;
}

export function formatChange(value: number, unit = "%", digits = 1): string {
  const text = Math.abs(value).toFixed(digits);
  const sign = Number(text) === 0 ? "" : value < 0 ? "−" : "+";
  return sign + text + (unit === "%" ? "%" : " " + unit);
}
