// The Data Hub's words. The freshness sentences come from the server (the Desk's own) and are shown as given; this file
// words only the conditions, the times, the use-class stamps, the special states and the citations. Third person.
import type { Citation, Condition, UseClass } from "./dataHubTypes.ts";

export const CONDITION_TEXT: Record<Condition, string> = {
  unverifiable: "Cannot be verified: the stored file could not be read, so no value is shown for this period.",
  never_requested: "Never requested: no retrieval has asked for this period.",
  refused: "The newest request for this series was refused, so nothing is held for this period.",
  outside_window: "Not requested: the period lies outside the window of every retrieval held.",
  missing_in_comparable: "Listed by an older retrieval but not by the newer one, which covers the period.",
  not_listed: "Inside the retrieval's window, but the provider did not list the period.",
  provider_null: "Reported by the provider without a value.",
  null_to_value: "Reported without a value, then with one.",
  value_to_null: "Reported with a value, then without one.",
  revised: "A number that changed between retrievals.",
  held: "Held, with the same number in every retrieval that lists it.",
};

export type TimeKind = "period" | "published" | "retrieved" | "first_held" | "server_last_modified"
  | "provider_prepared";

/** One time, worded for its kind. No time is derived from another; a null publication is stated as not stated. */
export function timeLabel(kind: TimeKind, value: string | null): string {
  if (kind === "published") {
    return value === null ? "Publication date not stated by the provider" : `Published by the provider: ${value}`;
  }
  const shown = value ?? "not recorded";
  switch (kind) {
    case "period": return `Period: ${shown}`;
    case "retrieved": return `Retrieved: ${shown}`;
    case "first_held": return `First held: ${shown}`;
    case "server_last_modified":
      return `Last-Modified from the provider's server (server metadata, not a verified publication time): ${shown}`;
    case "provider_prepared": return `Prepared stamp in the package, as printed: ${shown}`;
  }
}

const STAMPS: Record<UseClass | "Restricted", string> = {
  context: "Context",
  showcase: "Showcase",
  research: "Research",
  neither: "Neither showcase nor research",
  Restricted: "Restricted",
};
export const useClassStamp = (c: UseClass | "Restricted"): string => STAMPS[c];

const STATE_TEXT: Record<string, string> = {
  not_offered: "Not offered: held against the provider's terms as this project reads them",
  never_stored: "Never stored: no verified file holds this series.",
  no_evidence: "No recorded request or retained evidence for this series on this machine.",
  request_recorded: "A download attempt is recorded; no package or imported snapshot is retained.",
  package_unvalidated: "A package is retained but has not been validated; none of its values is used.",
  package_refused: "A package is retained, but its validation refused it; none of its values is used.",
  snapshot_without_package: "An imported snapshot verifies, but the package it came from is not kept here.",
  package_does_not_verify: "A retained package does not verify; no value is shown.",
  snapshot_does_not_verify: "An imported snapshot does not verify; no value is shown.",
  store_unreadable: "The research store cannot be read, so it is unknown whether a snapshot was imported.",
  last_request_failed: "The newest request stored no value.",
  terms_changed: "Held under other terms: what is held was taken under source terms other than those committed now.",
  held_not_charted: "Held, but not charted as one series.",
};
/** The states of an H.15 series that has no usable vintage: what is retained or recorded here is named, never "never". */
export const SOURCE_STATES = ["no_evidence", "request_recorded", "package_unvalidated", "package_refused",
  "snapshot_without_package", "package_does_not_verify", "snapshot_does_not_verify", "store_unreadable"];
export const isSourceState = (state: string): boolean => SOURCE_STATES.includes(state);
/** The states the Hub gives from what is held outside the Desk's freshness words: a newest request refused or failed,
 * files taken under other committed terms, and months held under two bases. The server's sentence carries the day or
 * the cause, so it is always shown with the label. */
export const REASON_STATES = ["last_request_failed", "terms_changed", "held_not_charted"];
const isReasonState = (state: string): boolean => REASON_STATES.includes(state);
/** The words of the special states (not offered, never stored, the H.15 source states and the reasons above); any other state is worded by the server's sentence, so this gives null. */
export const stateLabel = (state: string): string | null => STATE_TEXT[state] ?? null;
/** The words of an overview row: the label for an H.15 source state or a restricted series (their sentences are long),
 * else the server's sentence (never_stored's names the refusal and its day; a reason's, its day or cause). */
export const overviewWords = (state: string, sentence: string): string =>
  (isSourceState(state) || state === "not_offered" ? stateLabel(state) : null) ?? sentence;
/** The words that mark a vintage held under an earlier source-terms record (its terms_changed flag). */
export const EARLIER_TERMS = "held under an earlier source-terms record";
/** The note beside a selected vintage, or in the timeline, for values held under an earlier source-terms record. */
export const TERMS_NOTE = `These values were ${EARLIER_TERMS}; the committed record has changed since. They are shown `
  + "as held.";
type Flagged = { vintage_id: string; terms_changed: boolean };
/** Whether the reply's own vintage `id` was held under an earlier source-terms record, read from that vintage's
 * terms_changed: the one lookup behind every mark (the selected line, the chart caption, the observations summary and
 * the revisions), the source the timeline rows read too. An id the reply does not list is never marked. */
