import { useEffect, useState } from "react";
import { useLoad } from "../api";
import { Skeleton } from "../components/Chrome";
import { formatDay, formatUtc, shortHash } from "../format";
import { Link, navigate, useLocation } from "../router";
import {
  fetchBalance, names, waterfall, windowNotice,
  type BalancePage, type Check, type Vintage, type WindowInfo,
} from "../physicalBalance";
import "../physicalBalance.css";

const url = "/fuels/balance";
const link = (week: string, first = false) => url + "?week=" + week + (first ? "&vintage=first_held" : "");
const number = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 3 }).replace("-", "−");
const signed = (n: number) => (n > 0 ? "+" : "") + number(n);
const percentage = (n: number) => (n * 100).toFixed(1).replace("-", "−") + "%";
const errorText: Record<string, string> = {
  monthly_not_held: "Monthly observations are unavailable", too_few_years: "Fewer than four comparable years",
  period_withheld: "A required week is unavailable", does_not_close: "The balance exceeds the rounding bound",
  not_held: "An observation is missing", not_verified: "The series failed verification",
  not_in_vintage: "This retrieval lacks the series", schedule_unknown: "No covered release date",
  zero_start: "The starting difference is zero", null: "No published value",
  equals_norm: "The change equals its seasonal average", within_rounding: "The difference is within rounding",
  rounding_only: "Only the rounding gap differs", no_term_in_direction: "No term moves with the difference",
};

export function PhysicalBalancePage() {
  const q = new URLSearchParams(useLocation().search);
  const week = q.get("week");
  useEffect(() => { document.title = "U.S. distillate balance · Second Order"; }, []);
  return <BalanceRequest key={week ?? "latest"} week={week} first={q.get("vintage") === "first_held"} />;
}

function BalanceRequest({ week, first }: { week: string | null; first: boolean }) {
  const [loaded, retry] = useLoad(signal => fetchBalance(week, signal), "balance-" + week);
  if (loaded.state === "loading") return <Skeleton />;
  if (loaded.state !== "ready") return <section className="state-panel pb" role="alert">
    <h1>U.S. distillate balance</h1><p>{loaded.message}</p>
    <button type="button" onClick={retry}>Retry</button> <Link to={url}>Latest week</Link>
  </section>;
  const p = loaded.data;
  const v = first ? p.first_held : p.later;
  const single = p.first_held?.vintage === p.later?.vintage;
  return <article className="pb">
    <nav className="pb-nav" aria-label="Fuel research">
      <Link to="/fuels#weekly">← Weekly fuels</Link>
      <Link to="/events/mechanisms/distillate">Latest event map →</Link>
      <Link to="/companies/exposure?company=valero">Valero exposure →</Link>
    </nav>
    {p.synthetic && <p className="pb-warning">SYNTHETIC · Example data only</p>}
    <header className="pb-head">
      <div><p className="kicker">Physical balance · U.S. Energy Information Administration</p>
        <h1>U.S. distillate fuel oil</h1></div>
      {p.week && <label>Week ending
        <select value={p.week} onChange={event => navigate(link(event.target.value, first))}>
          {!p.weeks.includes(p.week) && <option value={p.week}>{formatDay(p.week)} · unavailable</option>}
          {p.weeks.map((d, i) => <option key={d} value={d}>{formatDay(d)}{!i && p.state === "selected" ? " · latest" : ""}</option>)}
        </select></label>}
    </header>
    {v && p.week ? <>
      <div className="pb-stamp">
        {single ? <strong>One complete retrieval</strong> :
          <div className="pb-group" role="group" aria-label="Data vintage">
            <button aria-pressed={first} onClick={() => navigate(link(p.week!, true))}>First held</button>
            <button aria-pressed={!first} onClick={() => navigate(link(p.week!))}>Latest held</button>
          </div>}
        <span>{v.published ? "Published " + formatDay(v.published) : "Publication date unavailable"}</span>
        {v.checks.scheduled && <span>Scheduled release {formatUtc(v.checks.scheduled)}</span>}
        <span>Retrieved {formatUtc(v.retrieved_at)}</span>
      </div>
      {p.revisions.length > 0 && <aside className="pb-warning"><strong>Revised since first held</strong>
        <p>{formatUtc(p.first_held!.retrieved_at)} → {formatUtc(p.later!.retrieved_at)}</p>
        {p.revisions.map(r => <div key={r.role + r.week}>{names[r.role]} · {formatDay(r.week)} · {r.first ?? "null"} → {r.later ?? "null"} {r.role === "stocks" ? "kb" : "kb/d"}</div>)}
      </aside>}
      <Ledger key={v.vintage} v={v} />
      <Readings v={v} />
    </> : <p role="status" className="pb-warning"><strong>Balance withheld. </strong>{p.problem}</p>}
    <Sources p={p} v={v} />
  </article>;
}

