// The general chains (second_order/chain_view.py): the chain view (chain-view-0.1), the Chains index
// (chains-index-0.1) and the event page's chain block (entry-chains-0.1); the settle reply (chain-settle-0.1) is read
// in chainSave.ts with the record readers exported here. Every reply is read fail-closed, as desk.ts and followUp.ts
// read theirs: the reader refuses the whole reply, naming the place and rule and never a served value. A link that
// shows a quote or a filled sentence while its problem says withheld is refused; a withheld field is null and has its
// reason. Reading requests nothing: the pages fetch the replies.
import { need, Refused } from "./deskChains.ts";

export { Refused };
export const CHAIN_VIEW_VERSION = "chain-view-0.1";
export const CHAINS_INDEX_VERSION = "chains-index-0.1";
export const ENTRY_CHAINS_VERSION = "entry-chains-0.1";
export const CHAIN_SETTLE_VERSION = "chain-settle-0.1";
export const CHAIN_HEADER = "X-Second-Order-Chain";
export const JUDGMENTS = ["holds", "offset", "neither", "not_sure"] as const;
export type Judgment = (typeof JUDGMENTS)[number];
export const HORIZONS = ["short_term", "long_term"] as const;
export type Horizon = (typeof HORIZONS)[number];
/** The four meanings of spec 6.2, shown beside each choice. */
export const MEANINGS: Record<Judgment, string> = {
  holds: "You judge that this claim applies to this party in this horizon: the main mechanism reaches it and outweighs "
    + "the offsets listed",
  offset: "You judge that the offsets listed outweigh the main mechanism for this party in this horizon",
  neither: "You judge that neither reaches this party in this horizon",
  not_sure: "You do not judge it now",
};
export const NOT_A_CAUSE = "Your choice is your judgment. The project does not test it, and nothing here shows a cause.";

// ---------------------------------------------------------------- types

export type ChainState = "available" | "newer_held" | "evidence_changed" | "cannot_verify";
export type ApprovalState = "awaiting_review" | "needs_revision" | "approved" | "approved_earlier_basis";
export type Account = { user_id: string; username: string };
export type HorizonFacts = { days: number; from: string; from_basis: string; through: string };
export type Side = { snapshot_id: string | null; retrieved_on: string | null; through: string | null;
  text: string | null; problem: string | null };
export type Rests = { text: string; state: string };
type LinkBase = { id: string; step: number; label: string | null; rests_on: Rests; assumes: string[];
  missing: string[] };
/** A fuels item as the content holds it now: live, labelled as current, never part of the basis or an approval. */
export type CurrentItem = { title: string; author: string; review: { state: string; reviewed_on: string | null };
  sources: Record<string, unknown>[] };
export type ServedLink = LinkBase & (
  { kind: "event"; ref: string; title: string; excerpt: string | null; link: string | null;
    feed_timestamp_raw: string | null; version: number | null; versions: number | null; state: string;
    pinned: { title: string; excerpt: string | null; link: string | null } | null }
  | { kind: "computed"; then: Side; now: Side; change: Record<string, unknown> | null }
  | { kind: "mechanism"; role: "main" | "offsetting" | "alternative"; ref: string; words: string | null;
    current: CurrentItem | null; bears_on: string[] }
  | { kind: "exposure"; of: "sector" | "company" | "thesis_element"; name: string; claim: string | null;
    sentence: string | null; conditions: string[]; lag: { text: string; sourced: boolean } | null;
    current: CurrentItem | null }
  | { kind: "stated"; passage: string; quote: string | null; where: string | null; problem: string | null }
  | { kind: "not_held"; text: string; for: string | null });
/** One party the reading judges: its claim in its sentence, the mechanisms that bear on it, its conditions and gaps. */
export type ServedExposure = { id: string; name: string; claim: string | null; sentence: string | null; main: string[];
  offsets: string[]; conditions: string[]; missing: string[] };
export type Approval = { state: ApprovalState | null; review_id: string | null; saved_at: string | null;
  notes: string | null; account: Account | null };
export type SnapshotFacts = { id: string; retrieved_on: string | null; through: string | null };
type Documents = { ref: string; acquisition_sha256: string | null; state: string }[];
export type ServedBasis = { snapshot: SnapshotFacts | null;
  entry: { version: number | null; versions: number | null } | null; documents: Documents;
  thesis: { version: number; sha256: string } | null;
  watch: { source: string; label: string; count: number | null }[]; saved_at: string | null };
export type Pairs = Record<string, Record<Horizon, Judgment>>;
type ChainRef = { id: string; sha256: string; version: number };
export type ReadingRecord = { reading_id: string; parent_reading_id: string | null; sequence: number;
  approval_id: string; basis_id: string; saved_at: string; account: Account; chain: ChainRef; horizon: HorizonFacts;
  judgments: Pairs; line: string; masked: boolean; mask_reason: string | null; seen: ServedBasis;
  state: "current" | "earlier_basis" };
export type ReviewRecord = { review_id: string; parent_review_id: string | null; sequence: number;
  status: "approved" | "needs_revision"; notes: string; saved_at: string; pin_sha256: string; account: Account;
  chain: ChainRef; state: string };
