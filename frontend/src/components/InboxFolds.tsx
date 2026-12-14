import type { ReactNode } from "react";
import { countsLine, kindNote, retrievalLine, sourceStatus, utcStamp, type InboxSource } from "../inbox";
import { Link } from "../router";

/**
 * A closed section of the Event Inbox, opened by choice. Its content is rendered only while it is open, so a closed
 * fold holds no controls (the Metals page's convention). `summaryRef` lets a caller focus the summary after opening it.
 */
export function Fold({ id, title, open, onToggle, children, summaryRef }: {
  id: "older" | "sources" | "how";
  title: string;
  open: boolean;
  onToggle: (open: boolean) => void;
  children: ReactNode;
  summaryRef?: (element: HTMLElement | null) => void;
}) {
  return (
    <details className="inbox-fold" data-fold={id} open={open}
      onToggle={(event) => { if (event.currentTarget.open !== open) onToggle(event.currentTarget.open); }}>
      <summary ref={summaryRef}>{title}</summary>
      {open && <div className="inbox-fold-body">{children}</div>}
    </details>
  );
}

/** What How this inbox works says: the inbox's rules, unchanged in substance from the page's former introduction. */
export function HowItWorks() {
  return (
    <>
      <p className="card-note">
        Monetary-policy announcements, employment and inflation releases, energy analysis articles and international
        trade news from five official publisher feeds, as retrieved by the last refresh. Only the BLS entries are
        formal statistical releases. Feeds are requested only when you choose Refresh events, never in the background;
        each of the five feeds is requested once, with no retry.
      </p>
      <p className="card-note">
        Analyze opens the Analyze an event page with the entry's headline and official link; nothing is captured,
        sent or analyzed until you preview and approve it there. A headline opens the entry's Event overview, with its
        feed timestamp and excerpt, market context (on Federal Reserve and BLS entries, daily Treasury yields around the
        date you confirm, requested only on approval) and your follow-up. The date a row shows is the feed's own date,
        not a verified release time.
      </p>
    </>
  );
}

/** Each official feed's card as 0.5.64's Sources and retrievals showed it (now in the home's Sources and data status):
 * its latest recorded request, any newer record that cannot be read and its local archive; then how many entries each
 * keeps. */
export function SourcesAndRetrievals({ sources, retention }: { sources: InboxSource[]; retention: string }) {
  return (
    <>
      <ul className="inbox-sources">
        {sources.map((source) => <SourceCard key={source.key} source={source} />)}
      </ul>
      <p className="inbox-retention">{retention}</p>
    </>
  );
}

/** The BIS snapshot link at the head of Older events. */
export function SnapshotLink() {
  return (
    <p className="inbox-snapshot-link">
      <Link to="/inbox/bis-snapshot">Retained BIS snapshot</Link>: BIS's News &amp; Updates page as retained once on
      approval, not a live feed. Browse its records and choose which to import here; importing is local and free.
    </p>
  );
}

function SourceCard({ source }: { source: InboxSource }) {
  const status = sourceStatus(source);
  const attempt = source.last_attempt;
  const latest = source.acquisitions?.latest ?? null;
  return (
    <li className={`inbox-source is-${status.tone}`} data-inbox-source={source.key} data-state={source.state}>
      <div className="inbox-source-head">
        <a href={source.feed_url} target="_blank" rel="noreferrer">{source.label}</a>
        <span className="inbox-source-state">{status.label}</span>
      </div>
      <p className="inbox-source-kind" data-kind={source.kind}>{source.category} · {kindNote(source.kind)}</p>
      <p className="inbox-source-credit">
        {source.publisher} · {source.attribution ? <>credited as “{source.attribution}”, as its </> : null}
        <a href={source.terms_url} target="_blank" rel="noreferrer">{source.attribution ? "terms" : "Terms"}</a>
        {source.attribution ? " ask." : "."}
      </p>
      <p className="inbox-source-detail">
        {source.last_success
          ? `Last successful retrieval ${utcStamp(source.last_success.retrieved_at)}: ${source.last_success.item_count} ` +
            `entries kept of ${source.last_success.listed} listed` +
            `${source.last_success.skipped_count ? `, ${source.last_success.skipped_count} skipped` : ""}.`
          : "No successful retrieval is recorded."}
        {attempt && ` Latest attempt ${utcStamp(attempt.started_at)}: ${attempt.outcome === "ok" ? "succeeded" : attempt.outcome === "not_requested" ? "not requested" : "failed"}.`}
      </p>
      {attempt?.detail && <p className="inbox-source-error">{attempt.detail}</p>}
      {source.problem && <p className="inbox-source-error">{source.problem}</p>}
      {latest && (
        <p className={`inbox-source-retrieval${latest.kept_copy === "differs" || latest.kept_copy === "missing"
          ? " inbox-source-error" : ""}`}>
          {retrievalLine(latest)}{latest.counts ? ` Entries: ${countsLine(latest.counts)}.` : ""}{" "}
          {source.acquisitions!.count} recorded {source.acquisitions!.count === 1 ? "request" : "requests"}.
        </p>
      )}
      {(source.acquisitions?.unreadable_newer ?? []).map((problem) => (
        <p key={problem} className="inbox-source-error">{problem}</p>
      ))}
      {source.archive && source.archive.state !== "missing" && (
        <p className={`inbox-source-archive${source.archive.state === "unreadable" ? " inbox-source-error" : ""}`}>
          {source.archive.state === "ok"
            ? `Local archive: ${source.archive.entries} entries, ${source.archive.versions} versions; ` +
              `${source.archive.retained} no longer in the feed.`
            : `Local archive unreadable and left as it is: ${source.archive.problem}`}
        </p>
      )}
    </li>
  );
}