function WindowNote({ w, expanded = false }: { w: WindowInfo; expanded?: boolean }) {
  return <div className="pb-window">
    {w.problem && <p className="pb-warning">{w.problem}</p>}
    <p><strong>{w.years.length} comparable {w.years.length === 1 ? "year" : "years"}</strong>
      {w.years.length > 0 && " · " + w.years.join(", ")}</p>
    {w.excluded.map(e => <p key={e.year}><strong>Excluded {e.year}. </strong>{e.reason}</p>)}
    {w.calendar_flags.map(f => <p className="pb-warning" key={f.week}>{windowNotice(f)} Weights are unchanged.</p>)}
    {expanded && w.matches.map((m, i) => <p className="pb-mono" key={w.years[i]}>{w.years[i]} · {m.join(" / ")}</p>)}
  </div>;
}

function Ledger({ v }: { v: Vintage }) {
  const [relative, change] = useState(v.season.week.stock_change !== null && v.balance.state === "computed" && v.balance.closes);
  const b = v.balance;
  const { week: w, four_week: four, stock_level_range: level } = v.season;
  if (b.state === "withheld") return <p role="status" className="pb-warning"><strong>Balance withheld. </strong>{b.problem}</p>;
  const c = w.stock_change;
  const delta = b.stock.change;
  const rows = b.terms.map((t, i) => ({
    label: names[t.role], note: t.class === "residual" ? "EIA residual" : t.class === "measured" ? "survey estimate" : t.class,
    amount: relative ? w.terms[i].deviation : t.contribution,
  }));
  rows.push({ label: "Reconciliation gap", note: "reported less implied", amount: relative ? w.closure_residual!.deviation : b.closure_residual });
  const { bars, zero } = waterfall(rows.map(t => t.amount));
  rows.push({ label: relative ? "Difference" : "Stock change", note: relative ? "from the norm" : "end less start", amount: relative ? c!.deviation : delta });
  return <>
    <section className="pb-lead" aria-label="Week at a glance">
      <div><div className="pb-tag">{delta < 0 ? "Stock draw" : delta > 0 ? "Stock build" : "Flat stocks"}</div>
        <strong>{signed(delta)} <small>kb</small></strong>
        <p>{number(b.stock.previous_level)} → {number(b.stock.level)} kb</p></div>
      <div><div className="pb-tag">Average weekly change</div>
        <strong>{c ? signed(c.average) : "—"} <small>kb</small></strong>
        <p>{c ? w.years.length + " years · " + w.years.join(", ") : "Insufficient history"}</p></div>
      <div><div className="pb-tag">Difference from average</div>
        <strong>{c ? signed(c.deviation) : "—"} <small>kb</small></strong>
        <p>{c ? "Change " + c.position + " the matched range" : "Comparison unavailable"}</p></div>
    </section>
    <section className="pb-sheet">
      <div className="pb-head"><h2>{relative ? "Difference from average" : "Weekly stock change"}</h2>
        {c && <div className="pb-group" role="group" aria-label="Waterfall values">
          <button aria-pressed={!relative} onClick={() => change(false)}>This week</button>
          <button aria-pressed={relative} onClick={() => change(true)}>Against average</button>
        </div>}
      </div>
      <p className="pb-small">{relative ? "Each bar compares a signed weekly contribution with its seasonal average." :
        "Each daily rate is multiplied by seven. Exports and product supplied enter with a minus sign."} All bars in thousand barrels (kb).</p>
      <div className="pb-chart" role="list" aria-label="Running total in thousand barrels">
        {rows.map(({ label, amount, note }, i) => <div className="pb-row" role="listitem" key={label}>
          <div><strong>{label}</strong><span>{note}</span></div>
          <div className="pb-rail" aria-hidden="true">
            <i className="pb-zero" style={{ left: zero + "%" }} />
            <i className={i === 3 ? "pb-residual" : i === 4 ? "pb-gap" : "pb-flow"} style={{ left: bars[i].start + "%", width: bars[i].width + "%" }} />
            {i < 4 && <i className="pb-join" style={{ left: bars[i].end + "%" }} />}
          </div>
          <b>{signed(amount)}</b>
        </div>)}
      </div>
      <p className={b.closes ? "pb-small" : "pb-warning"}><strong>{b.closes ? "Within rounding." : "Outside rounding. Checks withheld."}</strong>{" "}
        Flows imply {signed(b.implied_change)} kb. The gap is {signed(b.closure_residual)} kb against a ±{number(b.bound)} kb bound.</p>
      <p className="pb-caution"><strong>Product supplied is EIA’s residual.</strong> EIA calculates it from production, trade and stock change.
        It cannot distinguish fuel burned from barrels moving into distributors’ tanks. The arithmetic alone cannot establish why stocks changed.</p>
    </section>

    <section className="pb-section"><div className="pb-tag">Seasonal comparison</div>
      <h2>How unusual was the week?</h2>
      {c && <p>The stock change was <strong>{c.position}</strong> the range of {signed(c.low)} to {signed(c.high)} kb.</p>}
      <WindowNote w={w} />
      {w.closure_residual?.years_not_closing.map(year => <p key={year} className="pb-warning">
        The reference week {w.matches[w.years.indexOf(year)][0]} exceeds the rounding bound. Shares and readings are withheld.</p>)}
      <div className="pb-grid">
        {b.terms.map((t, i) => {
          const s = w.terms[i];
          return <div key={t.role}><h3>{names[t.role]}</h3>
            <b>{number(t.rate)} <small>kb/d</small></b>
            <p>{signed(t.contribution)} kb this week</p>
            {s && <>
              <p>Average {number(s.average)} kb/d</p>
              <p>{s.position} {number(s.low)}–{number(s.high)} kb/d</p>
              <p className="pb-diff">{signed(s.deviation)} kb <small>vs avg.</small></p>
              {s.standing && <p>{s.standing === "offsetting" ? "Offsets the difference" :
                percentage(s.share_of_difference!) + " share of the difference from the norm"}</p>}
            </>}
          </div>;
        })}
      </div>
      {w.shares && <p className="pb-small">{w.shares.withheld ? "Shares withheld. " + w.shares.withheld.words + "." :
        "Each share of the difference from the norm uses only terms moving in the same direction as the difference. Offsets and the reconciliation gap stay outside the denominator."}</p>}
      <details><summary>Matched weeks and stock levels</summary>
        <p>The nearest Friday to the same calendar date in each prior year is used. Every term uses the same years. The export undercount window runs from 29 Oct 2021 through 4 Mar 2022 under the project’s reading of EIA Appendix B, Note 6.</p>
        {w.matches.map(([matched], i) => <p key={matched} className="pb-mono">{formatDay(matched)}{c && " · " + signed(c.values[i]) + " kb"}</p>)}
        {level && <p>Stock levels use five years independently of the flow exclusions. {level.state === "computed"
          ? "The ending level was " + level.position + " the range of " + number(Number(level.low)) + " to " + number(Number(level.high)) + " kb."
          : level.problem}</p>}
      </details>
      {four.calendar_flags.map(f => <p className="pb-warning" key={f.week}>Trailing four weeks · {windowNotice(f)} Weights are unchanged.</p>)}
      <details><summary>Trailing four-week average rates</summary>
        <WindowNote w={four} expanded />
        {four.terms.map(t => <p key={t.role}><strong>{names[t.role]}</strong> · {number(t.average)} kb/d · {t.position} {number(t.low)}–{number(t.high)} kb/d</p>)}
      </details>
    </section>
  </>;
}

