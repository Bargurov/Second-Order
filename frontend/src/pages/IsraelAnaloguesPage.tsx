import { useEffect, useState } from "react";
import { type Loaded, useLoad } from "../api";
import { shortMonth } from "../israel";
import { Link, navigate, useLocation } from "../router";
import { CREDIT_BEFORE, CREDIT_INFO, CREDIT_LICENCE, CREDIT_MIDDLE, monthWords } from "../release";
import {
  type Annual, type Comparison, type Episode, type Era, type Horizon,
  formatChange as change, readComparison, replayMonths,
} from "../israelAnalogues";
import "../israelAnalogues.css";

const title = "Israel inflation analogues";
const horizons = ["3", "6", "12"] as const;
const pp = (n: number) => change(n, "pp", 2);
const median = (s: Annual) => change(s.median, "%", Number.isInteger(s.median * 10) ? 1 : 2);
const months = (list: string[] | null) =>
  list === null ? "Unavailable" : list.map(shortMonth).join(", ") || "None";
const span = (s: Annual) => change(s.low) + " to " + change(s.high);

async function load(month: string, signal: AbortSignal): Promise<Loaded<Comparison>> {
  try {
    if (month && !/^\d{4}-(0[1-9]|1[012])$/.test(month))
      return { state: "missing", message: "Use a calendar month in YYYY-MM format." };
    const response = await fetch("/api/israel/analogues" + (month ? "?month=" + month : ""), { signal });
    if (!response.ok) return { state: "error", message: "The local server returned HTTP " + response.status + "." };
    const data = readComparison(await response.json());
    if (data.state === "unavailable") return { state: "missing", message: data.message };
    if (month && month !== data.target.month) throw new Error();
    return { state: "ready", data };
  } catch {
    return { state: "error", message: "The CPI comparison could not be read." };
  }
}

export function IsraelAnaloguesPage() {
  const { search } = useLocation();
  const month = new URLSearchParams(search).get("month") || "";
  const [loaded, retry] = useLoad(signal => load(month, signal), month);
  useEffect(() => { document.title = title + " · Second Order"; }, []);
  const data = loaded.state === "ready" ? loaded.data : null;
  return <div className="ia" data-testid="israel-analogues">
    <header>
      <div>
        <Link to="/israel">← Israel overview</Link>
        <h1>{title}</h1>
      </div>
      {data && <label>Compare month
        <select value={data.target.month} onChange={e => navigate("/israel/analogues" +
          (e.target.value === data.latest ? "" : "?month=" + e.target.value))}>
          {replayMonths(data.latest).map(m =>
            <option key={m} value={m}>{monthWords(m)}{m === data.latest ? " · latest" : ""}</option>)}
        </select>
      </label>}
    </header>
    <p className="ia-lede">When did annual inflation look similar, and how far did consumer prices move afterward?</p>
    {loaded.state === "loading" ? <p role="status">Checking local CPI history…</p> :
      loaded.state === "ready" ? <Report key={loaded.data.target.month} data={loaded.data} /> :
        <section role="alert"><h2>Comparison unavailable</h2><p>{loaded.message}</p>
          <button onClick={retry}>Try again</button>
          {month && <Link to="/israel/analogues">Return to latest</Link>}
        </section>}
  </div>;
}

