// A manual event's row on the Events home (spec 7, "In the feed"), in place of its reports' rows, in the feed or under
// Older events. It holds, in order:
// - the "Manual event" tag with Fuels and its counts, and the title, which links to the event page;
// - the Updated line (the derived reason, its day and what changed), then the three times apart;
// - one line per report, each with its own checkbox, Analyze, Open report and Follow, bound to its own Event Inbox id as
//   on its own row (HomeRow's parts), and its "Also reported by". The first two reports show; the rest and the
//   background open with one button;
// - Open event, In Fuels (with the version the row shows) and Chain.
// A report the event cannot vouch for says "cannot be verified" and offers no action bound to a version; a verified one
// the feed does not list shows its pinned title with "not in the feed". A line a filter matched says so, and its fold
// opens. No figure is shown here (AGENTS.md rule 6: the crack is reached through Fuels and the chain). Showing the row
// requests nothing.
import { useEffect, useState, type MouseEvent } from "react";
import { isStateLine, lineItem, type EventItem, type MemberLine, type NewsItem } from "../deskNews";
import { dateParts, eventMeta, eventMore, eventTimes, eventUpdated, inFuelsHref, type HomeMatch } from "../homeFeed";
import { dossierPath } from "../eventCase";
import { Link } from "../router";
import { AlsoLine, CreditMark, OpenReport, plainClick, RowActions, TriageCheck } from "./HomeRow";

/** The reports shown before the row is opened. */
export const SHOWN_REPORTS = 2;

/** What the home binds to each report inside the row, by the report's Event Inbox id. */
export type MemberHandlers = {
  isSelected: (entryId: string) => boolean;
  isSelectable: (entryId: string) => boolean;
  onToggle: (entryId: string) => void;
  onAnalyze: (entryId: string) => void;
  /** A plain click that leaves for a report's page (its entry id) or the event's page (null), so the home can note where
   * the reader was. */
  onLeave: (entryId: string | null) => void;
  /** What the local records hold for the report's entry (rowProcessing); null without a record. */
  processing: (item: NewsItem) => { label: string; tone: string } | null;
};

const entryOf = (line: MemberLine): string => line.entry_id;

function ReportLine({ line, role, match, source, handlers }: {
  line: MemberLine; role: "core" | "background"; match: HomeMatch; source: string; handlers: MemberHandlers;
}) {
  const item = lineItem(line);
  const entryId = entryOf(line);
  const bound = !isStateLine(line);  // Verified: its actions are bound to the version the event pins.
  const state = isStateLine(line) ? line.state : "verified";
  const matched = match.viaMember === entryId;
  const selected = bound && handlers.isSelected(entryId);
  return (
    <li className={`home-member${selected ? " is-selected" : ""}`} data-member={entryId} data-member-role={role}
        data-member-state={state} data-member-match={matched ? "" : undefined}>
      {bound && line.triage && <TriageCheck title={line.title || "An entry without a title"} selected={selected}
        selectable={selected || handlers.isSelectable(entryId)} onToggle={() => handlers.onToggle(entryId)} />}
      <div className="home-member-main">
        {item === null ? <p className="home-member-title" data-member-missing="">
          {isStateLine(line) && line.title !== null ? line.title : entryId} ·{" "}
          {state === "not_listed" ? "not in the feed" : "cannot be verified"}</p> : <>
          <p className="home-member-title">{item.title || "An entry without a title"}</p>
          <ReportMeta item={item} bound={bound} matched={matched && match.viaAlso === null}
            processing={handlers.processing(item)} />
          <AlsoLine item={item} match={matched && match.viaAlso !== null ? source : null} inEvent />
          {bound ? <RowActions item={item} open="report" onAnalyze={() => handlers.onAnalyze(entryId)}
            onLeave={() => handlers.onLeave(entryId)} />
            : <p className="home-actions"><OpenReport item={item} onLeave={() => handlers.onLeave(entryId)} /></p>}
        </>}
      </div>
    </li>
  );
}

/** "EIA · Published 5 Nov 2026, 14:00 UTC", with First seen apart where it places the report, its credit where it
 * belongs on the face (as on its own row), "cannot be verified" for a report the event cannot vouch for, the processing
 * tag and the filter's match. */
