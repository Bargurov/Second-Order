import { EventCasePage } from "./EventCasePage";
import { dossierPath } from "../eventCase";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useLoad, type Loaded } from "../api";
import { EventFollowSection } from "../components/EventFollowSection";
import { Explanations, EventAside, MeasuredBlock, NotMeasured, SourcedClaims } from "../components/ManualEventParts";
import { ManualEventReports } from "../components/ManualEventReports";
import { fetchDesk } from "../desk";
import { reportsOf, type NewsItem } from "../deskNews";
import { arrivalOf } from "../eventFollowWords";
import { formatDay } from "../format";
import { eventTimes } from "../homeFeed";
import { fetchManualEvent, leaveEventReturn, type ManualEventView } from "../manualEvent";
import { clearEventReturn, readEventReturn, tabStorage } from "../manualEventReturn";
import { findingWords, PAGE_SECTIONS, requestedVersion, updateWords, versionLine, type DeskState } from "../manualEventWords";
import { Link, navigate } from "../router";
import { analyzeHref } from "../routes";
import "../desk.css";
import "../home.css";
import "../manualEvent.css";

function Header({ view }: { view: ManualEventView }) {
  const times = eventTimes(view.times);  // The server's times, worded by the feed row's own rule.
  return (
    <header className="me-head" data-event-header="">
      <p className="me-tag"><span className="desk-type" data-event-tag="">Manual event</span>{" "}
        <span data-event-version="">{versionLine(view)}</span>
        <span className="me-review" data-event-review="">{view.reviewed_on === null
          ? "AI-drafted, not reviewed by the owner" : `Reviewed by the owner, ${formatDay(view.reviewed_on)}`}</span></p>
      <h1 data-event-title="">{view.title}</h1>
      {(times.published !== null || times.observed !== null || times.retrieved !== null) && (
        <p className="me-times" data-event-times="">
          {times.published !== null && <span data-time="published">{times.published}</span>}
          {times.observed !== null && <span data-time="observed">{times.observed}</span>}
          {times.retrieved !== null && <span data-time="retrieved">{times.retrieved}</span>}</p>)}
      <Link className="ec-open" data-case-link="" to={dossierPath(view.id, view.version)}>Open event case →</Link>
    </header>
  );
}

/** The update, derived by the server and never typed: its reason and day, then what changed from the version before, found
 * by comparing the stored data each version cites: each reason's sentence (the feed row's), then each series it found,
 * by its label, id and date in words. Newer data held is a hint, not an update; its lines are the server's words. */
function Update({ view }: { view: ManualEventView }) {
  if (view.update === null && view.newer_held.length === 0) return null;
  return (
    <section className="me-update" data-update="" aria-label="What changed">
      {view.update !== null && <>
        <p className="me-updated" data-updated="">{updateWords(view.update)}</p>
        {view.changes.length > 0 ? <>
          <p className="me-note">What changed from version {view.version - 1}, found by comparing the stored data each version
            cites:</p>
          <ul className="me-changes" data-changes="">{view.changes.map((one) => <li key={one.reason}
            data-change-reason={one.reason}><p className="me-change-what" data-change-what="">{one.what}</p>
            <ul className="me-findings" data-findings="">{one.findings.map((finding, at) => {
              const words = findingWords(one, finding);
              return <li key={at} data-finding={words.seriesId ?? "source"}><span className="me-name">{words.name}</span>
                {words.seriesId !== null && <> <span className="me-ids" data-finding-series="">{words.seriesId}</span></>}
                {" · "}<span data-finding-text="">{words.text}</span></li>;
            })}</ul></li>)}</ul></>
          : <p className="me-note" data-update-earlier="">This version changed nothing the stored data shows; the update is
            from an earlier version: {view.update.what}</p>}</>}
      {view.newer_held.length > 0 && <div className="me-hint" data-newer-held="">
        {view.newer_held.map((line) => <p key={line}>{line}</p>)}
        <p className="me-note">A hint, not an update: this page still shows what this version cites.</p></div>}
    </section>
  );
}