function Report({ data }: { data: Comparison }) {
  const { target, primary, sensitivity, bands, credit } = data;
  return <>
    <p className="ia-tag">Exploratory reconstruction · CBS 120010 · Latest retrieval {data.retrieved.slice(0, 10)}</p>
    <div className="ia-strip">
      <div><span>Annual inflation</span><strong>{change(target.headline)}</strong>
        {shortMonth(target.month)} · within ±{bands.H.toFixed(1)} pp</div>
      <div><span>Change in annual rate</span><strong>{change(target.momentum, "pp")}</strong>
        Over three months · within ±{bands.M.toFixed(1)} pp</div>
      <div><span>Separate episodes</span><strong>{primary.verdict === "history_too_short" ? "—" : primary.episodes.length}</strong>
        {primary.qualified} of {primary.eligible} months matched</div>
      <div><span>Median price change · +12m</span><strong>{primary.summary ? median(primary.summary) : "—"}</strong>
        {primary.summary ? "Range " + span(primary.summary) : "Insufficient separate history"}</div>
    </div>
    <details>
      <summary>What moved the annual rate?</summary>
      <p>The last three months added {pp(target.entering)}. Replacing the same three months a year earlier
        accounted for {pp(target.leaving)}. Rounding in the two CBS annual figures accounts for {pp(target.rounding)}.
        One percentage point is abbreviated as pp.</p>
    </details>
    <p className="ia-note">The comparison uses the history available in the local archive today.
      It cannot establish what analysts saw at the time or what comes next.</p>
    <EraView era={primary} target={target} />
    <section>
      <h2>How much does the starting year matter?</h2>
      <p>The second comparison starts in January 2003, when the 1–3% inflation target was in place.
        It keeps the original matching bands.</p>
      {sensitivity ? <>
        <p className="ia-callout">{verdict(sensitivity)} {sensitivity.summary &&
          <>The 12-month median was <b>{median(sensitivity.summary)}</b>, with a range of {span(sensitivity.summary)}.</>}</p>
        <details><summary>Inspect the comparison from 2003</summary>
          <EraView era={sensitivity} target={target} />
        </details>
      </> : <p>April 2004 is the first month with a complete comparison state in this period.</p>}
    </section>
    <section>
      <h2>Method and sources</h2>
      <p>January 1999 marks the change to a rent-based measure of owner-occupied housing.
        April 2000 is the first month with the required 15 months of prior data.
        The latest candidate ends a full year before the selected month.</p>
      <p>For each measure the draft uses half its population standard deviation through the selected month,
        rounded to the nearest 0.1 pp, with a 0.1 pp minimum. All calendar months can match.
        Switching months recalculates these bands and the comparison. No method is frozen.</p>
      <p>Months that qualify within two months of each other form a run. Its closest month represents the run.
        Closeness is the larger of the two differences relative to its band. The closest representative
        wins any overlap, with ties going to the earlier month. Summaries require five separate episodes
        and room in the full history for at least ten.</p>
      <p>Israel Central Bureau of Statistics · General Consumer Price Index.
        The annual changes are CBS figures. Shorter changes and rate decompositions use linked index levels.
        The series may include revisions.</p>
      {data.printing.checked > 0 && <p>{data.printing.agree} of {data.printing.checked} retained monthly printings
        agree with this archive.{data.printing.differences.length > 0 &&
          <> Differences appear in {months(data.printing.differences)}.</>}</p>}
      <p>Index month {monthWords(target.month)} · {data.published
        ? "Released " + data.published.replace("T", " ")
        : "Release time unverified. The comparison uses the following month."} · Base chain v{data.chain}</p>
      <p dir="rtl" lang="he">{CREDIT_BEFORE(credit.product, credit.date)}
        <a href={credit.info}>{CREDIT_INFO}</a>{CREDIT_MIDDLE}<a href={credit.licence}>{CREDIT_LICENCE}</a>.</p>
      <details><summary>Reconstruction identifiers</summary>
        <p>Draft method <code>{data.method}</code></p><p>Inputs <code>{data.inputs}</code></p>
      </details>
    </section>
  </>;
}

function verdict(era: Era) {
  const n = era.episodes.length;
  switch (era.verdict) {
    case "analogue_set": return n + " separate episodes qualified.";
    case "isolated_parallels": return n + (n === 1 ? " isolated parallel." : " isolated parallels.") +
      " Fewer than five remain, so the median is withheld.";
    case "history_too_short": return "History is too short for a set. Fewer than ten separate years fit.";
    case "no_match": return "No earlier month met both conditions.";
  }
}