function ReportMeta({ item, bound, matched, processing }: {
  item: NewsItem; bound: boolean; matched: boolean; processing: { label: string; tone: string } | null;
}) {
  const { published, firstSeen } = dateParts(item);
  return (
    <p className="home-member-meta"><span data-member-source="">{item.short_name}</span> ·{" "}
      <span data-published="">{published}</span>
      {firstSeen !== null && <> · <span className="home-seen" data-first-seen="">{firstSeen}</span></>}
      <CreditMark item={item} />
      {!bound && <> · <span className="home-member-state" data-cannot-verify="">cannot be verified</span></>}
      {processing !== null && <>{" "}<span className={`home-processing is-${processing.tone}`}
        data-processing={processing.tone}>{processing.label}</span></>}
      {matched && <span className="home-also-why" data-member-match-why=""> · matches the filters</span>}</p>
  );
}

export function EventRow({ item, match, source, reveal, handlers }: {
  item: EventItem;
  /** How the filters matched the row: the report whose line shows the match, and the name under "Also reported by". */
  match: HomeMatch;
  /** The chosen source (the publisher's name), marked under "Also reported by" when only there it matches. */
  source: string;
  /** The report to show on the way back from Analyze: the row opens on it when it lies in the fold. */
  reveal: string | null;
  handlers: MemberHandlers;
}) {
  const folded = [...item.members.slice(SHOWN_REPORTS), ...item.background].map(entryOf);
  const matchFolded = match.viaMember !== null && folded.includes(match.viaMember);
  const [open, setOpen] = useState(() => reveal !== null && folded.includes(reveal));
  useEffect(() => {
    if (matchFolded) setOpen(true);  // The match is shown on its line, so a filter that finds a folded report opens it.
  }, [matchFolded, match.viaMember]);
  const leaveEvent = (event: MouseEvent) => { if (plainClick(event)) handlers.onLeave(null); };
  const times = eventTimes(item.times);
  const line = (role: "core" | "background") => (one: MemberLine) => (
    <ReportLine key={entryOf(one)} line={one} role={role} match={match} source={source} handlers={handlers} />);
  const core = open ? item.members : item.members.slice(0, SHOWN_REPORTS);
  return (
    <li className="home-row home-event" data-home-item={item.id} data-record="event">
      <div className="home-row-main">
        <p className="home-row-source" data-row-source=""><span className="desk-type">Manual event</span>{" "}
          <span data-event-meta="">{eventMeta(item)}</span></p>
        <p className="home-row-title"><Link to={item.path} data-headline="" onClick={leaveEvent}>{item.title}</Link></p>
        {item.update !== null && <p className="home-event-updated" data-updated="">
          <span className="home-tag">{eventUpdated(item.update)}</span>{" "}
          <span data-update-what="">{item.update.what}</span></p>}
        {(times.published !== null || times.observed !== null || times.retrieved !== null) && (
          <p className="home-event-times" data-event-times="">
            {times.published !== null && <span data-time="published">{times.published}</span>}
            {times.observed !== null && <span data-time="observed">{times.observed}</span>}
            {times.retrieved !== null && <span data-time="retrieved">{times.retrieved}</span>}</p>)}
        <p className="home-actions"><Link data-case-link="" to={dossierPath(item.id.replace(/^event:/, ""), item.version)}
          onClick={leaveEvent}>Open event case →</Link></p>
        {item.faults.map((fault) => <p key={fault} className="desk-withheld" data-event-fault="">{fault}</p>)}
        {core.length > 0 && <ol className="home-members" data-members="core" aria-label="Reports">{core.map(line("core"))}
        </ol>}
        {open && item.background.length > 0 && <>
          <p className="home-members-label" aria-hidden="true">Background</p>
          <ol className="home-members" data-members="background" aria-label="Background">
            {item.background.map(line("background"))}</ol></>}
        {folded.length > 0 && <button type="button" className="desk-button is-quiet home-event-more"
          data-event-more={folded.length} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Show fewer reports"
            : eventMore(folded.length - item.background.length, item.background.length)}</button>}
        <p className="home-actions home-event-foot">
          <Link to={item.path} className="desk-button home-analyze" data-open-manual-event=""
            onClick={leaveEvent}>Open event</Link>
          <Link to={inFuelsHref(item)} data-in-fuels="">In Fuels ›</Link>
          <Link to={item.chain.path} data-chain="">Chain ›</Link>
        </p>
      </div>
    </li>
  );
}