export type SinceItem =
  | { kind: "prices"; change: Record<string, unknown> | null; lines: string[]; counted: boolean }
  | { kind: "entry"; from: number | null; to: number | null; counted: boolean }
  | { kind: "watched"; source: string; label: string; state: "ok" | "unreadable";
    entries: { id: string; title: string; link: string; first_seen_at: string }[]; counted: boolean }
  | { kind: "document"; ref: string; counted: boolean }
  | { kind: "thesis"; from: number; to: number; counted: boolean }
  | { kind: "cited"; link: string; step: number; state: CitedChange; counted: boolean };
/** How a cited step changed: its words ("changed"), or what it shows beside them ("context_changed"). */
export type CitedChange = "changed" | "context_changed";
/** What the chain was held on: the raw basis a save is bound to (chain_basis.basis), whose digest the save names. */
export type Basis = { chain: { id: string; version: number; sha256: string | null }; approval_id: string | null;
  entry: { item_id: string; content_sha256: string; version: number | null; versions: number | null } | null;
  snapshot: string | null; documents: Documents; thesis: { version: number; sha256: string } | null;
  cited: Record<string, string>; steps: Record<string, number>; watch: { source: string; ids: string[] | null }[] };
export type ChainView = {
  view_version: string; provider_called: false; viewer: Account;
  chain: { id: string; title: string; domain: string; version: number; sha256: string; published_on: string;
    provenance: { prepared_by: string; ai_assisted: boolean; research_use: string }; state: ChainState;
    reasons: string[]; horizon: HorizonFacts };
  links: ServedLink[]; exposures: ServedExposure[]; approval: Approval;
  reading: (ReadingRecord & { current: boolean }) | null;
  since: { against: "reading" | "pin"; items: SinceItem[]; counted: number };
  bases: { approved: ServedBasis & { label: "approved" | "pinned";
    computed: { id: string; text: string | null; problem: string | null }[] };
    reading: ServedBasis | null; now: ServedBasis };
  history: { state: "valid" | "invalid"; problem: string | null;
    versions: { version: number; sha256: string; published_on: string; title: string; state: "latest" | "earlier";
      change: Record<string, unknown> | null; basis: ServedBasis }[];
    reviews: ReviewRecord[]; readings: ReadingRecord[] };
  basis: Basis; basis_id: string;
  binding: { chain_sha256: string; approval_id: string | null; parent_review_id: string | null;
    parent_reading_id: string | null };
};
export type ChainRow = { id: string; title: string; state: ChainState; approval: ApprovalState | null;
  reading: "current" | "earlier_basis" | null; recheck: number; path: string };
export type RefusedChain = { id: string; problem: string };
export type ChainIndex = { view_version: string;
  groups: { domain: string; chains: (ChainRow & { event_title: string })[] }[];
  refused: RefusedChain[];
  general: { state: "ready" | "unreadable"; problem: string | null };
  copper: { state: "ready" | "unreadable"; problem: string | null;
    chains: { id: string; title: string; state: string; path: string }[] } };
/** The event page's block: the chains that start from the entry, every chain that was refused (whether it starts from
 * the entry is not known) and the problem when the general chains could not be read at all. */
export type EntryChains = { view_version: string; item_id: string; chains: (ChainRow & { version: number })[];
  refused: RefusedChain[]; problem: string | null };

// ---------------------------------------------------------------- the reader

type Rec = Record<string, unknown>;
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNullText = (value: unknown): value is string | null => value === null || isText(value);
const isAnyText = (value: unknown): value is string | null => value === null || typeof value === "string";
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 0;
const isNullCount = (value: unknown): value is number | null => value === null || isCount(value);
const isSha = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
const isNullSha = (value: unknown): value is string | null => value === null || isSha(value);
const isDay = (value: unknown): value is string => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(`${value}T00:00:00Z`));
const isNullDay = (value: unknown): value is string | null => value === null || isDay(value);
const isMoment = (value: unknown): value is string => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/.test(value)
  && !Number.isNaN(Date.parse(value));
const isTexts = (value: unknown): value is string[] => Array.isArray(value) && value.every(isText);
const isOneOf = <T extends string>(value: unknown, words: readonly T[]): value is T => words.includes(value as T);
const CHAIN_ID = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const ITEM_ID = /^[a-z0-9]+(?:-[a-z0-9]+)*:[0-9a-f]{20}$/;
const STATES = ["available", "newer_held", "evidence_changed", "cannot_verify"] as const;
const APPROVALS = ["awaiting_review", "needs_revision", "approved", "approved_earlier_basis"] as const;
const READING_STATES = ["current", "earlier_basis"] as const;

