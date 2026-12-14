// A replay is a view of one stored retrieval and, if loaded, its predecessor. Never infer an older figure
// from first_held (the first listing can be null), today's condition, or the provider's publication metadata.
import type { Observation, SeriesPage, VintageView } from "./dataHubTypes.ts";
import { defaultAgainst } from "./dataHubShow.ts";

type Receipt = {
  id: string; at: string; window: VintageView["window"]; earlierTerms: boolean; observations?: Observation[];
};
type Change = "Revised" | "Null to value" | "Value to null" | "Now listed" | "No longer listed" | "New period"
  | "Unchanged";
export interface ReplayRow {
  period: string;
  firstHeld: string;
  value?: string | null;
  previous?: string | null;
  change?: Change;
}
interface Replay {
  status: "unavailable" | "before" | "not-loaded" | "ready";
  current?: Pick<Receipt, "id" | "at" | "earlierTerms">;
  previous?: Replay["current"];
  rows: ReplayRow[];
  withheld: number;
}

/** UTC ISO keys sort by instant. Date.parse alone would assume a local zone, roll impossible dates
 * forward and collapse receipts that differ by less than a millisecond. */
export function receiptTime(input: string): string | null {
  const parts = /^(\d{4}-\d\d-\d\d)T([01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.(\d{1,6}))?(Z|[+-]\d\d:\d\d)$/.exec(input);
  if (!parts) return null;
  const date = new Date(parts[1]);
  const ms = Date.parse(input);
  if (!Number.isFinite(ms) || !Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== parts[1]) return null;
  return new Date(ms).toISOString().slice(0, 19) + "." + (parts[3] ?? "").padEnd(6, "0") + "Z";
}

/** A CBS composite has no single receipt. A selected CBS vintage is comparable only within its own month. */
export function receipts(page: SeriesPage): Receipt[] {
  const selected = page.selected;
  if (page.restriction !== null || page.header.state === "unverifiable" || page.observations_basis !== "selected_vintage"
      || selected?.state !== "stored" || !selected.vintage_id) return [];
  const comparison = defaultAgainst(page.revisions, selected.vintage_id);
  const timeline = new Map(page.timeline.map(v => [v.vintage_id, v]));
  if (timeline.size !== page.timeline.length) return [];
  const found: Receipt[] = [];
  const ids = new Set<string>();
  for (const v of page.vintages) {
    if (v.state !== "stored") continue;
    if (selected.kind === "cbs_version" && (!selected.window || v.window?.[0] !== selected.window[0])) continue;
    const at = receiptTime(v.retrieved_at);
    const id = v.vintage_id;
    const event = timeline.get(id);
    if (!at || !id || ids.has(id) || event?.state !== "stored" || receiptTime(event.retrieved_at) !== at) return [];
    ids.add(id);
    const chosen = id === selected.vintage_id;
    if (chosen && receiptTime(selected.retrieved_at) !== at) return [];
    const rows = chosen ? page.observations : id === comparison ? page.compared_observations : undefined;
    const observations = rows && rows.length === v.count && new Set(rows.map(o => o.period)).size === rows.length
      ? rows : undefined;
    found.push({ id, at, observations, window: v.window, earlierTerms: v.terms_changed });
  }
  if (!ids.has(selected.vintage_id)) return [];
  return found.sort((a, b) => a.at < b.at ? -1 : a.at > b.at ? 1 : 0);
}

function validListing(period: string, firstHeld: string): boolean {
  const day = /^\d{4}-\d\d$/.test(period) ? period + "-01" : period;
  if (!/^\d{4}-\d\d-\d\d$/.test(day) || day > firstHeld.slice(0, 10)) return false;
  const date = new Date(day);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === day;
}

function difference(period: string, value: ReplayRow["value"], prior: ReplayRow["value"],
                    before: Receipt, changed: Set<string>): Change {
  if (value === undefined) return "No longer listed";
  if (prior === undefined) return before.window && (period < before.window[0] || period > before.window[1])
    ? "New period" : "Now listed";
  if (value === prior) return "Unchanged";
  if (prior === null) return "Null to value";
  if (value === null) return "Value to null";
  // The engine compares Decimal values, including strings with different numbers of trailing zeros.
  return changed.has(period) ? "Revised" : "Unchanged";
}

const stamp = ({ id, at, earlierTerms }: Receipt) => ({ id, at, earlierTerms });

export function replayAt(page: SeriesPage, cutoff: string): Replay {
  const unavailable: Replay = { status: "unavailable", rows: [], withheld: 0 };
  const through = receiptTime(cutoff);
  const all = receipts(page);
  if (!through || !all.length) return unavailable;
  const held = all.filter(r => r.at <= through);
  const current = held.at(-1);
  if (!current) return { ...unavailable, status: "before" };
  const previous = held.at(-2);
  if (previous?.at === current.at) return unavailable; // No reliable order within a tied receipt.
  if (!current.observations) return { ...unavailable, status: "not-loaded", current: stamp(current) };
  const prior = previous?.observations && held.at(-3)?.at !== previous.at ? previous : undefined;
  const old = new Map(prior?.observations?.map(o => [o.period, o.value]));
  const now = new Map(current.observations.map(o => [o.period, o.value]));
  const periods = new Set(now.keys());
  for (const period of old.keys()) {
    // A shorter request window does not remove an older period.
    if (!current.window || (period >= current.window[0] && period <= current.window[1])) periods.add(period);
  }
  const changed = new Set<string>();
  if (prior) for (const [period] of page.revisions?.changed ?? []) if (typeof period === "string") changed.add(period);
  const knownTimes = new Set(held.map(r => r.at));
  const rows: ReplayRow[] = [];
  for (const period of [...periods].sort().reverse()) {
    const firstHeld = receiptTime(page.first_held[period]);
    if (!firstHeld || !knownTimes.has(firstHeld) || !validListing(period, firstHeld)) continue;
    if (prior && (old.has(period) ? firstHeld > prior.at : firstHeld === prior.at)) continue;
    const value = now.get(period);
    const before = old.get(period);
    rows.push({ period, firstHeld, value, previous: before,
      change: prior && difference(period, value, before, prior, changed) });
  }
  return { status: "ready", current: stamp(current), previous: prior && stamp(prior), rows, withheld: periods.size - rows.length };
}
