// The owner's Desk (second_order/desk_view.py, desk-view-0.9): the news, follow-ups and data status in one read,
// with the one write of the page beside it, the explicit closing of a follow-up (second_order/desk_api.py). The reply
// is read fail-closed, as the copper research is (copperResearch.ts): the reader refuses the whole reply, naming the
// place and rule and never the value, when a served field is not exactly the shape or breaks a rule the server
// guarantees (a family with members not held never reads current; a thread's state follows from its date). A closing
// is one POST; a lost reply is settled from the record that follows the sent parent (`settleFollowUp`), never by
// sending again. Reading this page requests nothing: no feed, no model, no write. 0.6 adds the expectation trial's
// rounds to the follow-ups (follow_ups.rounds, read by round.ts), each with its round's state and never a due word.
// 0.8 adds the manual events' follow-ups (follow_ups.events, read by eventFollowUp.ts). 0.9 adds the CBS CPI months
// as news items of record kind "release" (read by release.ts) and the CBS line among the sources.
import type { Loaded } from "./api.ts";
import { accountBinding } from "./admin/adminApi.ts";
import { formatDay, formatUtc } from "./format.ts";
import { serverTrim } from "./serverText.ts";
import { deskChainOf, need, Refused, type DeskChain } from "./deskChains.ts";
import { newsOf, type NewsArea } from "./deskNews.ts";
import type { SourceState } from "./inbox.ts";
import { eventTrackingRefusal, type EventTracking } from "./eventFollowUp.ts";
import { roundsGroupRefusal, type RoundsGroup } from "./round.ts";

export const DESK_VIEW_VERSION = "desk-view-0.9";
export const FOLLOW_UP_HEADER = "X-Second-Order-Follow-Up";
export const SETTLE_VERSION = "follow-up-settle-0.1";
const RECORD_VERSION = "follow-up-0.1";
const DESK = "/api/desk";
const CLOSINGS = "/api/desk/follow-ups/closings";
const AFTER = "/api/desk/follow-ups/after";
const UNREACHABLE = "The local API did not answer. Start it with: python -m second_order serve";
const NO_REPLY = "No reply arrived from the local server.";
const UNREADABLE = "The reply could not be read as the closing that was sent; the saved follow-ups are checked "
  + "before anything else.";
const DUE_DAYS = 7;  // follow_ups.DUE_DAYS: a date within 7 days is due.
export const MAX_CLOSING = 2000;  // follow_ups.MAX_TEXT: a closing's words have a note's limit.

// ---------------------------------------------------------------- the reply

export type Due = "overdue" | "due" | "later" | "undated";
export type About = { kind: string; id: string };
export type SourceLine = { key: string; label: string; state: SourceState; requested_at: string | null;
  new: number | null; changed: number | null; reason: string | null };
export type Ledger = { state: "valid" | "invalid"; problem: string | null; latest: string | null };
export type Group<T> = { state: "ready" | "unreadable"; problem: string | null; items: T[] };
export type Thread = { about: About; ledger: "follow-ups" | "copper"; state: "open"; latest_note_id: string;
  notes: number; question: string | null; expectation: string | null; check_by: string | null; due: Due;
  opening_words: string; last_saved_at: string; closed: null; title: string | null; path: string; marks: string[];
  chain: DeskChain | null };
export type Closing = { note_id: string; parent_note_id: string | null; about: About;
  closes: { ledger: "follow-ups" | "copper"; note_id: string }; text: string; saved_at: string;
  account: { username: string }; reopened: boolean | null; title: string | null; path: string };
export type ChainRow = { id: string; title: string; waiting: string; path: string };
export type HypothesisRow = { id: string; title: string; date: string | null; waiting: string; path: string };
export type FollowUps = { ledger: Ledger; threads: Group<Thread>; closed: Group<Closing>; chains: Group<ChainRow>;
  hypotheses: Group<HypothesisRow>; rounds: RoundsGroup; events: EventTracking };
/** A feed's archive, its version history: a fact apart from its record (desk_collect._feed). */
export type Archive = { state: "ok" | "missing" | "unreadable"; problem: string | null };
export type Member = { id: string; title: string | null; file: string; held: boolean; not_held_reason: string | null;
  requested_at: string | null; attempted_at: string | null; data_through: string | null;
  /** "date_only" when a feed's newest publication is stated as a day without a time (desk_collect._newest). */
  data_basis: "date_only" | null; published: string | null;
  edition_date: string | null; period_end: string | null; newer_held: string | null;
  evidence_changed: string | null; note: string | null; path: string | null; archive: Archive | null;
  requested_days: number | null; data_days: number | null;
  expected_next: { date: string; basis: string; passed: boolean } | null; state: string; sentence: string };
export type Coverage = { members: number; held: number;
  not_held: { id: string; title: string | null; reason: string }[] };
export type Action = { kind: "button" | "link" | "command" | "text"; label: string; target: string | null };
export type DeskView = {
  view_version: string; provider_called: false; today: string;
  contact: { state: "set" | "unusable" | "not_set"; origin: string | null; problem: string | null };
  news: NewsArea; follow_ups: FollowUps;
  status: { rules: { version: string | null; sha256: string | null };
    families: { id: string; title: string; state: string; coverage: Coverage | null;
      held_state: { state: string; member: string } | null;
      archive_problems: { id: string; title: string | null; problem: string }[]; note: string | null; members: Member[];
      problem: string | null; action: Action }[] };
};
export type Family = DeskView["status"]["families"][number];

/** desk_freshness.STATES, most severe first; the family takes its held members' worst. */
const MEMBER_STATES = ["cannot_verify", "evidence_changed", "never_requested", "not_requested_contact", "newer_held",
  "no_newer_data", "refresh_due", "newer_expected", "current"];
