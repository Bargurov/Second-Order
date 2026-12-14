// The Events home's feed (spec 4.2-4.4, 5.1, 6.1): the fault lines, the region quick filters and the other filters
// (kept in the address with replaceState, no history entry per choice), the count line, the rows without a readable
// publication date one click away, the rows with Show 8 more, Older events in a fold opened by choice, the selection
// for headline triage and the triage panel, beside My tracking. Choosing, showing more and opening request nothing.
// Leaving for Analyze an event (from a row, the triage results or the top bar's empty form) or an overview notes the
// reader's place in this tab (homeFeed: leaveHomeReturn); the next visit restores it once and focuses the row left from.
// A manual event is one row (EventRow) holding its reports' lines; Analyze or a page opened from one of them notes the
// event's row and that report, and the way back opens the row and focuses the report's line. A note whose event is gone
// (refused or removed since) focuses nothing.
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { NEVER_REFRESHED } from "../desk";
import { hiddenLine, isEvent, TYPE_WORDS, type FeedItem, type NewsArea, type NewsItem, type Role } from "../deskNews";
import { formatUtc } from "../format";
import {
  anchorPlace, clearHomeReturn, entryIds, facetLabel, homeCountLine, homeFilterFromQuery, homeListed, homeMatch,
  homeQueryOf, isHomeDefault, leaveHomeReturn, NO_HOME_FILTER, opensEmptyAnalyze, readHomeReturn, regionFacts,
  regionHidden, regionUnconnected, rowsShown, undatedCounter, undatedLine, type HomeFilter, type Region,
} from "../homeFeed";
import { noteLeaving } from "../leave";
import type { InboxItem, InboxView, ProcessingIndex } from "../inbox";
import { PAGE, rowProcessing, type TriageReturn } from "../inboxList";
import { navigate } from "../router";
import { analyzeHref } from "../routes";
import { MAX_SELECTION, toggled } from "../triage";
import { FaultLines, type OpenSources } from "./DeskStatus";
import { EventRow, type MemberHandlers } from "./EventRow";
import { HeadlineTriage } from "./HeadlineTriage";
import { HomeRow } from "./HomeRow";
import { ReleaseRow } from "./ReleaseRow";
import { SnapshotLink } from "./InboxFolds";
import "../home.css";

const REGIONS: readonly [Region, string][] = [["", "All regions"], ["us", "U.S."], ["il", "Israel"]];
const TYPES: readonly ("" | Role)[] = ["", "official", "news", "company"];

/** This tab's sessionStorage, or null where the browser refuses it (the home then simply starts afresh). */
function tabStorage(): Storage | null {
  try { return window.sessionStorage; } catch { return null; }
}

/** The imports from the retained BIS snapshot, as the Inbox read states them (as Older events did in 0.5.64): their
 * statement, and one line for each imported record that cannot be read, which no row can show. */
function Imports({ inbox }: { inbox: InboxView }) {
  const imported = inbox.imported?.length ?? 0;
  const unreadable = inbox.imports?.unreadable ?? [];
  if (imported === 0 && unreadable.length === 0) return null;
  return (
    <div className="home-imports" data-imports={imported} aria-labelledby="home-imports-title">
      <h3 id="home-imports-title">Imported from a retained snapshot ({imported})</h3>
      <p className="home-imports-note" data-imports-statement="">{inbox.imports?.statement}</p>
      {unreadable.map((entry) => (
        <p key={entry.key} className="desk-withheld" data-import-unreadable={entry.key}>{entry.problem}</p>))}
    </div>
  );
}

/** The rows a list adds with one more Show 8 more, in words. */
const moreLabel = (left: number) => `Show ${Math.min(PAGE, left)} more`;

