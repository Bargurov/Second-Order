// My tracking (spec 5), compact beside the news: first the expectation trial's rounds, each with its first scheduled
// time and its state (never a due word); then the manual events updated after the owner closed them, each with Reopen;
// then what is due within 7 days and what changed under the owner's analyses, at most 5 rows, the next dated item when
// nothing is due, the chains awaiting review counted, and two folds below: the full open list (each thread with its
// Close…, a manual event's bound to the version its row was drawn with) and the closed follow-ups. The owner's words
// are only in the folds.
import { useState, type MouseEvent } from "react";
import {
  dueLabel, NOTHING_WAITING, subjectTitle, type Family, type FollowUps, type StoredRecord, type Thread, type WaitingRow,
} from "../desk";
import { chainLink, chainMarks } from "../deskChains";
import {
  closedRows, nextLabel, openRows, trackingClear, trackingOf, type RoundRow, type TrackRow, type UpdatedRow,
} from "../deskTracking";
import { basisLine, type EventLine } from "../eventFollowUp";
import { recordVersionLine } from "../eventFollowWords";
import { formatUtc } from "../format";
import { PERSONAL_MARK } from "../personalMark";
import { Link } from "../router";
import { CloseControl } from "./CloseFollowUp";
import { EventCloseControl } from "./EventFollowSection";
import "../desk.css";

/** The owner's standing question and expectation, or the opening words of the latest note when there are neither. */
function ThreadWords({ thread }: { thread: { question: string | null; expectation: string | null;
  opening_words: string } }) {
  return <>
    {thread.question !== null && <p className="desk-line" data-question="">Your question:{" "}
      <span className="desk-own" dir="auto">{thread.question}</span></p>}
    {thread.expectation !== null && <p className="desk-line" data-expectation="">Your expectation:{" "}
      <span className="desk-own" dir="auto">{thread.expectation}</span></p>}
    {thread.question === null && thread.expectation === null && <p className="desk-line" data-opening="">Your
      latest note begins: <span className="desk-own" dir="auto">{thread.opening_words}</span></p>}
  </>;
}

function ThreadItem({ thread, latest, onReload, onClosed }: { thread: Thread; latest: string | null;
  onReload: () => void; onClosed: (record: StoredRecord) => void }) {
  return (
    <li data-waiting="thread" data-thread={`${thread.about.kind}:${thread.about.id}`} data-due={thread.due}>
      <p className="desk-due" data-due-label={thread.due}>{dueLabel(thread)}</p>
      <p className="desk-title"><Link to={thread.path}>{subjectTitle(thread.about, thread.title)}</Link></p>
      <ThreadWords thread={thread} />
      {thread.marks.length > 0 && <ul className="desk-marks">{thread.marks.map((mark) => (
        <li key={mark} data-mark={mark}>{mark}</li>))}</ul>}
      {thread.chain !== null && (
        <div data-chain-of={thread.chain.id}>
          <p className="desk-line">Chain analysis: <Link to={chainLink(thread.chain).to}>{chainLink(thread.chain).label}</Link>
            {" "}({thread.chain.title})</p>
          {chainMarks(thread.chain).length > 0 && <ul className="desk-marks">{chainMarks(thread.chain).map((mark) => (
            <li key={mark} data-chain-mark={mark}>{mark}</li>))}</ul>}
        </div>)}
      <p className="desk-meta">{thread.notes} {thread.notes === 1 ? "note" : "notes"} · last saved{" "}
        {formatUtc(thread.last_saved_at)}</p>
      <CloseControl about={thread.about} closes={thread.latest_note_id} latest={latest} onReload={onReload}
                    onClosed={onClosed} />
    </li>
  );
}

/** A manual event's open thread, shown as ThreadItem shows a follow-up's, with the version its latest note was saved on
 * (basisLine) and Close…, bound to the line's own id and event version as the Desk read that drew the row gave them
 * (F1). A thread whose event cannot be read says why and offers no Close…. */