const FAMILY_IDS = ["official-feeds", "publisher-feeds", "treasury-yields", "fuel-prices", "sector-data",
  "company-reports", "analyses"];
const WITHHELD = ["not_enabled", "cannot_read"];
const FILES = ["verified", "changed", "missing", "unreadable", "not_applicable"];
const NOT_HELD = ["contact_not_set", "never_requested", "last_request_failed", "unreadable"];
const ARCHIVE_STATES = ["ok", "missing", "unreadable"];
const SUBJECTS = ["event", "comparison", "chain", "thesis"];

// ---------------------------------------------------------------- the reader

type Rec = Record<string, unknown>;
const SHA = /^[0-9a-f]{64}$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const ITEM_ID = /^([a-z0-9]+(?:-[a-z0-9]+)*):[0-9a-f]{20}$/;
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNullText = (value: unknown): value is string | null => value === null || isText(value);
const isInt = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value);
const isCount = (value: unknown): value is number => isInt(value) && value >= 0;
const isSha = (value: unknown): value is string => typeof value === "string" && SHA.test(value);
const isDay = (value: unknown): value is string => typeof value === "string" && DAY.test(value)
  && !Number.isNaN(Date.parse(`${value}T00:00:00Z`));
/** A time as the server writes one: an ISO date and time with its offset. */
const isMoment = (value: unknown): value is string => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/.test(value)
  && !Number.isNaN(Date.parse(value));
const isNullMoment = (value: unknown) => value === null || isMoment(value);
/** A page of this site: a path that starts with one slash. */
const isPath = (value: unknown): value is string => typeof value === "string" && /^\/(?![/\\])[^\s\\]*$/.test(value);

function rec(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}
function list(value: unknown, where: string): unknown[] {
  need(Array.isArray(value), where, "is not a list");
  return value;
}
function aboutOf(value: unknown, where: string): About {
  const about = rec(value, ["kind", "id"], where);
  need(SUBJECTS.includes(about.kind as string) && isText(about.id), where, "does not name a subject");
  need(about.kind !== "event" || ITEM_ID.test(about.id as string), `${where}.id`, "is not an Inbox entry id");
  return about as unknown as About;
}
const ledgerOf = (about: About) => (about.kind === "event" ? "follow-ups" : "copper");

function contactOf(value: unknown): void {
  const contact = rec(value, ["state", "origin", "problem"], "contact");
  const found = ["process", "windows_user"].includes(contact.origin as string);
  need((contact.state === "set" && found && contact.problem === null)
    || (contact.state === "unusable" && found && isText(contact.problem))
    || (contact.state === "not_set" && contact.origin === null && contact.problem === null),
  "contact", "is not a contact state with its origin and problem");
}

function groupOf(value: unknown, where: string, item: (value: unknown, where: string) => void): Group<unknown> {
  const group = rec(value, ["state", "problem", "items"], where);
  need(group.state === "ready" || group.state === "unreadable", `${where}.state`, "is not a group state");
  need(group.state === "ready" ? isNullText(group.problem) : isText(group.problem), `${where}.problem`,
    "does not follow from the group's state");
  const items = list(group.items, `${where}.items`);
  need(group.state === "ready" || items.length === 0, `${where}.items`, "lists rows in a group that cannot be read");
  items.forEach((one, at) => item(one, `${where}.items[${at}]`));
  return group as unknown as Group<unknown>;
}

function threadOf(value: unknown, where: string, today: string): void {
  const thread = rec(value, ["about", "ledger", "state", "latest_note_id", "notes", "question", "expectation",
    "check_by", "due", "opening_words", "last_saved_at", "closed", "title", "path", "marks", "chain"], where);
  const about = aboutOf(thread.about, `${where}.about`);
  need(thread.ledger === ledgerOf(about), `${where}.ledger`, "is not the ledger of its subject");
  need(thread.state === "open" && thread.closed === null, `${where}.state`, "is not an open thread");
  need(isSha(thread.latest_note_id) && isCount(thread.notes) && thread.notes >= 1, where, "does not name its notes");
  need(isNullText(thread.question) && isNullText(thread.expectation) && isText(thread.opening_words), where,
    "does not hold its words");
  need(thread.check_by === null || isDay(thread.check_by), `${where}.check_by`, "is not a date");
  need(thread.due === dueOf(thread.check_by as string | null, today), `${where}.due`,
    "does not follow from its date and today");
  need(isMoment(thread.last_saved_at), `${where}.last_saved_at`, "is not a time");
  need(isNullText(thread.title), `${where}.title`, "is not a title");
  need(isPath(thread.path), `${where}.path`, "is not a page of this site");
  need(Array.isArray(thread.marks) && thread.marks.every(isText), `${where}.marks`, "is not a list of marks");
  need(deskChainOf(thread.chain, `${where}.chain`) === null || about.kind === "event", `${where}.chain`,
    "is on a thread that is not an entry's");
}