export function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
function list(value: unknown, where: string): unknown[] {
  need(Array.isArray(value), where, "is not a list");
  return value;
}
function accountOf(value: unknown, where: string): Account {
  const found = rec(value, ["user_id", "username"], where);
  need(isText(found.user_id) && isText(found.username), where, "does not name an account");
  return found as Account;
}
function horizonOf(value: unknown, where: string): HorizonFacts {
  const found = rec(value, ["days", "from", "from_basis", "through"], where);
  need(isCount(found.days) && found.days >= 1 && isDay(found.from) && isText(found.from_basis) && isDay(found.through),
    where, "is not a horizon with its start day, its basis and its boundary");
  return found as HorizonFacts;
}
function chainRefOf(value: unknown, where: string): ChainRef {
  const found = rec(value, ["id", "sha256", "version"], where);
  need(typeof found.id === "string" && CHAIN_ID.test(found.id) && isSha(found.sha256) && isCount(found.version)
    && found.version >= 1, where, "does not name a chain version");
  return found as ChainRef;
}
function documentsOf(value: unknown, where: string): Documents {
  return list(value, where).map((item, at) => {
    const found = rec(item, ["ref", "acquisition_sha256", "state"], `${where}[${at}]`);
    need(isText(found.ref) && isNullSha(found.acquisition_sha256) && isText(found.state), `${where}[${at}]`,
      "is not a document with its acquisition and state");
    return found as Documents[number];
  });
}
function thesisOf(value: unknown, where: string): { version: number; sha256: string } | null {
  if (value === null) return null;
  const found = rec(value, ["version", "sha256"], where);
  need(isCount(found.version) && isSha(found.sha256), where, "is not a thesis version");
  return found as { version: number; sha256: string };
}
function servedBasisOf(value: unknown, where: string, extra: readonly string[] = []): ServedBasis {
  const found = rec(value, ["snapshot", "entry", "documents", "thesis", "watch", "saved_at", ...extra], where);
  if (found.snapshot !== null) {
    const snapshot = rec(found.snapshot, ["id", "retrieved_on", "through"], `${where}.snapshot`);
    need(isSha(snapshot.id) && isNullDay(snapshot.retrieved_on) && isNullDay(snapshot.through), `${where}.snapshot`,
      "is not a snapshot with its days");
  }
  if (found.entry !== null) {
    const entry = rec(found.entry, ["version", "versions"], `${where}.entry`);
    need(isNullCount(entry.version) && isNullCount(entry.versions), `${where}.entry`, "is not an entry version");
  }
  documentsOf(found.documents, `${where}.documents`);
  thesisOf(found.thesis, `${where}.thesis`);
  list(found.watch, `${where}.watch`).forEach((item, at) => {
    const watched = rec(item, ["source", "label", "count"], `${where}.watch[${at}]`);
    need(isText(watched.source) && isText(watched.label) && isNullCount(watched.count), `${where}.watch[${at}]`,
      "is not a watched source with its count");
  });
  need(found.saved_at === null || isMoment(found.saved_at), `${where}.saved_at`, "is not a time or null");
  return found as unknown as ServedBasis;
}

function figureOf(found: Rec, where: string, textKey: string): void {
  need(isNullText(found[textKey]) && isNullText(found.problem), where, "is not a figure with its reason");
  need(found[textKey] === null || found.problem === null, `${where}.${textKey}`,
    "is shown while its problem says withheld");
  need(found[textKey] !== null || found.problem !== null, `${where}.problem`, "does not say why the figure is withheld");
}
function sideOf(value: unknown, where: string): Side {
  const side = rec(value, ["snapshot_id", "retrieved_on", "through", "text", "problem"], where);
  need(isNullSha(side.snapshot_id) && isNullDay(side.retrieved_on) && isNullDay(side.through), where,
    "is not a figure side");
  figureOf(side, where, "text");
  return side as Side;
}

const LINK_BASE = ["id", "kind", "step", "label", "rests_on", "assumes", "missing"];
const LINK_FIELDS: Record<string, string[]> = {
  event: ["ref", "title", "excerpt", "link", "feed_timestamp_raw", "version", "versions", "state", "pinned"],
  computed: ["then", "now", "change"],
  mechanism: ["role", "ref", "words", "current", "bears_on"],
  exposure: ["of", "name", "claim", "sentence", "conditions", "lag", "current"],
  stated: ["passage", "quote", "where", "problem"],
  not_held: ["text", "for"],
};

/** A fuels item as the content holds it now, or null: exactly its four fields, the review as the content files hold
 * it. `served` says whether a link of this kind may carry one. */
function currentOf(value: unknown, where: string, served: boolean): void {
  if (value === null) return;
  need(served, where, "is served where no fuels item is read");
  const found = rec(value, ["title", "author", "review", "sources"], where);
  need(isText(found.title) && isText(found.author), where, "is not a fuels item with its title and author");
  const review = rec(found.review, ["state", "reviewed_on"], `${where}.review`);
  need(isText(review.state) && isNullDay(review.reviewed_on), `${where}.review`, "is not a review state");
  need(list(found.sources, `${where}.sources`).every(isRec), `${where}.sources`, "is not a list of sources");
}

