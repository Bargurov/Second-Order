// The fixed words of the chain pages: the labels of the states, the marks of a row, and the one place a claim is found
// inside its sentence. The page shows the reader's values with these words; it never decides a state itself.
import type { ApprovalState, ChainRow, ChainState, ChainView, CurrentItem, EntryChains, ServedLink } from "./chains.ts";

export const STATE_LABEL: Record<ChainState, string> = { available: "Available", newer_held: "Newer data is held",
  evidence_changed: "Evidence changed", cannot_verify: "Cannot be verified" };
export const APPROVAL_LABEL: Record<ApprovalState, string> = { awaiting_review: "awaiting your review",
  needs_revision: "needs revision", approved: "approved", approved_earlier_basis: "approved on an earlier basis" };
export const NO_APPROVAL_LABEL = "review state cannot be verified";

/** Plain words for every code a chain reply serves on screen: a link's state and the state of what it rests on, a
 * document's state, a review state (the owner's, and the content's), an exposure's kind. One map: a code it does not
 * list is shown with every underscore as a space, never raw. */
export const CODE_WORDS: Record<string, string> = {
  ...APPROVAL_LABEL, same: "as pinned", left_feed: "left its feed; kept in the local archive",
  later: "a later version is held", differs: "differs from the pinned version", not_held: "not held on this machine",
  archive_unreadable: "not in its feed; its archive cannot be read", changed: "changed",
  context_changed: "changed beside its cited words", gone: "gone",
  unreadable: "cannot be read", not_pinned: "not pinned by this version", verified: "verified",
  superseded: "a later acquisition is held; the pinned copy verifies", missing: "missing",
  not_found: "not found where it is cited", record_gone: "its record is gone", record_changed: "its record changed",
  filled: "filled", withheld: "withheld", available: "available", unavailable: "unavailable",
  needs_revalidation: "needs revalidation", gap: "a gap", reviewed: "reviewed", unreviewed: "unreviewed",
  sector: "sector party", company: "company", thesis_element: "thesis element",
};
export const plainWord = (code: string): string =>
  (Object.hasOwn(CODE_WORDS, code) ? CODE_WORDS[code] : code.replaceAll("_", " "));

export const approvalLabel = (state: ApprovalState | null): string =>
  (state === null ? NO_APPROVAL_LABEL : APPROVAL_LABEL[state]);
export const readingLabel = (reading: ChainRow["reading"]): string =>
  (reading === null ? "no reading yet" : reading === "current" ? "reading saved" : "reading saved on an earlier basis");

/** The marks under a row: the review state, whether a reading exists and how many items wait for a recheck. */
export function rowMarks(row: Pick<ChainRow, "approval" | "reading" | "recheck">): string[] {
  const marks = [approvalLabel(row.approval), readingLabel(row.reading)];
  if (row.recheck > 0) marks.push(`${row.recheck} to recheck`);
  return marks;
}

/** A sentence cut at its claim, or null when the claim is not inside it (then it is shown beside the sentence). */
export function claimParts(sentence: string | null, claim: string | null): [string, string, string] | null {
  if (sentence === null || claim === null || claim === "") return null;
  const at = sentence.indexOf(claim);
  return at < 0 ? null : [sentence.slice(0, at), claim, sentence.slice(at + claim.length)];
}

/** A state word of the general chains or, for a copper chain, the copper page's own state in plain words. */
export const stateLabel = (state: string): string =>
  (Object.hasOwn(STATE_LABEL, state) ? STATE_LABEL[state as ChainState] : plainWord(state));

/** The heading of a computed link's Then side: what Then is depends on what Since your reading compares against. */
export const thenHeading = (against: ChainView["since"]["against"]): string =>
  (against === "reading" ? "Then · what your reading saw" : "Then · what this version was pinned on");

/** Who speaks in a link, from what the link itself serves (its kind and where its pinned text comes from), never
 * assumed. The content's live author and review state are not the voice of the pinned text: they show only in the
 * line labelled as current (currentLine). */