function closingOf(value: unknown, where: string): void {
  const closing = rec(value, ["note_id", "parent_note_id", "about", "closes", "text", "saved_at", "account",
    "reopened", "title", "path"], where);
  const about = aboutOf(closing.about, `${where}.about`);
  need(isSha(closing.note_id) && (closing.parent_note_id === null || isSha(closing.parent_note_id)), where,
    "does not name its record");
  const closes = rec(closing.closes, ["ledger", "note_id"], `${where}.closes`);
  need(closes.ledger === ledgerOf(about) && isSha(closes.note_id), `${where}.closes`,
    "is not a note of its subject's ledger");
  need(isText(closing.text) && isMoment(closing.saved_at), where, "does not hold its words and saving time");
  need(isText(rec(closing.account, ["username"], `${where}.account`).username), `${where}.account`,
    "is not an account");
  // Only a copper closing's reopening can be not known: the copper notes are read apart and may fail.
  need(typeof closing.reopened === "boolean" || (closing.reopened === null && closes.ledger === "copper"),
    `${where}.reopened`, "is not true or false, or not known for a closing that is not a copper one");
  need(isNullText(closing.title), `${where}.title`, "is not a title");
  need(isPath(closing.path), `${where}.path`, "is not a page of this site");
}

function waitingOf(keys: readonly string[]) {
  return (value: unknown, where: string) => {
    const row = rec(value, keys, where);
    need(isText(row.id) && isText(row.title) && isText(row.waiting), where, "does not say what is waiting");
    need(!("date" in row) || row.date === null || isDay(row.date), `${where}.date`, "is not a date");
    need(isPath(row.path), `${where}.path`, "is not a page of this site");
  };
}

function followUpsOf(value: unknown, today: string): void {
  const area = rec(value, ["ledger", "threads", "closed", "chains", "hypotheses", "rounds", "events"], "follow_ups");
  const ledger = rec(area.ledger, ["state", "problem", "latest"], "follow_ups.ledger");
  need(ledger.state === "valid" ? ledger.problem === null && (ledger.latest === null || isSha(ledger.latest))
    : ledger.state === "invalid" && isText(ledger.problem) && ledger.latest === null, "follow_ups.ledger",
  "is not a ledger state with its problem and latest id");
  for (const name of ["threads", "closed"]) {
    const group = groupOf(area[name], `follow_ups.${name}`, name === "threads"
      ? (one, where) => threadOf(one, where, today) : closingOf);
    need(ledger.state === "valid" || group.state === "unreadable", `follow_ups.${name}`,
      "is listed while the ledger cannot be verified");
  }
  groupOf(area.chains, "follow_ups.chains", waitingOf(["id", "title", "waiting", "path"]));
  groupOf(area.hypotheses, "follow_ups.hypotheses", waitingOf(["id", "title", "date", "waiting", "path"]));
  const rounds = roundsGroupRefusal(area.rounds, "follow_ups.rounds");
  if (rounds !== null) throw new Refused(rounds);
  const events = eventTrackingRefusal(area.events, "follow_ups.events");
  if (events !== null) throw new Refused(events);
}

function memberOf(value: unknown, where: string): Member {
  const member = rec(value, ["id", "title", "file", "held", "not_held_reason", "requested_at", "attempted_at",
    "data_through", "data_basis", "published", "edition_date", "period_end", "newer_held", "evidence_changed", "note",
    "path", "archive", "requested_days", "data_days", "expected_next", "state", "sentence"], where);
  need(isText(member.id) && isNullText(member.title) && FILES.includes(member.file as string), where,
    "does not name its member and file state");
  need(member.held === true ? member.not_held_reason === null
    : member.held === false && NOT_HELD.includes(member.not_held_reason as string), `${where}.held`,
  "is not held or not held with its reason");
  need(isNullMoment(member.requested_at), `${where}.requested_at`, "is not a time");
  need(isNullMoment(member.attempted_at), `${where}.attempted_at`, "is not a time");
  if (member.archive !== null) {
    const archive = rec(member.archive, ["state", "problem"], `${where}.archive`);
    need(ARCHIVE_STATES.includes(archive.state as string)
      && (archive.state === "unreadable" ? isText(archive.problem) : archive.problem === null), `${where}.archive`,
    "is not an archive state with its problem only when it cannot be read");
  }
  need(["data_through", "published", "edition_date", "period_end", "newer_held", "note"]
    .every((key) => isNullText(member[key])), where, "holds a date or a sentence that is not text");
  need(member.data_basis === null || (member.data_basis === "date_only" && isDay(member.data_through)),
    `${where}.data_basis`, "is not null, or date_only beside a day");
  need(member.path === null || isPath(member.path), `${where}.path`, "is not a page of this site");
  need([member.requested_days, member.data_days].every((days) => days === null || isInt(days)), where,
    "holds an age that is not a whole number of days");
  if (member.expected_next !== null) {
    const next = rec(member.expected_next, ["date", "basis", "passed"], `${where}.expected_next`);
    need(isDay(next.date) && isText(next.basis) && typeof next.passed === "boolean", `${where}.expected_next`,
      "is not a date with its basis");
  }
  need(MEMBER_STATES.includes(member.state as string) && isText(member.sentence), `${where}.state`,
    "is not a member state with its sentence");
  // A general or copper chain's evidence change: what its state says, or apart from the causes of Cannot be verified.
  need((member.state === "evidence_changed" ? isText(member.evidence_changed) : member.state === "cannot_verify"
    ? isNullText(member.evidence_changed) : member.evidence_changed === null)
    && (member.evidence_changed === null || /^(general-)?chain:/.test(String(member.id))),
  `${where}.evidence_changed`,
  "is not a chain's text in Evidence changed, its text or null in Cannot be verified, and null otherwise");
  return member as unknown as Member;
}

function actionOf(value: unknown, where: string): void {
  const action = rec(value, ["kind", "label", "target"], where);
  need(isText(action.label), where, "has no label");
  need(action.kind === "button" ? action.target === "refresh_events"
    : action.kind === "link" ? isPath(action.target)
      : action.kind === "command" ? isText(action.target) : action.kind === "text" && action.target === null,
  where, "is not a button, a link to a page of this site, a command or a sentence");
}

