// The parts of the round read (fuels-round-view-0.4) about what was held and what was judged: the evidence the page
// shows before entry and its server-issued digest, part 1 of the expectation of record ("held when you saved", the
// set check and the loaded-after marks), the release-day guard, and the verdicts (the terms a closing may use now, the
// verdict of record and the later ones). round.ts reads the rest of the reply and calls these; they share its
// fail-closed rules: each refusal names the place and the rule, never the value. The page never computes a digest.
import { equal, lessThan, ofPlain, sub, type Rat } from "./copperNumbers.ts";
import {
  isDay, isFriday, isMoment, isPlain, isSha, isText, list, ms, need, rec, type Figure, type Range, type Rec,
  type StoredNote, type ThreadRecord,
} from "./round.ts";

export type Shown = { state: "shown" | "withheld" | "none"; problem: string | null; snapshot_id: string | null;
  retrieved_at: string | null; week: string | null; value: string | null;
  previous: { week: string; value: string | null } | null; change: { value: string; word: "build" | "draw" | null } | null;
  change_problem: string | null; range: Range | null };
/** What the panel showed and every verified snapshot id held, with the SHA-256 only the server computes. */
export type Evidence = { shown: Shown; snapshot_ids: string[]; sha256: string };
export const VERDICT_WORDS = ["held", "did_not_hold", "partly", "cant_judge"] as const;
export type VerdictWord = (typeof VERDICT_WORDS)[number];
/** The observation a verdict judges: the first value's snapshot (and the last revision's), or EIA's verified null. */
export type Against = { snapshot_id: string; week: string; value_state: "value" | "no_value"; value: string | null;
  newest_revision_snapshot_id: string | null };
export type Verdict = { word: VerdictWord; against: Against };
export type VerdictTerms = { words: VerdictWord[]; against: Against | null };
export type LoadedAfter = { state: "computed" | "withheld"; problem: string | null;
  weeks: { week: string; first_loaded: string; rule_time: string | null }[]; change_from_later: boolean | null };
export type HeldWhenSaved = { set: { state: "matches" | "cannot_confirm"; problem: string | null };
  shown: Shown | null; shown_from: "record" | "recomputed" | null;
  snapshots: { snapshot_id: string; retrieved_at: string | null }[]; loaded_after: LoadedAfter };
export type EarlyRelease = { release_date: string; close_day: string };
export type VerdictBrief = { closing_id: string; word: VerdictWord; against: Against; saved_at: string };
export type AfterVerdict = { snapshot_id: string; retrieved_at: string | null; from: string | null;
  value: string | null };
export type VerdictOfRecord = VerdictBrief & { revisions_after: AfterVerdict[] };

/** The same JSON value, whatever the order of an object's keys. */
export function same(a: unknown, b: unknown): boolean {
  if (Array.isArray(a) || Array.isArray(b)) {
    return Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((one, at) => same(one, b[at]));
  }
  if (typeof a === "object" && a !== null && typeof b === "object" && b !== null) {
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length && keys.every((key) => Object.hasOwn(b, key)
      && same((a as Rec)[key], (b as Rec)[key]));
  }
  return a === b;
}

const newYorkDays = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", year: "numeric",
  month: "2-digit", day: "2-digit" });