function linkOf(value: unknown, at: number, ids: Set<string>): ServedLink {
  const where = `links[${at}]`;
  need(isRec(value) && Object.hasOwn(LINK_FIELDS, String(value.kind)), `${where}.kind`, "is not a link kind");
  const kind = value.kind as string;
  const link = rec(value, [...LINK_BASE, ...LINK_FIELDS[kind]], where);
  need(isText(link.id) && CHAIN_ID.test(link.id) && !ids.has(link.id), `${where}.id`, "is not a unique link id");
  need(link.step === at + 1, `${where}.step`, "is not the link's position");
  need(isNullText(link.label), `${where}.label`, "is not a label or null");
  const rests = rec(link.rests_on, ["text", "state"], `${where}.rests_on`);
  need(isText(rests.text) && isText(rests.state), `${where}.rests_on`, "does not say what the link rests on");
  need(isTexts(link.assumes) && link.assumes.length > 0, `${where}.assumes`, "is not a non-empty list of lines");
  need(isTexts(link.missing) && link.missing.length > 0, `${where}.missing`, "is not a non-empty list of lines");
  if (kind === "event") {
    need(isText(link.ref) && typeof link.title === "string" && isAnyText(link.excerpt) && isAnyText(link.link)
      && isAnyText(link.feed_timestamp_raw) && isNullCount(link.version) && isNullCount(link.versions)
      && isText(link.state), where, "is not an event with its title, excerpt and version");
    if (link.pinned !== null) {
      const pinned = rec(link.pinned, ["title", "excerpt", "link"], `${where}.pinned`);
      need(typeof pinned.title === "string" && isAnyText(pinned.excerpt) && isAnyText(pinned.link),
        `${where}.pinned`, "is not the pinned entry");
    }
  } else if (kind === "computed") {
    sideOf(link.then, `${where}.then`);
    sideOf(link.now, `${where}.now`);
    need(link.change === null || isRec(link.change), `${where}.change`, "is not a change or null");
  } else if (kind === "mechanism") {
    need(isOneOf(link.role, ["main", "offsetting", "alternative"] as const), `${where}.role`,
      "is not main, offsetting or alternative");
    need(isText(link.ref) && isNullText(link.words), where, "is not a mechanism with its words");
    currentOf(link.current, `${where}.current`, !link.ref.startsWith("metals:"));
    need(isTexts(link.bears_on), `${where}.bears_on`, "is not a list of ids");
  } else if (kind === "exposure") {
    need(isOneOf(link.of, ["sector", "company", "thesis_element"] as const), `${where}.of`,
      "is not sector, company or thesis_element");
    need(isText(link.name) && isNullText(link.claim) && isNullText(link.sentence) && isTexts(link.conditions), where,
      "is not an exposure with its claim and conditions");
    if (link.lag !== null) {
      const lag = rec(link.lag, ["text", "sourced"], `${where}.lag`);
      need(isText(lag.text) && typeof lag.sourced === "boolean", `${where}.lag`, "is not a lag");
    }
    currentOf(link.current, `${where}.current`, link.of === "sector");
  } else if (kind === "stated") {
    need(isText(link.passage) && isNullText(link.where), where, "is not a stated passage");
    figureOf(link, where, "quote");
  } else {
    need(isText(link.text) && isNullText(link.for), where, "is not a not-held line");
  }
  return link as unknown as ServedLink;
}

function exposureOf(value: unknown, at: number, links: ServedLink[]): void {
  const where = `exposures[${at}]`;
  const found = rec(value, ["id", "name", "claim", "sentence", "main", "offsets", "conditions", "missing"], where);
  const link = links.find((one) => one.id === found.id);
  need(link !== undefined && link.kind === "exposure" && found.name === link.name, `${where}.id`,
    "is not an exposure of this chain");
  need(isNullText(found.claim) && isNullText(found.sentence) && isTexts(found.conditions) && isTexts(found.missing),
    where, "does not hold its claim, conditions and gaps");
  for (const key of ["main", "offsets"] as const) {
    need(isTexts(found[key]) && (found[key] as string[]).every((id) => links.some((one) => one.id === id
      && one.kind === "mechanism")), `${where}.${key}`, "is not a list of this chain's mechanisms");
  }
}

function approvalOf(value: unknown): Approval {
  const found = rec(value, ["state", "review_id", "saved_at", "notes", "account"], "approval");
  need(found.state === null || isOneOf(found.state, APPROVALS), "approval.state", "is not an approval state");
  if (found.review_id === null) {
    need(found.saved_at === null && found.notes === null && found.account === null, "approval",
      "holds a review without naming it");
  } else {
    need(isSha(found.review_id) && isMoment(found.saved_at) && isText(found.notes), "approval",
      "does not hold its review");
    accountOf(found.account, "approval.account");
  }
  return found as unknown as Approval;
}

/** One judgment for each horizon of each exposure, as a reading stores them. */
export function judgmentsOf(value: unknown, where: string): Pairs {
  need(isRec(value) && Object.keys(value).length > 0, where, "does not judge any exposure");
  for (const [id, pair] of Object.entries(value)) {
    const found = rec(pair, HORIZONS, `${where}.${id}`);
    need(HORIZONS.every((horizon) => isOneOf(found[horizon], JUDGMENTS)), `${where}.${id}`,
      "is not a judgment for each horizon");
  }
  return value as Pairs;
}

function readingOf(value: unknown, where: string, extra: readonly string[] = []): ReadingRecord {
  const found = rec(value, ["reading_id", "parent_reading_id", "sequence", "approval_id", "basis_id", "saved_at",
    "account", "chain", "horizon", "judgments", "line", "masked", "mask_reason", "seen", "state", ...extra], where);
  need(isSha(found.reading_id) && isNullSha(found.parent_reading_id) && isCount(found.sequence) && found.sequence >= 1
    && isSha(found.approval_id) && isSha(found.basis_id) && isMoment(found.saved_at) && typeof found.line === "string",
  where, "does not name its record");
  accountOf(found.account, `${where}.account`);
  chainRefOf(found.chain, `${where}.chain`);
  horizonOf(found.horizon, `${where}.horizon`);
  judgmentsOf(found.judgments, `${where}.judgments`);
  need(typeof found.masked === "boolean" && isNullText(found.mask_reason)
    && found.masked === (found.mask_reason !== null), `${where}.masked`, "does not follow from its reason");
  servedBasisOf(found.seen, `${where}.seen`);
  need(isOneOf(found.state, READING_STATES), `${where}.state`, "is not current or earlier_basis");
  return found as unknown as ReadingRecord;
}