function checkName(c: Check) {
  const label = names[c.role];
  switch (c.kind) {
    case "monthly": return c.series + " below the weekly estimate";
    case "position": return label + " " + c.positions!.join(" or ") + " the range";
    case "four_week_position": return label + " over four weeks " + c.positions!.join(" or ") + " the range";
    case "share": return label + " below a one-third share of the difference from the norm";
    case "sign_next": return label + " deviation keeps its sign the following week";
    case "kept_later": return "Four weeks retain at least two thirds of the starting stock deviation";
    case "vs_average": return label + " offsets the stock deviation or equals its average";
    default: return label + (c.weakens_if === "same_direction" ? " continues in the same direction across four weeks" :
      " has a zero or negative cumulative rate deviation across four weeks");
  }
}

function checkResult(c: Check) {
  if (c.state === "waiting") return "Waiting · scheduled " + c.needs!.map(n => formatUtc(n.scheduled)).join(", ");
  if (c.state === "cannot_check") return "Cannot check · " + (errorText[c.reason!] ?? "Missing data") + (c.period ? " · " + c.period : "");
  const result = c.state === "weakens" ? "Weakens" : "Does not weaken";
  const value = typeof c.value !== "number" ? c.value ?? "offsetting" : ["kept_later", "share"].includes(c.kind)
    ? percentage(c.value) : signed(c.value) + " kb/d";
  return result + " · " + value;
}

