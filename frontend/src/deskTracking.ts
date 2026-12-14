// My tracking (spec 5): the few rows the Desk shows from the follow-up area and the analyses family, and first the
// expectation trial's rounds, each with its round's state (never a due word). Nothing here reads or writes anything;
// the owner's own words are never repeated in a row.
import { dueLabel, dueOf, closedLines, REOPENED, subjectTitle, waitingRows, type ClosedLine, type Due, type Family,
  type FollowUps, type WaitingRow } from "./desk.ts";
import { basisLine, type EventLine } from "./eventFollowUp.ts";
import { formatUtc } from "./format.ts";
import { updateWords } from "./manualEventWords.ts";
import type { RoundState } from "./round.ts";
import { roundStateShort, scheduleLine } from "./roundText.ts";

export const MAX_TRACK_ROWS = 5;
const THREAD_MARKS = ["entry changed since your note", "saved on an earlier basis"];
const MEMBER_STATES = ["newer_held", "evidence_changed", "cannot_verify"];
const AWAITING = /^(chain )?awaiting your review/i;

export type TrackRow = { key: string; date: string | null; title: string; path: string; line: string };
/** A round of the expectation trial: what it is, its first scheduled time (New York, UTC, Israel) and its state. */
export type RoundRow = { key: string; title: string; path: string; kind: string; schedule: string; line: string;
  state: RoundState };
/** An event closed and then updated (spec 6): its reason as the event page words it, and the link that opens the page at
 * its note form. Outside the five rows, as the rounds are. */
export type UpdatedRow = { key: string; title: string; path: string; line: string; reopen: string };
export type Tracking = { rounds: RoundRow[]; updated: UpdatedRow[]; due: TrackRow[]; changed: TrackRow[];
  next: { date: string; title: string; path: string } | null; awaitingReview: number; open: number };

const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);
/** A sentence's first clause: up to the first full stop or semicolon. */
const firstClause = (text: string): string => capital((text.split(/[.;](?:\s|$)/)[0] ?? text).trim());

/** The open list's rows: the follow-ups' own, and the open threads of the manual events. */
export type OpenRow = WaitingRow | { kind: "event"; key: string; due: Due; date: string | null; thread: EventLine };
const eventTitle = (thread: EventLine): string => thread.title ?? thread.id;
const dated = (a: OpenRow, b: OpenRow): number => Number(a.date === null) - Number(b.date === null)
  || (a.date ?? "").localeCompare(b.date ?? "");

/** waitingRows plus the open event threads, dated first by date (overdue first), undated last. */
export function openRows(area: FollowUps, today: string): OpenRow[] {
  const events = area.events.threads.filter((thread) => thread.state === "open").map((thread): OpenRow => ({
    kind: "event", key: `event:${thread.id}`, due: thread.due as Due, date: thread.check_by, thread }));
  return [...waitingRows(area, today), ...events].sort(dated);
}

/** The follow-ups' closings and the events' own, newest first. */
export type ClosedRow = ClosedLine;
export function closedRows(area: FollowUps): ClosedRow[] {
  const lines = closedLines(area.closed);
  const rows = [
    ...lines.map((line, at) => ({ at: Date.parse(area.closed.items[at].saved_at), line })),
    ...area.events.closings.map((item) => ({ at: Date.parse(item.saved_at), line: {
      id: item.note_id, title: item.title ?? item.about.id, path: item.path,
      closed: `Closed ${formatUtc(item.saved_at)} by ${item.account.username}`, words: item.text,
      reopened: item.reopened ? REOPENED : null } })),
  ];
  return rows.sort((a, b) => b.at - a.at).map((row) => row.line);
}

