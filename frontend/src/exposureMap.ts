import type { ChainView, ServedLink } from "./chains.ts";

type Mechanism = Extract<ServedLink, { kind: "mechanism" }>;
const sameSet = (actual: string[], expected: Mechanism[]) =>
  actual.length === expected.length && new Set(actual).size === actual.length
  && expected.every(m => actual.includes(m.id));

/** Map only the chain's direct references. An alternative explanation of a figure
 * is not an offset to a party. Do not infer relationships from similar text. */
export function mapExposures(view: ChainView, exclude?: string) {
  if (view.chain.state === "cannot_verify" || !view.exposures.length) return null;
  const named = new Set(view.exposures.map(p => p.id));
  if (named.size !== view.exposures.length) return null;
  const links = view.links.filter((m): m is Mechanism => m.kind === "mechanism"
    && m.role !== "alternative" && m.bears_on.some(id => named.has(id)));
  const grouped = new Map<string, number[]>();
  for (const m of links) {
    if (!m.ref.trim()) return null;
    grouped.set(m.ref, [...(grouped.get(m.ref) ?? []), m.step]);
  }
  const groups = [...grouped].map(([ref, steps]) => ({ ref, steps }));
  const parties = [];
  for (const p of view.exposures) {
    const direct = links.filter(m => m.bears_on.includes(p.id));
    if (!sameSet(p.main, direct.filter(m => m.role === "main"))
        || !sameSet(p.offsets, direct.filter(m => m.role === "offsetting"))) return null;
    const kept = direct.filter(m => m.ref !== exclude);
    parties.push({ id: p.id, name: p.name, conditions: p.conditions, missing: p.missing,
      main: kept.filter(m => m.role === "main"), offsets: kept.filter(m => m.role === "offsetting"),
      removed: direct.filter(m => m.ref === exclude).map(m => m.step) });
  }
  return { groups, parties };
}

/** All feasible allocations assuming full substitution up to shared capacity.
 * The paired endpoints are opposite: the two upper bounds need not coexist. */
export function sharedSupply(a: number, b: number, capacity: number) {
  if (![a, b, capacity, a + b].every(n => Number.isSafeInteger(n) && n >= 0)) return null;
  const total = Math.max(0, a + b - capacity);
  return { total, first: [Math.max(0, total - b), Math.min(total, a)],
    second: [Math.max(0, total - a), Math.min(total, b)] };
}
