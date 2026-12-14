// One row of the Events home (spec 4.2), in the spec's order: the triage checkbox (current and retained Event Inbox
// entries only), the type mark, publisher and kind, the headline (to the event overview where there is one, else to the
// publisher's page), the date line with First seen apart, the region, the topic and the processing tag, the publisher's
// own excerpt, "Also reported by", then the actions and the closed Details. Every action carries the row's leading
// record's Event Inbox id; a name under "Also reported by" carries none. Showing a row requests nothing. The checkbox,
// the credit on the face, "Also reported by" and the actions are exported, so each report inside a manual event's row
// (EventRow) has the very same ones, bound to its own id.
import type { MouseEvent } from "react";
import { lowerFirst, type ItemRegion, type NewsItem, type Role } from "../deskNews";
import { formatDay, formatUtc } from "../format";
import { dateParts, faceCredit, regionWords, versionLine } from "../homeFeed";
import { Link } from "../router";
import { MAX_SELECTION } from "../triage";

/** The source-type mark of a row: the registry role in words. */
const ROLE_WORDS: Record<Role, string> = { official: "Official release", news: "News report", company: "Company statement" };
const PUBLISHER_ANALYZE = "Available for the official feeds' entries; this report comes from a publisher feed";

/** Only a plain click leaves this tab; a modified one (a new tab or window) leaves the home where it is. */
export const plainClick = (event: MouseEvent): boolean => event.button === 0 && !event.metaKey && !event.ctrlKey
  && !event.shiftKey && !event.altKey;

/** The feed's own stamp as the details state it: the raw value and the element it came from, and its reading. */
function StampLine({ item }: { item: NewsItem }) {
  const { raw, element } = item.details;
  const from = element === null ? "" : ` (${element})`;
  if (raw === null) return <p data-detail="stamp">Feed timestamp{from}: none stated.</p>;
  const reading = item.at_basis === "published" ? ` = ${formatUtc(item.at)}`
    : item.at_basis === "dated" || item.at_basis === "listing" ? ` = ${formatDay(item.at)}` : "";
  return (
    <p data-detail="stamp">Feed timestamp{from}: <code>{raw}</code>{reading}. The feed's own stamp, not a verified release
      time.{item.at_basis === "listing" && " Listing metadata, not the release's dateline."}</p>
  );
}

