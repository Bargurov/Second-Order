// The historical analogues page (/fuels/analogues, design section 8): the engine's report for one week of WDISTUS1,
// shown as served, with its four panels, its tables, its time lanes and the stored reports. Saving is an explicit
// action; the report shown stays on the page whatever the save's answer, and only the stored list is read again.
import { useRef, useState, type CSSProperties } from "react";
import { Link } from "../router";
import { useLoad } from "../api";
import {
  AFTER_CAPTION, ANALOGUES_SERIES, fetchAnalogues, FEATURES, GAP_NOTE, HORIZONS, saveWords, storeReport, widened,
  WINDOW_NOTE, WORDS, type AnaloguesView, type Report, type StoreResult, type StoredItem,
} from "../analogues.ts";
import { BAND, CalendarPanel, dayText, EPISODE, EventPanel, HorizonPanel, LEVEL, MIDDLE, TARGET } from "../components/AnalogueChart";
import "../analogues.css";

const FEATURE_WORDS = { A: "Level gap", C4: "4-week change", C13: "13-week momentum" } as const;
const BINDS = { A: "level", C4: "4-week", C13: "momentum" } as const;
const DIFFER_WORDS = { long_history: "long history", method: "method file", report: "report as computed now" } as const;
const grouped = (kb: string) => Number(kb).toLocaleString("en-US");

/** The stored list as read again after a save, for the view it was read for (a new load drops it). */
interface Reread { base: AnaloguesView; stored: StoredItem[] | null; stored_problem: string | null; newer: boolean;
  failed: string | null }

export function AnaloguesPage({ week }: { week: string | null }) {
  const [loaded, retry] = useLoad((signal) => fetchAnalogues(week, signal), `analogues:${week ?? ""}`);
  const [reread, setReread] = useState<Reread | null>(null);
  if (loaded.state === "loading") return <article className="an-page"><p className="an-note">Reading the long history
    and the method…</p></article>;
  if (loaded.state !== "ready") {
    return <article className="an-page">
      <p className="an-kicker">{WORDS.kicker}</p>
      <h1>{loaded.state === "missing" ? "No such week" : "The analogues cannot be shown"}</h1>
      <p className="an-problem">{loaded.message}</p>
      {week && loaded.state === "missing" && <p>Requested week ending {week}.{" "}
        <Link className="an-button" to="/fuels/analogues">Open the available history</Link></p>}
      {loaded.state === "error" && <button type="button" className="an-button" onClick={retry}>Read again</button>}
    </article>;
  }
  const view = loaded.data;
  if (view.state !== "ready" || !view.report) return <Blocked view={view} />;
  return <ReportPage view={view} report={view.report} reread={reread?.base === view ? reread : null}
    onReread={setReread} />;
}

function Blocked({ view }: { view: AnaloguesView }) {
  const title = view.state === "long_history_missing" ? "The long history is not on this machine yet"
    : view.state === "method_not_frozen" ? "The method is not frozen yet" : "A local file no longer verifies";
  return <article className="an-page">
    <p className="an-kicker">{WORDS.kicker} · {ANALOGUES_SERIES}</p>
    <h1>{title}</h1>
    <p className="an-problem">{view.problem}</p>
    {view.command && <>
      <p className="an-note">The missing step, to run in the project folder:</p>
      <pre className="an-command"><code>{view.command}</code></pre>
    </>}
    <p className="an-note">No report runs until then; nothing is filled in to make one.</p>
  </article>;
}

