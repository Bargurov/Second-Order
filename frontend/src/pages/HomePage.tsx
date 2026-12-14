import { useEffect, useState, type MouseEvent } from "react";
import { useLoad, type Loaded } from "../api";
import { RefreshButton, RefreshOutcome, useRefresh } from "../components/DeskRefresh";
import { SourcesFold } from "../components/DeskStatus";
import { TrackingArea } from "../components/DeskTracking";
import { HomeFeed } from "../components/HomeFeed";
import type { DeskView } from "../desk";
import { familyRetrievals, headerRetrieval } from "../deskSources";
import { trackingOf, trackingStrip } from "../deskTracking";
import { loadHome, type HomeReads } from "../homeFeed";
import type { InboxView, ProcessingIndex } from "../inbox";
import "../desk.css";

const PAGE_SENTENCE = "What was published, newest first, with what you are tracking beside it.";

/** The three reads of the home, made together (GET /api/desk, /api/inbox, /api/events/processing). */
const readHome = (signal: AbortSignal): Promise<Loaded<HomeReads>> =>
  loadHome(undefined, signal).then((data) => ({ state: "ready", data }));

const problemOf = <T,>(loaded: Loaded<T>): string | null => (loaded.state === "ready" || loaded.state === "loading"
  ? null : loaded.message);

/**
 * The Events home (/, spec 4): one feed of what was published, from the Desk's news pool and the Event Inbox records,
 * with Older events, My tracking beside it and the sources and data status in a closed fold at the foot. It reads the
 * Desk, the Event Inbox and the processing records together on load and again after each refresh reply (the owner's
 * refinement R1), so an entry the refresh added can be selected for triage and opened in Analyze at once; a refresh
 * refused for another account reads nothing again (useRefresh). The last accepted view of each read stays on screen
 * while they are read again. Its only requests besides the reads are the explicit ones: the one Refresh, triage and the
 * closing of a follow-up.
 */
export function HomePage() {
  const [loaded, reload] = useLoad(readHome, "home");
  const [desk, setDesk] = useState<DeskView | null>(null);
  const [inbox, setInbox] = useState<InboxView | null>(null);
  const [processing, setProcessing] = useState<ProcessingIndex | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const refresh = useRefresh(reload, desk?.news.sources ?? []);
  useEffect(() => { document.title = "Events · Second Order"; }, []);
  useEffect(() => {
    if (loaded.state !== "ready") return;
    const reads = loaded.data;
    if (reads.desk.state === "ready") setDesk(reads.desk.data);
    if (reads.inbox.state === "ready") setInbox(reads.inbox.data);
    if (reads.processing.state === "ready") setProcessing(reads.processing.data);
  }, [loaded]);
  const failed = loaded.state === "ready" ? problemOf(loaded.data.desk) : null;
  if (desk === null) {
    if (failed === null) return <p className="desk-loading" role="status">Reading the Events home…</p>;
    return (
      <section className="state-panel" role="alert">
        <p>The Events home could not be read: {failed}</p>
        <button type="button" className="button" onClick={reload}>Try again</button>
      </section>
    );
  }
  // A fault line or the refresh outcome opens the sources fold and brings it into view, with no history entry.
  const openSources = (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault();
    setSourcesOpen(true);
    document.getElementById("desk-sources")?.scrollIntoView({ block: "start" });
  };
  const retrieved = headerRetrieval(familyRetrievals(desk.status.families, desk.news.sources));
  const inboxProblem = loaded.state === "ready" ? problemOf(loaded.data.inbox) : null;
  const analyses = desk.status.families.find((family) => family.id === "analyses");
  const track = trackingOf(desk.follow_ups, analyses, desk.today);
  return (
    <article className="desk-page desk-home home-page" data-page="home">
      <header className="desk-top">
        <div className="desk-top-title">
          <h1>Events</h1>
          <p className="lede">{PAGE_SENTENCE}</p>
        </div>
        <div className="desk-top-refresh">
          <RefreshButton refresh={refresh} />
          {retrieved !== null && <p className="desk-meta" data-last-retrieved="">{retrieved}</p>}
        </div>
      </header>
      {failed !== null && (
        <p className="desk-problem" role="alert">The Events home could not be read again: {failed}{" "}
          <button type="button" className="desk-button" onClick={reload}>Try again</button></p>)}
      <RefreshOutcome message={refresh.message} onSources={openSources} />
      <HomeFeed news={desk.news} inbox={inbox} processing={processing} onSources={openSources}
        inboxProblem={inboxProblem}
        trackingLine={trackingStrip(desk.follow_ups, track)}
        tracking={<TrackingArea area={desk.follow_ups} today={desk.today} onReload={reload} analyses={analyses} />} />
      <SourcesFold view={desk} inbox={inbox} inboxProblem={inboxProblem} refresh={refresh} open={sourcesOpen}
        onToggle={setSourcesOpen} />
    </article>
  );
}