/** Coverage counts the members; the held members' state is the most severe among them; the family's state is
 * Nothing retrieved, Partial coverage, or the held members' state when every member is held (never Current while a
 * member is not held). */
function familyOf(value: unknown, at: number): void {
  const where = `status.families[${at}]`;
  const found = rec(value, ["id", "title", "state", "coverage", "held_state", "archive_problems", "note", "members",
    "problem", "action"], where);
  need(found.id === FAMILY_IDS[at] && isText(found.title) && isNullText(found.note), where,
    "is not the expected family with its title");
  actionOf(found.action, `${where}.action`);
  const members = list(found.members, `${where}.members`).map((item, index) => memberOf(item,
    `${where}.members[${index}]`));
  // Exactly the members whose archive cannot be read, in order, each with that archive's problem.
  const unread = members.filter((member) => member.archive?.state === "unreadable");
  const problems = list(found.archive_problems, `${where}.archive_problems`);
  need(problems.length === unread.length && problems.every((item, index) => isRec(item)
    && Object.keys(item).length === 3 && item.id === unread[index].id && item.title === unread[index].title
    && item.problem === unread[index].archive!.problem), `${where}.archive_problems`,
  "are not the members whose archive cannot be read");
  if (WITHHELD.includes(found.state as string)) {
    need(found.coverage === null && found.held_state === null && members.length === 0, where,
      "holds members while it is withheld");
    need(found.state === "cannot_read" ? isText(found.problem) : found.problem === null, where,
      "does not say why it is withheld");
    return;
  }
  need(found.problem === null, `${where}.problem`, "is set on a family that is read");
  const coverage = rec(found.coverage, ["members", "held", "not_held"], `${where}.coverage`);
  const held = members.filter((member) => member.held);
  const notHeld = list(coverage.not_held, `${where}.coverage.not_held`).map((item, index) =>
    rec(item, ["id", "title", "reason"], `${where}.coverage.not_held[${index}]`));
  need(coverage.members === members.length && coverage.held === held.length
    && notHeld.length === members.length - held.length
    && notHeld.every((item, index) => item.id === members.filter((member) => !member.held)[index].id
      && isNullText(item.title) && isText(item.reason)), `${where}.coverage`, "does not count its members");
  const worst = held.reduce<Member | null>((most, member) => (most === null
    || MEMBER_STATES.indexOf(member.state) < MEMBER_STATES.indexOf(most.state) ? member : most), null);
  if (worst === null) {
    need(found.held_state === null, `${where}.held_state`, "is set although nothing is held");
  } else {
    const state = rec(found.held_state, ["state", "member"], `${where}.held_state`);
    need(state.state === worst.state
      && held.some((member) => member.id === state.member && member.state === state.state),
    `${where}.held_state`, "is not the most severe state among the held members");
  }
  need(found.state === (worst === null ? "nothing_retrieved" : notHeld.length > 0 ? "partial_coverage" : worst.state),
    `${where}.state`, "does not follow from its coverage and its held members");
}

function statusOf(value: unknown): void {
  const status = rec(value, ["rules", "families"], "status");
  const rules = rec(status.rules, ["version", "sha256"], "status.rules");
  need((rules.version === null && rules.sha256 === null) || (isText(rules.version) && isSha(rules.sha256)),
    "status.rules", "does not name the rules it applied");
  const families = list(status.families, "status.families");
  need(families.length === FAMILY_IDS.length && families.every((item, at) => isRec(item) && item.id === FAMILY_IDS[at]),
    "status.families", "are not the seven families in order");
  families.forEach(familyOf);
}

/** Why a served Desk cannot be read, naming the place and rule (never a value), or null when it can. */
export function deskRefusal(body: unknown): string | null {
  try {
    const found = rec(body, ["view_version", "provider_called", "today", "contact", "news", "follow_ups", "status"],
      "reply");
    need(found.view_version === DESK_VIEW_VERSION, "view_version", "is not the version this page reads");
    need(found.provider_called === false, "provider_called", "is not false");
    need(isDay(found.today), "today", "is not a date");
    contactOf(found.contact);
    newsOf(found.news);
    followUpsOf(found.follow_ups, found.today);
    statusOf(found.status);
    return null;
  } catch (error) {
    if (error instanceof Refused) return error.message;
    if (error instanceof TypeError || error instanceof RangeError) return "reply: is not shaped as expected";
    throw error;
  }
}

const detailOf = (body: unknown): string | null => (isRec(body) && typeof body.detail === "string" ? body.detail
  : null);