function EventThreadItem({ thread, latest, onReload, onClosed }: { thread: EventLine; latest: string | null;
  onReload: () => void; onClosed: (record: StoredRecord) => void }) {
  return (
    <li data-waiting="event" data-thread={`manual_event:${thread.id}`} data-due={thread.due}>
      <p className="desk-due" data-due-label={thread.due}>{dueLabel(thread)}</p>
      <p className="desk-title"><Link to={thread.path}>{thread.title ?? thread.id}</Link></p>
      <ThreadWords thread={thread} />
      {thread.marks.length > 0 && <ul className="desk-marks">{thread.marks.map((mark) => (
        <li key={mark} data-mark={mark}>{mark}</li>))}</ul>}
      {thread.event === null ? <p className="desk-withheld" data-event-problem="">{thread.event_problem}</p>
        : <p className="desk-line" data-basis-line="">{basisLine(thread)}</p>}
      <p className="desk-meta">{thread.notes} {thread.notes === 1 ? "note" : "notes"} · last saved{" "}
        {formatUtc(thread.last_saved_at)}</p>
      {thread.event !== null && (
        <EventCloseControl drawn={{ id: thread.id, version: thread.event.version, sha256: thread.event.sha256 }}
                           closes={thread.latest_note_id} latest={latest} onReload={onReload} onClosed={onClosed} />)}
    </li>
  );
}

/** A manual event closed and then updated by a verified version (spec 6): its title to the event, the update as the
 * event page words it, and Reopen, which opens the event page at its note form. */
function UpdatedItem({ row }: { row: UpdatedRow }) {
  return (
    <li data-track="updated" data-track-key={row.key}>
      <p className="desk-track-title"><Link to={row.path}>{row.title}</Link></p>
      <p className="desk-track-line" data-updated-line="">{row.line}</p>
      <p className="desk-track-reopen"><Link to={row.reopen} data-reopen="">Reopen</Link></p>
    </li>
  );
}

function WaitingItem({ row }: { row: Exclude<WaitingRow, { kind: "thread" }> }) {
  const item = row.kind === "chain" ? row.chain : row.hypothesis;
  return (
    <li data-waiting={row.kind} data-due={row.due}>
      <p className="desk-due" data-due-label={row.due}>{dueLabel({ due: row.due, check_by: row.date })}</p>
      <p className="desk-title"><Link to={item.path}>{item.title}</Link></p>
      <p className="desk-line">{item.waiting}</p>
    </li>
  );
}

/** Every closing ever saved, the follow-ups' and the manual events', newest first, behind a disclosure that states
 * their number (spec 4.2); a manual event's also names the version it was saved on. Each ledger is read on its own:
 * closings of the follow-ups that cannot be read keep their sentence, and the events' are listed all the same. */
function ClosedList({ area, withheld }: { area: FollowUps; withheld: string | null }) {
  const closed = area.closed;
  const lines = closedRows(area);
  const named = new Map(area.events.closings.map((item) => [item.note_id, item.named.version]));
  const unread = closed.state === "unreadable" && closed.problem !== withheld
    ? <p className="desk-withheld" data-group-problem="closed">{closed.problem}</p> : null;
  if (closed.state === "unreadable" && lines.length === 0) return unread;
  return (
    <>
      {unread}
      <details className="desk-details" data-closed-count={lines.length}>
        <summary>Closed follow-ups ({lines.length})</summary>
        {closed.state === "ready" && closed.problem !== null && <p className="desk-withheld"
          data-group-problem="closed">{closed.problem}</p>}
        {lines.length === 0 ? <p className="desk-empty">No follow-up has been closed.</p>
          : <ol className="desk-list">{lines.map((line) => {
            const version = named.get(line.id);
            return (
              <li key={line.id} data-closing={line.id}>
                <p className="desk-title"><Link to={line.path}>{line.title}</Link></p>
                <p className="desk-meta" data-closed-at="">{line.closed}</p>
                {version !== undefined && <p className="desk-meta" data-closed-version="">
                  {recordVersionLine("closing", version)}</p>}
                <div className="desk-owner">
                  <p className="desk-mark" data-mark="personal">{PERSONAL_MARK}</p>
                  <p className="desk-own desk-words" dir="auto" data-closing-words="">{line.words}</p>
                </div>
                {line.reopened !== null && <p className="desk-line" data-reopened="">{line.reopened}</p>}
              </li>);
          })}</ol>}
      </details>
    </>
  );
}

function TrackItem({ row, group }: { row: TrackRow; group: "due" | "changed" }) {
  return (
    <li data-track={group} data-track-key={row.key}>
      <p className="desk-track-title"><Link to={row.path}>{row.title}</Link></p>
      <p className="desk-track-line">{row.line}</p>
    </li>
  );
}

/** A round of the expectation trial: what it is, its title to the round's page, when it was first scheduled, and its
 * state. */
function RoundItem({ row }: { row: RoundRow }) {
  return (
    <li data-track="round" data-track-key={row.key} data-round-state={row.state}>
      <p className="desk-track-kind">{row.kind}</p>
      <p className="desk-track-title"><Link to={row.path}>{row.title}</Link></p>
      <p className="desk-track-line">{row.schedule}</p>
      <p className="desk-track-line desk-track-state" data-round-line="">{row.line}</p>
    </li>
  );
}