export function voiceOf(link: ServedLink): string {
  switch (link.kind) {
    case "event": case "stated": return "the source's words";
    case "computed": return "filled by code from one snapshot";
    case "not_held": return "a gap, not a judgment";
    case "mechanism": return `conditional · from ${link.ref.startsWith("drivers:") ? "a fuels driver"
      : link.ref.startsWith("transmission:") ? "a fuels channel" : "the metals list"}`;
    default: return `conditional · from ${link.of === "sector" ? "a channel" : link.of === "company" ? "a stated passage"
      : "a thesis element"}`;
  }
}

/** A fuels item as the content holds it now, in one line labelled as current and outside the approved basis: its
 * title, author and review state (with its date when there is one). */
export const currentLine = (current: CurrentItem): string =>
  `Now, outside the approved basis: ${current.title} · ${current.author} · ${plainWord(current.review.state)}`
  + (current.review.reviewed_on === null ? "" : ` on ${current.review.reviewed_on}`);

/** Why a link's own words are not shown: what the link served that it rests on. */
export const withheldReason = (link: ServedLink | undefined): string =>
  (link === undefined ? "no reason was served" : `${link.rests_on.text} (${plainWord(link.rests_on.state)})`);

/** A withheld figure or quote in its place: the server's reason, said once after "Withheld: " (most of the server's
 * reasons already begin with it). */
export const withheldLine = (problem: string | null): string =>
  (problem === null ? "Withheld: no reason was served" : problem.startsWith("Withheld") ? problem : `Withheld: ${problem}`);

export const NEEDS_APPROVAL = "A reading is saved against an approved version of this chain; this version has no "
  + "current approval.";
export const CHAINS_LEDE = "Each chain is an AI draft; your review and your reading are yours.";
/** The chain page's lede: its computed figures describe a snapshot's own window, never the event's effect. */
export const CHAIN_LEDE = "A conditional reading, link by link. It does not measure the event's effect and claims no "
  + "cause.";

export const judgmentWord = (judgment: string): string => judgment.replaceAll("_", " ");

export const UNKNOWN_HERE = "A chain could not be read on this machine, so whether one starts from this entry is not "
  + "known.";
export const UNKNOWN_ALSO = "Another chain could not be read on this machine, so whether it also starts from this entry "
  + "is not known.";

/** What the event page's block says when a chain could not be read (a refused chain, or the general chains unread):
 * whether one starts from this entry is not known; null when every chain was read. */
export function entryUnknown(entry: Pick<EntryChains, "chains" | "refused" | "problem">): string | null {
  if (entry.problem === null && entry.refused.length === 0) return null;
  return entry.chains.length > 0 ? UNKNOWN_ALSO : UNKNOWN_HERE;
}

type Computed = Extract<ServedLink, { kind: "computed" }>;

const notCompared = (change: Record<string, unknown> | null): number =>
  (change !== null && Array.isArray(change.not_compared) ? change.not_compared.length : 0);

/** Whether a computed link's Then and Now are one box: one snapshot, or a later retrieval of the same prices (the
 * served change's case "same") with every series compared and both sides filled. Otherwise Then stands beside Now, so a
 * valid earlier basis is never hidden and a withheld side keeps its reason (spec 8.4). */
export const sameData = (link: Computed): boolean =>
  (link.then.snapshot_id !== null && link.then.snapshot_id === link.now.snapshot_id)
  || (link.change?.case === "same" && notCompared(link.change) === 0 && link.then.text !== null && link.now.text !== null);

/** The server's own lines about comparing the prices (Since your reading's prices item, never retyped here): for a
 * later retrieval of the same prices every line, the requested-again line first; otherwise the Not compared lines the
 * server puts last, every one. Empty when there is nothing to say. */
export function comparisonLines(view: ChainView): string[] {
  const item = view.since.items.find((one) => one.kind === "prices");
  if (item === undefined || item.kind !== "prices") return [];
  if (item.change?.case === "same") return item.lines;
  // Relies on fuels_changes.lines putting the Not compared lines last, one per role (pinned in test_fuels_changes).
  const count = notCompared(item.change);
  return count === 0 ? [] : item.lines.slice(-count);
}

/** The count of one watched source's entries in words: "1 entry from X", "2 entries from X", "0 entries from X". */
export const entriesFrom = (count: number, label: string): string =>
  `${count} ${count === 1 ? "entry" : "entries"} from ${label}`;
