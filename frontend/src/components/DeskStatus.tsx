// The Events home's sources and data status (spec 6), closed by default at the foot of the page: each feed's latest
// request, the last refresh made on this page per source, the official feeds' recorded requests and kept copies (from
// the Event Inbox read, as 0.5.64's Sources and retrievals showed them), the region scopes with their status and the
// publishers' definitions, the contact line, and the families with their members, dates, actions and commands,
// unchanged in content. Its summary names the families needing attention. The fault lines above the feed open it.
import type { MouseEvent } from "react";
import {
  archiveLine, contactLine, contactNowLine, coverageLine, evidenceAlsoLine, familyState, laterBasisLine,
  memberArchiveLine, memberDates, memberLabel, memberNote, notHeldLine, sourceLine, type Action, type DeskView,
  type Family, type Member,
} from "../desk";
import { faultLines, type NewsArea } from "../deskNews";
import { attentionLine, attentionNames, familyRetrievals, retrievalWords } from "../deskSources";
import type { InboxView } from "../inbox";
import { Link } from "../router";
import { RefreshButton, RefreshLines, type Refresh } from "./DeskRefresh";
import { SourcesAndRetrievals } from "./InboxFolds";
import "../desk.css";
import "../inbox.css";

export type OpenSources = (event: MouseEvent<HTMLAnchorElement>) => void;

/** At most three lines above the feed, each opening the sources fold; the rest counted in one more line. */
export function FaultLines({ news, onSources }: { news: NewsArea; onSources: OpenSources }) {
  const { lines, more } = faultLines(news);
  if (lines.length === 0) return null;
  return (
    <div className="desk-faults">
      {lines.map((line, at) => (
        <p key={`${line.kind}:${at}`} className="desk-withheld" role="note" data-fault={line.kind}>{line.text}{" "}
          <a href="#desk-sources" onClick={onSources}>Sources and data ›</a></p>))}
      {more > 0 && <p className="desk-withheld" role="note" data-fault-more={more}>and {more} more in{" "}
        <a href="#desk-sources" onClick={onSources}>Sources and data</a></p>}
    </div>
  );
}

/** The region scopes (spec 5.2): each source whose whole series is about one place by the publisher's own definition,
 * with its status (proposed until the owner approves it, with a date) and the definitions, as recorded. */