function ReportPage({ view, report, reread, onReread }: { view: AnaloguesView; report: Report; reread: Reread | null;
  onReread: (reread: Reread) => void }) {
  const result = report.result;
  const bands = report.parameters.bands_pp;
  const computable = report.target.state !== undefined;
  return <article className="an-page">
    <p className="an-kicker">{WORDS.kicker} · {report.method} · method frozen {report.parameters.frozen_on ?? "—"}</p>
    <h1>{WORDS.title} {report.target.label}</h1>
    <p className="an-lede">{result.words}</p>
    <p className="an-note">{report.data.label}. Engine of record: A, the band rule (level gap ±{bands.A} pp, 4-week change
      ±{bands.C4} pp, 13-week momentum ±{bands.C13} pp, within ±{report.parameters.season_days} days of the season).
      {" "}{WORDS.history}</p>
    {view.newer_words && <div className="an-flag"><p>{view.newer_words}</p>
      {view.newer_commands.map((command) => <pre key={command} className="an-command"><code>{command}</code></pre>)}</div>}
    {view.weekly_problem && <div className="an-flag"><p>No weekly snapshot is read here, so whether newer weeks are
      held and the target's first-held value are not checked. The server's words:</p>
      <p className="an-sub">{view.weekly_problem}</p></div>}

    {computable && <>
      <Tiles report={report} />
      <h2>{WORDS.panel1}</h2>
      <figure className="an-figure">
        <figcaption>{WORDS.panel1Caption} {WINDOW_NOTE} After week 0: {AFTER_CAPTION}.</figcaption>
        <div className="an-wide"><EventPanel report={report} /></div>
        <div className="an-key">
          <span style={{ "--c": TARGET, "--w": "3px" } as CSSProperties}>now (stops at week 0)</span>
          {result.episodes.length > 0 && <>
            <span style={{ "--c": EPISODE } as CSSProperties}>past episode, core</span>
            <span style={{ "--c": EPISODE, opacity: 0.55 } as CSSProperties}>past episode, edge</span></>}
          {result.nearest && <span style={{ "--c": LEVEL } as CSSProperties}>{WORDS.nearest}</span>}
          <span className="an-swatch" style={{ "--c": BAND } as CSSProperties}>every year at this season, range</span>
          <span className="an-swatch" style={{ "--c": MIDDLE } as CSSProperties}>middle half of those years</span>
          <span className="an-cross">a week without a gap</span>
        </div>
        <p className="an-note">{GAP_NOTE}</p>
      </figure>

      {result.episodes.length > 0 && <>
        <h2>{WORDS.panel2}</h2>
        <div className="an-multiples">{result.episodes.map((episode) => <div key={episode.week} className="an-multiple">
          <h3>{episode.label}</h3>
          <p>{episode.core ? "core" : "edge"} · binds: {BINDS[episode.binding]} · run {episode.run.weeks} wk
            · {WORDS.reconstructed}</p>
          <EventPanel report={report} only={episode} width={300} height={170} />
        </div>)}</div>
      </>}

      {report.references && <>
        <h2>{WORDS.panel3}</h2>
        <figure className="an-figure"><figcaption>{WORDS.panel3Caption}</figcaption>
          <div className="an-wide"><HorizonPanel report={report} /></div></figure>
      </>}
    </>}
    <h2>{WORDS.panel4}</h2>
    <figure className="an-figure"><figcaption>{WORDS.panel4Caption} {computable ? WORDS.diamond : WORDS.noState}
      {" "}{GAP_NOTE}</figcaption>
      <div className="an-wide"><CalendarPanel report={report} gaps={view.gaps} /></div></figure>

    {computable && <>
      {result.episodes.length > 0 && <EpisodeTable report={report} />}
      <Followed report={report} />
      <Matched report={report} />
      {report.cross_check && <CrossCheck report={report} />}
    </>}

    <h2>Not compared</h2>
    <p className="an-note">{report.not_compared.join(", ")}. The engine sees inventories only; why a past period was
      tight or loose is outside it.</p>
    <Lanes report={report} />
    <Stored view={view} report={report} reread={reread} onReread={onReread} />
  </article>;
}