export function HomeFeed({ news, inbox, inboxProblem, processing, onSources, tracking, trackingLine }: {
  news: NewsArea;
  /** The latest Event Inbox read (headline triage works from its full records); null until one was read. */
  inbox: InboxView | null;
  inboxProblem: string | null;
  processing: ProcessingIndex | null;
  onSources: OpenSources;
  /** My tracking, beside the feed; on a phone behind a one-line strip that opens it in place. */
  tracking: ReactNode;
  trackingLine: string;
}) {
  // The note left on the way to Analyze an event or an overview: read when the home opens, cleared once used.
  const [arrival] = useState(() => readHomeReturn(tabStorage()));
  // The filters: the address's, or on a way back by a link to / (Analyze's "← Events"), the note's.
  const [chosen, setChosen] = useState<HomeFilter>(() => homeFilterFromQuery(window.location.search
    || (arrival?.query ?? ""), news));
  const [undated, setUndated] = useState(arrival?.undated ?? false);  // Only the rows without a readable date.
  // The rows shown in the feed; null is the view's opening rows (the default view's capped first view).
  const [shown, setShown] = useState<number | null>(arrival?.shown ?? null);
  const [olderOpen, setOlderOpen] = useState(arrival?.olderOpen ?? false);
  const [olderShown, setOlderShown] = useState(Math.max(arrival?.olderShown ?? PAGE, PAGE));
  const [selected, setSelected] = useState<string[]>(arrival?.selected ?? []);  // Inbox entries checked for triage.
  const [filtersOpen, setFiltersOpen] = useState(false);  // On a phone: type, topic and source behind one button.
  const [trackingOpen, setTrackingOpen] = useState(false);  // On a phone: My tracking opened from its strip.
  // The row to bring back into view and focus; one left from the triage results is focused there instead. Inside an
  // event's row, the report left from: the row opens on it and its line takes the focus.
  const anchor = useRef<string | null>(arrival?.triage?.focus ? null : arrival?.anchor ?? null);
  const [revealed] = useState(() => (arrival?.triage?.focus ? null : arrival?.member ?? null));
  const member = useRef<string | null>(revealed);
  const triageShown = useRef<Omit<TriageReturn, "focus"> | null>(null);  // The triage results on screen, if any.
  const focusRow = useRef<number | null>(null);  // The feed row whose headline takes focus after Show more.
  const sectionRef = useRef<HTMLElement | null>(null);
  const listRef = useRef<HTMLOListElement | null>(null);
  useEffect(() => {
    if (!arrival) return;
    clearHomeReturn(tabStorage());
    if (window.location.search === "" && arrival.query !== "") {  // The note's filters, written back to the address.
      window.history.replaceState(window.history.state, "",
        `${window.location.pathname}${homeQueryOf(chosen)}${window.location.hash}`);
    }
  }, [arrival]);  // Once: the note is read when the home opens.

  const filter = homeFilterFromQuery(homeQueryOf(chosen), news);
  const ready = news.state === "ready";
  const listedAll = homeListed(news.items, filter);
  const listed = undated ? listedAll.filter((one) => one.undated) : listedAll;
  const rows = undated ? listed.slice(0, shown ?? PAGE) : rowsShown(listedAll, filter, news, shown);
  const olderListed = homeListed(news.older, filter);
  const olderRows = olderListed.slice(0, olderShown);
  const regionsUnreadable = news.regions_problem !== null;
  // A chosen region's sources on this server and its rows in both lists: why its view lists no row, when it lists none.
  const region = regionFacts(news, filter.region);
  const count = undated ? undatedCounter(rows.length, listed.length)
    : homeCountLine(filter, rows.length, listedAll.length, regionHidden(news.items, filter), olderListed.length,
      regionsUnreadable, region) + (isHomeDefault(filter) ? ` in the last ${news.window_days} days, newest first` : "");
  const undatedText = undated ? "" : undatedLine(listedAll, rows);
  const hidden = isHomeDefault(filter) ? hiddenLine(news.items) : null;
  const held = useMemo(() => inbox === null ? [] : [...inbox.items, ...(inbox.retained ?? [])], [inbox]);
  const inboxById = useMemo(() => new Map((inbox === null ? [] : [...held, ...(inbox.imported ?? [])])
    .map((item) => [item.id, item])), [held, inbox]);
  const topicLabels = new Map(news.facets.topics.map((topic) => [topic.interest, topic.label]));
  const activeFilters = [filter.type, filter.topic, filter.publisher].filter((value) => value !== "").length;

  // An entry no longer held by the Inbox, current or retained, leaves the selection once the Inbox has been read (a
  // selection restored on the way back must not be emptied while it is still being read).
  useEffect(() => {
    if (inbox === null) return;
    setSelected((current) => {
      const kept = current.filter((id) => held.some((item) => item.id === id));
      return kept.length === current.length ? current : kept;
    });
  }, [held, inbox]);

  useLayoutEffect(() => {
    if (focusRow.current !== null) {
      listRef.current?.querySelectorAll<HTMLElement>(":scope > li")[focusRow.current]
        ?.querySelector<HTMLElement>("[data-headline]")?.focus();
      focusRow.current = null;
    }
    // Back from Analyze or an overview: the row left from comes back into view with its first action focused. One now
    // under Older events opens that fold (and shows enough of it) first; one the filters hide is not focused.
    const id = anchor.current;
    if (id === null) return;
    const place = anchorPlace(id, rows, olderListed);
    const at = olderListed.findIndex((one) => one.id === id || one.entry_id === id);
    if (place === "older" && (!olderOpen || at >= olderShown)) {
      setOlderOpen(true);
      setOlderShown((current) => Math.max(current, Math.ceil((at + 1) / PAGE) * PAGE));
      return;
    }
    anchor.current = null;
    const entry = member.current;
    member.current = null;
    const item = [...rows, ...olderRows].find((one) => one.id === id || one.entry_id === id);
    const row = item === undefined ? null
      : sectionRef.current?.querySelector<HTMLElement>(`li[data-home-item="${CSS.escape(item.id)}"]`);
    // An event's row: the report's line (its Analyze, else its Open report), else the row's Open event.
    const line = entry === null ? null : row?.querySelector<HTMLElement>(`li[data-member="${CSS.escape(entry)}"]`);
    const target = item !== undefined && isEvent(item)
      ? line?.querySelector<HTMLElement>("button[data-analyze]") ?? line?.querySelector<HTMLElement>("a[data-open-report]")
        ?? row?.querySelector<HTMLElement>("a[data-open-manual-event]")
      : row?.querySelector<HTMLElement>("button[data-analyze]") ?? row?.querySelector<HTMLElement>("a[data-open-event]")
        ?? row?.querySelector<HTMLElement>("[data-headline]");
    if (row && target) {
      (line ?? row).scrollIntoView({ block: "center" });
      target.focus({ preventScroll: true });
    }
  });

  const choose = (next: HomeFilter) => {
    setChosen(next);
    setShown(null);  // A new filter starts again from its opening rows, in the feed and under Older events.
    setOlderShown(PAGE);
    window.history.replaceState(window.history.state, "",
      `${window.location.pathname}${homeQueryOf(next)}${window.location.hash}`);
  };
  const narrow = (only: boolean) => {  // Either way the first row of the new list takes focus.
    focusRow.current = 0;
    setUndated(only);
    setShown(null);
  };
  const showMore = () => {
    focusRow.current = rows.length;
    setShown(Math.min(rows.length + PAGE, listed.length));
  };
  /** Note the reader's place, then leave: for Analyze (with the entry, from a row, a report inside an event's row or the
   * triage results) or an overview. A report inside an event is noted as the event's row ("event:<id>") and that
   * report's entry. Open triage results are noted too, with the result row to focus when Analyze came from them. */
  const leave = (anchorId: string | null, fromTriage = false, memberId: string | null = null) => leaveHomeReturn(
    tabStorage(), { v: 2, query: homeQueryOf(filter), undated, shown, olderOpen, olderShown, selected, anchor: anchorId,
      member: memberId, triage: triageShown.current ? { ...triageShown.current, focus: fromTriage ? anchorId : null }
        : null });
  /** Analyze an entry; `event` is the event's row when the entry is a report inside it. */
  const analyze = (id: string, fromTriage = false, event: string | null = null) => {
    leave(event ?? id, fromTriage, event === null ? null : id);
    if (navigate(analyzeHref(id))) window.scrollTo({ top: 0 });
  };
  // The top bar's Analyze an event (an empty form) notes the place too, with no row to focus; a row's Analyze and an
  // overview have written their own note. A link opened in a new tab never reaches the router, so it notes nothing.
  const latestLeave = useRef(leave);
  latestLeave.current = leave;
  useEffect(() => noteLeaving((to) => {
    if (opensEmptyAnalyze(to)) latestLeave.current(null);
  }), []);
  const goToTriage = () => {
    const heading = document.getElementById("triage-title");
    heading?.scrollIntoView({ block: "start" });
    heading?.focus();
  };
  const retrievedOf = (item: NewsItem): string => {
    const record = inboxById.get(item.entry_id);
    if (record !== undefined) {
      return `${formatUtc(record.retrieved_at)}${record.imported ? ", when the snapshot was retained"
        : record.history ? ", when it was last seen in its feed" : ", at its feed's latest successful request"}`;
    }
    const source = news.sources.find((one) => one.key === item.source);
    return item.record === "publisher" && source?.state === "ok" && source.requested_at !== null
      ? `${formatUtc(source.requested_at)}, at its feed's latest request`
      : "at an earlier request of its feed; its latest request did not succeed";
  };
  const processingOf = (item: NewsItem) => (processing !== null && item.record !== "publisher"
    ? rowProcessing(processing.items[item.entry_id]) : null);
  /** Each report inside an event's row, bound to its own entry, as on its own row. */
  const handlersOf = (eventId: string): MemberHandlers => ({
    isSelected: (id) => selected.includes(id),
    isSelectable: () => selected.length < MAX_SELECTION,
    onToggle: (id) => setSelected((current) => toggled(current, id)),
    onAnalyze: (id) => analyze(id, false, eventId),
    onLeave: (id) => leave(eventId, false, id),
    processing: processingOf,
  });
  const row = (item: FeedItem) => {
    const found = homeMatch(item, filter);
    if (isEvent(item)) {
      return <EventRow key={item.id} item={item} match={found} source={filter.publisher}
        reveal={item.id === arrival?.anchor ? revealed : null} handlers={handlersOf(item.id)} />;
    }
    const { viaAlso } = found;
    const topic = item.topics.length === 0 ? topicLabels.get("other") ?? "Other"
      : item.topics.map((one) => topicLabels.get(one.interest) ?? one.interest).join(", ");
    if (item.record === "release") return <ReleaseRow key={item.id} item={item} topic={topic} />;
    return (
      <HomeRow key={item.id} item={item} match={viaAlso === null ? null : filter.publisher}
        topic={topic}
        selected={selected.includes(item.entry_id)}
        selectable={selected.includes(item.entry_id) || selected.length < MAX_SELECTION}
        onToggle={() => setSelected((current) => toggled(current, item.entry_id))}
        onAnalyze={() => analyze(item.entry_id)} onLeave={() => leave(item.entry_id)}
        processing={processingOf(item)} retrieved={retrievedOf(item)} />
    );
  };
  // The entries on show: each row's own, or every report inside an event's row (its fold one click away).
  const onShow = new Set([...rows, ...(olderOpen ? olderRows : [])].flatMap(entryIds));
  const notShown = selected.filter((id) => !onShow.has(id)).length;
  // The count line says all there is when a region has no source here and no listed row, or cannot be attributed.
  const quiet = regionUnconnected(filter, region) || (filter.region !== "" && regionsUnreadable);

  return (
    <>
      <FaultLines news={news} onSources={onSources} />
      {ready && <div className="home-controls">
        <div className="home-regions" role="group" aria-label="Region">{REGIONS.map(([code, label]) => (
          <button key={code || "all"} type="button" data-region={code} aria-pressed={filter.region === code}
            onClick={() => choose({ ...filter, region: code })}>{label}{" "}
            <span className="home-n">{homeListed(news.items, { ...filter, region: code }).length}</span></button>))}
        </div>
        <button type="button" className="home-filters-toggle" data-filters-toggle="" aria-expanded={filtersOpen}
          aria-controls="home-filters" onClick={() => setFiltersOpen((open) => !open)}>
          Filters · {activeFilters} active</button>
        <div id="home-filters" className={`desk-filter home-filters${filtersOpen ? " is-open" : ""}`}>
          <div className="desk-types" role="group" aria-label="Source type">{TYPES.map((type) => {
            const n = homeListed(news.items, { ...filter, type }).length;
            const pressed = filter.type === type;
            return (
              <button key={type || "all"} type="button" aria-pressed={pressed} disabled={!pressed && n === 0}
                data-filter-type={type || "all"} onClick={() => choose({ ...filter, type })}>
                {type === "" ? "All" : TYPE_WORDS[type]} {n}</button>);
          })}</div>
          <label className={`desk-select${filter.topic === "" ? "" : " is-chosen"}`}>Topic{" "}
            <select value={filter.topic} data-filter-topic="" onChange={(event) => choose({ ...filter,
              topic: event.target.value })}>
              <option value="">All topics</option>
              {news.facets.topics.map((topic) => (
                <option key={topic.interest} value={topic.interest}>{facetLabel(topic.label, topic)}</option>))}
            </select></label>
          <label className={`desk-select${filter.publisher === "" ? "" : " is-chosen"}`}>Source{" "}
            <select value={filter.publisher} data-filter-publisher="" onChange={(event) => choose({ ...filter,
              publisher: event.target.value })}>
              <option value="">All sources</option>
              {news.facets.publishers.map((publisher) => (
                <option key={publisher.publisher} value={publisher.publisher}>{facetLabel(publisher.short_name,
                  publisher)}</option>))}
            </select></label>
        </div>
        <p className="home-count" data-home-count="" aria-live="polite"><span data-count-line="">{count}</span>
          {filter.region !== "" && !undated && <>{" · "}<button type="button" className="desk-link"
            data-all-regions="" onClick={() => choose({ ...filter, region: "" })}>All regions</button></>}
          {undated && <>{" · "}<button type="button" className="desk-link" data-undated-back=""
            onClick={() => narrow(false)}>Back to the full list</button></>}</p>
        {undatedText !== "" && <p className="home-undated" data-undated-count={listedAll.filter((one) => one.undated)
          .length}>{undatedText}{" "}<button type="button" className="desk-link" data-undated-only=""
          onClick={() => narrow(true)}>Show only these</button></p>}
      </div>}
      <button type="button" className="home-tracking-strip" data-tracking-strip="" aria-expanded={trackingOpen}
        aria-controls="desk-tracking" onClick={() => setTrackingOpen((open) => !open)}>
        <span>{trackingLine}</span><span aria-hidden="true">{trackingOpen ? "▾" : "▸"}</span></button>
      <div className="desk-columns home-columns">
        <section id="home-feed" className="desk-col home-feed" aria-label="Feed" ref={sectionRef}>
          {news.state === "unreadable" ? <p className="desk-problem" role="alert" data-area-problem="news">
            {news.problem}</p>
            : <>{news.state === "never_refreshed"
              ? <p className="desk-empty" data-empty="never-refreshed">{NEVER_REFRESHED}</p> : <>
                {listed.length > 0 ? <ol className="home-list" data-home-list="feed" ref={listRef}>{rows.map(row)}</ol>
                  : !quiet && <p className="desk-empty" data-empty={isHomeDefault(filter) && !undated ? "window"
                    : "filtered"}>{undated ? "No row without a readable publication date matches these filters."
                    : isHomeDefault(filter) ? `Nothing published in the last ${news.window_days} days is held here.`
                      : `Nothing in the last ${news.window_days} days matches these filters.`}{" "}
                    {!isHomeDefault(filter) && <button type="button" className="desk-link" data-clear-filters=""
                      onClick={() => choose(NO_HOME_FILTER)}>Clear filters</button>}</p>}
                {listed.length > rows.length && <button type="button" className="desk-button is-quiet home-more"
                  data-show-more={listed.length - rows.length} onClick={showMore}>{moreLabel(listed.length - rows.length)}
                </button>}
                {hidden !== null && <p className="desk-meta home-hidden" data-news-hidden-count={hidden.count}>
                  {hidden.text}</p>}</>}
                {/* Older events, with its count and the BIS snapshot link, in every readable state (Ruling 11). */}
                <details id="home-older" className="home-older" data-older={olderListed.length} open={olderOpen}
                  onToggle={(event) => { const now = event.currentTarget.open; if (now !== olderOpen) setOlderOpen(now); }}>
                  <summary><span className="home-older-title">Older events</span>{" "}
                    <span className="desk-fold-sub">({isHomeDefault(filter) ? olderListed.length
                      : `${olderListed.length} of ${news.older.length}`}) · published before the last {news.window_days}{" "}
                      days, BIS imports and recent older arrivals</span></summary>
                  {olderOpen && <div className="home-older-body">
                    <SnapshotLink />
                    {olderListed.length === 0 ? <p className="desk-empty" data-empty="older">{news.older.length === 0
                      ? "Nothing older is listed." : "No older row matches these filters."}</p>
                      : <ol className="home-list" data-home-list="older">{olderRows.map(row)}</ol>}
                    {olderListed.length > olderRows.length && <button type="button" className="desk-button is-quiet home-more"
                      data-older-more={olderListed.length - olderRows.length}
                      onClick={() => setOlderShown((current) => current + PAGE)}>
                      {moreLabel(olderListed.length - olderRows.length)}</button>}
                    {inbox !== null && <Imports inbox={inbox} />}
                  </div>}
                </details>
              </>}
          {inboxProblem !== null && <p className="desk-withheld" data-inbox-problem="">The Event Inbox could not be read:
            {" "}{inboxProblem} Headline triage waits until it can be read again.</p>}
          {selected.length > 0 && (  // Kept in view while the list scrolls: ticking a row moves no row.
            <div className="home-selected">
              <span role="status">{selected.length} selected{notShown > 0 && ` · ${notShown} not shown; `
                + `${notShown === 1 ? "it stays" : "they stay"} selected for triage`}</span>
              <button type="button" className="desk-button is-quiet" data-go-triage="" onClick={goToTriage}>Go to
                triage</button>
            </div>)}
          {inbox !== null && <HeadlineTriage current={held} selected={selected} onSelect={setSelected}
            onClear={() => setSelected([])} onAnalyze={(item: InboxItem) => analyze(item.id, true)}
            restore={arrival?.triage ?? null} onViewChange={(view) => { triageShown.current = view; }} />}
        </section>
        <div className={`home-tracking${trackingOpen ? " is-open" : ""}`}>{tracking}</div>
      </div>
    </>
  );
}
