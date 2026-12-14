// The words of "What drives demand" (spec 2026-11-24-what-drives-demand-plates-design.md, sections 2 to 5, with the
// owner's round two): the block's fixed headings, captions and lines, and the builders that set the figures the reader
// has already checked (metalsDemand.ts) into them. Nothing here computes a share, a part or a factor.

/** Stored kt text with thousands commas; its decimals as stored ("27775" is "27,775", "57.8" stays "57.8"). */
export function kt(stored: string): string {
  const negative = stored.startsWith("-");
  const [whole, decimals] = (negative ? stored.slice(1) : stored).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}${grouped}${decimals === undefined ? "" : `.${decimals}`}`;
}
/** A stored change in kt with its sign: "+969", "−102.5" (a minus sign), "0". */
export function signed(stored: string): string {
  if (stored.startsWith("-")) return `−${kt(stored.slice(1))}`;
  return /^0+(\.0+)?$/.test(stored) ? kt(stored) : `+${kt(stored)}`;
}
/** A shown percentage (one decimal, or "under 0.1") with a minus sign in place of a hyphen. */
export const num = (shown: string): string => shown.replace(/^-/, "−");
/** "Electric vehicles" as it reads inside a sentence: "electric vehicles"; "Solar PV" keeps its capitals ("solar PV"). */
export const inSentence = (use: string): string => use.charAt(0).toLowerCase() + use.slice(1);
/** A scenario's name without its last word: "Stated Policies scenario" is "Stated Policies". */
export const scenarioShort = (scenario: string): string => scenario.replace(/\s+scenario$/i, "");

// --- The head (spec 2) ---------------------------------------------------------------------------------------------
export const TITLE = "What drives demand";
/** The one line copper shows above "Industrial uses" when the reply's demand part is withheld (spec 8: the part is
 * withheld alone, with its problem); null for any other metal or state. */
export function withheldLine(metal: string, demand: { state: string; problem: string | null }): string | null {
  return metal === "copper" && demand.state === "withheld" && demand.problem !== null
    ? `${TITLE} is not shown: ${demand.problem}` : null;
}
export const BLOCK_TEASER = "IEA · Critical Minerals Dataset 2026, sheet 1 · reasons backed by retained filings";
export const INTRO = "Each main use is drawn with one sentence on why it takes copper, where a retained source backs "
  + "one, and two numbers kept apart: its share of all copper demand in 2025, and its part of the rise the IEA projects "
  + "from 2025 to the end year chosen below. Electric vehicles come first, as the worked example; Other uses, the "
  + "largest row, follows.";
export const LEGEND_SOLID = "Solid frame: one year, out of all demand";
export const LEGEND_DASHED = "Dashed frame: a projected change, out of the projected rise";
export const LEGEND_GOLD = "Gold: where the sentence places the copper, drawn in general";
export const SCENARIO_LABEL = "Scenario for the rise";
export const YEAR_LABEL = "End year";
export const MOVES = "These change the projected figures only; the 2025 numbers stay the same.";

// --- Plates --------------------------------------------------------------------------------------------------------
export const ROW_NAMED = "as the IEA sheet names the row";
export const FIRST_EXAMPLE = "First example";
export const LEAD_HEADING = "Why making an electric car takes copper";
export const ILLUSTRATION = "General illustration · not to scale";
export const AI_TAG = "AI draft, awaiting your review";
export const NOT_STATED_TAG = "Reason not stated by the source";
export const OTHER_STAMP = "The largest row · one combined row";
export const OTHERS_HEADING = "The other main uses";
export const OTHERS_ORDER = "by their share of 2025 demand, largest first";

// --- The two totals (spec 3.3) -------------------------------------------------------------------------------------
export const TWO_TOTALS_HEADING = "How much copper: one use, two totals";
export const TOTALS_INTRO = "Each number is read against its own total.";
export const TOTALS_ONE = "divides by all the copper used in 2025.";
export const totalsTwo = (year: string, scenario: string) =>
  `divides only by the extra copper the IEA projects between 2025 and ${year} in its ${scenario}.`;
export const upperHead = (base: string) => `All copper demand in 2025 · ${base} kt`;
export const underUpper = (use: string, kt: string, share: string) =>
  `${use}: ${kt} kt, ${share}% of all copper demand in 2025`;
export const upperRight = (year: string, rise: string) => `the projected rise to ${year}, ${rise} kt`;
export const enlarged = (factor: string) => `The rise, enlarged ${factor} times`;
export const lowerHead = (rise: string, year: string, scenario: string) =>
  `Only the projected rise · ${rise} kt · 2025 → ${year} · ${scenario}`;
export const underLower = (use: string, kt: string, part: string) => `${use}: ${kt} kt, ${part}% of the projected rise`;
export const lowerRight = (rise: string) => `the whole rise, ${rise} kt = 100%`;
export const noRise = (year: string) =>
  `The total does not rise between 2025 and ${year} in this scenario, so no part of a rise is shown.`;
/** Spec 3.3's caption, without the formula (round two: the formula is in the opened plate). */
export const FIGURE_CAPTION = "Both bars are drawn to scale from the sheet’s rows. The lower bar is the end piece of the "
  + "upper one, enlarged so its parts can be read. The upper bar divides by 2025; the lower bar divides by the rise alone.";

// --- The summary (spec 3.2, round two) -----------------------------------------------------------------------------
export const summaryShare = (share: string, use: string, base: string) =>
  `${share}% of all copper demand in 2025 · ${use} of ${base} kt`;
export const summaryPart = (part: string, change: string, rise: string, year: string, scenario: string) =>
  `${part}% of the projected rise, 2025 → ${year}, ${scenario} · ${change} of ${rise} kt`;

// --- The tiles (spec 3.4) ------------------------------------------------------------------------------------------
export const SHARE_TILE = "Share of all demand";
export const PART_TILE = "Part of the projected rise";
export const shareTileLine = (use: string) => `Of all the copper used in 2025, the part that went into ${inSentence(use)}`;
export const partTileLine = (year: string, use: string) =>
  `Of the extra copper the IEA projects for ${year}, the part for ${inSentence(use)}`;
export const ofKt = (part: string, whole: string) => `${part} of ${whole} kt`;
export const SHARE_BAR = "the bar runs 0 to 100% of all demand";
export const PART_BAR = "the bar runs 0 to 100% of the rise";
export const PART_BAR_FALL = "the bar runs 0 to 100% of the rise; the fall is drawn left of the zero mark, to the same scale";
export const DT_YEAR = "Year";
export const DT_YEARS = "Years";
export const DT_OUT_OF = "Out of";
export const DT_SOURCE = "Source";
export const DT_KIND = "Kind";
export const shareOutOf = (base: string) => `all copper demand, ${base} kt, by weight`;
export const shareSource = (row: number) => `IEA, Critical Minerals Dataset 2026, sheet 1, row ${row}`;
export const SHARE_KIND = "IEA’s 2025 value; share computed here. The sheet does not say measured or estimated.";
export const years = (year: string) => `2025 → ${year}`;
export const partOutOf = (rise: string) => `the rise in all copper demand, ${rise} kt`;
export const partSource = (row: number) => `the same sheet, row ${row}`;
export const kindLine = (scenario: string) => `IEA projection, ${scenario}. Not an observation.`;
export const READ_APART = "Read the two apart.";
export const readApart = (share: string, part: string, year: string) =>
  `${share}% is out of all the copper used in 2025. ${part}% is out of only the extra copper the IEA projects for `
  + `${year}. They divide by different totals, so neither can be read from the other.`;
export const readApartNoRise = (share: string, year: string) =>
  `${share}% is out of all the copper used in 2025. ${noRise(year)}`;

// --- The closed lines (spec 3.5, 4, 5; ruling R16: only the engine's IEA arrow) -------------------------------------
const ARROW = { up: "▲", down: "▼", mixed: "◆" } as const;
export const arrowSymbol = (arrow: "up" | "down" | "mixed") => ARROW[arrow];
export const arrowLine = (arrow: "up" | "down" | "mixed", use: string) =>
  `${ARROW[arrow]} ${inSentence(use)} (IEA projection)`;
export const leadCloser = (moves: string) =>
  `Why, in three steps, with the quotes · the numbers in full · what may change it: ${moves}`;
export const otherCloser = (moves: string) => `The numbers in full · what may change it: ${moves}`;
export const plateCloser = (moves: string) => `The reason and the numbers in full · what may change it: ${moves}`;

// --- The opened plates (spec 3.5; ruling R17) ----------------------------------------------------------------------
export const STEPS_HEADING = "Why, in three steps";
export const STEPS_BEFORE = "Each step is the assistant’s plain wording,";
export const STEPS_AFTER = ". Under it, the retained passages that back it, quoted as printed.";
export const UNCHECKED = "The passage that backs this step could not be checked on this read.";
export const UNCHECKED_PLATE = "The passage that backs this sentence could not be checked on this read.";
export const REASON_HEADING = "The reason";
export const REASON_INTRO = "The sentence is the assistant’s plain wording. Under it, the retained passages that back "
  + "it, quoted as printed.";
export const VERIFIED = "verified on this read";
export const NOT_CHECKED = "could not be checked on this read";
export const quoteWithheld = (problem: string) => `Quote withheld: ${problem}`;
export const MARKS_HEADING = "What the drawing marks, and what it does not";
export const KEY_HEADING = "In the drawing";
/** The marks the key bolds in its lines (spec 3.1). */
export const KEY_MARKS = ["General illustration", "Not marked as copper"] as const;
/** Spec 3.5 part 2's three points, the sketch's wording; `strong` is the part set in bold. */
export const MARKS: readonly { before: string; strong?: string; after?: string }[] = [
  { before: "Gold: the motor’s windings and the cable’s core, where the sentence places copper. Both are a ",
    strong: "general illustration",
    after: ", the assistant’s reading; no retained source says which parts of a car hold copper, or draws them." },
  { before: "Not gold: the battery pack. No retained source says what copper it holds, so it is drawn without copper." },
  { before: "Not drawn: a charger; the IEA’s sheet does not say whether its row counts charging. Nothing in the "
      + "drawing is to scale, and it carries no number." },
];
export const NUMBERS_HEADING = "The two numbers, and the enlargement, computed";
export const NUMBERS_FULL_HEADING = "The numbers in full";
export const ROW_KT = "Row, kt";
export const CHANGE = "Change";
export const TOTAL_ROW = "Total demand, as printed";
export const shareFormula = (use: string, base: string) => `Share of all demand, 2025 = ${use} ÷ ${base} = `;
export const partFormula = (end: string, base: string, totalEnd: string, totalBase: string, change: string, rise: string) =>
  `Part of the projected rise = (${end} − ${base}) ÷ (${totalEnd} − ${totalBase}) = ${change} ÷ ${rise} = `;
export const partKind = (scenario: string) => `IEA projection, ${scenario}`;
export const formula = (base: string, rise: string, factor: string) =>
  `The lower bar enlarges the rise = (${base} + ${rise}) ÷ ${rise} = ${factor} times · a drawing scale, not a finding`;
export const numbersSource = (row: number, totalRow: number, year: string, scenario: string) =>
  `IEA, Critical Minerals Dataset 2026 (CC BY 4.0), sheet “1 Total demand for key minerals”, rows ${row} and `
  + `${totalRow}, the 2025 and ${scenarioShort(scenario)} ${year} columns · computed here, one decimal, half to even · `
  + "region: not printed by the source";
export const CHANGE_HEADING = "What may change it";
export const IEA_STAMP = "IEA projection";
const STANDING = {
  up: (base: string) => `Above ${base} kt in every scenario and year the sheet prints.`,
  down: (base: string) => `Below ${base} kt in every scenario and year the sheet prints.`,
  mixed: (base: string) => `Not above ${base} kt in every scenario and year the sheet prints, nor below it in every one.`,
} as const;
export const standing = (arrow: "up" | "down" | "mixed", base: string) => STANDING[arrow](base);
export const rangeLine = (year: string, low: string, lowScenario: string, high: string, highScenario: string) =>
  low === high ? `In ${year} it stands at ${low} kt in every scenario.`
    : `In ${year} it stands at ${low} kt (${scenarioShort(lowScenario)}) to ${high} kt (${scenarioShort(highScenario)}).`;
/** "Its part of the rise to 2030 is 27.5% (Current Policies), 27.0% (Stated Policies) and 29.2% (High Demand)." */
export function partsLine(year: string, parts: readonly { scenario: string; part: string | null }[]): string {
  const each = parts.map(({ scenario, part }) => part === null
    ? `no part (${scenarioShort(scenario)}: the total does not rise)` : `${num(part)}% (${scenarioShort(scenario)})`);
  const list = each.length > 1 ? `${each.slice(0, -1).join(", ")} and ${each[each.length - 1]}` : each.join("");
  return `Its part of the rise to ${year} is ${list}.`;
}
export const changeSource = (row: number) =>
  `The same sheet, row ${row}, every scenario and year column · range and arrow computed here`;
export const NOT_SHOWN_HEADING = "Not shown, and why";
export const NOT_SHOWN = [
  "No past change: the sheet holds one year, 2025, outside its scenario columns.",
  "No copper per car: no retained source the project can cite prints one. The IEA’s 2021 report is retained but not "
    + "cited: its PDF says “All rights reserved”, and its per-car figures are bars without printed values.",
  "No copper in the battery: no retained source states it.",
  "No region: the sheet prints none.",
] as const;

// --- Other uses (spec 4; ruling R7) --------------------------------------------------------------------------------
/** A content template with its {name} placeholders filled. */
export const fill = (template: string, values: Readonly<Record<string, string>>) =>
  template.replace(/\{(\w+)\}/g, (whole, name: string) => (Object.hasOwn(values, name) ? values[name] : whole));

// --- The rest (spec 2, 5) ------------------------------------------------------------------------------------------
const COUNT = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"];
export const smallerHeading = (n: number) => `${COUNT[n] ?? String(n)} smaller use${n === 1 ? "" : "s"}, not drawn`;
export const SMALLER_LINE = "Each holds under 1% of 2025 demand and under 5% of the projected rise to 2030 in the Stated "
  + "Policies scenario, the column that fixes the plates. Same sheet, same totals; the dashed figures follow the selects.";
export const SMALLER_SHARE = "share of 2025 demand";
export const SMALLER_PART = "part of the projected rise";
export const NO_RISE_CHIP = "no rise";
/** The sign of an excess, from the stored rows and total (metalsDemand.excessSign), never from its shown text. */
export type Sign = -1 | 0 | 1;
const excessWords = (shown: string, sign: Sign) => `${shown.replace(/^-/, "")} kt ${sign < 0 ? "less" : "more"}`;
/** Spec 5's caption, with the rows' excess over the printed total for 2025 and for the chosen column: each as shown
 * ("41.8", "-24.3", "under 0.1", "0.0") with its sign from the stored figures, so "under 0.1" still says more or less. */
export function caption(baseExcess: string, baseSign: Sign, excess: string, sign: Sign, year: string,
  scenario: string): string {
  const base = baseSign === 0 ? "exactly the printed total in 2025"
    : `${excessWords(baseExcess, baseSign)} than the printed total in 2025`;
  const column = sign === 0 ? (baseSign === 0 ? `in ${year}` : `exactly the printed total in ${year}`)
    : `${excessWords(excess, sign)} in ${year}`;
  return "The drawings show where copper sits in each technology, in general. They are not drawn to scale, and the "
    + `IEA’s sheet does not say which parts its rows count. The rows add to ${base} and ${column} (${scenario}); `
    + "nothing is rescaled. No past change can be shown: the sheet holds one year outside its scenario columns.";
}
export const FOLD_FIGURES = "The figures behind the plates";
export const FOLD_FIGURES_TEASER = "every row, in kt, for 2025 and the chosen year";
export const FIGURES_CAPTION = "Sheet 1, the copper block, every row as printed, kt";
export const SHEET_ROW = "Sheet row";
export const FOLD_ENERGY = "Energy technologies only, as the IEA scopes them";
export const FOLD_CUTS = "Other cuts, quoted and not drawn";
export const cutsTeaser = (n: number) => `${n === 0 ? "no" : n} quoted passage${n === 1 ? "" : "s"}, by other totals`;