function Tiles({ report }: { report: Report }) {
  const state = report.target.state!;
  const items = [
    ["Level gap", `${state.A} pp`, `of the five-year average · ${state.position} its range`],
    ["4-week change", `${state.C4} pp`, "change in the gap over 4 weeks"],
    ["13-week momentum", `${state.C13} pp`, `${state.C13_stock} pp the stock's own change, ${state.C13_norm} pp the average moving`],
    ["Stock", `${grouped(state.S_kb)} kb`, `five-year average ${grouped(state.N_kb)} kb`],
  ];
  return <div className="an-tiles">{items.map(([label, value, sub]) => <div key={label} className="an-tile">
    <div className="an-label">{label}</div><div className="an-value">{value}</div><div className="an-sub">{sub}</div>
  </div>)}</div>;
}

function EpisodeTable({ report }: { report: Report }) {
  const result = report.result;
  const state = report.target.state!;
  return <>
    <h2>How each episode compares</h2>
    <div className="an-scroll"><table className="an-table">
      <thead><tr><th>Episode (week ending)</th><th>Core or edge</th><th className="num">Season offset, days</th>
        {FEATURES.map((f) => <th key={f} className="num">{FEATURE_WORDS[f]}, pp</th>)}<th>What differs</th></tr></thead>
      <tbody>
        <tr className="an-now"><td><b>Now: {report.target.label}</b></td><td></td><td className="num">0</td>
          {FEATURES.map((f) => <td key={f} className="num"><b>{state[f]}</b></td>)}<td></td></tr>
        {result.episodes.map((e) => <tr key={e.week}>
          <td>{e.label}<br /><span className="an-sub">run {dayText(e.run.first)} to {dayText(e.run.last)}, {e.run.weeks}
            {e.run.weeks > 1 ? " weeks" : " week"} · {WORDS.reconstructed}</span><br />
            <span className="an-sub">shared input weeks with now: {e.shared_inputs.count} of {e.shared_inputs.checked}</span></td>
          <td>{e.core ? "core" : "edge"}</td>
          <td className="num">{e.season_offset_days > 0 ? `+${e.season_offset_days}` : e.season_offset_days}</td>
          {FEATURES.map((f) => <td key={f} className="num">{e.gaps[f].episode}<br />
            <span className="an-sub">apart {e.gaps[f].gap} (±{e.gaps[f].band})</span></td>)}
          <td><ul className="an-plain">{e.differences.map((line) => <li key={line}>{line}</li>)}</ul></td>
        </tr>)}
      </tbody>
    </table></div>
    {result.stability && <p className="an-note">Core, still found with every band x0.75:{" "}
      {result.episodes.filter((e) => e.core).map((e) => e.label).join(", ") || "none"}.
      {widened(report).map((wide) => ` With every band x${wide.factor} these enter: ${wide.entered_weeks.join(", ")
        || "none"}.`).join("")}</p>}
  </>;
}

const range = (low?: string, high?: string) => (low !== undefined && high !== undefined ? <><br />{low} to {high}</> : null);

function Followed({ report }: { report: Report }) {
  const result = report.result;
  const notHeld = HORIZONS.flatMap((h) => result.episodes.flatMap((e) => {
    const s = e.subsequent[h];
    return s.held ? [] : [`${e.label}, +${h} weeks (${dayText(s.week)}): ${s.reason}`];
  }));
  const references = (["level", "season"] as const).flatMap((key) => {
    const ref = report.references?.[key];
    return ref && ref.years.length ? [[key, ref] as const] : [];
  });
  if (!result.episodes.length && !references.length) return null;
  return <>
    <h2>What followed, in numbers</h2>
    <div className="an-scroll"><table className="an-table">
      <thead><tr><th>What followed then (change in the gap from week 0, pp)</th>
        {HORIZONS.map((h) => <th key={h} className="num">+{h} wk</th>)}</tr></thead>
      <tbody>
        {result.episodes.map((e) => <tr key={e.week}><td>{e.label}</td>{HORIZONS.map((h) => {
          const s = e.subsequent[h];
          return <td key={h} className="num" title={s.held ? undefined : s.reason}>{s.held ? s.gap_change : WORDS.notHeld}</td>;
        })}</tr>)}
        {result.summary && <tr><td><b>Episodes: median (range)</b></td>{HORIZONS.map((h) => {
          const s = result.summary![h];
          return <td key={h} className="num">{s.median === undefined ? WORDS.notHeld
            : <><b>{s.median}</b>{range(s.min, s.max)}</>}</td>;
        })}</tr>}
        {references.map(([key, ref]) => <tr key={key}>
          <td>{key === "level" ? "Same level gap, any direction" : "Every year at this season"} (n {ref.years.length}):
            {" "}median (range)</td>
          {HORIZONS.map((h) => <td key={h} className="num">{ref.horizons[h].median ?? WORDS.notHeld}
            {range(ref.horizons[h].min, ref.horizons[h].max)}</td>)}</tr>)}
      </tbody>
    </table></div>
    {notHeld.length > 0 && <><p className="an-note">Not held, never filled in:</p>
      <ul className="an-plain">{notHeld.map((line) => <li key={line}>{line}</li>)}</ul></>}
  </>;
}