function reviewOf(value: unknown, where: string): ReviewRecord {
  const found = rec(value, ["review_id", "parent_review_id", "sequence", "status", "notes", "saved_at", "pin_sha256",
    "account", "chain", "state"], where);
  need(isSha(found.review_id) && isNullSha(found.parent_review_id) && isCount(found.sequence) && found.sequence >= 1
    && isOneOf(found.status, ["approved", "needs_revision"] as const) && isText(found.notes) && isMoment(found.saved_at)
    && isSha(found.pin_sha256) && isText(found.state), where, "does not name its record");
  accountOf(found.account, `${where}.account`);
  chainRefOf(found.chain, `${where}.chain`);
  return found as unknown as ReviewRecord;
}

/** The stored reading as the saver reads it (chain_records.READING_FIELDS plus what the record keeps). */
export function storedReadingOf(value: unknown, where: string): StoredReading {
  const found = rec(value, ["record_version", "chain_id", "sequence", "request_id", "chain", "account", "saved_at",
    "reading_id", "parent_reading_id", "approval_id", "basis_id", "seen", "horizon", "judgments", "line"], where);
  need(found.record_version === "event-chain-reading-0.2" && typeof found.chain_id === "string"
    && CHAIN_ID.test(found.chain_id) && isCount(found.sequence) && found.sequence >= 1
    && typeof found.request_id === "string" && /^[0-9a-f]{32}$/.test(found.request_id) && isMoment(found.saved_at)
    && isSha(found.reading_id) && isNullSha(found.parent_reading_id) && isSha(found.approval_id)
    && isSha(found.basis_id) && typeof found.line === "string", where, "does not name its record");
  accountOf(found.account, `${where}.account`);
  chainRefOf(found.chain, `${where}.chain`);
  need(isRec(found.seen) && isRec(found.horizon), where, "does not hold what it saw");
  judgmentsOf(found.judgments, `${where}.judgments`);
  return found as unknown as StoredReading;
}
/** The stored review as the saver reads it. */
export function storedReviewOf(value: unknown, where: string): StoredReview {
  const found = rec(value, ["record_version", "chain_id", "sequence", "request_id", "chain", "account", "saved_at",
    "review_id", "parent_review_id", "pin_sha256", "status", "notes"], where);
  need(found.record_version === "event-chain-review-0.2" && typeof found.chain_id === "string"
    && CHAIN_ID.test(found.chain_id) && isCount(found.sequence) && found.sequence >= 1
    && typeof found.request_id === "string" && /^[0-9a-f]{32}$/.test(found.request_id) && isMoment(found.saved_at)
    && isSha(found.review_id) && isNullSha(found.parent_review_id) && isSha(found.pin_sha256)
    && isOneOf(found.status, ["approved", "needs_revision"] as const) && typeof found.notes === "string", where,
  "does not name its record");
  accountOf(found.account, `${where}.account`);
  chainRefOf(found.chain, `${where}.chain`);
  return found as unknown as StoredReview;
}
type StoredCommon = { chain_id: string; sequence: number; request_id: string; chain: ChainRef; account: Account;
  saved_at: string };
export type StoredReading = StoredCommon & { record_version: "event-chain-reading-0.2"; reading_id: string;
  parent_reading_id: string | null; approval_id: string; basis_id: string; seen: Rec; horizon: Rec; judgments: Pairs;
  line: string };
export type StoredReview = StoredCommon & { record_version: "event-chain-review-0.2"; review_id: string;
  parent_review_id: string | null; pin_sha256: string; status: "approved" | "needs_revision"; notes: string };

const CITED_CHANGES = ["changed", "context_changed"] as const;

function sinceOf(value: unknown): void {
  const found = rec(value, ["against", "items", "counted"], "since");
  need(isOneOf(found.against, ["reading", "pin"] as const), "since.against", "is not reading or pin");
  const keys: Record<string, string[]> = { prices: ["change", "lines", "counted"], entry: ["from", "to", "counted"],
    watched: ["source", "label", "state", "entries", "counted"], document: ["ref", "counted"],
    thesis: ["from", "to", "counted"], cited: ["link", "step", "state", "counted"] };
  const items = list(found.items, "since.items").map((item, at) => {
    const where = `since.items[${at}]`;
    need(isRec(item) && Object.hasOwn(keys, String(item.kind)), `${where}.kind`, "is not a kind of change");
    const one = rec(item, ["kind", ...keys[item.kind as string]], where);
    need(typeof one.counted === "boolean", `${where}.counted`, "is not true or false");
    switch (one.kind) {
      case "prices":
        need((one.change === null || isRec(one.change)) && isTexts(one.lines), where, "is not a price change");
        break;
      case "entry": need(isNullCount(one.from) && isNullCount(one.to), where, "is not an entry change"); break;
      case "watched":
        need(isText(one.source) && isText(one.label) && isOneOf(one.state, ["ok", "unreadable"] as const)
          && list(one.entries, `${where}.entries`).every((entry) => isRec(entry) && isText(entry.id)
            && typeof entry.title === "string" && typeof entry.link === "string" && isMoment(entry.first_seen_at)),
        where, "is not a watched source's change");
        need(one.state === "ok" || (one.entries as unknown[]).length === 0 && one.counted === false, where,
          "counts or lists entries of a source that could not be read");
        break;
      case "document": need(isText(one.ref), where, "is not a document change"); break;
      case "thesis": need(isCount(one.from) && isCount(one.to), where, "is not a thesis change"); break;
      default: need(isText(one.link) && isCount(one.step) && isOneOf(one.state, CITED_CHANGES), where,
        "is not a cited-words change");
    }
    return one;
  });
  need(found.counted === items.filter((item) => item.counted).length, "since.counted",
    "is not the number of counted items");
}