function EraView({ era, target }: { era: Era; target: Comparison["target"] }) {
  const [selected, choose] = useState(0);
  const episode = era.episodes[selected];
  const { summary, references, checks } = era;
  return <section>
    <h2>What followed the matches since {era.first.slice(0, 4)}?</h2>
    <p>{verdict(era)} Start months are at least a year apart. Each change measures cumulative price movement
      from that month.</p>
    {episode && <>
      <div className="ia-table">
        <table>
          <caption>Select a month to inspect its path and seasonal comparisons.</caption>
          <thead><tr><th>Episode</th><th>Annual CPI</th><th>3m shift</th>
            {horizons.map(h => <th key={h}>+{h}m</th>)}</tr></thead>
          <tbody>{era.episodes.map((row, i) => <tr key={row.month} className={i === selected ? "ia-active" : ""}>
            <th scope="row"><button aria-pressed={i === selected} onClick={() => choose(i)}>{shortMonth(row.month)}</button></th>
            <td>{change(row.headline)}</td><td>{change(row.momentum, "pp")}</td>
            {horizons.map(h => <td key={h}>{change(row.forward[h].change, "%", h === "12" ? 1 : 2)}</td>)}
          </tr>)}</tbody>
        </table>
      </div>
      {summary && references && <p className="ia-callout">Over 12 months the median change was <b>{median(summary)}</b>.
        Across all {references.all.n} eligible months, including overlapping years, it was <b>{median(references.all)}</b>.
        {references.level ? <> Matching only the annual rate gave <b>{median(references.level)}</b> across {references.level.n} episodes.</>
          : <> Matching only the annual rate left too few episodes for a median.</>}</p>}
      <EpisodeView key={episode.month} episode={episode} target={target} />
    </>}
    <details><summary>How the {era.eligible} eligible months were screened</summary>
      <p>At most {era.pool} start months fit a year apart. There are {era.blocks} complete blocks of 12 consecutive
        eligible months. {era.qualified} months met both conditions.</p>
      {era.aside.length > 0 && <p>Set aside for overlap with a closer match — {era.aside.map(a =>
        shortMonth(a.month) + " with " + shortMonth(a.overlaps)).join(" · ")}.</p>}
      <p>Runs retained with bands 25% narrower — {months(checks.core)}.</p>
      <p>Additional runs with bands 25% wider — {checks.wider.join(", ") || "None"}.</p>
      <p>Nearest eight within 0.75 standardised distance — {months(checks.distance)}.</p>
      <p>Similar 12-month paths of annual inflation — {months(checks.path)}.
        The root mean square difference must fit the annual rate band. {checks.skipped} paths crossed the era boundary.</p>
    </details>
  </section>;
}

function EpisodeView({ episode, target }: { episode: Episode; target: Comparison["target"] }) {
  return <div className="ia-inspect" aria-live="polite">
    <h3>{monthWords(episode.month)} in detail</h3>
    <div className="ia-figures">
      <figure>
        <figcaption>Annual inflation · context</figcaption>
        <div className="ia-legend"><span>{shortMonth(episode.month)}</span><span>{shortMonth(target.month)}</span></div>
        <RatePath episode={episode} target={target} />
        <p>The dashed line ends at the selected month. Month 0 aligns the two starting points.</p>
        {(episode.path[0] === null || target.path[0] === null) &&
          <p>The earlier part of this path falls outside the comparison period.</p>}
      </figure>
      <figure>
        <figcaption>Prices after the same calendar month</figcaption>
        <div className="ia-legend ia-season"><span>{shortMonth(episode.month)}</span><span>Other years</span></div>
        <SeasonDots h={3} cell={episode.forward["3"]} />
        <SeasonDots h={6} cell={episode.forward["6"]} />
        <p>Each dot is one year with a complete horizon. The two rows use separate scales.</p>
      </figure>
    </div>
    <details><summary>See each year’s price changes</summary>
      {(["3", "6"] as const).map(h => <div key={h}>
        <h4>+{h} months after {shortMonth(episode.month).split(" ")[0]}</h4>
        <div className="ia-years">{episode.forward[h].season?.map(r =>
          <span key={r.month}>{r.month.slice(0, 4)} <b>{change(r.change, "%", 2)}</b></span>)}</div>
      </div>)}
    </details>
    <details><summary>Why this month matched and what moved the annual rate</summary>
      <p>{episode.binding === "H" ? "Annual inflation" : "The three-month shift"} used the larger share of its band.
        Shared inputs with the selected month — {months(episode.shared)}.</p>
      <p>Over the prior quarter, entering months accounted for {pp(episode.entering)}, leaving months for {pp(episode.leaving)}
        and rounding for {pp(episode.rounding)}.</p>
      <p>The annual rate at each horizon combines price changes already in the window at month 0 with changes
        since then. The two contributions and rounding are in percentage points.</p>
      <table className="ia-context">
        <thead><tr><th>Month</th><th>Carried</th><th>New</th><th>Rounding</th><th>Rate</th></tr></thead>
        <tbody>{horizons.map(h => {
          const cell = episode.forward[h];
          return <tr key={h}><th>+{h}</th>
            {[cell.scheduled, cell.new, cell.rounding].map((v, i) => <td key={i}>{v.toFixed(2)}</td>)}
            <td>{change(cell.rate)}</td></tr>;
        })}</tbody>
      </table>
    </details>
  </div>;
}

