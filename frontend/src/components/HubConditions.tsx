import { CONDITIONS } from "../dataHubTypes";
import type { Condition, PeriodItem, Periods } from "../dataHub";
import { brief, shortId, showPeriod, showTime } from "../dataHubShow";
import { CONDITION_TEXT } from "../dataHubText";
import "../dataHub.css";

// `detail` is Record<string, unknown> | null; each condition's keys are read through one small typed helper.
type Detail = Record<string, unknown> | null;
type HistoryEntry = [string, string, string | null];
const historyOf = (d: Detail): HistoryEntry[] => (Array.isArray(d?.history) ? d.history : [])
  .filter((h): h is [string, string, string | null] => Array.isArray(h) && typeof h[0] === "string"
    && typeof h[1] === "string" && (h[2] === null || typeof h[2] === "string"));
const idsOf = (d: Detail, key: "missing_from" | "listed_in"): string[] => (Array.isArray(d?.[key]) ? d[key] as unknown[] : [])
  .filter((v): v is string => typeof v === "string");
const closureOf = (d: Detail): string | null => (typeof d?.closure === "string" ? d.closure : null);
const transitionsOf = (d: Detail): { from: string; to: string; kind: string }[] => (Array.isArray(d?.transitions) ? d.transitions : [])
  .filter((t): t is { from: string; to: string; kind: string } => typeof t === "object" && t !== null
    && typeof t.from === "string" && typeof t.to === "string" && typeof t.kind === "string");
const numbersDiffer = (d: Detail): boolean => d?.numbers_differ === true;
const windowOf = (d: Detail): [string, string] | null => {
  const w = d?.nearest_window;
  return Array.isArray(w) && typeof w[0] === "string" && typeof w[1] === "string" ? [w[0], w[1]] : null;
};

/** The lines that explain one period's condition, from its narrowed detail. */
function detailLines(item: PeriodItem): string[] {
  const d = item.detail;
  const out: string[] = [];
  const history = historyOf(d);
  const closure = closureOf(d);
  if (closure !== null) out.push(`Market calendar: ${closure}.`);
  if (item.condition === "outside_window") {
    const w = windowOf(d);
    if (w !== null) out.push(`The nearest window runs ${showPeriod(w[0])} to ${showPeriod(w[1])}.`);
  }
  if (item.condition === "missing_in_comparable") {
    const listed = idsOf(d, "listed_in").map(shortId).join(", ");
    const missing = idsOf(d, "missing_from").map(shortId).join(", ");
    if (listed) out.push(`Listed in ${listed}.`);
    if (missing) out.push(`Not listed in ${missing}.`);
  }
  if (history.length > 0) {
    // The whole history in order, so a null and a number each show with their retrieval; never worded as a revision
    // unless the condition is `revised` (a number that changed).
    out.push(`In order: ${history.map(([id, at, value]) => `${value === null ? "no value" : value} in ${shortId(id)} (retrieved ${showTime(at)})`).join("; then ")}.`);
  }
  for (const t of transitionsOf(d)) {
    out.push(`${t.kind === "null_to_value" ? "No value, then a number" : "A number, then no value"}: ${shortId(t.from)} to ${shortId(t.to)}.`);
  }
  if (numbersDiffer(d)) out.push("The numbers held also differ between retrievals.");
  return out;
}

/** The counts of the eleven conditions, and every period that is not simply held, grouped by condition. */
export function HubConditions({ periods }: { periods: Periods | null }) {
  if (periods === null) return <p className="dh-note" data-conditions="none">No period conditions are shown for this series.</p>;
  const order = CONDITIONS.filter((c) => c !== "held");
  const groups = order.map((c) => ({ c, items: periods.items.filter((i) => i.condition === c) })).filter((g) => g.items.length > 0);
  return (
    <div className="dh-conditions" data-conditions="shown">
      <ul className="dh-counts" aria-label="Periods by condition">
        {CONDITIONS.filter((c) => periods.counts[c] > 0).map((c) => (
          <li key={c} data-condition={c} title={CONDITION_TEXT[c]}><b className="num">{periods.counts[c]}</b> {c.replaceAll("_", " ")}</li>))}
      </ul>
      {periods.counts.held > 0 && <p className="dh-note">{periods.counts.held} {CONDITION_TEXT.held.toLowerCase()}</p>}
      {groups.map(({ c, items }) => <Group key={c} condition={c} items={items} />)}
    </div>
  );
}

function Group({ condition, items }: { condition: Condition; items: PeriodItem[] }) {
  const whole = items.filter((i) => i.period === null);
  const named = items.filter((i) => i.period !== null);
  // Periods that share the same explanation are listed together.
  const same = new Map<string, string[]>();
  for (const item of named) {
    const key = detailLines(item).join("\n");
    same.set(key, [...(same.get(key) ?? []), item.period as string]);
  }
  return (
    <details className="dh-group" data-condition={condition} open={items.length <= 12}>
      <summary><b>{items.length}</b> · {CONDITION_TEXT[condition]}</summary>
      {whole.length > 0 && (
        <p className="dh-fault" data-whole-series="true">This is about the whole series, not one period; the problem is
          stated once, at the top of the page.</p>)}
      <ul className="dh-plain">
        {[...same.entries()].map(([text, periods]) => (
          <li key={text}>
            <span className="mono">{brief(periods.map(showPeriod))}</span>
            {text !== "" && <span className="dh-why"> {text.split("\n").map((line) => <span key={line}>{line} </span>)}</span>}
          </li>))}
      </ul>
    </details>
  );
}
