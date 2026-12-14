import { useEffect, useRef, useState } from "react";
import { useLoad } from "../api";
import { Skeleton } from "../components/Chrome";
import { HubConditions } from "../components/HubConditions";
import { HubRefresh } from "../components/HubRefresh";
import { HubReplay } from "../components/HubReplay";
import { HubRevisions } from "../components/HubRevisions";
import { HubSeriesChart } from "../components/HubSeriesChart";
import { HubTimeline } from "../components/HubTimeline";
import { HubUses } from "../components/HubUses";
import { fetchDataSeries, type SeriesPage } from "../dataHub";
import {
  compareOptions, defaultAgainst, kindLabel, observationUnit, plural, retrievalCounts, shortId, showPeriod, showTime,
} from "../dataHubShow";
import {
  TERMS_NOTE, headerLines, heldEarlier, isSourceState, noChartNote, termsMark, timeLabel, useClassStamp,
} from "../dataHubText";
import { observationAt, eventSourcePath, matchesSource, requestedSnapshot } from "../hubLinks";
import { Link, navigate } from "../router";
import "../dataHub.css";

const OBSERVATION_LIMIT = 200;

function vintageOption(v: SeriesPage["vintages"][number], familyId: string) {
  return `${shortId(v.vintage_id)} · ${kindLabel(v.kind, familyId)} · ${showTime(v.retrieved_at)}${v.state === "stored" ? "" : ` · ${v.state}`}`;
}