export function trackingOf(area: FollowUps, analyses: Family | undefined, today: string): Tracking {
  const waiting = openRows(area, today);
  const due: TrackRow[] = [];
  const changed: TrackRow[] = [];
  let awaitingReview = 0;
  let next: Tracking["next"] = null;
  for (const row of waiting) {
    if (row.kind === "event") {
      const title = eventTitle(row.thread);
      if (row.due === "overdue" || row.due === "due") {
        due.push({ key: row.key, date: row.date, title, path: row.thread.path,
          line: dueLabel({ due: row.due, check_by: row.date }) });
      }
      if (row.thread.line === "basis_changed") {
        changed.push({ key: `${row.key}:basis`, date: null, title, path: row.thread.path, line: basisLine(row.thread) });
      }
      if (row.date !== null && dueOf(row.date, today) === "later" && (next === null || row.date < next.date)) {
        next = { date: row.date, title, path: row.thread.path };
      }
      continue;
    }
    if (row.kind === "chain") {
      if (AWAITING.test(row.chain.waiting)) awaitingReview += 1;
      else changed.push({ key: row.key, date: null, title: row.chain.title, path: row.chain.path, line: row.chain.waiting });
      continue;
    }
    const title = row.kind === "thread" ? row.thread.title ?? subjectTitle(row.thread.about, null) : row.hypothesis.title;
    const path = row.kind === "thread" ? row.thread.path : row.hypothesis.path;
    if (row.due === "overdue" || row.due === "due") {
      const mark = row.kind === "thread" ? THREAD_MARKS.find((one) => row.thread.marks.includes(one)) : undefined;
      // Each row leads with its due word and date (spec 5), then a thread's basis mark or what the pilot waits for.
      const after = row.kind === "thread" ? mark : row.hypothesis.waiting;
      due.push({ key: row.key, date: row.date, title, path,
        line: dueLabel({ due: row.due, check_by: row.date }) + (after ? ` · ${after}` : "") });
      continue;
    }
    if (row.kind === "thread") {
      const mark = THREAD_MARKS.find((one) => row.thread.marks.includes(one));
      if (mark) changed.push({ key: row.key, date: null, title, path, line: capital(mark) });
    }
    if (row.date !== null && dueOf(row.date, today) === "later" && (next === null || row.date < next.date)) {
      next = { date: row.date, title, path };
    }
  }
  const listed = new Set([...due, ...changed].map((row) => row.path));
  for (const member of analyses?.members ?? []) {
    if (!MEMBER_STATES.includes(member.state) || (member.path !== null && listed.has(member.path))) continue;
    changed.push({ key: `analysis:${member.id}`, date: null, title: member.title ?? member.id,
      path: member.path ?? "/", line: firstClause(member.sentence) });
  }
  const room = Math.max(0, MAX_TRACK_ROWS - due.length);
  // The rounds are listed apart and before the due rows, as the server sends them; they take no room from the five.
  const rounds = area.rounds.items.map((item): RoundRow => ({ key: `round:${item.id}`, title: item.title,
    path: item.path, kind: `Release · EIA weekly round${item.round === null ? "" : ` · round ${item.round}`}`,
    schedule: item.first_scheduled === null ? "Not in the schedule files"
      : `First scheduled ${scheduleLine(item.first_scheduled)}`, line: roundStateShort(item), state: item.state }));
  // Closed threads whose event has been updated: apart from the five rows, like the rounds.
  const updated = area.events.threads.filter((thread) => thread.line === "updated_after_closing" && thread.update !== null)
    .map((thread): UpdatedRow => ({ key: `event:${thread.id}`, title: eventTitle(thread), path: thread.path,
      line: updateWords(thread.update as Parameters<typeof updateWords>[0]), reopen: `${thread.path}#reopen` }));
  return { rounds, updated, due: due.slice(0, MAX_TRACK_ROWS), changed: changed.slice(0, room), next, awaitingReview,
    open: waiting.length };
}

/** Whether every part of My tracking could be read: the saved follow-ups verified, and the threads, chains,
 * hypotheses and rounds each read without a problem. Only then may a line say that nothing is due. */
export function trackingClear(area: FollowUps): boolean {
  return area.ledger.state === "valid" && [area.threads, area.chains, area.hypotheses, area.rounds]
    .every((group) => group.state === "ready" && group.problem === null)
    && area.events.state === "ready" && area.events.problem === null && area.events.ledger.state === "valid";
}

/** The phone strip's one line (spec 4.3): the counts while every part could be read; otherwise what could not be, in
 * the area's own words (saved follow-ups that cannot be verified, a group that cannot be read), after the counts of
 * what could still be read, if any. Never "0 due" for follow-ups it could not see. */
export function trackingStrip(area: FollowUps, track: Tracking): string {
  const rounds = track.rounds.length === 0 ? "" : `${track.rounds.length} round${track.rounds.length === 1 ? "" : "s"} · `;
  const updated = track.updated.length === 0 ? "" : `${track.updated.length} updated · `;
  const counts = `${rounds}${updated}${track.due.length} due · ${track.changed.length} changed`;
  if (trackingClear(area)) return `My tracking: ${counts}`;
  const missing = area.ledger.state === "invalid" ? "cannot be verified" : "cannot be read";
  return track.rounds.length + track.updated.length + track.due.length + track.changed.length === 0 ? `My tracking: ${missing}`
    : `My tracking: ${counts}; the rest ${missing}`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "9 Dec, FOMC pilot: statement of 2026-12-09": the next dated item, with the year when it is not today's. */
export function nextLabel(next: NonNullable<Tracking["next"]>, today: string): string {
  const [year, month, day] = next.date.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]}${String(year) === today.slice(0, 4) ? "" : ` ${year}`}, ${next.title}`;
}