/** "2026-11-04": the instant's date in New York, from the formatter's parts, never its locale's layout. */
export const newYorkDate = (iso: string): string => {
  const parts = Object.fromEntries(newYorkDays.formatToParts(new Date(iso)).map((part) => [part.type, part.value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
};

// ---------------------------------------------------------------- the panel and the evidence

/** A five-year range as fuels_weekly_range gives it, against `value` (the week's own level). */
export function rangeOf(value: unknown, level: Rat, where: string): void {
  const range = rec(value, ["state", "problem", "weeks", "low", "high", "position"], where);
  const levels = list(range.weeks, `${where}.weeks`).map((one, at) => {
    const week = rec(one, ["year", "target", "week", "held", "value"], `${where}.weeks[${at}]`);
    need(typeof week.year === "number" && Number.isInteger(week.year) && isDay(week.target) && isFriday(week.week)
      && typeof week.held === "boolean" && (week.value === null || isPlain(week.value)) && (week.held || week.value === null),
    `${where}.weeks[${at}]`, "is not a reference week");
    return week.value === null ? null : ofPlain(week.value) as Rat;
  });
  need(levels.length === 5, `${where}.weeks`, "are not the five reference weeks");
  if (levels.includes(null)) {
    need(range.state === "unavailable" && isText(range.problem) && range.low === null && range.high === null
      && range.position === null, where, "is not withheld although a reference week has no level");
    return;
  }
  const held = levels as Rat[];
  const low = held.reduce((a, b) => (lessThan(b, a) ? b : a));
  const high = held.reduce((a, b) => (lessThan(a, b) ? b : a));
  need(range.state === "computed" && range.problem === null && isPlain(range.low) && isPlain(range.high)
    && equal(ofPlain(range.low) as Rat, low) && equal(ofPlain(range.high) as Rat, high), where,
  "is not the lowest and highest of its five weeks");
  need(range.position === (lessThan(level, low) ? "below" : lessThan(high, level) ? "above" : "within"),
    `${where}.position`, "does not follow the figure and the range");
}

/** The change from the week before as the weekly view gives it: the value minus the week before's, its word by the
 * sign; with no value the week before, no change and the reason. */
export function changeOf(previous: unknown, change: unknown, problem: unknown, level: Rat, week: string,
  where: string): void {
  if (previous !== null) {
    const before = rec(previous, ["week", "value"], `${where}.previous`);
    need(isFriday(before.week) && (before.value === null || isPlain(before.value))
      && ms(`${week}T00:00:00Z`) - ms(`${before.week as string}T00:00:00Z`) === 7 * 86_400_000, `${where}.previous`,
    "is not the week before with its value");
  }
  const before = previous === null ? null : (previous as Rec).value as string | null;
  if (before === null) {
    need(change === null && isText(problem), `${where}.change`, "is shown without the week before's value");
    return;
  }
  const found = rec(change, ["value", "word"], `${where}.change`);
  const difference = sub(level, ofPlain(before) as Rat);
  need(problem === null && isPlain(found.value) && equal(ofPlain(found.value) as Rat, difference), `${where}.change`,
    "is not the figure minus the week before's");
  need(found.word === (difference.n === 0n ? null : difference.n > 0n ? "build" : "draw"), `${where}.change.word`,
    "does not follow the sign of the change");
}

const SHOWN = ["state", "problem", "snapshot_id", "retrieved_at", "week", "value", "previous", "change",
  "change_problem", "range"];
/** What the panel shows (fuels_round_held.held_panel): nothing held and why, a value withheld and why (its snapshot
 * only), or the latest week held with its change and five-year range, the range re-checked here. */
export function shownOf(value: unknown, where: string): Shown {
  const shown = rec(value, SHOWN, where);
  need(["shown", "withheld", "none"].includes(shown.state as string), `${where}.state`, "is not a panel state");
  const nothing = (keys: string[]) => keys.every((key) => shown[key] === null);
  if (shown.state === "none") {
    need(isText(shown.problem) && nothing(SHOWN.slice(2)), where, "shows something while nothing is held");
  } else if (shown.state === "withheld") {
    need(isText(shown.problem) && isSha(shown.snapshot_id)
      && (shown.retrieved_at === null || isMoment(shown.retrieved_at)) && nothing(SHOWN.slice(4)), where,
    "is not a value withheld with its snapshot and reason only");
  } else {
    need(shown.problem === null && isSha(shown.snapshot_id) && (shown.retrieved_at === null
      || isMoment(shown.retrieved_at)) && isFriday(shown.week) && isPlain(shown.value), where,
    "is not the latest week held with its value and snapshot");
    const level = ofPlain(shown.value) as Rat;
    changeOf(shown.previous, shown.change, shown.change_problem, level, shown.week as string, where);
    if (shown.range !== null) rangeOf(shown.range, level, `${where}.range`);
  }
  return shown as unknown as Shown;
}

/** The ids every 0.2 note and the read's evidence carry: verified snapshot ids, the shown one among them. */
function idsOf(value: unknown, shown: Shown, where: string): string[] {
  const ids = list(value, where);
  need(ids.every(isSha) && new Set(ids).size === ids.length, where, "are not snapshot ids, each once");
  need(shown.snapshot_id === null || ids.includes(shown.snapshot_id), where, "do not hold the snapshot shown");
  return ids as string[];
}

/** The evidence before entry: the panel, the ids and the server's digest (64 lowercase hex characters, never computed
 * here); the ids are those the read counted in `held_now`. */
export function evidenceOf(value: unknown, heldNow: { snapshots_checked: number; newest_snapshot_id: string | null }):
  Evidence {
  const evidence = rec(value, ["shown", "snapshot_ids", "sha256"], "before_entry");
  const shown = shownOf(evidence.shown, "before_entry.shown");
  const ids = idsOf(evidence.snapshot_ids, shown, "before_entry.snapshot_ids");
  need(isSha(evidence.sha256), "before_entry.sha256", "is not the SHA-256 this server gave");
  need(ids.length === heldNow.snapshots_checked
    && (heldNow.newest_snapshot_id === null || ids.includes(heldNow.newest_snapshot_id)), "before_entry.snapshot_ids",
  "are not the snapshots the read counted");
  return evidence as unknown as Evidence;
}

/** A release-note-0.2 basis adds the evidence the note was saved against: the panel, the ids (as many as the snapshots
 * it counted) and the digest the page echoed. */
export function basisEvidenceOf(basis: Rec, where: string): void {
  const data = basis.data as { snapshots_checked: number; newest_snapshot_id: string | null };
  const shown = shownOf(basis.shown, `${where}.shown`);
  const ids = idsOf(basis.snapshot_ids, shown, `${where}.snapshot_ids`);
  need(ids.length === data.snapshots_checked && (data.newest_snapshot_id === null
    || ids.includes(data.newest_snapshot_id)), `${where}.snapshot_ids`, "are not the snapshots the note counted");
  need(isSha(basis.evidence_sha256), `${where}.evidence_sha256`, "is not a SHA-256");
}

// ---------------------------------------------------------------- part 1: when you saved

/** Part 1 of the expectation of record (fuels_round_held.held_when_saved). Under 0.2 the panel is the note's own, its
 * ids listed in order; under 0.1 it is recomputed only when the set check passes. The loaded-after marks are computed
 * only when it passes, and cover the weeks of the figure's change and range. */
export function heldWhenSavedOf(value: unknown, note: StoredNote, figure: Figure): HeldWhenSaved {
  const where = "expectation_of_record.held_when_saved";
  const held = rec(value, ["set", "shown", "shown_from", "snapshots", "loaded_after"], where);
  const set = rec(held.set, ["state", "problem"], `${where}.set`);
  need(set.state === "matches" ? set.problem === null : set.state === "cannot_confirm" && isText(set.problem),
    `${where}.set`, "is not a set check with its reason only when it cannot confirm");
  const passes = set.state === "matches";
  const snapshots = list(held.snapshots, `${where}.snapshots`).map((one, at) => {
    const item = rec(one, ["snapshot_id", "retrieved_at"], `${where}.snapshots[${at}]`);
    need(isSha(item.snapshot_id) && (item.retrieved_at === null || isMoment(item.retrieved_at)),
      `${where}.snapshots[${at}]`, "is not a snapshot with its retrieval time");
    return item as { snapshot_id: string; retrieved_at: string | null };
  });
  const basis = note.basis;
  if (basis.shown !== undefined) {
    need(held.shown_from === "record" && same(held.shown, basis.shown), `${where}.shown`,
      "is not the panel the note recorded");
    need(same(snapshots.map((one) => one.snapshot_id), basis.snapshot_ids), `${where}.snapshots`,
      "are not the ids the note lists, in order");
  } else if (passes) {
    need(held.shown_from === "recomputed", `${where}.shown_from`, "is not recomputed for a release-note-0.1 note");
    shownOf(held.shown, `${where}.shown`);
    need(snapshots.length === basis.data.snapshots_checked && snapshots.every((one) => one.retrieved_at !== null
      && ms(one.retrieved_at) <= ms(note.saved_at)), `${where}.snapshots`,
    "are not the snapshots the note counted, retrieved by its saving time");
  } else {
    need(held.shown === null && held.shown_from === null && snapshots.length === 0, where,
      "shows a release-note-0.1 panel the set check cannot confirm");
  }
  const after = rec(held.loaded_after, ["state", "problem", "weeks", "change_from_later"], `${where}.loaded_after`);
  const weeks = list(after.weeks, `${where}.loaded_after.weeks`).map((one, at) => {
    const item = rec(one, ["week", "first_loaded", "rule_time"], `${where}.loaded_after.weeks[${at}]`);
    need(isFriday(item.week) && isMoment(item.first_loaded) && ms(item.first_loaded) > ms(note.saved_at)
      && (item.rule_time === null || isMoment(item.rule_time)), `${where}.loaded_after.weeks[${at}]`,
    "is not a week first loaded after the saving time");
    return item.week as string;
  });
  if (!passes) {
    need(after.state === "withheld" && after.problem === set.problem && weeks.length === 0
      && after.change_from_later === null, `${where}.loaded_after`, "is not withheld with the set check's reason");
    return held as unknown as HeldWhenSaved;
  }
  const marked = new Set<string>();
  if (figure.state === "value") {
    if (figure.previous !== null) marked.add(figure.previous.week);
    figure.range?.weeks.forEach((one) => { if (one.held) marked.add(one.week); });
  }
  need(after.state === "computed" && after.problem === null
    && weeks.every((week, at) => marked.has(week) && (at === 0 || weeks[at - 1] < week)), `${where}.loaded_after`,
  "are not the weeks of the figure's change and range, in order");
  need(after.change_from_later === (figure.state === "value" ? figure.previous !== null
    && weeks.includes(figure.previous.week) : null), `${where}.loaded_after.change_from_later`,
  "does not follow from the weeks and the figure");
  return held as unknown as HeldWhenSaved;
}

/** The release-day guard: set exactly when the history file's stated day is before the New York day the window closed
 * and on or before the New York day the note was saved. */
export function earlyReleaseOf(value: unknown, publication: { date: string } | null, note: StoredNote): void {
  const where = "expectation_of_record.early_release";
  const close = newYorkDate(note.basis.window_close);
  const fires = publication !== null && publication.date < close && publication.date <= newYorkDate(note.saved_at);
  if (!fires) {
    need(value === null, where, "is set although the stated release was not before the close and the saving day");
    return;
  }
  const guard = rec(value, ["release_date", "close_day"], where);
  need(guard.release_date === publication.date && guard.close_day === close, where,
    "is not the stated release day and the New York day the window closed");
}

// ---------------------------------------------------------------- verdicts

export function againstOf(value: unknown, where: string): Against {
  const against = rec(value, ["snapshot_id", "week", "value_state", "value", "newest_revision_snapshot_id"], where);
  need(isSha(against.snapshot_id) && isFriday(against.week)
    && (against.value_state === "value" ? isPlain(against.value)
      : against.value_state === "no_value" && against.value === null)
    && (against.newest_revision_snapshot_id === null || isSha(against.newest_revision_snapshot_id)), where,
  "is not an observation a verdict judges");
  return against as unknown as Against;
}

/** A release-note-0.2 closing's verdict: null (the owner's words only) or a word and the observation it judges. */
export function verdictOf(value: unknown, where: string): Verdict | null {
  if (value === null) return null;
  const verdict = rec(value, ["word", "against"], where);
  need(VERDICT_WORDS.includes(verdict.word as VerdictWord), `${where}.word`, "is not a verdict word");
  againstOf(verdict.against, `${where}.against`);
  return verdict as unknown as Verdict;
}

/** What a closing may say now (fuels_round_notes.verdict_terms): no expectation, or no observation held, no word; a
 * value, all four against the first value and the last revision; EIA's null, Can't judge only against it. */
export function expectedTerms(figure: Figure, hasExpectation: boolean, week: string): VerdictTerms {
  if (hasExpectation && figure.state === "value" && figure.first_value !== null) {
    return { words: [...VERDICT_WORDS], against: { snapshot_id: figure.first_value.snapshot_id, week,
      value_state: "value", value: figure.first_value.value,
      newest_revision_snapshot_id: figure.revisions.at(-1)?.snapshot_id ?? null } };
  }
  if (hasExpectation && figure.state === "no_value" && figure.first_null !== null) {
    return { words: ["cant_judge"], against: { snapshot_id: figure.first_null.snapshot_id, week,
      value_state: "no_value", value: null, newest_revision_snapshot_id: null } };
  }
  return { words: [], against: null };
}

function briefOf(value: unknown, keys: string[], closing: ThreadRecord | undefined, where: string): VerdictBrief {
  const brief = rec(value, keys, where);
  need(closing !== undefined && closing.record_kind === "closing" && closing.verdict !== undefined
    && closing.verdict !== null && brief.closing_id === closing.note_id && brief.word === closing.verdict.word
    && same(brief.against, closing.verdict.against) && brief.saved_at === closing.saved_at, where,
  "is not the closing with that verdict, in the ledger's order");
  return brief as unknown as VerdictBrief;
}

/** The terms, the verdict of record (the first closing with a verdict, a text-only or 0.1 closing never) with what
 * was held after it, and the later verdicts, apart. Nothing counts the words. */
export function verdictsOf(view: Rec, records: ThreadRecord[], figure: Figure, week: string): void {
  const terms = rec(view.verdict_terms, ["words", "against"], "verdict_terms");
  need(same(terms, expectedTerms(figure, view.expectation_of_record !== null, week)), "verdict_terms",
    "do not follow from the expectation of record and the figure");
  const judged = records.filter((one) => one.record_kind === "closing" && one.verdict !== undefined
    && one.verdict !== null);
  need(view.expectation_of_record !== null || judged.length === 0, "thread.records",
    "hold a verdict on a round with no expectation of record");
  const later = list(view.later_verdicts, "later_verdicts");
  if (judged.length === 0) {
    need(view.verdict_of_record === null && later.length === 0, "verdict_of_record",
      "is set although no closing carries a verdict");
    return;
  }
  const brief = briefOf(view.verdict_of_record, ["closing_id", "word", "against", "saved_at", "revisions_after"],
    judged[0], "verdict_of_record");
  need(later.length === judged.length - 1, "later_verdicts", "are not the later closings with a verdict");
  later.forEach((one, at) => briefOf(one, ["closing_id", "word", "against", "saved_at"], judged[at + 1],
    `later_verdicts[${at}]`));
  const saved = ms(brief.saved_at);
  const seen = brief.against.value_state === "value" || figure.first_value === null ? figure.revisions
    : [{ ...figure.first_value, from: null }, ...figure.revisions];
  const expected = seen.filter((one) => one.retrieved_at !== null && ms(one.retrieved_at) > saved)
    .map((one) => ({ snapshot_id: one.snapshot_id, retrieved_at: one.retrieved_at, from: one.from, value: one.value }));
  need(same((view.verdict_of_record as Rec).revisions_after, expected), "verdict_of_record.revisions_after",
    "are not the observations held after the verdict");
}