function basisOf(value: unknown): Basis {
  const found = rec(value, ["chain", "approval_id", "entry", "snapshot", "documents", "thesis", "cited", "steps",
    "watch"], "basis");
  const chain = rec(found.chain, ["id", "version", "sha256"], "basis.chain");
  need(typeof chain.id === "string" && CHAIN_ID.test(chain.id) && isCount(chain.version) && isNullSha(chain.sha256),
    "basis.chain", "does not name a chain version");
  need(isNullSha(found.approval_id) && isNullSha(found.snapshot), "basis", "does not name its approval and snapshot");
  if (found.entry !== null) {
    const entry = rec(found.entry, ["item_id", "content_sha256", "version", "versions"], "basis.entry");
    need(typeof entry.item_id === "string" && ITEM_ID.test(entry.item_id) && isSha(entry.content_sha256)
      && isNullCount(entry.version) && isNullCount(entry.versions), "basis.entry", "does not name an entry version");
  }
  documentsOf(found.documents, "basis.documents");
  thesisOf(found.thesis, "basis.thesis");
  need(isRec(found.cited) && Object.values(found.cited).every(isText), "basis.cited", "is not a state for each line");
  need(isRec(found.steps) && Object.values(found.steps).every((step) => isCount(step) && step >= 1), "basis.steps",
    "is not a step for each line");
  list(found.watch, "basis.watch").forEach((item, at) => {
    const watched = rec(item, ["source", "ids"], `basis.watch[${at}]`);
    need(isText(watched.source) && (watched.ids === null || isTexts(watched.ids)), `basis.watch[${at}]`,
      "is not a watched source with its ids");
  });
  return found as unknown as Basis;
}

/** The chain view, or throws Refused naming the place and rule (never a value). */
export function parseChain(body: unknown): ChainView {
  const top = rec(body, ["view_version", "provider_called", "viewer", "chain", "links", "exposures", "approval",
    "reading", "since", "bases", "history", "basis", "basis_id", "binding"], "reply");
  need(top.view_version === CHAIN_VIEW_VERSION, "view_version", "is not the version this page reads");
  need(top.provider_called === false, "provider_called", "is not false");
  accountOf(top.viewer, "viewer");
  const chain = rec(top.chain, ["id", "title", "domain", "version", "sha256", "published_on", "provenance", "state",
    "reasons", "horizon"], "chain");
  need(typeof chain.id === "string" && CHAIN_ID.test(chain.id) && isText(chain.title) && isText(chain.domain)
    && isCount(chain.version) && chain.version >= 1 && isSha(chain.sha256) && isDay(chain.published_on), "chain",
  "does not name its version");
  need(isOneOf(chain.state, STATES), "chain.state", "is not a state of a chain");
  need(isTexts(chain.reasons), "chain.reasons", "is not a list of lines");
  const provenance = rec(chain.provenance, ["prepared_by", "ai_assisted", "research_use"], "chain.provenance");
  need(isText(provenance.prepared_by) && typeof provenance.ai_assisted === "boolean" && isText(provenance.research_use),
    "chain.provenance", "is not a provenance");
  horizonOf(chain.horizon, "chain.horizon");
  const ids = new Set<string>();
  const links = list(top.links, "links").map((item, at) => {
    const link = linkOf(item, at, ids);
    ids.add(link.id);
    return link;
  });
  need(links.length > 0, "links", "is empty");
  for (const [at, link] of links.entries()) {
    need(link.kind !== "mechanism" || link.bears_on.every((id) => ids.has(id)), `links[${at}].bears_on`,
      "names a line this chain does not hold");
  }
  const shown = list(top.exposures, "exposures");
  shown.forEach((item, at) => exposureOf(item, at, links));
  need(shown.length === links.filter((link) => link.kind === "exposure").length, "exposures",
    "is not one per exposure link");
  const approval = approvalOf(top.approval);
  const binding = rec(top.binding, ["chain_sha256", "approval_id", "parent_review_id", "parent_reading_id"], "binding");
  need(binding.chain_sha256 === chain.sha256, "binding.chain_sha256", "is not this chain version");
  need(isNullSha(binding.approval_id) && isNullSha(binding.parent_review_id) && isNullSha(binding.parent_reading_id),
    "binding", "does not name its records");
  need((binding.approval_id === null) === (approval.state !== "approved")
    && (binding.approval_id === null || binding.approval_id === approval.review_id), "binding.approval_id",
  "is not the current approval");
  need(isSha(top.basis_id), "basis_id", "is not a digest");
  const basis = basisOf(top.basis);
  need(basis.approval_id === binding.approval_id && basis.chain.sha256 === chain.sha256, "basis",
    "is not the basis of this chain version and approval");
  const reading = top.reading === null ? null
    : readingOf(top.reading, "reading", ["current"]) as ReadingRecord & { current: boolean };
  if (reading !== null) {
    need(reading.current === (reading.state === "current"), "reading.current", "does not follow from its state");
  }
  const bases = rec(top.bases, ["approved", "reading", "now"], "bases");
  const approved = servedBasisOf(bases.approved, "bases.approved", ["label", "computed"]) as
    ChainView["bases"]["approved"];
  need(isOneOf(approved.label, ["approved", "pinned"] as const), "bases.approved.label", "is not approved or pinned");
  list(approved.computed, "bases.approved.computed").forEach((item, at) => {
    const where = `bases.approved.computed[${at}]`;
    const found = rec(item, ["id", "text", "problem"], where);
    need(isText(found.id), where, "is not a computed link");
    figureOf(found, where, "text");
  });
  if (bases.reading !== null) servedBasisOf(bases.reading, "bases.reading");
  servedBasisOf(bases.now, "bases.now");
  const history = rec(top.history, ["state", "problem", "versions", "reviews", "readings"], "history");
  need(isOneOf(history.state, ["valid", "invalid"] as const) && (history.state === "invalid") === isText(history.problem),
    "history.state", "does not follow from its problem");
  list(history.versions, "history.versions").forEach((item, at) => {
    const where = `history.versions[${at}]`;
    const found = rec(item, ["version", "sha256", "published_on", "title", "change", "state", "basis"], where);
    need(isCount(found.version) && isSha(found.sha256) && isDay(found.published_on) && isText(found.title)
      && (found.change === null || isRec(found.change)) && isOneOf(found.state, ["latest", "earlier"] as const), where,
    "is not a version of this chain");
    servedBasisOf(found.basis, `${where}.basis`);
  });
  const reviews = list(history.reviews, "history.reviews").map((item, at) => reviewOf(item, `history.reviews[${at}]`));
  const readings = list(history.readings, "history.readings")
    .map((item, at) => readingOf(item, `history.readings[${at}]`));
  if (history.state === "valid") {
    need(binding.parent_review_id === (reviews.at(-1)?.review_id ?? null), "binding.parent_review_id",
      "is not the latest review");
    need(binding.parent_reading_id === (readings.at(-1)?.reading_id ?? null)
      && (reading?.reading_id ?? null) === binding.parent_reading_id, "binding.parent_reading_id",
    "is not the latest reading");
  } else {
    need(reviews.length === 0 && readings.length === 0 && approval.state === null && reading === null, "history",
      "shows records it could not verify");
  }
  sinceOf(top.since);
  return top as unknown as ChainView;
}

