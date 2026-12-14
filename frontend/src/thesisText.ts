// Reading aids for a committed thesis (moved here unchanged from thesis.ts, which re-exports them, to keep that reader
// under the project's size limit): days, periods, figures and transcriptions as a reader says them.
import { formatDay, monthLabel } from "./format.ts";
import type { Figure, ThesisSource, Unit } from "./thesis.ts";

/** "16 Nov 2026" for a YYYY-MM-DD day. */
export const dayText = (value: string) => formatDay(`${value}T00:00:00Z`);

/** A figure's period as a reader says it ("Oct 2026", "Q3 2026", "15 Oct 2026"), else its year, else "". */
export function periodText(figure: Pick<Figure, "year" | "period">): string {
  const period = figure.period;
  if (period === null) return figure.year ?? "";
  const year = Number(period.slice(0, 4));
  if (period[4] === "M") return monthLabel(Date.UTC(year, Number(period.slice(5)) - 1, 1), true);
  if (period[4] === "Q") return `${period.slice(4)} ${year}`;
  return dayText(period);
}

const UNIT_TEXT: Record<Unit, string> = { kt: "kt", million_t: "million t", t: "t", kg: "kg",
  kg_per_unit: "kg per unit", usd_per_tonne: "USD per tonne", usd_per_lb: "USD per lb",
  usd_cents_per_lb: "US cents per pound", usd: "USD",
  usd_million: "USD million", percent: "percent", count: "" };

/** "22,900 kt · Synthetic USGS 2026 · 2024": a figure as its source prints it, with its unit, its source by publisher
 * and edition (required, so a raw source id is never reader text) and its period or year. A printed "$" or "%" already
 * names the unit. */
export function figureText(figure: Figure, source: Pick<ThesisSource, "publisher" | "edition">): string {
  let unit = UNIT_TEXT[figure.unit];
  if (figure.as_shown.startsWith("$")) unit = unit.replace(/^USD ?/, "");
  if (figure.as_shown.endsWith("%") && figure.unit === "percent") unit = "";
  return [unit ? `${figure.as_shown} ${unit}` : figure.as_shown, `${source.publisher} ${source.edition}`,
    periodText(figure)].filter((part) => part !== "").join(" · ");
}

/** "transcribed from the page image (pages 1, 2 of the PDF)": the method used, verbatim (R17), else null. */
export function transcriptionText(source: Pick<ThesisSource, "transcription">): string | null {
  const t = source.transcription, s = t && t.pages.length > 1 ? "s" : "";
  return t ? `${t.method} (page${s} ${t.pages.join(", ")} of the PDF)` : null;
}