export async function fetchDesk(signal?: AbortSignal): Promise<Loaded<DeskView>> {
  let response: Response;
  try {
    response = await fetch(DESK, { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    return { state: "error", message: UNREACHABLE };
  }
  const body: unknown = await response.json().catch(() => null);
  const message = detailOf(body) ?? `Unexpected response (${response.status}).`;
  if (response.status === 404) return { state: "missing", message };
  if (!response.ok) return { state: "error", message };
  const refusal = deskRefusal(body);
  return refusal === null ? { state: "ready", data: body as DeskView }
    : { state: "error", message: `The reply could not be read by this page (${refusal}).` };
}

// ---------------------------------------------------------------- closing a follow-up, and settling a lost reply

export type SaveResult = { state: "saved"; record: unknown }
  | { state: "refused"; status: number; detail: string; latest: string | null }
  | { state: "unconfirmed"; message: string };  // the reply was lost: settle from the saved records
/** A closing's request. `verdict` is a round's only (round.ts closingWithVerdict): a follow-up's never carries it. */
export type ClosingBody = { parent_note_id: string | null; about: { kind: string; id: string }; closes: string;
  text: string; verdict?: import("./roundHeld.ts").Verdict | null };
/** The whole request of a save, as the server will store it: the record to look for when its reply is lost. An event
 * note: the parent, the subject, the entry version named (origin), follows, the words, the question, the expectation
 * and the date. A closing: the parent, the subject, the note it closes and the words. */
export type Sent = { parent_note_id: string | null; about: { kind: string; id: string }; text: string } & (
  { record_kind: "event_note"; origin: { item_id: string; content_sha256: string }; follows: string | null;
    question: string | null; expectation: string | null; check_by: string | null }
  | { record_kind: "closing"; closes: string });
export type EventBasis = { item_id: string; source: string; content_sha256: string; version: number | null;
  versions: number; location: string; title: string; link: string; feed_timestamp_raw: string | null };
type StoredCommon = { record_version: string; note_id: string; parent_note_id: string | null; sequence: number;
  about: About; account: { user_id: string; username: string }; saved_at: string };
/** A record of the follow-ups ledger as follow_ups.py writes it: an event note or a closing. */
export type StoredRecord = StoredCommon & ({ record_kind: "event_note"; follows: string | null; text: string;
  question: string | null; expectation: string | null; check_by: string | null; basis: { event: EventBasis } }
  | { record_kind: "closing"; closes: { ledger: "follow-ups" | "copper"; note_id: string }; text: string });
export type Settled = { state: "saved"; record: StoredRecord } | { state: "not_saved" }
  | { state: "unknown"; message: string };

const COMMON = ["record_version", "record_kind", "note_id", "parent_note_id", "sequence", "about", "account",
  "saved_at"];
const BASIS = ["item_id", "source", "content_sha256", "version", "versions", "location", "title", "link",
  "feed_timestamp_raw"];

/** A stored record with exactly the fields its kind holds (follow_ups.RECORD_FIELDS). */
function storedOf(value: unknown, where: string): StoredRecord {
  need(isRec(value) && (value.record_kind === "event_note" || value.record_kind === "closing"), `${where}.record_kind`,
    "is not an event note or a closing");
  const note = value.record_kind === "event_note";
  const found = rec(value, [...COMMON, ...(note ? ["follows", "text", "question", "expectation", "check_by", "basis"]
    : ["closes", "text"])], where);
  need(found.record_version === RECORD_VERSION && isSha(found.note_id) && isCount(found.sequence)
    && (found.parent_note_id === null || isSha(found.parent_note_id)), where, "does not name its record");
  const about = aboutOf(found.about, `${where}.about`);
  const account = rec(found.account, ["user_id", "username"], `${where}.account`);
  need(isText(account.user_id) && isText(account.username) && isMoment(found.saved_at) && isText(found.text), where,
    "does not hold its account, saving time and words");
  if (note) {
    need(about.kind === "event" && (found.follows === null || isSha(found.follows)) && isNullText(found.question)
      && isNullText(found.expectation) && (found.check_by === null || isDay(found.check_by)), where,
    "is not an event note");
    rec(rec(found.basis, ["event"], `${where}.basis`).event, BASIS, `${where}.basis.event`);
  } else {
    const closes = rec(found.closes, ["ledger", "note_id"], `${where}.closes`);
    need(closes.ledger === ledgerOf(about) && isSha(closes.note_id), `${where}.closes`,
      "is not a note of its subject's ledger");
  }
  return found as unknown as StoredRecord;
}

/** An optional text as follow_ups._optional stores it: null stays null, any other is stripped as the words are. */
const asStored = (value: string | null) => (value === null ? null : serverTrim(value));

/** Whether a stored record is the one that was sent: its whole request, each field as follow_ups.py stores it (the
 * words, the question and the expectation stripped as Python's str.strip() does, an absent one null; the parent, the
 * subject, the version named, follows, the date and the note closed kept as sent). The one rule of the 201 reply and
 * of the settle read. */
export function isSent(record: StoredRecord, sent: Sent): boolean {
  if (record.parent_note_id !== sent.parent_note_id || record.about.kind !== sent.about.kind
    || record.about.id !== sent.about.id || record.text !== serverTrim(sent.text)) return false;
  if (record.record_kind === "closing") return sent.record_kind === "closing" && record.closes.note_id === sent.closes;
  return sent.record_kind === "event_note" && record.basis.event.item_id === sent.origin.item_id
    && record.basis.event.content_sha256 === sent.origin.content_sha256 && record.follows === sent.follows
    && record.question === asStored(sent.question) && record.expectation === asStored(sent.expectation)
    && record.check_by === sent.check_by;
}

/** Whether the owner's draft may be cleared after a save or its settle read (components/settledSave.ts): only for a
 * "saved" result whose record is the whole request that was sent. Every other result keeps every word. */
export function clearsDraft(outcome: SaveResult | Settled, sent: Sent): boolean {
  return outcome.state === "saved" && isSent(outcome.record as StoredRecord, sent);
}

/** Close the open follow-up about `body.about` at its latest note `body.closes`: one POST with the follow-up header
 * and the account binding, the body holding exactly the four fields (the words trimmed as the server stores them).
 * 201 with the sent closing is "saved"; a 409 with exactly {detail, latest} and another 4xx are "refused"; a 5xx, a
 * lost reply or one that cannot be read as the sent closing is "unconfirmed" and is never sent again from here. */
export async function closeFollowUp(body: ClosingBody): Promise<SaveResult> {
  const exact = { parent_note_id: body.parent_note_id, about: { kind: body.about.kind, id: body.about.id },
    closes: body.closes, text: body.text };
  let response: Response;
  try {
    response = await fetch(CLOSINGS, { method: "POST", body: JSON.stringify(exact),
      headers: { "Content-Type": "application/json", Accept: "application/json", [FOLLOW_UP_HEADER]: "1",
                 ...accountBinding() } });
  } catch {
    return { state: "unconfirmed", message: NO_REPLY };
  }
  const payload: unknown = await response.json().catch(() => null);
  const detail = detailOf(payload);
  if (response.status === 409) {
    const latest = isRec(payload) ? payload.latest : undefined;
    return isRec(payload) && Object.keys(payload).length === 2 && detail !== null
      && (latest === null || isSha(latest))
      ? { state: "refused", status: 409, detail, latest: latest as string | null }
      : { state: "unconfirmed", message: `Unexpected response (${response.status}).` };
  }
  if (response.status >= 400 && response.status < 500) {
    return { state: "refused", status: response.status, detail: detail ?? `Unexpected response (${response.status}).`,
      latest: null };
  }
  if (!response.ok) return { state: "unconfirmed", message: detail ?? `Unexpected response (${response.status}).` };
  const sent: Sent = { parent_note_id: exact.parent_note_id, record_kind: "closing", about: exact.about,
    text: exact.text, closes: exact.closes };
  try {
    const record = response.status === 201 ? storedOf(rec(payload, ["record"], "reply").record, "record") : null;
    if (record !== null && isSent(record, sent)) return { state: "saved", record };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
  }
  return { state: "unconfirmed", message: UNREADABLE };
}

/** What the ledger says about a save whose reply was lost (spec 5.5), from the one record that follows the sent
 * parent: "saved" when it is the whole sent request (`isSent`); "not_saved" when none follows it or another record
 * does, even one with the same words; "unknown" when the read fails, cannot be read by this page or the ledger cannot
 * be verified. A GET only: never sends again. */
export async function settleFollowUp(sent: Sent): Promise<Settled> {
  const url = sent.parent_note_id === null ? AFTER : `${AFTER}?parent=${encodeURIComponent(sent.parent_note_id)}`;
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: "application/json" } });
  } catch {
    return { state: "unknown", message: NO_REPLY };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) return { state: "unknown", message: detailOf(body) ?? `Unexpected response (${response.status}).` };
  try {
    const found = rec(body, ["view_version", "ledger", "record"], "reply");
    need(found.view_version === SETTLE_VERSION, "view_version", "is not the version this page reads");
    const ledger = rec(found.ledger, ["state", "problem", "latest"], "ledger");
    if (ledger.state !== "valid") {
      need(ledger.state === "invalid" && isText(ledger.problem), "ledger", "is not a ledger state with its problem");
      return { state: "unknown", message: ledger.problem as string };
    }
    if (found.record === null) return { state: "not_saved" };
    const record = storedOf(found.record, "record");
    need(record.parent_note_id === sent.parent_note_id, "record.parent_note_id", "is not the parent that was asked");
    return isSent(record, sent) ? { state: "saved", record } : { state: "not_saved" };
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
    return { state: "unknown", message: `The saved follow-ups could not be read by this page (${error.message}).` };
  }
}

