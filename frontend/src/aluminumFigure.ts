// The engraved figure's geometry: three fills at the proportion of the rule's three checked parts, on one floor.
export type Part = "bauxite" | "alumina" | "aluminum";
export const PARTS: Part[] = ["bauxite", "alumina", "aluminum"];
export const FLOOR_Y = 300;
export const FULL = 200;
export const NOT_TO_SCALE = "Cannot be drawn to scale: the rule's source did not verify.";

export interface Fill { top: number; height: number }
export interface StageGeometry { drawable: boolean; fills: Record<Part, Fill> | null; note: string | null;
  /** The smallest part's height: one part, for the dotted measure lines; null when not drawable. */
  unit: number | null }

const positive = (text: string | null): number | null => {
  if (text === null || text.trim() === "") return null;
  const n = Number(text.replace(/,/g, ""));
  return Number.isFinite(n) && n > 0 ? n : null;
};

export function stageGeometry(parts: Record<Part, string | null>): StageGeometry {
  const values = PARTS.map((p) => positive(parts[p]));
  if (values.some((v) => v === null)) return { drawable: false, fills: null, note: NOT_TO_SCALE, unit: null };
  const largest = Math.max(...(values as number[]));
  const fills = {} as Record<Part, Fill>;
  PARTS.forEach((p, i) => {
    const height = ((values[i] as number) / largest) * FULL;
    fills[p] = { top: FLOOR_Y - height, height };
  });
  return { drawable: true, fills, note: null, unit: Math.min(...PARTS.map((p) => fills[p].height)) };
}