function RatePath({ episode, target }: { episode: Episode; target: Comparison["target"] }) {
  const values = [...episode.path, ...target.path].filter((v): v is number => v !== null);
  const low = Math.min(0, Math.floor(Math.min(...values)));
  const high = Math.max(1, Math.ceil(Math.max(...values)));
  const x = (i: number) => 42 + i * 13;
  const y = (v: number) => 145 - (v - low) * 127 / (high - low);
  return <svg viewBox="0 0 375 178" role="img"
    aria-label={"Annual inflation paths around " + monthWords(episode.month) + " and " + monthWords(target.month)}>
    {Array.from(new Set([low, 0, high])).map(v => <g key={v}>
      <line x1={x(0)} x2={x(24)} y1={y(v)} y2={y(v)} stroke="var(--rule)" />
      <text x={34} y={y(v) + 4} textAnchor="end">{v}%</text>
    </g>)}
    <line x1={x(12)} x2={x(12)} y1="10" y2="150" stroke="var(--rule-strong)" />
    {[0, 6, 12, 18, 24].map(i =>
      <text key={i} x={x(i)} y="169" textAnchor="middle">{i > 12 ? "+" : ""}{i - 12}m</text>)}
    {[episode, target].map((row, j) => <g key={row.month} stroke={j ? "var(--stamp)" : "var(--accent)"}>
      <polyline points={row.path.map((v, i) => v === null ? "" : x(i) + "," + y(v)).join(" ")}
        fill="none" strokeDasharray={j ? "5 4" : undefined} strokeWidth="2.5" strokeLinejoin="round" />
      <circle cx={x(12)} cy={y(row.headline)} r={3.6} strokeWidth="2" fill="var(--paper-raised)" />
    </g>)}
  </svg>;
}

function SeasonDots({ cell, h }: { cell: Horizon; h: number }) {
  const years = cell.season || [];
  const values = years.map(y => y.change).concat(cell.change);
  const low = Math.floor(Math.min(0, ...values));
  const high = Math.ceil(Math.max(1, ...values));
  const at = (v: number) => ((v - low) / (high - low)) * 100 + "%";
  return <div className="ia-dots">
    <span>+{h} months <b>{change(cell.change, "%", 2)}</b></span>
    <div className="ia-axis" role="img" aria-label={years.length + " other years, scale " + low + "% to " + high + "%"}>
      <i style={{ left: at(0) }} />
      {years.map(y => <span key={y.month} style={{ left: at(y.change) }} title={shortMonth(y.month) + " · " + change(y.change, "%", 2)} />)}
      <b style={{ left: at(cell.change) }} />
    </div>
    <div className="ia-ends"><span>{low}%</span><span>{high}%</span></div>
  </div>;
}