function rowOf(value: unknown, where: string, extra: readonly string[]): Rec {
  const found = rec(value, ["id", "title", ...extra, "state", "approval", "reading", "recheck", "path"], where);
  need(typeof found.id === "string" && CHAIN_ID.test(found.id) && isText(found.title) && isOneOf(found.state, STATES)
    && (found.approval === null || isOneOf(found.approval, APPROVALS))
    && (found.reading === null || isOneOf(found.reading, READING_STATES))
    && isCount(found.recheck) && found.path === `/events/chains/${found.id}`, where, "is not a chain row");
  return found;
}

function refusedOf(value: unknown, where: string): void {
  list(value, where).forEach((item, at) => {
    const found = rec(item, ["id", "problem"], `${where}[${at}]`);
    need(typeof found.id === "string" && CHAIN_ID.test(found.id) && isText(found.problem), `${where}[${at}]`,
      "is not a refused chain with its problem");
  });
}

/** The Chains index, or throws Refused. General chains that could not be read at all list no row and no refused
 * chain, and say why; the copper chains are listed apart either way. */
export function parseIndex(body: unknown): ChainIndex {
  const top = rec(body, ["view_version", "groups", "refused", "general", "copper"], "reply");
  need(top.view_version === CHAINS_INDEX_VERSION, "view_version", "is not the version this page reads");
  list(top.groups, "groups").forEach((group, at) => {
    const found = rec(group, ["domain", "chains"], `groups[${at}]`);
    need(isText(found.domain), `groups[${at}].domain`, "is not a domain");
    list(found.chains, `groups[${at}].chains`).forEach((row, place) => {
      const where = `groups[${at}].chains[${place}]`;
      need(isText(rowOf(row, where, ["event_title"]).event_title), `${where}.event_title`, "is not a title");
    });
  });
  refusedOf(top.refused, "refused");
  const general = rec(top.general, ["state", "problem"], "general");
  need(isOneOf(general.state, ["ready", "unreadable"] as const)
    && (general.state === "unreadable") === isText(general.problem), "general.state", "does not follow from its problem");
  need(general.state === "ready" || ((top.groups as unknown[]).length === 0 && (top.refused as unknown[]).length === 0),
    "general", "lists chains it could not read");
  const copper = rec(top.copper, ["state", "problem", "chains"], "copper");
  need(isOneOf(copper.state, ["ready", "unreadable"] as const) && (copper.state === "unreadable") === isText(copper.problem),
    "copper.state", "does not follow from its problem");
  list(copper.chains, "copper.chains").forEach((item, at) => {
    const found = rec(item, ["id", "title", "state", "path"], `copper.chains[${at}]`);
    need(isText(found.id) && isText(found.title) && isText(found.state) && isText(found.path), `copper.chains[${at}]`,
      "is not a copper chain row");
  });
  return top as unknown as ChainIndex;
}