// ---------------------------------------------------------------- plain rendering rules of the page

export const NEVER_REFRESHED = "No feed has been requested on this machine yet. Refresh requests each connected "
  + "feed once; there is no charge.";
export const NOTHING_WAITING = "Nothing is waiting. Follow an event above, or leave a question in a note on a copper "
  + "comparison.";
export const REOPENED = "Reopened by a later note.";
const REOPENED_UNKNOWN = "Reopening cannot be checked: the copper notes could not be read.";

/** The fixed words of each state: a member's (spec 6.1), and the family states the view adds. */
export const STATE_WORDS: Record<string, string> = {
  cannot_verify: "Cannot be verified", evidence_changed: "Evidence changed", never_requested: "Never requested",
  not_requested_contact: "Not requested: no contact at its last attempt", newer_held: "Newer data is held",
  no_newer_data: "No newer data returned", refresh_due: "Refresh due",
  newer_expected: "Newer publication expected (not confirmed)", current: "Current",
  nothing_retrieved: "Nothing retrieved", partial_coverage: "Partial coverage",
  not_enabled: "Not enabled on this server", cannot_read: "Cannot be read on this machine",
};
const DUE_WORDS: Record<Due, string> = { overdue: "Overdue", due: "Due", later: "Later", undated: "Undated" };

/** A member's tag: its state's fixed word, unless its facts say more than the state it shares (spec 6.1): a member not
 * held because its last request failed, and a held member whose request time is not recorded, are never tagged "Never
 * requested". The family's held-state line shows the tag of the member that gives it. */
export function memberLabel(member: Member): string {
  if (member.state === "never_requested" && member.held) return "Request time not recorded";
  if (member.state === "never_requested" && member.not_held_reason === "last_request_failed") {
    return "Not held: last request failed";
  }
  return STATE_WORDS[member.state] ?? member.state;
}

/** A member's note as served, or null when it has none or when its sentence already states it: a member that cannot
 * be verified names its causes, which are its note, in its sentence, so the cause is shown once. */
export const memberNote = (member: Member): string | null => (member.note === null
  || (member.state === "cannot_verify" && member.sentence.includes(member.note.replace(/\.$/, ""))) ? null
  : member.note);

/** The newer data a member that cannot be verified, or whose evidence changed, also holds (a retained later basis: a
 * later acquisition, a changed record, a newer thesis version, new prices), shown apart under its own words, never as a
 * cause or as the change; null otherwise. A member in the state newer_held says it in its own sentence. */
