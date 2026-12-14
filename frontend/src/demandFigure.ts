// The geometry of "What drives demand"'s bars (spec 2026-11-24, section 3.3), in percent of a bar's width. The upper
// bar spans 2025 plus the chosen column's rise: its solid part and its end piece are twoTotals' widths, so the lower
// bar, drawn at the figure's full width, enlarges the end piece by the stated factor in every column. Nothing here
// computes a share or a part; the shown figures come from the reply, already checked by metalsDemand.ts.
import { twoTotals, UNDER } from "./metalsDemand.ts";

/** A shown percentage as a bar width inside its piece: "under 0.1" is the minimal 1 px bar. */
const widthOf = (shown: string) => (shown === UNDER ? "1px" : Number(shown) < 0 ? "0%" : `${shown}%`);

/**
 * The upper bar and the funnel for one use in the chosen column. `solid` and `end` are the 2025 part's and the end
 * piece's widths of the whole bar; `useInSolid` and `changeInEnd` the use's hatched pieces inside each (none for a use
 * that falls); `funnel` the x (0..1000) where the end piece starts, and `guide` the dotted line from the use's piece to
 * its width on the lower bar; both null, like `factor`, when the total does not rise.
 */
export function upperBar(base: string, rise: string, use: string, change: string, share: string, part: string | null,
  falls: boolean): {
  solid: number; end: number; factor: string | null; useInSolid: string; changeInEnd: string | null;
  funnel: number | null; guide: [number, number] | null;
} {
  const t = twoTotals(base, rise, use, change);
  const solid = Number(t.solid), end = Number(t.end);
  const rising = t.factor !== null && part !== null;
  const piece = rising && !falls && part !== UNDER ? Math.min(100, Number(part)) : 0;
  return {
    solid, end, factor: t.factor, useInSolid: widthOf(share),
    changeInEnd: rising && !falls ? widthOf(part as string) : null,
    funnel: rising ? solid * 10 : null,
    guide: piece > 0 ? [(solid + (end * piece) / 100) * 10, piece * 10] : null,
  };
}

/**
 * A bar from 0 to 100% (of all demand, or of the rise). A fall gets a zero mark and its stretch below 0 to the same
 * scale, and a part over 100% stretches the bar past 100 the same way. `width` null is the minimal 1 px bar ("under
 * 0.1"); `empty` is a zero part, drawn with no fill. `falls` is the sign taken from the stored figures (the reply's
 * `falls`: the use's value below its 2025 value), since "under 0.1" carries none: a fall under 0.1 is the 1 px bar at
 * the bar's left end, with its zero mark just after it (rangeStyle).
 */
export function rangeBar(shown: string, falls = shown.startsWith("-")):
  { left: number; width: number | null; zero: number | null; fall: boolean; empty: boolean } {
  if (shown === UNDER && falls) return { left: 0, width: null, zero: 0, fall: true, empty: false };
  const value = shown === UNDER ? 0 : Number(shown);
  const low = Math.min(0, value), high = Math.max(100, value), span = high - low;
  const zero = low < 0 ? (-low / span) * 100 : 0;
  return {
    left: value < 0 ? ((value - low) / span) * 100 : zero,
    width: shown === UNDER ? null : (Math.abs(value) / span) * 100,
    zero: low < 0 ? zero : null, fall: value < 0, empty: value === 0 && shown !== UNDER,
  };
}

/** A range bar as CSS: the fill's left and width, and the zero mark's left (null when there is none). A fall under 0.1
 * is the 1 px fill at the left end (2 px with its dashed edge, demand.css) and its zero mark stands 2 px in, so the
 * fall lies left of the mark. */
export function rangeStyle(bar: ReturnType<typeof rangeBar>): { left: string; width: string; zero: string | null } {
  const minimalFall = bar.fall && bar.width === null;
  return {
    left: `${bar.left}%`, width: bar.width === null ? "1px" : `${bar.width}%`,
    zero: bar.zero === null ? null : minimalFall ? "2px" : `${bar.zero}%`,
  };
}