function RegionScopes({ news }: { news: NewsArea }) {
  const label = (key: string) => news.sources.find((source) => source.key === key)?.label ?? key;
  return (
    <section className="desk-scopes" aria-labelledby="desk-scopes-title">
      <h2 id="desk-scopes-title">Region scopes</h2>
      {news.regions_problem !== null && <p className="desk-withheld" data-regions-problem="">{news.regions_problem}</p>}
      {news.scopes.length === 0 ? <p className="desk-empty">No series scope is recorded.</p> : (
        <table className="desk-scopes-table" data-scopes={news.scopes.length}>
          <thead><tr><th scope="col">Source</th><th scope="col">Scope</th><th scope="col">Status</th>
            <th scope="col">The publisher's definition</th></tr></thead>
          <tbody>{news.scopes.map((scope) => (
            <tr key={scope.source} data-scope={scope.source} data-scope-status={scope.status}>
              <td>{label(scope.source)}</td>
              <td>{scope.label} · {scope.scope}</td>
              <td>{scope.status === "approved" ? `Approved ${scope.approved_on}` : "Proposed (not approved by the owner)"}</td>
              <td>{scope.definitions.map((definition) => (
                <p key={definition.url}><a href={definition.url} target="_blank" rel="noreferrer">
                  {definition.url.replace(/^https:\/\//, "")} <span aria-hidden="true">↗</span></a>: “{definition.quote}”</p>))}
              </td>
            </tr>))}</tbody>
        </table>)}
      <p className="desk-meta">A proposed scope still attributes its rows, which say so. No other source has a scope: EIA
        Today in Energy, the White House, the WTO and the news outlets cover many places, and a place named in a headline,
        the publisher's country or a model's words are never an attribution.</p>
    </section>
  );
}

/** The official feeds' records, from the Event Inbox read the home already makes (Ruling 15), as 0.5.64's Sources and
 * retrievals showed them: each feed's card with its latest recorded request (status, body and SHA-256, and whether its
 * kept copy still matches its record or is missing), any newer record that cannot be read, the kept and skipped counts
 * and the local archive; then the retention statement. Until the Inbox has been read, a line says why nothing is here. */
function OfficialRecords({ inbox, problem }: { inbox: InboxView | null; problem: string | null }) {
  return (
    <section className="desk-retrievals" aria-labelledby="desk-retrievals-title"
             data-retrievals={inbox === null ? "" : inbox.sources.length}>
      <h2 id="desk-retrievals-title">Official feeds: recorded requests and kept copies</h2>
      {inbox !== null ? <SourcesAndRetrievals sources={inbox.sources} retention={inbox.retention.statement} />
        : <p className="desk-withheld" data-retrievals-problem="">{problem === null ? "The Event Inbox is being read."
          : `The Event Inbox could not be read, so its feeds' recorded requests are not shown: ${problem}`}</p>}
    </section>
  );
}

/** A family's action, as it exists today: a button (the page's one Refresh, in the page's own words: it requests every
 * connected feed, whatever the family's served label says), a link, a command shown as text (never run from here) or
 * a sentence. */
function ActionLine({ action, refresh }: { action: Action; refresh: Refresh }) {
  if (action.kind === "button") {
    return (
      <p className="desk-actions" data-action="button"><RefreshButton refresh={refresh} fold /></p>);
  }
  if (action.kind === "link" && action.target !== null) {
    return <p className="desk-line" data-action="link"><Link to={action.target}>{action.label}</Link></p>;
  }
  if (action.kind === "command") {
    return <p className="desk-line" data-action="command">{action.label}, in a terminal:{" "}
      <code className="desk-command" data-command="">{action.target}</code></p>;
  }
  return <p className="desk-meta" data-action="text">{action.label}</p>;
}

function MemberItem({ member }: { member: Member }) {
  const dates = memberDates(member);
  const label = memberLabel(member);
  const note = memberNote(member);
  const evidence = evidenceAlsoLine(member);
  const later = laterBasisLine(member);
  const archive = memberArchiveLine(member);
  return (
    <li data-member={member.id} data-member-state={member.state}>
      <p className="desk-label">{member.title ?? member.id}{" "}
        <span className="desk-tag">{label}</span></p>
      {member.sentence !== `${label}.` && <p className="desk-meta">{member.sentence}</p>}
      {dates !== "" && <p className="desk-meta">{dates}</p>}
      {note !== null && <p className="desk-meta" data-member-note="">{note}</p>}
      {/* What is said apart, in the states' order of severity: the evidence change, then newer data held. */}
      {evidence !== null && <p className="desk-meta" data-member-evidence="">{evidence}</p>}
      {later !== null && <p className="desk-meta" data-member-later="">{later}</p>}
      {archive !== null && <p className="desk-withheld" data-member-archive="">{archive}</p>}
      {member.path !== null && <p className="desk-meta"><Link to={member.path}>Open its page</Link></p>}
    </li>
  );
}

/** One family (spec 4.3): its coverage first when a member is not held (with the contact as it is now beside feeds
 * whose last attempt went without one), then the held members' state with the dates of the member that gives it, then
 * any archive that cannot be read (the version history, apart from the records), then its action; the members behind a
 * disclosure. */
function FamilyRow({ family, contact, refresh }: { family: Family; contact: DeskView["contact"]; refresh: Refresh }) {
  const coverage = coverageLine(family);
  const contactNow = contactNowLine(contact, family.members.filter((member) => member.state === "not_requested_contact")
    .length);
  const archive = archiveLine(family);
  const held = family.held_state;
  const worst = held === null ? undefined : family.members.find((member) => member.id === held.member);
  const count = family.members.filter((member) => member.held).length;
  const dates = worst === undefined ? "" : memberDates(worst);
  return (
    <li data-family={family.id} data-family-state={family.state}>
      <h3>{family.title}</h3>
      {coverage !== null && <>
        <p className="desk-line" data-coverage=""><strong>{familyState(family)}</strong>: {coverage}</p>
        <p className="desk-meta" data-not-held="">{notHeldLine(family)}</p>
        {contactNow !== null && <p className="desk-meta" data-contact-now={family.id}>{contactNow}</p>}
      </>}
      {held !== null && worst !== undefined ? (
        <div data-held-state={held.state}>
          <p className="desk-line">{coverage !== null && "What is held: "}<strong>{memberLabel(worst)}</strong>
            {count > 1 && ` · the most severe of ${count} held: ${worst.title ?? worst.id}`}</p>
          {dates !== "" && <p className="desk-meta">{dates}</p>}
          <p className="desk-meta">{worst.sentence}</p>
        </div>)
        : coverage === null && <p className="desk-line" data-family-line=""><strong>{familyState(family)}</strong></p>}
      {archive !== null && <p className="desk-withheld" data-archive-problem="">{archive}</p>}
      {family.note !== null && <p className="desk-meta" data-family-note="">{family.note}</p>}
      <ActionLine action={family.action} refresh={refresh} />
      {family.members.length > 0 && (
        <details className="desk-details">
          <summary>Members ({family.members.length})</summary>
          <ul className="desk-list">{family.members.map((member) => (
            <MemberItem key={member.id} member={member} />))}</ul>
        </details>)}
    </li>
  );
}

function StatusArea({ view, refresh }: { view: DeskView; refresh: Refresh }) {
  return (
    <section id="desk-status" className="desk-area" aria-labelledby="desk-status-title">
      <h2 id="desk-status-title">Data status</h2>
      <p className="desk-note">One row per family of information: how much of it is held, the state of what is held
        in fixed words, and the step that refreshes it. No state confirms that a retained copy is the publisher's
        latest.</p>
      <p className="desk-line" data-contact={view.contact.state}>{contactLine(view.contact)}</p>
      <ul className="desk-list desk-families">{view.status.families.map((family) => (
        <FamilyRow key={family.id} family={family} contact={view.contact} refresh={refresh} />))}</ul>
    </section>
  );
}

/** The fold (closed on load; a fault line or the refresh outcome opens it): its one-line summary, then each feed's latest
 * request with the per-source lines of the last refresh made here, the official feeds' recorded requests and kept
 * copies (the latest Event Inbox read, `inbox`; null until one was read, with `inboxProblem` when it failed), the region
 * scopes, and the data status as it was. */
export function SourcesFold({ view, inbox, inboxProblem, refresh, open, onToggle }: { view: DeskView;
  inbox: InboxView | null; inboxProblem: string | null; refresh: Refresh; open: boolean; onToggle: (open: boolean) => void }) {
  const retrievals = familyRetrievals(view.status.families, view.news.sources);
  const names = attentionNames(view.status.families);
  const attention = attentionLine(names);
  return (
    <details id="desk-sources" className="desk-sources-fold" data-sources={names.length} open={open}
             onToggle={(event) => onToggle(event.currentTarget.open)}>
      <summary><span className="desk-fold-title">Sources and data status</span>
        <span className="desk-fold-sub" data-retrievals=""> · {retrievals.map(retrievalWords).join(" · ")}</span>
        {attention !== null && <span className="desk-fold-sub" data-attention={names.length}> · {attention}</span>}
      </summary>
      <div className="desk-sources-body">
        <section className="desk-requests" aria-labelledby="desk-requests-title">
          <h2 id="desk-requests-title">Feeds, latest requests</h2>
          {view.news.sources.length === 0 ? <p className="desk-empty">No feed is listed on this server.</p>
            : <ul className="desk-list desk-sources">{view.news.sources.map((source) => (
              <li key={source.key} data-source={source.key} data-source-state={source.state}>
                <p className="desk-label">{source.label}</p>
                <p className="desk-meta">{sourceLine(source)}</p>
              </li>))}</ul>}
          <RefreshLines message={refresh.message} />
        </section>
        <OfficialRecords inbox={inbox} problem={inboxProblem} />
        <RegionScopes news={view.news} />
        <StatusArea view={view} refresh={refresh} />
      </div>
    </details>
  );
}