function Selectors({ page, vintage, against, onVintage, onAgainst }: {
  page: SeriesPage; vintage: string; against: string; onVintage: (v: string) => void; onAgainst: (v: string) => void;
}) {
  if (page.vintages.length === 0) return null;
  const family = page.header.family_id;
  const composite = page.observations_basis === "newest_version_per_period" && vintage === "";
  const options = compareOptions(page.vintages, vintage);
  return (
    <div className="dh-controls">
      <label>Vintage{" "}
        <select value={vintage} onChange={(e) => onVintage(e.target.value)} aria-label="Vintage">
          {composite && <option value="">Each month's newest version</option>}
          {page.vintages.map((v) => <option key={v.vintage_id} value={v.vintage_id}>{vintageOption(v, family)}</option>)}
        </select></label>
      {page.vintages.length > 1 && options.length > 0 && (
        <label>Compare with{" "}
          <select value={against} onChange={(e) => onAgainst(e.target.value)} aria-label="Compare with"
                  disabled={against === ""}>
            {against === "" && <option value="">No comparison</option>}
            {options.map((v) => (
              <option key={v.vintage_id} value={v.vintage_id}>{vintageOption(v, family)}</option>))}
          </select></label>)}
    </div>
  );
}

function Observations({ page }: { page: SeriesPage }) {
  const rows = [...page.observations].reverse();
  const shown = rows.slice(0, OBSERVATION_LIMIT);
  const mark = page.observations_basis === "selected_vintage" ? termsMark(page.vintages, page.selected?.vintage_id ?? null)
    : null;
  return (
    <details className="dh-more" data-observations="table">
      <summary>Observations of the selected vintage ({rows.length}){mark && <span data-terms="observations">, {mark}</span>}</summary>
      <div className="dh-wrap"><table className="dh-table">
        <thead><tr><th scope="col">Period</th><th scope="col" className="num">Value ({observationUnit(page.header)})</th>
          <th scope="col" className="num">First held</th></tr></thead>
        <tbody>{shown.map((o) => (
          <tr key={o.period}><td>{showPeriod(o.period)}</td><td className="num">{o.value ?? "no value"}</td>
            <td className="num">{page.first_held[o.period] ? showTime(page.first_held[o.period]) : "—"}</td></tr>))}</tbody>
      </table></div>
      {rows.length > shown.length && <p className="dh-note">The newest {shown.length} of {rows.length} are shown.</p>}
    </details>
  );
}

type SeriesProps = {
  page: SeriesPage; vintage: string; against: string; onVintage: (v: string) => void; onAgainst: (v: string) => void;
  busy: boolean; observed: string | null;
};

function Series(props: SeriesProps) {
  const { page, busy } = props;
  const [replay, setReplay] = useState(false);
  const canReplay = page.restriction === null && page.selected?.state === "stored"
    && page.observations_basis === "selected_vintage";
  return (
    <article className={`dh-page${busy ? " busy" : ""}`} data-page="data-series" data-hub-id={page.hub_id}>
      <p className="dh-crumbs"><Link to="/data">Data</Link> › {page.header.family_title}</p>
      <div className="dh-replay-title">
        <h1>{page.header.label} <span className="dh-h1-id">{page.header.source_id}</span></h1>
        {canReplay && <button type="button" className="dh-replay-button" data-replay-toggle="" aria-pressed={replay}
          disabled={busy} onClick={() => setReplay(!replay)}>{replay ? "Exit replay" : "Point-in-time replay"}</button>}
      </div>
      {!replay && props.observed && <p className="dh-selected" data-source-day={props.observed}>
        Selected observation · {props.observed} · <b>{observationAt(page.observations, props.observed)} {observationUnit(page.header)}</b>
        {" "}· as stored in this snapshot
      </p>}
      {canReplay && replay ? <HubReplay page={page} /> : <CurrentSeries {...props} />}
    </article>
  );
}

function CurrentSeries({ page, vintage, against, onVintage, onAgainst }: SeriesProps) {
  const h = page.header;
  const restricted = page.restriction !== null;
  const stamps = restricted ? [{ key: "restricted", text: useClassStamp("Restricted") }]
    : page.use_classes.map((u) => ({ key: u.class, text: useClassStamp(u.class) }));
  const wholeSeries = page.periods?.items.some((i) => i.period === null) === true;
  const sel = page.selected;
  const showChart = !restricted && sel !== null && page.observations.length > 0;
  const cbs = !page.vintages.some((v) => v.kind === "cbs_version") ? null
    : page.observations_basis === "newest_version_per_period" ? "composite" : "version";
  return (
    <>
      <p className="dh-facts">{stamps.map((s) => <span key={s.key} className={`dh-stamp ${s.key}`}>{s.text}</span>)}
        {" "}{observationUnit(h)} · {h.frequency} · {plural(h.count, "period")}{h.nulls ? `, ${h.nulls} without a value` : ""} · {retrievalCounts(h, page.vintages)}</p>
      <p className="dh-lede" data-about="record">What it measures: {page.about.label} <span className="dh-small">(record{" "}
        <code>{page.about.file}</code>, key <code>{page.about.key}</code>)</span></p>
      {page.next_release && (
        <p className="dh-lede" data-cbs-plan>
          Planned CPI release · {page.next_release.date} {page.next_release.time_israel} Israel time
          {" "}(<a href={page.next_release.source.url}>CBS printed schedule {page.next_release.source.release}</a>).
          This is a plan, not a publication time.
        </p>
      )}
      <p className="dh-state-line" data-state={h.state}>
        {headerLines(h.state, h.sentence, h.problem).map((line, i) => (i === 0 ? <b key={i}>{line}</b> : <span key={i} className="dh-sentence"> {line}</span>))}</p>
      {restricted && <p className="dh-fault" data-restriction="series">{page.restriction}</p>}
      {h.refusal !== null && h.state === "never_stored" && (
        <p className="dh-fault" data-refusal="newest"><b>Never stored.</b> The newest request,{" "}
          <code>{shortId(h.refusal.vintage_id)}</code> ({timeLabel("retrieved", showTime(h.refusal.retrieved_at))}), refused it:{" "}
          {h.refusal.problem}.{h.refusal.record_changed ? " The record has changed since that file." : ""}</p>)}
      {h.problem !== null && h.problem !== h.sentence && h.refusal === null && !wholeSeries && !isSourceState(h.state) && (
        <p className="dh-fault" data-problem="series">{h.problem}</p>)}

      <div className="dh-two">
        <div className="dh-main">
          {restricted ? (
            <>
              <h2>Coverage</h2>
              <p className="dh-facts">{h.first ? <>From {timeLabel("period", showPeriod(h.first)).replace("Period: ", "")} to{" "}
                {showPeriod(h.last ?? h.first)}, </> : null}{plural(h.count, "period")} · {retrievalCounts(h, page.vintages)}. No value, chart or
                revision is shown for this series.</p>
            </>
          ) : (
            <>
              <Selectors page={page} vintage={vintage} against={against} onVintage={onVintage} onAgainst={onAgainst} />
              {cbs === "composite" && <p className="dh-note">Select a month version to replay its receipts.</p>}
              {sel !== null && (
                <div className="dh-selected" data-selected={sel.vintage_id}>
                  <p className="dh-facts" data-basis={page.observations_basis}>
                    {page.observations_basis === "newest_version_per_period"
                      ? <b>Each month's newest version</b>
                      : <b>Selected vintage <code>{shortId(sel.vintage_id)}</code></b>} · {plural(page.observations.length, "period")}
                    {h.last ? ` · ${timeLabel("period", showPeriod(h.last))} (the latest)` : ""}</p>
                  {h.last && page.first_held[h.last] && (
                    <ul className="dh-times"><li data-time="first_held">{timeLabel("first_held", showTime(page.first_held[h.last]))} (the latest period)</li></ul>)}
                  {heldEarlier(page.vintages, sel.vintage_id) && <p className="dh-fault" data-terms="changed">{TERMS_NOTE}</p>}
                </div>)}
              {showChart
                ? <HubSeriesChart observations={page.observations} compared={page.compared_observations} basis={page.observations_basis} selectedId={sel.vintage_id}
                    againstId={against || null} unit={observationUnit(h)} vintages={page.vintages} />
                : <p className="dh-note" data-chart="none">{noChartNote(h.state, sel?.state ?? null)}</p>}
              {showChart && <Observations page={page} />}
            </>
          )}
          <h2>What was held when</h2>
          <HubTimeline timeline={page.timeline} familyId={h.family_id} state={h.state} selectedId={sel?.vintage_id ?? null}
                       againstId={restricted ? null : against || null} />
          {!restricted && (
            <>
              <h2>Revisions</h2>
              <HubRevisions revisions={page.revisions} vintages={page.vintages} cbs={cbs} />
              <h2>Each period's condition</h2>
              <HubConditions periods={page.periods} />
            </>)}
        </div>
        <aside className="dh-aside">
          {!restricted && <HubRefresh refresh={page.refresh} sourceId={h.source_id} />}
          <HubUses uses={page.uses} citations={page.citations} plumbing={page.plumbing} vintages={page.vintages} />
        </aside>
      </div>
    </>
  );
}

function Unavailable({ message, missing }: { message: string; missing?: boolean }) {
  return (
    <section className="state-panel" role="alert">
      <p className="kicker">Data</p>
      <h1>{missing ? "No such series" : "The series could not be read"}</h1>
      <p>{message}</p>
      <p><Link to="/data">Back to the Data page</Link></p>
    </section>
  );
}

/** The router remounts on series or search changes. Reject a malformed pin before requesting anything. */
export default function DataSeriesPage({ hubId, search }: { hubId: string; search: string }) {
  useEffect(() => { document.title = "Data · Second Order"; }, []);
  const pin = requestedSnapshot(hubId, search);
  if (pin === null) return <Unavailable message="This source address must identify one EIA snapshot." />;
  return <SeriesReader hubId={hubId} pin={pin} observed={new URLSearchParams(search).get("observed")} />;
}

function SeriesReader({ hubId, pin, observed }: { hubId: string; pin?: string; observed: string | null }) {
  const [vintage, setVintage] = useState(pin);
  const [against, setAgainst] = useState<string | undefined>(undefined);
  const [loaded] = useLoad(fetchDataSeries(hubId, vintage, against), `series:${hubId}:${vintage ?? ""}:${against ?? ""}`);
  const last = useRef<SeriesPage | null>(null);
  const page = loaded.state === "ready" ? loaded.data : loaded.state === "loading" ? last.current : null;
  if (loaded.state === "loading" && page === null) return <Skeleton />;
  if (page === null) {
    const message = loaded.state === "ready" || loaded.state === "loading" ? "" : loaded.message;
    return <Unavailable message={message} missing={loaded.state === "missing" && !pin} />;
  }
  if (page.hub_id !== hubId || (pin && !matchesSource(page, hubId, pin))) {
    return <Unavailable message="The requested series and snapshot could not be verified." />;
  }
  if (observed && observationAt(page.observations, observed) === null) {
    return <Unavailable message="This snapshot does not supply a unique figure for the requested day." />;
  }
  if (loaded.state === "ready") last.current = page;
  const chooseVintage = (v: string) => {
    if (pin) {
      const path = eventSourcePath(page.header.source_id, v);
      if (path) navigate(path);
      return;
    }
    setVintage(v || undefined);
    setAgainst(a => a === v ? undefined : a);
  };
  // The composite (CBS, none chosen) is not one vintage: its select reads "" and nothing is compared.
  const composite = page.observations_basis === "newest_version_per_period" && vintage === undefined;
  const selectedId = composite ? "" : vintage ?? page.selected?.vintage_id ?? "";
  const shownId = selectedId || page.selected?.vintage_id || "";
  const againstId = against ?? defaultAgainst(page.revisions, shownId);
  return <Series page={page} observed={observed} vintage={selectedId} against={againstId} busy={loaded.state === "loading"}
                 onVintage={chooseVintage} onAgainst={setAgainst} />;
}