export const laterBasisLine = (member: Member): string | null => ((member.state === "cannot_verify"
  || member.state === "evidence_changed") && member.newer_held !== null
  ? `Newer data is also held: ${member.newer_held.replace(/\.$/, "")}.` : null);

/** A general or copper chain that cannot be verified and whose evidence also changed: the change, apart from the
 * causes its sentence names; null otherwise (a member in the state evidence_changed says it in its own sentence). */
export const evidenceAlsoLine = (member: Member): string | null => (member.state === "cannot_verify"
  && member.evidence_changed !== null ? `The evidence also changed: ${member.evidence_changed.replace(/\.$/, "")}.`
  : null);

/** "/events/inbox/<id>", the id encoded once (its colon too), as the server builds the path. */
export const eventPath = (itemId: string): string => `/events/inbox/${encodeURIComponent(itemId)}`;

/** A date's state on `today` (follow_ups._due): before today overdue, within 7 days due, later, or undated. */
export function dueOf(date: string | null, today: string): Due {
  if (date === null) return "undated";
  if (date < today) return "overdue";
  const limit = new Date(Date.parse(`${today}T00:00:00Z`) + DUE_DAYS * 86_400_000).toISOString().slice(0, 10);
  return date <= limit ? "due" : "later";
}

/** "Overdue · 2026-11-10", "Due · …", "Later · …" or "Undated". */
export function dueLabel(row: { due: string; check_by: string | null }): string {
  const word = DUE_WORDS[row.due as Due] ?? row.due;
  return row.due === "undated" || row.check_by === null ? word : `${word} · ${row.check_by}`;
}

/** How much of a family is held, with each reason a member is not, grouped by the members' reason codes: "3 of 5
 * retrieved · 2 not requested at the last attempt: the contact was not set then". A reason with no fixed wording here
 * keeps the server's. Null when every member is held, or when the family holds no coverage (withheld). */
export function coverageLine(family: Family): string | null {
  const coverage = family.coverage;
  if (coverage === null || coverage.not_held.length === 0) return null;
  const codes = new Map(family.members.map((member) => [member.id, member.not_held_reason]));
  const counts = new Map<string, number>();
  for (const item of coverage.not_held) {
    const code = codes.get(item.id);
    const key = code === "contact_not_set" || code === "never_requested" ? code : `other:${item.reason}`;
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  const reasons = [...counts].map(([key, count]) => key === "contact_not_set"
    ? `${count} not requested at the last attempt: the contact was not set then`
    : key === "never_requested" ? `${count} never requested`
      : `${count} not held: ${key.slice("other:".length)}`);
  return [`${coverage.held} of ${coverage.members} retrieved`, ...reasons].join(" · ");
}

/** Each member that is not held, by name, with its reason (spec 4.3: always visible); null when every one is held. */
export function notHeldLine(family: Family): string | null {
  const missing = family.coverage?.not_held ?? [];
  return missing.length === 0 ? null
    : `Not held: ${missing.map((item) => `${item.title ?? item.id} (${item.reason})`).join("; ")}.`;
}

/** What a feed member's record is, from why it is not held: it reads (held, or its last attempt failed or went
 * without the contact), it cannot be read, or none is held. */
function recordOf(member: Member | undefined): "reads" | "unreadable" | "none" {
  if (member === undefined || member.not_held_reason === "unreadable") return "unreadable";
  return member.not_held_reason === "never_requested" ? "none" : "reads";
}
const RECORD_CLAUSE = { reads: "", unreadable: "; its feed record cannot be read either",
  none: "; no feed record is held" };
const TAIL = "earlier versions and version numbers cannot be shown while";

/** The family's members whose version history (archive) cannot be verified, each with the archive's problem and,
 * apart, what is true of its record: only a record that reads is said to give the state and dates shown. Null when
 * every archive reads. */
export function archiveLine(family: Family): string | null {
  const problems = family.archive_problems;
  if (problems.length === 0) return null;
  const records = problems.map((item) => recordOf(family.members.find((member) => member.id === item.id)));
  const named = problems.map((item, at) => `${item.title ?? item.id} (${item.problem}${RECORD_CLAUSE[records[at]]})`)
    .join("; ");
  const one = problems.length === 1;
  const reading = records.filter((record) => record === "reads").length;
  const closing = reading === problems.length
    ? `${one ? "Its feed record reads" : "Their feed records read"}, and the state and dates shown come from `
      + `${one ? "it; its" : "them; their"} ${TAIL} ${one ? "its archive" : "their archives"} cannot be read.`
    : reading === 0 ? `${one ? "Its" : "Their"} ${TAIL} ${one ? "its archive" : "their archives"} cannot be read.`
      : `Where a feed record reads, the state and dates shown come from it; ${TAIL} an archive cannot be read.`;
  return `Version history cannot be verified for ${named}. ${closing}`;
}

const MEMBER_RECORD = { reads: "The feed record reads", unreadable: "The feed record cannot be read either",
  none: "No feed record is held" };

/** A member's own line when its archive cannot be read, with what is true of its record; null otherwise (a member
 * with no archive included). */
export const memberArchiveLine = (member: Member): string | null => (member.archive?.state === "unreadable"
  ? `Version history cannot be verified (${member.archive.problem}). ${MEMBER_RECORD[recordOf(member)]}; ${TAIL} the `
    + "archive cannot be read." : null);

/** A family's state in words, with the reader's reason class when the server could not read it. */
export const familyState = (family: Family): string => (family.state === "cannot_read" && family.problem !== null
  ? `${STATE_WORDS.cannot_read} (${family.problem})` : STATE_WORDS[family.state] ?? family.state);

const ago = (days: number) => (days === 0 ? "today" : days === 1 ? "1 day ago" : days > 0 ? `${days} days ago`
  : `in ${-days} days`);
const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** A member's dates, each stated apart (spec 6.1): requested, data through (a feed's newest publication stated as a day
 * without a time reads "13 Nov 2026 (date only)"), published, edition and period end. The expected-next date and its
 * basis reach the owner only through the server's state sentence. Empty when it has none. */