/** Qualifying weeks and the runs set aside (design 7.4: always shown). */
function Matched({ report }: { report: Report }) {
  const result = report.result;
  return <p className="an-note">{result.qualifying_weeks ?? 0} qualifying weeks within every band, from {report.pool.count}
    {" "}years at this season ({report.pool.eligible_weeks} weeks compared). {result.set_aside.length
    ? `Set aside because a closer run lies within ${report.parameters.separation_weeks} weeks: ${result.set_aside
      .map((item) => `${item.label} (beside ${dayText(item.overlaps)})`).join(", ")}.` : "No run was set aside."}</p>;
}

function CrossCheck({ report }: { report: Report }) {
  const cross = report.cross_check!;
  const approaches = [["band", "A. Band rule, of record", null], ["distance", "B. Standardised distance", cross.distance],
    ["path", "C. Path", cross.path]] as const;
  const cell = (row: (typeof cross.agreement)[number], name: "band" | "distance" | "path") =>
    row[name] === null ? <span className="an-sub">{WORDS.unavailable}</span>
      : row[name] ? row.weeks[name] : <span className="an-sub">·</span>;
  return <>
    <h2>Cross-check: which years each approach finds</h2>
    {approaches.map(([name, words, approach]) => approach && !approach.available
      ? <p key={name} className="an-flag">{words} is {WORDS.unavailable}: {approach.reason}. The band result of record
        and the other comparisons stand.</p> : null)}
    {cross.agreement.length === 0 ? <p className="an-note">No approach found an episode.</p>
      : <div className="an-scroll"><table className="an-table">
        <thead><tr>{approaches.map(([name, words, approach]) => <th key={name}>{words}{approach && !approach.available
          ? ` (${WORDS.unavailable})` : ` (${cross.agreement.filter((row) => row[name]).length})`}</th>)}</tr></thead>
        <tbody>{cross.agreement.map((row) => <tr key={row.season_year}>
          <td>{cell(row, "band")}</td><td>{cell(row, "distance")}</td><td>{cell(row, "path")}</td></tr>)}</tbody>
      </table></div>}
    <p className="an-note">One row per season; each cell is the week that approach kept for that season. B keeps at most
      {" "}{report.parameters.cross_check.distance_k} episodes within {report.parameters.cross_check.distance_cap} typical
      deviations; C keeps paths within {report.parameters.cross_check.path_cap_pp} pp root mean square over
      {" "}{report.parameters.cross_check.path_weeks} weeks. Neither changes the band result of record.</p>
  </>;
}

