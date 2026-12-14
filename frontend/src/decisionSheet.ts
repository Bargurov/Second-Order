// The copper decision sheet (GET /api/theses/copper/decision-sheet, decision-sheet-0.1, second_order/decision_sheet_view.py),
// read fail-closed: exact keys at every level, the view version, no provider call, and every Filled (a line of text the
// server filled from resolved records) holding exactly one of text and problem. The reply carries no stance and no
// notes; a reply that does is refused. This module computes nothing: numbers are shown as the server sends them.
import type { Loaded } from "./api";
import type { ChainParts } from "./thesisChain.ts";

export const DECISION_SHEET_VIEW = "decision-sheet-0.1";
export const LOSS_HEADING = "Loss not computed";
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const SHA = /^[0-9a-f]{64}$/;

export interface Filled { text: string | null; problem: string | null }
export interface Line { ref: string | null; measure: string | null; display: string | null; unit: string | null;
  period_end: string | null; problem: string | null }
export interface Quote { ref: string; quote: string | null; problem: string | null }
export interface SheetReading { reading: string; thresholds: Filled[]; magnitude: Filled | null }
export interface WatchRow { id: string; observation: Filled; expected: Filled; expected_basis: Filled;
  held_now: Filled; against_a: Filled; against_b: Filled }
/** The readings and observations exactly as the thesis view serves them (thesisChain.ts), or null when the version
 * serves none. */
export type SheetReadings = ChainParts["readings"];
export type SheetObservations = ChainParts["observations"];
export interface DecisionSheet {
  view_version: typeof DECISION_SHEET_VIEW; provider_called: false; today: string; watch_until: string | null;
  thesis: { id: string; version: number; sha256: string; draft: boolean; latest_published: number | null;
    newer: string | null };
  magnitudes: { state: "available" | "refused"; problem: string | null; version: number | null;
    sha256: string | null; draft: boolean | null };
  price: { headline: Line; through: string | null; days_old: number | null; others: Line[]; thesis_record: Line };
  tc: { text: Filled; quotes: Quote[] };
  readings: SheetReadings | null; sheet_readings: SheetReading[]; observations: SheetObservations | null;
  grasberg: { sentence: Filled; basis: Filled; scale_note: Filled; chain_note: Filled; not_measured: Filled;
    method: Filled[]; loss: { label: Filled; why: Filled; missing: Filled; examples: Filled[] } };
  watch: WatchRow[];
}

type Rec = Record<string, unknown>;
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const exact = (value: unknown, keys: readonly string[]): value is Rec =>
  isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key));
const text = (value: unknown) => typeof value === "string" && value.length > 0;
const orNull = (value: unknown) => value === null || text(value);
const count = (value: unknown) => typeof value === "number" && Number.isInteger(value) && value >= 0;
const day = (value: unknown) => typeof value === "string" && DAY.test(value);
const list = <T,>(value: unknown, ok: (item: unknown) => item is T): value is T[] => Array.isArray(value) && value.every(ok);

const isFilled = (value: unknown): value is Filled =>
  exact(value, ["text", "problem"]) && orNull(value.text) && orNull(value.problem)
  && text(value.text) !== text(value.problem);
const isLine = (value: unknown): value is Line =>
  exact(value, ["ref", "measure", "display", "unit", "period_end", "problem"]) && orNull(value.ref)
  && orNull(value.measure) && orNull(value.display) && orNull(value.unit) && orNull(value.problem)
  && (value.period_end === null || day(value.period_end)) && text(value.display) !== text(value.problem);
const isQuote = (value: unknown): value is Quote =>
  exact(value, ["ref", "quote", "problem"]) && text(value.ref) && orNull(value.quote) && orNull(value.problem)
  && text(value.quote) !== text(value.problem);
const isSheetReading = (value: unknown): value is SheetReading =>
  exact(value, ["reading", "thresholds", "magnitude"]) && text(value.reading) && list(value.thresholds, isFilled)
  && (value.magnitude === null || isFilled(value.magnitude));
const WATCH_KEYS = ["observation", "expected", "expected_basis", "held_now", "against_a", "against_b"] as const;
const isWatchRow = (value: unknown): value is WatchRow =>
  exact(value, ["id", ...WATCH_KEYS]) && text(value.id) && WATCH_KEYS.every((key) => isFilled(value[key]));

function fillers(body: DecisionSheet): Filled[] {
  const g = body.grasberg;
  return [g.sentence, g.basis, g.scale_note, g.chain_note, g.not_measured, ...g.method, g.loss.label, g.loss.why,
    g.loss.missing, ...g.loss.examples, body.tc.text, ...body.sheet_readings.flatMap((item) => [...item.thresholds,
      ...(item.magnitude ? [item.magnitude] : [])]), ...body.watch.flatMap((row) => WATCH_KEYS.map((key) => row[key]))];
}

/** The readings and observations are the thesis view's own parts. This page shows their text and withheld problems, so
 * every field it reads is held here (a reading's id, title, state, statement text, problems and weakened_by texts, and
 * the together statement); every figure and passage is held by the thesis page's own reader of the same parts. */