export function memberDates(member: Member): string {
  const parts = [
    member.requested_at === null ? null : `requested ${formatUtc(member.requested_at)}`
      + (member.requested_days === null ? "" : ` (${ago(member.requested_days)})`),
    member.data_through === null ? null : member.data_basis === "date_only"
      ? `data through ${formatDay(member.data_through)} (date only)`
        + (member.data_days === null ? "" : `, ${ago(member.data_days)}`)
      : `data through ${member.data_through}` + (member.data_days === null ? "" : ` (${ago(member.data_days)})`),
    member.published === null ? null : `published ${member.published}`,
    member.edition_date === null ? null : `edition dated ${member.edition_date}`,
    member.period_end === null || member.period_end === member.data_through ? null
      : `period ended ${member.period_end}`,
  ].filter((part): part is string => part !== null);
  return capital(parts.join(" · "));
}

/** One source's latest request: when, how many entries it found new and changed, or why it was not requested. */
export function sourceLine(source: SourceLine): string {
  const parts = [source.requested_at === null ? null : `requested ${formatUtc(source.requested_at)}`,
    source.new === null ? null : `${source.new} new`, source.changed === null ? null : `${source.changed} changed`,
    source.reason].filter((part): part is string => part !== null);
  return parts.length === 0 ? "No request is recorded on this machine." : capital(parts.join(" · "));
}

/** Whether the feed contact is set, usable and where it was found; never its value (spec 7.3). A value that is not
 * usable stops every feed refresh before any feed is requested (api.py, news_feeds.fetcher_for). */
export function contactLine(contact: DeskView["contact"]): string {
  if (contact.state === "not_set") return "Feed contact: not set. The feeds that require one are not requested.";
  const found = contact.origin === "process" ? "the server's process environment" : "the Windows user's environment";
  if (contact.state === "unusable") {
    return `Feed contact: set in ${found}, but not usable: ${contact.problem}. Every feed refresh is refused until it `
      + "is corrected, so no feed is requested.";
  }
  return `Feed contact: set, found in ${found}.`;
}

/** The contact as it is now, beside feeds whose last attempt was not sent for want of one (`waiting` of them; null
 * when none): the attempt is history, this is the present. Never the value, which no reply holds. */
export function contactNowLine(contact: DeskView["contact"], waiting: number): string | null {
  if (waiting === 0) return null;
  if (contact.state === "not_set") return "The feed contact is still not set: a refresh does not request the feeds "
    + "that need one.";
  const found = contact.origin === "process" ? "the server's process environment" : "the Windows user's environment";
  if (contact.state === "unusable") {
    return `The feed contact is set now in ${found}, but not usable: ${contact.problem}. Every feed refresh is refused `
      + "until it is corrected.";
  }
  return `The feed contact is set now, found in ${found}: the next refresh requests the feeds that were not requested `
    + "then.";
}

/** The subject's title, or what it is when the title cannot be read on this machine. */
export const subjectTitle = (about: About, title: string | null): string => title
  ?? (about.kind === "event" ? `The entry ${about.id}, not held on this machine`
    : `The copper ${about.kind} ${about.id}`);

export type WaitingRow = { kind: "thread"; key: string; due: Due; date: string | null; thread: Thread }
  | { kind: "chain"; key: string; due: Due; date: null; chain: ChainRow }
  | { kind: "hypothesis"; key: string; due: Due; date: string | null; hypothesis: HypothesisRow };

/** The open list (spec 4.2): the threads, the chains waiting and the hypotheses, merged and sorted dated first by
 * date (so overdue first), undated last, each group in its served order otherwise. A group that cannot be read gives
 * no rows. */
export function waitingRows(area: FollowUps, today: string): WaitingRow[] {
  const rows: WaitingRow[] = [
    ...area.threads.items.map((thread): WaitingRow => ({ kind: "thread", key: `thread:${thread.about.kind}:`
      + thread.about.id, due: thread.due, date: thread.check_by, thread })),
    ...area.chains.items.map((chain): WaitingRow => ({ kind: "chain", key: `${chain.path.startsWith("/events/chains/") ? "general-" : ""}chain:${chain.id}`, due: "undated",
      date: null, chain })),
    ...area.hypotheses.items.map((hypothesis): WaitingRow => ({ kind: "hypothesis", key: `hypothesis:${hypothesis.id}`,
      due: dueOf(hypothesis.date, today), date: hypothesis.date, hypothesis })),
  ];
  return rows.sort((a, b) => Number(a.date === null) - Number(b.date === null)
    || (a.date ?? "").localeCompare(b.date ?? ""));
}

export type ClosedLine = { id: string; title: string; path: string; closed: string; words: string;
  reopened: string | null };

/** Every closing, newest first as served: its subject, when it was saved and by whom, the owner's words, and whether a
 * later note reopened the thread (not known for a copper one while the copper notes cannot be read). */
export function closedLines(closed: Group<Closing>): ClosedLine[] {
  return closed.items.map((item) => ({ id: item.note_id, title: subjectTitle(item.about, item.title), path: item.path,
    closed: `Closed ${formatUtc(item.saved_at)} by ${item.account.username}`, words: item.text,
    reopened: item.reopened === null ? REOPENED_UNKNOWN : item.reopened ? REOPENED : null }));
}
