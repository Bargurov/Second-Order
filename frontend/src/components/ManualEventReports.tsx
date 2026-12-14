// The reports of a manual event on its page (spec 7): one line per member, core first and then the background. A verified
// report offers Analyze (bound to its own Event Inbox id), Open report and Follow (reportActions), with the credit and
// "Also reported by" when the Desk's feed item is known; the Desk's answer only adds to the line, it never removes
// Analyze. A report the event cannot vouch for says "cannot be verified" and offers no Analyze or Follow. The line is found
// by `li[data-member="<entry id>"]`, so the way back from Analyze focuses its Analyze button, as on the home. There is no
// triage checkbox here: headline triage is on the Events home, in the event's row. Times are the view's own.
import type { NewsItem } from "../deskNews";
import type { ManualEventView, MemberView } from "../manualEvent";
import { memberTimes, reportActions, type DeskState } from "../manualEventWords";
import { Link } from "../router";
import { AlsoLine, CreditMark } from "./HomeRow";

export type ReportHandlers = { onAnalyze: (entryId: string) => void };

function ReportLine({ line, item, desk, handlers }: {
  line: MemberView; item: NewsItem | null; desk: DeskState; handlers: ReportHandlers;
}) {
  const verified = line.state === "verified";
  const entryId = line.entry_id;
  const times = verified ? memberTimes(line) : null;
  const act = reportActions(line, item, desk);
  return (
    <li className="home-member me-report" data-member={entryId} data-member-role={line.role} data-member-state={line.state}>
      <div className="home-member-main me-report-main">
        {verified ? <p className="home-member-title" data-member-title="">{line.title}</p>
          : <p className="home-member-title" data-member-missing="">{entryId} ·{" "}
            <span className="home-member-state" data-cannot-verify="">cannot be verified</span></p>}
        {times !== null && <p className="home-member-meta">
          <span data-member-source="">{item?.short_name ?? line.source}</span> ·{" "}
          <span data-published="">{times.published}</span>
          {times.firstSeen !== null && <> · <span className="home-seen" data-first-seen="">{times.firstSeen}</span></>}
          {item !== null && <CreditMark item={item} />}</p>}
        {!verified && <p className="home-member-meta" data-member-problem="">{line.problem}</p>}
        {item !== null && <AlsoLine item={item} match={null} inEvent />}
        {(act.analyze || act.open !== null || act.follow !== null || act.following) && <p className="home-actions">
          {act.analyze && <button type="button" className="desk-button home-analyze" data-analyze=""
            onClick={() => handlers.onAnalyze(entryId)}>Analyze</button>}
          {act.open !== null && ("internal" in act.open
            ? <Link to={act.open.internal} data-open-report="">Open report</Link>
            : <a href={act.open.external} target="_blank" rel="noreferrer" data-open-report="">Open report{" "}
              <span aria-hidden="true">↗</span></a>)}
          {act.follow !== null && <Link to={`${act.follow}#follow-up`} data-follow="">Follow</Link>}
          {act.following && <span className="desk-following" data-following="">Following</span>}</p>}
        {act.followWhy !== null && <p className="home-member-meta" data-follow-why="">{act.followWhy}</p>}
      </div>
    </li>
  );
}

export function ManualEventReports({ view, items, desk, handlers }: {
  view: ManualEventView; items: Map<string, NewsItem>; desk: DeskState; handlers: ReportHandlers;
}) {
  const of = (role: "core" | "background") => view.members.filter((line) => line.role === role);
  const list = (role: "core" | "background", label: string) => of(role).length === 0 ? null
    : <ol className="home-members me-members" data-members={role} aria-label={label}>
      {of(role).map((line) => <ReportLine key={line.ref} line={line} item={items.get(line.entry_id) ?? null}
        desk={desk} handlers={handlers} />)}</ol>;
  return (
    <>
      {list("core", "Reports")}
      {of("background").length > 0 && <p className="home-members-label" aria-hidden="true">Background</p>}
      {list("background", "Background")}
      <p className="me-note">Each action acts on that report's own Event Inbox entry. Analyze opened here comes back to this
        page, on the same line.</p>
      <p className="me-note" data-triage-note="">Headline triage is on the Events home, in this event's row.</p>
    </>
  );
}
