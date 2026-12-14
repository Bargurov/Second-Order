// The link-card page's layout, read from the card's own fields so that a card the assistant writes later lays out the
// same way without being drawn by hand. Nothing here adds a fact: every caption, note and name is a card field, a
// field shortened by a fixed rule, or a fixed phrase that names a field's absence.
//
// The key items, in the order the path cites them:
// - a chain: the first run of two or more consecutive path steps that rest on passages only; the mechanism draws it as
//   a flow of names only where a drawing was made for this card version (linkCardDrawings.ts);
// - up to two shares (basis share, a percent up to 100 or a fraction), each at the first step that cites it, or, for a
//   share this project computed, the first step that cites its numerator; a figure that is not a share is never
//   charted (it is drawn as a share's part or whole, and listed in the details);
// - with neither, the passage the path cites first (or else the card's first passage): a card whose only evidence is
//   text leads with it.
// An open question about a path step with no evidence is tied to the first share it also names (its bar then says it
// shows the share alone); the page reads every question about a step or a shown figure under "What remains uncertain".
import { formatDay } from "./format.ts";
import { DRAWN_CHAINS } from "./linkCardDrawings.ts";
import type { Card, Figure, Passage, Source } from "./linkCardReviews.ts";

export type Question = Card["open_questions"][number];
export type ChainStep = { number: number; id: string; step: string; passages: Passage[] };
export type KeyBlock =
  | { kind: "chain"; step: number; steps: ChainStep[] }
  | { kind: "share"; step: number; number: number; figure: Figure; fraction: number; shown: string; caption: string;
      calculated: boolean; parts: Figure[]; sources: Source[]; wholeGiven: boolean; note: string | null;
      question: Question | null; gapSteps: number[] }
  | { kind: "passage"; step: number | null; passage: Passage };
export type OpenItem = { question: Question; gapSteps: number[] };
export type KeyEvidence = { blocks: KeyBlock[]; open: OpenItem[]; differentWholes: boolean; charted: boolean };

const MAX_SHARES = 2;
const NUMBERS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];

/** The fraction a share's bar is long, or null when the figure is no share that can be drawn as part of a whole. */
export function shareFraction(figure: Figure): number | null {
  if (figure.basis !== "share") return null;
  if (figure.unit === "percent") {
    const value = Number(figure.value);
    return Number.isFinite(value) && value >= 0 && value <= 100 ? value / 100 : null;
  }
  if (figure.unit === "fraction") {
    const match = /^(\d+(?:\.\d+)?)\/(\d+(?:\.\d+)?)$/.exec(figure.value);
    if (match === null) return null;
    const [top, bottom] = [Number(match[1]), Number(match[2])];
    return bottom > 0 && top <= bottom ? top / bottom : null;
  }
  return null;
}

/** A figure's value as the page shows it: 67%, about 33% (an approximate computed share), 1/3, 16 million tonnes. */
export function shownValue(figure: Figure): string {
  if (figure.unit === "percent") return `${figure.calculation?.approximate ? "about " : ""}${figure.value}%`;
  if (figure.unit === "fraction") return figure.value;
  return `${figure.value} ${figure.unit}`;
}

/** A period as a phrase after a label: " in 2024" for a bare year, ", Fiscal year 2025" otherwise, "" for none. */
const periodPhrase = (period: string | null) =>
  period === null ? "" : /^\d{4}$/.test(period) ? ` in ${period}` : `, ${period}`;

/**
 * A chart's caption: the card's own label for the figure plus its period, so the caption reads alone. A closing word
 * of the label that the period already gives in brackets is said once ("…production, estimated" and "2025
 * (estimated)" read "…production, 2025 (estimated)").
 */
export function caption(figure: Figure): string {
  const closing = /, ([a-z]+)$/.exec(figure.label);
  const label = closing !== null && figure.period?.includes(`(${closing[1]})`)
    ? figure.label.slice(0, closing.index) : figure.label;
  return `${label}${periodPhrase(figure.period)}`;
}