function Lanes({ report }: { report: Report }) {
  const held = report.lanes.held_at_time;
  return <>
    <h2>Time lanes and provenance</h2>
    <dl className="an-lanes">
      <dt>Now, week ending {report.target.label}</dt>
      <dd>{held ? <><span className="an-tag an-held">{WORDS.heldAtTime}</span> first held here at {held.held_at} as
        {" "}{grouped(held.first_value_kb)} kb{held.revised ? `; the history now holds ${held.value_now_kb === null
          ? "no value" : `${grouped(held.value_now_kb)} kb`}: revised after it was first held` : "; unchanged since"}.</>
        : <><span className="an-tag">{WORDS.reconstructed}</span> no first-held value near its release is recorded here.</>}</dd>
      <dt>Every past state and what followed</dt>
      <dd><span className="an-tag">{WORDS.reconstructed}</span> {report.lanes.reconstruction}</dd>
    </dl>
    <ul className="an-plain">{report.lanes.lines.map((line) => <li key={line}>{line}</li>)}</ul>
    <details className="an-details"><summary>The report's own words</summary>
      <ul className="an-plain">{report.lines.map((line, i) => <li key={i}>{line}</li>)}</ul></details>
    <p className="an-note">Method {report.method}; {report.data.vintage}; long history {report.data.long_id.slice(0, 12)};
      target week {report.target.week}.</p>
  </>;
}

function Stored({ view, report, reread, onReread }: { view: AnaloguesView; report: Report; reread: Reread | null;
  onReread: (reread: Reread) => void }) {
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<StoreResult | null>(null);
  const sending = useRef(false);  // one request per click, even for two clicks in one task
  const stored = reread ? reread.stored : view.stored;
  const problem = reread ? reread.stored_problem : view.stored_problem;
  const save = async () => {
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    try {
      const answer = await storeReport(report.target.week);
      setSaved(answer);
      if (answer.state === "created" || answer.state === "reused" || answer.state === "unconfirmed") {
        const again = await fetchAnalogues(report.target.week);  // the shown week, whatever the page's default
        if (again.state === "ready" && again.data.state === "ready" && again.data.report) {
          onReread({ base: view, stored: again.data.stored, stored_problem: again.data.stored_problem,
            newer: JSON.stringify(again.data.report) !== JSON.stringify(report), failed: null });
        } else {
          onReread({ base: view, stored: view.stored, stored_problem: view.stored_problem, newer: false,
            failed: `${WORDS.reread}: ${again.state === "ready" ? again.data.problem : again.state === "loading"
              ? "no answer" : again.message}` });
        }
      }
    } finally {
      sending.current = false;
      setBusy(false);
    }
  };
  const done = saved?.state === "created" || saved?.state === "reused";
  return <section className="an-stored" aria-labelledby="an-stored-title">
    <h2 id="an-stored-title">Stored reports for this week</h2>
    <p className="an-note">{WORDS.saveNote}</p>
    <button type="button" className="an-button" onClick={save} disabled={busy}>{busy ? WORDS.saving : WORDS.save}</button>
    <p className={saved ? (done ? "an-done" : "an-problem") : "an-status"} role="status" aria-live="polite">
      {saved ? saveWords(saved) : ""}</p>
    {reread?.failed && <p className="an-problem">{reread.failed}</p>}
    {reread?.newer && <p className="an-flag">{WORDS.newerReport}</p>}
    {stored === null ? <><p className="an-flag">{WORDS.storedWithheld}</p><p className="an-problem">{problem}</p></>
      : stored.length === 0 ? <p className="an-note">{WORDS.storedNone}</p>
        : <ol className="an-records">{stored.map((item) => <StoredRow key={item.record_id} item={item} />)}</ol>}
  </section>;
}

function StoredRow({ item }: { item: StoredItem }) {
  const earlier = item.standing === "earlier";
  return <li className={earlier ? "an-earlier" : undefined}>
    <span className={`an-tag ${earlier ? "" : "an-current"}`}>{earlier ? WORDS.earlier : WORDS.current}</span>{" "}
    record {item.record_id.slice(0, 12)}, computed {item.computed_at}
    {earlier && <> · differs: {item.differs.map((name) => DIFFER_WORDS[name]).join(", ")}. {WORDS.earlierNote}</>}
    <p className="an-sub">{item.report.result.words} ({item.report.data.label})</p>
  </li>;
}