function Readings({ v }: { v: Vintage }) {
  const r = v.checks;
  const applicable = r.readings.filter(item => item.state === "applicable");
  const later = v.season.later;
  const failures = [...new Set(applicable.flatMap(item => item.checks.filter(c =>
    c.reason === "does_not_close" && c.period).map(c => c.period!)))];
  if (v.balance.state === "withheld") return null;
  return <section className="pb-section">
    <div className="pb-tag">Possible interpretations · Unreviewed</div>
    <h2>What else could this pattern fit?</h2>
    <p className="pb-small">{r.author} · Prepared {formatDay(r.prepared_on)} · {r.mode ?? "Release schedule unavailable"}.
      Each check names a condition that would weaken the interpretation. Thresholds are assumptions.
      The checks use only this retrieval.</p>
    {r.reason && <p>{errorText[r.reason] ?? "Checks unavailable"}.</p>}
    {failures.map(day => <p key={day} className="pb-warning">
      Checks using <Link to={link(day)}>{formatDay(day)}</Link> are withheld. That week’s balance exceeds the rounding bound.
    </p>)}
    {r.direction && <p>The change was {r.direction === "draw" ? "below" : "above"} its seasonal average.
      {r.direction === "build" && " Only the two interpretations that apply in either direction are available."}</p>}
    {later.calendar_flags.map(f => <p key={f.week} className="pb-warning">Four-week follow-up · {windowNotice(f)} Weights are unchanged.</p>)}
    {applicable.map(item => <details key={item.id} className="pb-reading">
      <summary>{item.title}</summary>
      <p>{item.logic}</p><p><strong>Pattern to look for. </strong>{item.signature}</p>
      <ul>{item.checks.map((check, i) => <li key={i}><span>{checkName(check)}</span>
        <strong>{checkResult(check)}</strong></li>)}</ul>
      <p>{item.cannot_tell} <strong>Additional evidence</strong> · {item.outside}</p>
    </details>)}
    {applicable.length > 0 && <details><summary>Reference dates for follow-up checks</summary>
      <p>The starting week and three following weeks use the same reference years. A pending release can leave the full window unavailable.</p>
      <WindowNote w={later} expanded />
    </details>}
  </section>;
}

function Sources({ p, v }: { p: BalancePage; v: Vintage | null }) {
  return <footer className="pb-section">
    <details><summary>Coverage and limits</summary><ul>
      <li>EIA estimates exports to Canada and uses historical averages when current customs data are unavailable. The series does not flag individual weeks.</li>
      <li>Refinery utilization uses lagged monthly capacity. It sits outside the balance.</li>
      {p.missing.map(text => <li key={text}>{text}</li>)}</ul></details>
    <details><summary>Sources and retrieval records</summary>
      <p>U.S. Energy Information Administration · Weekly Petroleum Status Report. Local files only. Retrieval time records when the data were saved. It may differ from publication time.</p>
      {v?.release_date && <p>History file release {formatDay(v.release_date)}. This date applies only to the newest week in those files.</p>}
      {Object.entries(p.series).map(([key, series]) => <p key={key}>{names[key]} · {series} {v &&
        <><br />{v.attribution[key]}<br /><code>{v.sources[key]}</code></>}</p>)}
      <p>Definition <code>{p.definition_sha256}</code></p><p>Weekly sources <code>{p.sources_sha256}</code></p>
      {v && <><p>Readings <code>{v.checks.readings_sha256}</code></p>
        <p>{v.checks.engine_version} · {v.checks.season_version} · {p.view_version}</p></>}
    </details>
    {p.skipped.length > 0 && <details open={!v}><summary>Skipped series in retained files ({p.skipped.length})</summary>
      <p>These entries were excluded individually. A separate complete retrieval can still be used.</p>
      {p.skipped.map(s => <p key={s.snapshot_id + s.role}>{s.role ? names[s.role] : "Retrieval"} · {s.state.replaceAll("_", " ")} · <code>{shortHash(s.snapshot_id)}</code></p>)}
    </details>}
  </footer>;
}