/** Where a row's region comes from: the publisher's tag, or a series scope with its status and definition links. */
function RegionBasis({ region }: { region: ItemRegion | null }) {
  if (region === null) {
    return <p data-detail="region">Region: No stated region. Neither the item nor its series states one.</p>;
  }
  if (region.basis === "publisher_tag") return <p data-detail="region">Region: {region.label} · publisher's tag: {region.tag}</p>;
  const status = region.status === "approved" ? `approved ${region.approved_on}` : "proposed";
  return (
    <p data-detail="region">Region: {region.label} · series scope ({status}): {region.scope}
      {region.definitions.map((definition) => <span key={definition.url}> · definition:{" "}
        <a href={definition.url} target="_blank" rel="noreferrer">{definition.url.replace(/^https:\/\//, "")}{" "}
          <span aria-hidden="true">↗</span></a> “{definition.quote}”</span>)}</p>
  );
}

/** " · credited as “…”" after a report's dates, when its credit belongs on its face (faceCredit). */
export function CreditMark({ item }: { item: NewsItem }) {
  const credit = faceCredit(item);
  return credit === null ? null : <> · <span className="home-credit" data-credit="">credited as “{credit}”</span></>;
}

/** The triage checkbox of a current or retained Event Inbox entry; at the limit it says why it cannot be ticked. */
export function TriageCheck({ title, selected, selectable, onToggle }: {
  title: string; selected: boolean; selectable: boolean; onToggle: () => void;
}) {
  return (
    <label className="home-check" title={selectable ? undefined : `At most ${MAX_SELECTION} entries can be triaged at once`}>
      <input type="checkbox" data-triage="" checked={selected} disabled={!selectable} onChange={onToggle} />
      <span className="visually-hidden">Select for triage: {title}</span>
    </label>
  );
}

/** "Also reported by": each report of the same story with its own link, never dropped; the one the chosen source
 * (`match`) names is marked. Inside an event each link says so (`data-also-member`). */
export function AlsoLine({ item, match, inEvent = false }: { item: NewsItem; match: string | null; inEvent?: boolean }) {
  if (item.also.length === 0) return null;
  return (
    <p className="home-also" data-also={item.also.length}>Also reported by{" "}
      {item.also.map((also, at) => {
        const link = <a href={also.link} target="_blank" rel="noreferrer" data-also-member={inEvent ? "" : undefined}>
          {also.short_name}{" "}<span aria-hidden="true">↗</span></a>;
        return <span key={`${also.link}:${at}`}>{at > 0 && ", "}
          {match !== null && also.publisher === match ? <mark data-also-match="">{link}</mark> : link}</span>;
      })}
      {match !== null && <span className="home-also-why"> · matches the source filter</span>}</p>
  );
}

/** A report's own page from inside an event: its Event Inbox page, or the publisher's page for a report without one. */
export function OpenReport({ item, onLeave }: { item: NewsItem; onLeave: () => void }) {
  const leave = (event: MouseEvent) => { if (plainClick(event)) onLeave(); };
  return item.internal_path !== null
    ? <Link to={item.internal_path} data-open-report="" onClick={leave}>Open report</Link>
    : <a href={item.link} target="_blank" rel="noreferrer" data-open-report="">Open report{" "}
      <span aria-hidden="true">↗</span></a>;
}

/** A report's actions, each bound to its own Event Inbox id: Analyze, its page (Open event on its own row, Open report
 * inside an event), Follow, or Following. */
export function RowActions({ item, open, onAnalyze, onLeave }: {
  item: NewsItem; open: "event" | "report"; onAnalyze: () => void; onLeave: () => void;
}) {
  const path = item.internal_path;
  const leave = (event: MouseEvent) => { if (plainClick(event)) onLeave(); };
  if (!(item.analyze || path !== null || item.followed || open === "report")) return null;
  return (
    <p className="home-actions">
      {item.analyze && <button type="button" className="desk-button home-analyze" data-analyze=""
        onClick={onAnalyze}>Analyze</button>}
      {open === "report" ? <OpenReport item={item} onLeave={onLeave} />
        : path !== null && <Link to={path} data-open-event="" onClick={leave}>Open event</Link>}
      {item.follow && path !== null && <Link to={`${path}#follow-up`} data-follow="" onClick={leave}>Follow</Link>}
      {item.followed && <span className="desk-following" data-following="">Following</span>}
    </p>
  );
}

function RowDetails({ item, retrieved }: { item: NewsItem; retrieved: string }) {
  const { note, credit, terms_url: terms } = item.details;
  const version = versionLine(item);  // "version 2 of 2, seen …": a new version shows here, never as a move (spec 6.2).
  return (
    <details className="desk-news-details home-details" data-row-details="">
      <summary>Details</summary>
      <StampLine item={item} />
      <p data-detail="first-seen">First seen here {formatUtc(item.first_seen_at)}
        {version !== null && <> · <span data-detail-version="">{version}</span></>}</p>
      <p data-detail="retrieved">Retrieved {retrieved}</p>
      <RegionBasis region={item.region} />
      {item.record === "imported" && <p data-detail="triage">Not offered for headline triage.</p>}
      {item.record === "publisher" && <p data-detail="analyze">Analyze: {PUBLISHER_ANALYZE}</p>}
      {note !== null && <p data-detail="note">{note}</p>}
      {item.also.length > 0 && <p data-detail="also">Also reported:{" "}
        {item.also.map((also, at) => <span key={`${also.link}:${at}`}>{at > 0 && "; "}
          <a href={also.link} target="_blank" rel="noreferrer">{also.short_name} <span aria-hidden="true">↗</span></a>
          {", "}{formatUtc(also.at)}</span>)}</p>}
      {(credit !== null || terms !== null) && <p data-detail="credit">
        {credit !== null && `Credit: ${credit}`}{credit !== null && terms !== null && " · "}
        {terms !== null && <a href={terms} target="_blank" rel="noreferrer">reuse terms{" "}
          <span aria-hidden="true">↗</span></a>}</p>}
    </details>
  );
}

export function HomeRow({ item, topic, match, selected, selectable, onToggle, onAnalyze, onLeave, processing, retrieved }: {
  item: NewsItem;
  /** The row's topic in words. */
  topic: string;
  /** The chosen source when only a name under "Also reported by" matches it: that name is marked. */
  match: string | null;
  selected: boolean;
  selectable: boolean;
  onToggle: () => void;
  onAnalyze: () => void;
  /** Called on a plain click that leaves for the row's overview, so the home can note where the reader was. */
  onLeave: () => void;
  /** What the local records hold for the row's Inbox entry (rowProcessing); null without a record. */
  processing: { label: string; tone: string } | null;
  /** When this project last fetched the record, in words. */
  retrieved: string;
}) {
  const { published, firstSeen } = dateParts(item);
  const region = regionWords(item);
  const path = item.internal_path;
  const leave = (event: MouseEvent) => { if (plainClick(event)) onLeave(); };
  const title = item.title || "An entry without a title";
  return (
    <li className={`home-row${selected ? " is-selected" : ""}`} data-home-item={item.id} data-record={item.record}
        data-type={item.role}>
      {item.triage && <TriageCheck title={title} selected={selected} selectable={selectable} onToggle={onToggle} />}
      <div className="home-row-main">
        <p className="home-row-source" data-row-source=""><span className="desk-type">{ROLE_WORDS[item.role]}</span>{" "}
          {item.short_name} · {lowerFirst(item.kind)}</p>
        {item.record === "imported" && item.details.import_label !== null && (
          <p className="home-import" data-import-label="">{item.details.import_label}</p>)}
        <p className="home-row-title">{path !== null
          ? <Link to={path} data-headline="" onClick={leave}>{title}</Link>
          : <a href={item.link} target="_blank" rel="noreferrer" data-headline="">{title}{" "}
            <span className="desk-out" aria-hidden="true">↗</span></a>}</p>
        <p className="home-row-dates"><span data-published="">{published}</span>
          {firstSeen !== null && <> · <span className="home-seen" data-first-seen="">{firstSeen}</span></>}
          <CreditMark item={item} /></p>
        <p className="home-row-region"><span className={`home-tag${item.region === null ? " is-none" : ""}`}
          data-region-tag="">{region.tag}</span>
          {region.note !== null && <span className="home-region-note" data-region-note="">{region.note}</span>}</p>
        <p className="home-row-topic"><span data-topic="">{topic}</span>
          {processing !== null && <span className={`home-processing is-${processing.tone}`}
            data-processing={processing.tone}>{processing.label}</span>}</p>
        {item.summary !== null && <p className="home-row-summary" data-summary="">{item.summary}</p>}
        <AlsoLine item={item} match={match} />
        <div className="home-row-foot">
          <RowActions item={item} open="event" onAnalyze={onAnalyze} onLeave={onLeave} />
          <RowDetails item={item} retrieved={retrieved} />
        </div>
      </div>
    </li>
  );
}