const strings = (value: unknown) => Array.isArray(value) && value.every((item) => typeof item === "string");
const isShownPart = (value: unknown) =>
  isRec(value) && typeof value.state === "string" && strings(value.problems)
  && (value.statement === null || (isRec(value.statement) && text(value.statement.text)));
const isReadings = (value: unknown): value is SheetReadings =>
  isRec(value) && Array.isArray(value.items) && value.items.length > 0 && value.items.length <= 26
  && isShownPart(value.together)
  && value.items.every((item) => isShownPart(item) && text(item.id) && orNull(item.title)
    && Array.isArray(item.logic) && list(item.weakened_by, (weak): weak is unknown => isRec(weak) && text(weak.text)));
const isObservations = (value: unknown): value is SheetObservations =>
  isRec(value) && Array.isArray(value.items) && isRec(value.through);

export function isDecisionSheet(value: unknown): value is DecisionSheet {
  if (!exact(value, ["view_version", "provider_called", "today", "watch_until", "thesis", "magnitudes", "price", "tc",
    "readings", "sheet_readings", "observations", "grasberg", "watch"])) return false;
  const { thesis, magnitudes, price, tc, grasberg } = value;
  if (value.view_version !== DECISION_SHEET_VIEW || value.provider_called !== false) return false;
  if (!day(value.today) || !(value.watch_until === null || day(value.watch_until))) return false;
  if (!exact(thesis, ["id", "version", "sha256", "draft", "latest_published", "newer"]) || !text(thesis.id)
    || !count(thesis.version) || typeof thesis.sha256 !== "string" || !SHA.test(thesis.sha256)
    || typeof thesis.draft !== "boolean" || !(thesis.latest_published === null || count(thesis.latest_published))
    || !orNull(thesis.newer)) return false;
  if (!exact(magnitudes, ["state", "problem", "version", "sha256", "draft"])) return false;
  const refused = magnitudes.state === "refused";
  if (!refused && magnitudes.state !== "available") return false;
  if (refused ? !text(magnitudes.problem) : magnitudes.problem !== null) return false;
  if (!refused && (!count(magnitudes.version) || typeof magnitudes.sha256 !== "string" || !SHA.test(magnitudes.sha256)
    || typeof magnitudes.draft !== "boolean")) return false;
  if (refused && !(magnitudes.version === null || count(magnitudes.version))) return false;
  if (!exact(price, ["headline", "through", "days_old", "others", "thesis_record"]) || !isLine(price.headline)
    || !list(price.others, isLine) || !isLine(price.thesis_record) || !(price.through === null || day(price.through))
    || !(price.days_old === null || (typeof price.days_old === "number" && Number.isInteger(price.days_old)))
    || (price.through === null) !== (price.days_old === null)) return false;
  if (!exact(tc, ["text", "quotes"]) || !isFilled(tc.text) || !list(tc.quotes, isQuote)) return false;
  if (value.readings !== null && !isReadings(value.readings)) return false;
  if (value.observations !== null && !isObservations(value.observations)) return false;
  if (!list(value.sheet_readings, isSheetReading) || !list(value.watch, isWatchRow)) return false;
  if (!exact(grasberg, ["sentence", "basis", "scale_note", "chain_note", "not_measured", "method", "loss"])
    || !(["sentence", "basis", "scale_note", "chain_note", "not_measured"] as const).every((key) => isFilled(grasberg[key]))
    || !list(grasberg.method, isFilled)) return false;
  const loss = grasberg.loss;
  if (!exact(loss, ["label", "why", "missing", "examples"]) || !isFilled(loss.label) || !isFilled(loss.why)
    || !isFilled(loss.missing) || !list(loss.examples, isFilled)) return false;
  const body = value as unknown as DecisionSheet;
  if (refused) {
    // A refused magnitudes version withholds every line of it: no text, no figure, no list.
    const lines = [body.price.headline, body.price.thesis_record, ...body.price.others];
    if (fillers(body).some((item) => item.text !== null) || lines.some((item) => item.display !== null)
      || body.price.others.length > 0 || body.tc.quotes.length > 0 || body.sheet_readings.length > 0
      || body.watch.length > 0 || body.grasberg.method.length > 0 || body.grasberg.loss.examples.length > 0) return false;
  }
  return true;
}

/**
 * True when the loss label says no more than the heading the page already shows above it ("Loss not computed", case,
 * surrounding space and trailing punctuation aside), so the page can leave the label line out. A withheld label (no
 * text) never repeats the heading: its problem is still shown.
 */
export function lossLabelRepeatsHeading(label: Filled): boolean {
  if (label.text === null) return false;
  return label.text.trim().replace(/[.!?:;,\s]+$/, "").toLowerCase() === LOSS_HEADING.toLowerCase();
}

export async function fetchDecisionSheet(signal?: AbortSignal): Promise<Loaded<DecisionSheet>> {
  let response: Response;
  try {
    response = await fetch("/api/theses/copper/decision-sheet", { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const message = isRec(body) && typeof body.detail === "string" ? body.detail
    : `Unexpected response (${response.status}).`;
  if (response.status === 404) return { state: "missing", message };
  if (!response.ok) return { state: "error", message };
  return isDecisionSheet(body) ? { state: "ready", data: body }
    : { state: "error", message: "The reply could not be read by this page." };
}