export const heldEarlier = (vintages: readonly Flagged[], id: string | null): boolean =>
  id !== null && vintages.some((v) => v.vintage_id === id && v.terms_changed);
/** The mark after one vintage's line (the chart caption, the observations summary), or null when it is not flagged. */
export const termsMark = (vintages: readonly Flagged[], id: string | null): string | null =>
  heldEarlier(vintages, id) ? EARLIER_TERMS : null;
/** The revisions block's line naming the side or sides of the pair held under an earlier source-terms record, or null
 * when neither was. The numbers are still compared as held. */
export function revisionsTermsNote(vintages: readonly Flagged[], older: string, newer: string): string | null {
  const before = heldEarlier(vintages, older);
  const after = heldEarlier(vintages, newer);
  if (!before && !after) return null;
  const sides = before && after ? "Both retrievals were" : before ? "The older retrieval was" : "The newer retrieval was";
  return `${sides} ${EARLIER_TERMS}, so a difference across this pair may reflect the change of record and not a `
    + "revision by the provider. The numbers are compared as held.";
}
const ROW_STATES: Record<string, string> = { refused: "Refused", unverifiable: "Cannot be verified" };
/** A timeline row's line for a vintage that holds no value: its state, then its own stored problem as the server gave
 * it ("Refused: <problem>"). */
export function timelineStateLine(state: string, problem: string | null): string {
  const word = ROW_STATES[state] ?? `State: ${state}`;
  return problem ? `${word}: ${problem}` : `${word}.`;
}

/** One citation, worded. An unreadable source is not a use of the series. An evaluation shows only its id, its rules
 * version and its stored verdict. */
export function citationText(citation: Citation): string {
  const { kind, record, note, version } = citation;
  const tail = note === null || note === "" ? "" : `: ${note}`;
  switch (kind) {
    case "manual_event": return `Manual event ${record}${tail}`;
    case "round": return `Round ${record}${tail}`;
    case "round_note": return `Note on round ${record}${tail}`;
    case "freeze_binding": return `Baseline bound at freeze, ${record}${tail}`;
    case "evaluation": return `Evaluation ${record} (rules version ${version ?? "not stated"})${tail}`;
    case "unreadable": return `A source could not be read: ${record} — ${note ?? "no note"}`;
  }
}

/** The lines of a series header: the state's words, and for a source state also the reader's own sentence, verbatim
 * (the problem when there is one, else the sentence), so a verification message is always shown; for a reason state
 * the server's sentence, which carries its day or cause. */
export function headerLines(state: string, sentence: string, problem: string | null): string[] {
  const label = stateLabel(state);
  if (label === null) return [sentence];
  if (isSourceState(state)) return [label, problem ?? sentence];
  return isReasonState(state) ? [label, sentence] : [label];
}

/** The note where a chart would be, chosen from what is held: the selected vintage's state when one is chosen, else
 * the series' state. "Nothing is held" only for a series nothing at all is recorded for. */
export function noChartNote(state: string, selected: string | null = null): string {
  if (selected === "refused") return "The selected retrieval was refused, so it holds no value to chart.";
  if (selected === "unverifiable") return "The selected version cannot be verified, so it holds no value to chart.";
  if (selected === "stored") return "The selected retrieval lists no period, so there is no chart.";
  if (isSourceState(state)) return "No usable vintage is held, so there is no chart.";
  switch (state) {
    case "never_requested": return "Nothing is held for this series, so there is no chart.";
    case "unverifiable": return "The held files cannot be verified, so there is no chart.";
    case "never_stored": return "Only refused retrievals are held, so there is no chart.";
    case "last_request_failed": return "Every request recorded failed, so no value is held to chart.";
    case "held_not_charted": return "Every month held is stated under more than one base, so none is charted.";
    case "terms_changed": return "Only files from another provider are held, so there is no chart.";
    default: return "No usable vintage is held, so there is no chart.";
  }
}

/** The timeline's line when it lists no vintage, chosen by state: "No retrieval of this series is held" only when no
 * retrieval is recorded at all. */
export function emptyTimelineNote(state: string): string {
  if (state === "never_requested" || state === "no_evidence") return "No retrieval of this series is held.";
  if (isSourceState(state)) return "No usable vintage is held; what is retained here is named above.";
  switch (state) {
    case "unverifiable": return "The held files cannot be verified, so no retrieval is listed.";
    case "last_request_failed": return "No month version is held; the failed request is named above.";
    case "terms_changed": return "Only files from another provider are held, and they are not listed here.";
    default: return "No usable vintage is listed for this series.";
  }
}

/** The revisions note when no revision can be shown, by the number of stored retrievals; for CBS, by month versions:
 * "composite" (each month's newest version is shown) or "version" (one version is chosen). */
export function revisionsNote(stored: number, cbs: "composite" | "version" | null = null): string {
  if (cbs === "composite") return "No month has more than one version, so nothing is compared.";
  if (cbs === "version") return "The selected version has no earlier stored version of its month, so nothing is compared.";
  return stored > 1 ? `These ${stored} stored retrievals hold no period in common, so no revision can be shown.`
    : stored === 1 ? "Only one stored retrieval holds this series, so nothing is compared."
      : "No usable vintage is held, so nothing is compared.";
}