/** The event page's chain block, or throws Refused. A read that failed whole lists no chain and no refused chain. */
export function parseEntryChains(body: unknown): EntryChains {
  const top = rec(body, ["view_version", "item_id", "chains", "refused", "problem"], "reply");
  need(top.view_version === ENTRY_CHAINS_VERSION, "view_version", "is not the version this page reads");
  need(typeof top.item_id === "string" && ITEM_ID.test(top.item_id), "item_id", "is not an entry id");
  list(top.chains, "chains").forEach((row, at) => {
    const shown = rowOf(row, `chains[${at}]`, ["version"]);
    need(isCount(shown.version) && shown.version >= 1, `chains[${at}].version`, "is not a version number");
  });
  refusedOf(top.refused, "refused");
  need(isNullText(top.problem) && (top.problem === null
    || ((top.chains as unknown[]).length === 0 && (top.refused as unknown[]).length === 0)), "problem",
  "is not null or a problem of a read that listed nothing");
  return top as unknown as EntryChains;
}

// ---------------------------------------------------------------- plain rendering rules

const NOT_VERIFIED = "; not a verified publication date";

/** The sentence of spec 6.3: the start day and what it is, the boundary, and where the check-by date lives. */
export function horizonLine(h: HorizonFacts): string {
  const unverified = h.from_basis.endsWith(NOT_VERIFIED);
  const basis = unverified ? h.from_basis.slice(0, -NOT_VERIFIED.length) : h.from_basis;
  return `Short term: ${h.days} days counted from ${h.from}, ${basis}. `
    + (unverified ? "That is not a verified publication date. " : "")
    + `The short term ends on ${h.through}; the long term is after it. `
    + "The check-by date of an expectation stays in your follow-up.";
}

/** The one line for a cited step that changed, in Since your reading and above the form after a 409: its words, or
 * what it shows beside them. */
export const citedChangeLine = (state: CitedChange, step: number): string =>
  (state === "context_changed" ? `What step ${step} shows beside the words it cites changed.`
    : `The words step ${step} cites changed.`);

/** What differs between the basis a page showed and the basis it now holds, as fixed lines (spec 6.4), in the order
 * the spec names them. The list is never empty when the two basis ids differ: a change with no line of its own (a
 * document, thesis, entry or snapshot appearing from or going to nothing) is one fallback line. */
export function basisChanges(before: ChainView, after: ChainView): string[] {
  const lines: string[] = [];
  const was = before.basis, now = after.basis;
  if (now.snapshot !== null && now.snapshot !== was.snapshot) {
    const day = after.bases.now.snapshot?.retrieved_on;
    if (day !== null && day !== undefined) lines.push(`A fuels snapshot retrieved on ${day}.`);
  }
  if (now.entry !== null && was.entry !== null && now.entry.content_sha256 !== was.entry.content_sha256) {
    if (now.entry.version !== null && now.entry.versions !== null && was.entry.version !== null) {
      lines.push(`The entry now has version ${now.entry.version} of ${now.entry.versions}.`);
    } else {
      lines.push("The entry now differs from the version this page showed; this machine cannot number its versions.");
    }
  }
  const held = new Map(was.documents.map((item) => [item.ref, item.acquisition_sha256]));
  for (const item of now.documents) {
    const earlier = held.get(item.ref);
    if (earlier && item.acquisition_sha256 !== null && earlier !== item.acquisition_sha256) {
      lines.push(`A document this chain cites has another acquisition: ${item.ref}.`);
    }
  }
  if (now.thesis !== null && was.thesis !== null && now.thesis.sha256 !== was.thesis.sha256) {
    lines.push(`The thesis has version ${now.thesis.version}.`);
  }
  for (const [link, state] of Object.entries(now.cited)) {
    if (isOneOf(state, CITED_CHANGES) && was.cited[link] !== state) lines.push(citedChangeLine(state, now.steps[link]));
  }
  for (const item of now.watch) {
    const earlier = was.watch.find((one) => one.source === item.source)?.ids;
    const known = was.watch.some((one) => one.source === item.source);
    const label = after.bases.now.watch.find((one) => one.source === item.source)?.label ?? item.source;
    if (known && earlier !== undefined && earlier !== null && item.ids === null) {
      lines.push(`The archive of ${label} cannot be read now.`);
      continue;
    }
    if (known && earlier === null && item.ids !== null) {
      lines.push(`The archive of ${label} can be read again.`);
      continue;
    }
    if (item.ids === null || !earlier) continue;
    const added = item.ids.filter((id) => !earlier.includes(id)).length;
    if (added > 0) lines.push(`${added} new ${added === 1 ? "entry" : "entries"} from ${label}.`);
  }
  if (now.approval_id !== was.approval_id) lines.push("The chain's approval changed.");
  if (now.chain.sha256 !== was.chain.sha256) lines.push("The chain has a new version.");
  if (lines.length === 0 && before.basis_id !== after.basis_id) {
    lines.push("Something this page rests on changed; the page now shows what is held.");
  }
  return lines;
}