/** The compact area. A ledger that cannot be verified and a group that cannot be read keep their sentences above the
 * rows; a sentence that says nothing is due is shown only when every group could be read. */
export function TrackingArea({ area, analyses, today, onReload }: { area: FollowUps; analyses: Family | undefined;
  today: string; onReload: () => void }) {
  const [message, setMessage] = useState<string | null>(null);
  const [listOpen, setListOpen] = useState(false);
  const rows = openRows(area, today);
  const track = trackingOf(area, analyses, today);
  const clear = trackingClear(area);
  const closed = (record: StoredRecord) => {
    setMessage(`Closed: the closing was saved ${formatUtc(record.saved_at)} and is listed under Closed follow-ups.`);
    onReload();
  };
  const openList = (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault();
    setListOpen(true);
    document.getElementById("desk-open-follow-ups")?.scrollIntoView({ block: "nearest" });
  };
  const next = track.next === null ? null : <>{" "}<span className="desk-track-next">Next:</span>{" "}
    <Link to={track.next.path} data-track-next={track.next.date}>{nextLabel(track.next, today)}</Link></>;
  const nothing = track.due.length === 0 && track.changed.length === 0;
  return (
    <aside id="desk-tracking" className="desk-col desk-tracking" aria-labelledby="desk-tracking-title">
      <h2 id="desk-tracking-title">My tracking</h2>
      <p className="desk-line"><Link to="/events/record" className="desk-link" data-call-record="">Call record: every expectation you
        saved ›</Link></p>
      {area.ledger.state === "invalid" && <p className="desk-problem" role="alert" data-ledger="invalid">
        {area.ledger.problem}</p>}
      {(["threads", "chains", "hypotheses", "rounds", "events"] as const).map((name) => area[name].problem !== null && (
        <p key={name} className="desk-withheld" data-group-problem={name}>{area[name].problem}</p>))}
      {message !== null && <p className="desk-message" role="status" data-closing-saved="">{message}</p>}
      {track.rounds.length > 0 && <>
        <p className="desk-group-name">Release rounds</p>
        <ul className="desk-track-rows" data-track-group="rounds">{track.rounds.map((row) => (
          <RoundItem key={row.key} row={row} />))}</ul>
      </>}
      {track.updated.length > 0 && <>
        <p className="desk-group-name">Updated after you closed it</p>
        <ul className="desk-track-rows" data-track-group="updated">{track.updated.map((row) => (
          <UpdatedItem key={row.key} row={row} />))}</ul>
      </>}
      {nothing ? clear && <p className="desk-track-empty" data-track-empty="">Nothing due this week and no basis
        changed.{next}</p>
        : <>
          {(track.due.length > 0 || clear) && <p className="desk-group-name">Due</p>}
          {track.due.length > 0 ? <ul className="desk-track-rows">{track.due.map((row) => (
            <TrackItem key={row.key} row={row} group="due" />))}</ul>
            : clear && <p className="desk-track-empty" data-track-empty="due">Nothing due this week.{next}</p>}
          {track.changed.length > 0 && <>
            <p className="desk-group-name">Basis changed</p>
            <ul className="desk-track-rows">{track.changed.map((row) => (
              <TrackItem key={row.key} row={row} group="changed" />))}</ul>
          </>}
        </>}
      {track.awaitingReview > 0 && <p className="desk-awaiting" data-awaiting-review={track.awaitingReview}>
        <a href="#desk-open-follow-ups" onClick={openList}>Awaiting your review: {track.awaitingReview}{" "}
          {track.awaitingReview === 1 ? "chain" : "chains"} ›</a></p>}
      <details id="desk-open-follow-ups" className="desk-details" data-open-count={track.open} open={listOpen}
               onToggle={(event) => setListOpen(event.currentTarget.open)}>
        <summary>All open follow-ups ({track.open})</summary>
        {rows.length > 0 ? (
          <ol className="desk-list desk-waiting">{rows.map((row) => row.kind === "thread"
            ? <ThreadItem key={row.key} thread={row.thread} latest={area.ledger.latest} onReload={onReload}
                          onClosed={closed} />
            : row.kind === "event"
              ? <EventThreadItem key={row.key} thread={row.thread} latest={area.events.ledger.latest}
                                 onReload={onReload} onClosed={closed} />
              : <WaitingItem key={row.key} row={row} />)}</ol>)
          : clear && <p className="desk-empty" data-empty="follow-ups">{NOTHING_WAITING}</p>}
      </details>
      <ClosedList area={area} withheld={area.threads.problem} />
    </aside>
  );
}