function EventBody({ view, requested, items, desk, deskProblem, today }: { view: ManualEventView;
  requested: number | null; items: Map<string, NewsItem>; desk: DeskState; deskProblem: string | null;
  today: string | null }) {
  const [arrival] = useState(() => readEventReturn(tabStorage()));
  // #reopen and #follow, read once as the page opens: the follow-up section acts on them when its read has answered.
  const [addressed] = useState(() => arrivalOf(window.location.hash));
  const left = useRef<string | null>(arrival?.event === view.id ? arrival.member : null);
  useEffect(() => {
    if (arrival !== null) clearEventReturn(tabStorage());  // Used once: only the visit that follows Analyze is restored.
  }, [arrival]);
  useLayoutEffect(() => {
    const entry = left.current;
    if (entry === null) return;
    left.current = null;
    const line = document.querySelector<HTMLElement>(`li[data-member="${CSS.escape(entry)}"]`);
    const target = line?.querySelector<HTMLElement>("button[data-analyze]") ?? line?.querySelector<HTMLElement>("a[data-open-report]");
    if (line && target) {
      line.scrollIntoView({ block: "center" });
      target.focus({ preventScroll: true });
    }
  });
  const handlers = {
    // Analyze, bound to the report's own entry; the page's note brings the reader back to this line.
    onAnalyze: (id: string) => {
      leaveEventReturn(tabStorage(), { v: 1, event: view.id, version: requested, member: id });
      if (navigate(analyzeHref(id))) window.scrollTo({ top: 0 });
    },
  };
  return (
    <>
      <Header view={view} />
      <div className="me-layout">
        <div className="me-main">
          <Update view={view} />
          <SourcedClaims view={view} />
          <MeasuredBlock view={view} />
          <NotMeasured view={view} />
          <Explanations view={view} />
          <section className="me-block" data-section={PAGE_SECTIONS[4].attribute} aria-labelledby="me-reports">
            <h2 id="me-reports">{PAGE_SECTIONS[4].title}</h2>
            {deskProblem !== null && <p className="desk-withheld" role="status" data-desk-problem="">Report actions are
              not available: {deskProblem}</p>}
            <ManualEventReports view={view} items={items} desk={desk} handlers={handlers} />
          </section>
          <EventFollowSection page={view} today={today} arrival={addressed} />
        </div>
        <EventAside view={view} />
      </div>
    </>
  );
}

/**
 * One manual fuels event (/events/event/<id>, with ?version=N for an earlier version; spec 7): the header, what changed,
 * the four blocks in order (sourced claims, measured, not measured, possible explanations), its reports with their own
 * actions, Your follow-up after them (#follow, #reopen), and In Fuels, Before and after, Chain and Versions beside them.
 * The event is read against what this machine holds; the reports' actions come from the Desk's feed items, found by
 * entry id. A refusal or a 404 shows its reason and the way back to the Events home. Reading requests only local reads:
 * the event, the Desk and the event's follow-up; the only writes are the owner's explicit note and closing.
 */
export function ManualEventPage({ id, search }: { id: string; search: string }) {
  if (new URLSearchParams(search).has("case")) return <EventCasePage id={id} search={search} />;
  return <ReadingPage id={id} search={search} />;
}

function ReadingPage({ id, search }: { id: string; search: string }) {
  const asked = requestedVersion(search);
  const requested = asked === "invalid" ? null : asked;
  const [loaded] = useLoad((signal): Promise<Loaded<ManualEventView>> => asked === "invalid"
    ? Promise.resolve({ state: "missing", message: "The version in the address is not a whole number from 1 to 9999." })
    : fetchManualEvent(id, asked, signal), `manual-event:${id}:${asked}`);
  const [desk] = useLoad(fetchDesk, "manual-event-desk");
  const items = useMemo(() => new Map<string, NewsItem>(desk.state !== "ready" ? [] : [...desk.data.news.items,
    ...desk.data.news.older].flatMap(reportsOf).map((item) => [item.entry_id, item])), [desk]);
  // The event shows at once; the report actions that need the Desk arrive when its read answers, or say why they cannot.
  // While it is read, no reason is given: none is known yet.
  const deskState: DeskState = desk.state === "loading" ? "loading" : desk.state === "ready" ? "ready" : "failed";
  const deskProblem = desk.state === "ready" || desk.state === "loading" ? null
    : desk.message || "the Desk could not be read.";
  // The server's day, from the Desk's read: the earliest check-by date a note may name.
  const today = desk.state === "ready" ? desk.data.today : null;
  useEffect(() => {
    document.title = `${loaded.state === "ready" ? loaded.data.title : "Manual event"} · Second Order`;
  }, [loaded]);
  const back = <p className="analyze-back-row"><Link className="analyze-back" to="/">← Events</Link></p>;
  if (loaded.state === "loading") {
    return <>{back}<p role="status" data-event-state="loading">Reading the event…</p></>;
  }
  if (loaded.state !== "ready") {
    return <>{back}<p className="desk-problem" role="alert" data-event-state={loaded.state}>{loaded.message}</p></>;
  }
  return <article className="me-page" data-manual-event={id} data-version={loaded.data.version}>{back}
    <EventBody key={`${id}:${loaded.data.version}`} view={loaded.data} requested={requested} items={items}
      desk={deskState} deskProblem={deskProblem} today={today} /></article>;
}