/**
 * The one note under a share's bar. A reported share names its whole: the whole's figure, or the card's label for a
 * whole the source does not give, with a missing period said there too. A computed share names its parts above the bar,
 * so its note says only, when a question stands beside the bar, that the bar's length is the share alone.
 */
export function wholeNote(card: Card, figure: Figure, besideQuestion: boolean): string | null {
  if (figure.calculation !== null) {
    return besideQuestion ? `The bar's length shows only ${figure.label}.` : null;
  }
  const denominator = figure.denominator;
  if (denominator === null) return null;
  const whole = card.figures.find((item) => item.id === denominator.figure);
  const noYear = figure.period === null ? " The source gives no year for this share." : "";
  if (whole === undefined) return `The whole: ${denominator.label}.${noYear}`;
  return `The whole: ${whole.scope}, ${shownValue(whole)}${periodPhrase(whole.period)}.${noYear}`;
}

/**
 * A publisher's own abbreviation in brackets (UNCTAD), or the publisher up to its first comma or bracket. With
 * initials, an agency whose name has three or more capitalised words is named by their capitals (U.S. Geological
 * Survey is USGS); a company keeps its name.
 */
export function shortPublisher(publisher: string, initials = false): string {
  const own = /\(([A-Z][A-Z.&-]{1,11})\)/.exec(publisher);
  if (own !== null) return own[1];
  const name = publisher.split(/,|\s\(/)[0].trim();
  const capitalised = name.split(/\s+/).filter((word) => /^[A-Z]/.test(word));
  return initials && capitalised.length >= 3 ? capitalised.map((word) => word.replace(/[^A-Z]/g, "")).join("") : name;
}

/** A source's short name for its button: the short publisher and the printed page, or the year when no page is named. */
export function sourceLabel(source: Source): string {
  const page = /\bp\.\s?(\d+)/.exec(source.locator) ?? /printed page (\d+)/i.exec(source.locator)
    ?? /\bpage (\d+)/i.exec(source.locator);
  return `${shortPublisher(source.publisher, source.kind === "official_publication")}, ${page !== null ? `p. ${page[1]}` : source.date.slice(0, 4)}`;
}

/** The short names of several sources, each once. */
export const sourcesLabel = (sources: Source[]) => [...new Set(sources.map(sourceLabel))].join("; ");

/** A report's date as the page writes it (10 Mar 2026), or the source's own text when it is not a full date. */
export const shownDate = (date: string) => /^\d{4}-\d{2}-\d{2}$/.test(date) ? formatDay(date) : date;

function commonPrefix(titles: string[]): string | null {
  const prefixes = titles.map((title) => (title.includes(": ") ? title.slice(0, title.indexOf(": ")) : null));
  const first = prefixes[0];
  return first !== null && first !== undefined && prefixes.every((prefix) => prefix === first) ? first : null;
}

/** The tabs' names: each card's title without the prefix every title shares ("Hormuz: "). */
export function tabTitles(titles: string[]): string[] {
  const prefix = commonPrefix(titles);
  if (prefix === null) return titles;
  return titles.map((title) => {
    const rest = title.slice(prefix.length + 2);
    return rest.charAt(0).toUpperCase() + rest.slice(1);
  });
}

/** The page's short title: the shared prefix and how many links ("Hormuz: two possible links"). */
export function pageTitle(titles: string[]): string {
  const count = NUMBERS[titles.length] ?? String(titles.length);
  const links = `possible link${titles.length === 1 ? "" : "s"}`;
  const prefix = commonPrefix(titles);
  if (prefix !== null) return `${prefix}: ${count} ${links}`;
  return `${count.charAt(0).toUpperCase()}${count.slice(1)} ${links} from this report`;
}

/**
 * The names a chain is drawn with (linkCardDrawings.ts), or null: only on the card version whose SHA-256 the drawing
 * names (the review reply's binding.card_sha256 for the version shown), and only for the very steps it was drawn for.
 * Any other version shows its steps as the card words them.
 */
export function chainNames(card: Card, chain: Extract<KeyBlock, { kind: "chain" }>, cardSha256: string): string[] | null {
  const drawing = DRAWN_CHAINS[card.id];
  if (drawing === undefined || drawing.card_sha256 !== cardSha256) return null;
  if (drawing.names.length !== chain.steps.length + 1 || drawing.steps.length !== chain.steps.length) return null;
  return drawing.steps.every((id, at) => chain.steps[at].id === id) ? [...drawing.names] : null;
}

// ---------------------------------------------------------------- the reading layer
// The page reads in one order: the hypothesis, the mechanism (a drawn flow where the card version was drawn, then every
// path step as the card words it), the key evidence (one row per charted share, or the key passage), what remains
// uncertain, what would weaken it, then the details. The functions below choose, from the card's fields alone, what
// each step points to, which open questions the reading layer shows, and the facts under each share.

type ShareBlock = Extract<KeyBlock, { kind: "share" }>;
export type MechanismStep = { number: number; id: string; step: string; rows: ShareBlock[]; others: string[];
  open: boolean };
export type Uncertain = { question: Question; ask: string; more: string; about: string };

/** Every figure a charted row shows, by id: the share itself, its whole, and the parts it is computed from. */
export function chartedFigures(key: KeyEvidence): Map<string, ShareBlock> {
  const shown = new Map<string, ShareBlock>();
  for (const block of key.blocks) {
    if (block.kind !== "share") continue;
    for (const id of [block.figure.id, block.figure.denominator?.figure ?? null, ...block.parts.map((part) => part.id)]) {
      if (id !== null && !shown.has(id)) shown.set(id, block);
    }
  }
  return shown;
}

/** A share as the page names it in running text: 67%, 33% (without "about"), 1/3. */
export const shortShare = (block: ShareBlock) =>
  block.figure.unit === "percent" ? `${block.figure.value}%` : block.figure.value;

/**
 * Each path step as the mechanism lists it: the evidence rows that show what it cites, the passages and figures no row
 * shows (its Source control opens them), and whether it cites nothing, which leaves it open.
 */
export function mechanismSteps(card: Card, key: KeyEvidence): MechanismStep[] {
  const charted = chartedFigures(key);
  return card.path.map((step, at) => ({
    number: at + 1, id: step.id, step: step.step,
    rows: [...new Set(step.evidence.flatMap((ref) => charted.get(ref) ?? []))],
    others: step.evidence.filter((ref) => !charted.has(ref)),
    open: step.evidence.length === 0,
  }));
}

/** "Path step 3 has no evidence yet." for the steps an open question names and nothing supports. */
export function gapText(steps: number[]): string {
  if (steps.length === 0) return "";
  if (steps.length === 1) return `Path step ${steps[0]} has no evidence yet.`;
  return `Path steps ${steps.slice(0, -1).join(", ")} and ${steps[steps.length - 1]} have no evidence yet.`;
}

/** An open question as the card words it: the question, and the explanation that follows its question mark. */
export function questionParts(text: string): [string, string] {
  const end = text.indexOf("?");
  if (end < 0 || end === text.length - 1) return [text, ""];
  return [text.slice(0, end + 1), text.slice(end + 1).trim()];
}

const joined = (items: string[]) =>
  items.length <= 1 ? (items[0] ?? "") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;

/**
 * What remains uncertain: the open questions that name a path step or a figure the key evidence shows are read with the
 * card; the others (about single exposures) wait in the details. Each shown question says what it is about, in fixed
 * words: the steps it leaves without evidence, the share and its whole or parts, other steps, figures and exposures.
 */
export function uncertainty(card: Card, key: KeyEvidence): { shown: Uncertain[]; more: Question[] } {
  const charted = chartedFigures(key);
  const steps = card.path.map((step, at) => ({ ...step, number: at + 1 }));
  const inLayer = (id: string) => charted.has(id) || steps.some((step) => step.id === id);
  const shown: Uncertain[] = [];
  const more: Question[] = [];
  for (const question of card.open_questions) {
    if (!question.about.some(inLayer)) { more.push(question); continue; }
    const gaps = steps.filter((step) => step.evidence.length === 0 && question.about.includes(step.id));
    const rest = question.about.filter((id) => !gaps.some((step) => step.id === id));
    const rows = [...new Set(rest.flatMap((id) => charted.get(id) ?? []))];
    const names = rows.map((block) => {
      const ids = rest.filter((id) => charted.get(id) === block);
      const own = ids.includes(block.figure.id);
      const whole = block.parts.length === 0 && ids.includes(block.figure.denominator?.figure ?? "");
      const parts = ids.some((id) => block.parts.some((part) => part.id === id));
      if (!own) return whole ? `the whole of the ${shortShare(block)}` : `the figures the ${shortShare(block)} is computed from`;
      return `the ${shortShare(block)}${whole ? " with its whole" : ""}${parts ? " with the figures it is computed from" : ""}`;
    });
    for (const id of rest.filter((ref) => !charted.has(ref))) {
      const step = steps.find((item) => item.id === id);
      const figure = card.figures.find((item) => item.id === id);
      const exposure = card.exposures.find((item) => item.id === id);
      names.push(step !== undefined ? `path step ${step.number}`
        : figure !== undefined ? `${figure.label} (${shownValue(figure)})` : exposure?.name ?? id);
    }
    const [ask, rest_] = questionParts(question.question);
    shown.push({ question, ask, more: rest_,
      about: [gapText(gaps.map((step) => step.number)), names.length > 0 ? `About ${joined(names)}.` : ""]
        .filter((part) => part !== "").join(" ") });
  }
  return { shown, more };
}

/**
 * The facts under a share's row: what it is a share of (with the whole's own figure, unless the parts are drawn above the
 * bar), its period when the source states none (otherwise the caption gives it), and its scope.
 */
export function shareFacts(card: Card, block: ShareBlock): Array<[string, string]> {
  const figure = block.figure;
  const whole = card.figures.find((item) => item.id === figure.denominator?.figure);
  const of = figure.denominator === null ? "No whole stated"
    : `${figure.denominator.label}${whole !== undefined && block.parts.length === 0 ? ` · ${shownValue(whole)}` : ""}`;
  return [["Share of", of], ...(figure.period === null ? [["Period", "Not stated by the source"] as [string, string]] : []),
    ["Scope", figure.scope]];
}

/** The note under two shares of different wholes: they are never combined. */
export function wholesNote(key: KeyEvidence): string | null {
  const shares = key.blocks.filter((block): block is ShareBlock => block.kind === "share");
  if (!key.differentWholes || shares.length !== 2) return null;
  return `Each figure is a share of the whole named under it. The wholes differ, so the ${shares[0].shown} and the `
    + `${shares[1].shown} are never added, multiplied or read as one share.`;
}

/**
 * Whether a phone shows the key evidence before the mechanism: when this card version shows no drawn flow, so that the
 * first key item (a share and its caption, or the key passage) comes right after the claim on the first screen.
 */
export function evidenceFirst(card: Card, key: KeyEvidence, cardSha256: string): boolean {
  const chain = key.blocks.find((block): block is Extract<KeyBlock, { kind: "chain" }> => block.kind === "chain");
  return chain === undefined || chainNames(card, chain, cardSha256) === null;
}

/**
 * Why a reader cannot save, split for a quiet column: the first sentence stays in view; any further sentences are the
 * setup steps, shown behind "How to enable reviews", with a JSON example set apart.
 */
export function accessText(problem: string): { first: string; rest: string; example: string | null } {
  const cut = problem.indexOf(". ");
  const first = cut < 0 ? problem : problem.slice(0, cut + 1);
  const rest = cut < 0 ? "" : problem.slice(cut + 2).trim();
  const example = /\{.*\}/.exec(rest);
  return { first: /[.!?]$/.test(first) ? first : `${first}.`,
    rest: example === null ? rest : rest.slice(0, example.index).trim(), example: example?.[0] ?? null };
}

/** What leads the card, chosen from its fields by the rules at the top of this file. */
export function keyEvidence(card: Card): KeyEvidence {
  const figures = new Map(card.figures.map((item) => [item.id, item]));
  const passages = new Map(card.passages.map((item) => [item.id, item]));
  const steps = card.path.map((step, at) => ({ ...step, number: at + 1 }));
  const blocks: KeyBlock[] = [];

  const restsOnPassages = (step: (typeof steps)[number]) =>
    step.evidence.length > 0 && step.evidence.every((ref) => passages.has(ref));
  for (let at = 0; at < steps.length; at++) {
    let end = at;
    while (end < steps.length && restsOnPassages(steps[end])) end++;
    if (end - at >= 2) {
      blocks.push({ kind: "chain", step: steps[at].number, steps: steps.slice(at, end).map((step) => ({
        number: step.number, id: step.id, step: step.step, passages: step.evidence.map((ref) => passages.get(ref)!) })) });
      break;
    }
    at = end;
  }

  const gapSteps = steps.filter((step) => step.evidence.length === 0);
  const gapsOf = (question: Question) => gapSteps.filter((step) => question.about.includes(step.id))
    .map((step) => step.number);
  const asked = card.open_questions.filter((question) => gapsOf(question).length > 0);

  const cited = card.figures.flatMap((figure) => {
    const fraction = shareFraction(figure);
    if (fraction === null) return [];
    const leads = [figure.id, ...(figure.calculation !== null ? [figure.calculation.numerator] : [])];
    const step = steps.find((item) => item.evidence.some((ref) => leads.includes(ref)));
    if (step === undefined) return [];
    const order = Math.min(...leads.map((ref) => step.evidence.indexOf(ref)).filter((index) => index >= 0));
    return [{ figure, fraction, step: step.number, order }];
  }).sort((a, b) => a.step - b.step || a.order - b.order).slice(0, MAX_SHARES);

  const placed = new Set<string>();
  cited.forEach(({ figure, fraction, step }, at) => {
    const parts = figure.calculation !== null
      ? [figures.get(figure.calculation.numerator), figures.get(figure.denominator?.figure ?? "")]
        .filter((item): item is Figure => item !== undefined)
      : [];
    const named = [figure.id, ...parts.map((item) => item.id), figure.denominator?.figure ?? ""];
    const question = asked.find((item) => !placed.has(item.id) && item.about.some((ref) => named.includes(ref))) ?? null;
    if (question !== null) placed.add(question.id);
    const sources = (figure.source !== null ? [figure.source] : parts.map((item) => item.source))
      .filter((item): item is Source => item !== null);
    blocks.push({ kind: "share", step, number: at + 1, figure, fraction, shown: shownValue(figure),
      caption: caption(figure), calculated: figure.calculation !== null, parts, sources,
      wholeGiven: figure.denominator?.figure !== null && figure.denominator?.figure !== undefined,
      note: wholeNote(card, figure, question !== null), question, gapSteps: question === null ? [] : gapsOf(question) });
  });

  if (blocks.length === 0) {
    const first = steps.find((step) => step.evidence.some((ref) => passages.has(ref)));
    const lead = first !== undefined ? passages.get(first.evidence.find((ref) => passages.has(ref))!) : card.passages[0];
    if (lead !== undefined) blocks.push({ kind: "passage", step: first?.number ?? null, passage: lead });
  }
  blocks.sort((a, b) => (a.step ?? Infinity) - (b.step ?? Infinity));

  const shares = cited.map(({ figure }) => figure.denominator?.figure ?? `blank:${figure.id}`);
  return {
    blocks,
    open: asked.filter((question) => !placed.has(question.id))
      .map((question) => ({ question, gapSteps: gapsOf(question) })),
    differentWholes: shares.length === 2 && shares[0] !== shares[1],
    charted: cited.length > 0,
  };
}
