import { useEffect, useState } from "react";
import { useLoad } from "../api";
import { Skeleton } from "../components/Chrome";
import { fetchDataOverview, seriesPath, type Family, type Overview, type OverviewSeries } from "../dataHub";
import { plural, retrievedCell, retrievedMeta, showPeriod, showTime } from "../dataHubShow";
import { overviewWords, useClassStamp } from "../dataHubText";
import { Link } from "../router";
import "../dataHub.css";

const humanize = (state: string): string => {
  const text = state.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
};
const BADGE: Record<string, string> = { not_offered: "Not offered", never_stored: "Never stored",
  held_not_charted: "Held, not charted" };
const stateClass = (state: string): string => (state === "current" ? "ok"
  : state === "refresh_due" || state === "terms_changed" ? "due"
    : state === "refused" || state === "never_stored" || state === "last_request_failed" ? "s-refused" : "never");

/** A day for a card's second line: the year is left off when it is the year the page was read. */
const shortDay = (value: string, year: string): string => {
  const day = showTime(value).split(",")[0];
  return day.endsWith(` ${year}`) ? day.slice(0, -(year.length + 1)) : day;
};

const filters = {
  All: (_row: OverviewSeries) => true,
  Missing: ({ quality: q }: OverviewSeries) => !!q && (!q.last_value || q.missing > 0),
  Stale: ({ quality: q }: OverviewSeries) => q?.stale === true,
  Revised: ({ quality: q }: OverviewSeries) => !!q?.revised,
  Unchecked: ({ quality: q }: OverviewSeries) => !q,
};
type Filter = keyof typeof filters;

function Checks({ row }: { row: OverviewSeries }) {
  const q = row.quality;
  if (!q) return null;
  const facts = [
    !q.last_value && "No usable value",
    q.missing > 0 && `${q.missing} missing · latest ${q.latest_missing}`,
    q.stale && `Stale · last value ${q.last_value} · ${q.limit_days}-day limit`,
    q.revised > 0 && `${q.revised} revised · latest ${q.latest_revised}`,
  ].filter(Boolean);
  return facts.length ? <span className="dh-check">{facts.join(" / ")}</span> : null;
}

function Row({ row, restricted, year }: { row: OverviewSeries; restricted: boolean; year: string }) {
  const words = overviewWords(row.state, row.sentence);
  const meta = [row.source_id, row.last ? `through ${shortDay(row.last, year)}` : null,
    retrievedMeta(row.state, row.newest_retrieved_at ? shortDay(row.newest_retrieved_at, year) : null)].filter(Boolean).join(" · ");
  return (
    <tr data-series={row.hub_id} data-state={row.state}>
      <td className="dh-name">{restricted && row.vintages === 0
        ? row.label : <Link to={seriesPath(row.hub_id)}>{row.label}</Link>}<Checks row={row} /></td>
      <td className="dh-id wide">{row.source_id}</td>
      <td className="num wide">{row.last ? showPeriod(row.last) : "—"}</td>
      <td className="num wide">{retrievedCell(row.state, row.newest_retrieved_at)}</td>
      <td className="num wide">{row.vintages}</td>
      <td className="dh-state"><span className={`dh-badge ${stateClass(row.state)}`}>{BADGE[row.state] ?? humanize(row.state)}</span>
        <span className="dh-sentence">{words}</span></td>
      <td className="dh-meta" aria-hidden="true">{meta}</td>
    </tr>
  );
}

function FamilyBlock({ family, year }: { family: Family; year: string }) {
  const restricted = family.restriction !== null;
  return (
    <section className="dh-family" data-family={family.id} aria-labelledby={`dh-fam-${family.id}`}>
      <div className="dh-famhead">
        <h2 id={`dh-fam-${family.id}`}>{family.title}</h2>
        {restricted
          ? <span className="dh-stamp restricted">{useClassStamp("Restricted")}</span>
          : family.use_classes.map((u) => <span key={u.class} className={`dh-stamp ${u.class}`} title={u.basis}>{useClassStamp(u.class)}</span>)}
        <span className="dh-small">{plural(family.series.length, "series", "series")}</span>
      </div>
      {family.restriction !== null && <p className="dh-fault" data-restriction="family">{family.restriction}</p>}
      {family.problem !== null && <p className="dh-fault" data-problem="family">{family.problem}</p>}
      {family.desk_family_note !== null && <p className="dh-fault" data-desk-note="family">{family.desk_family_note}</p>}
      <table className="dh-table dh-overview">
        <thead><tr><th scope="col">Series</th><th scope="col">Id</th><th scope="col" className="num">Through</th>
          <th scope="col" className="num">Retrieved</th><th scope="col" className="num dh-vint">Vintages</th>
          <th scope="col">State</th></tr></thead>
        <tbody>{family.series.map((row) => <Row key={row.hub_id} row={row} restricted={restricted} year={year} />)}</tbody>
      </table>
    </section>
  );
}

function Hub({ view }: { view: Overview }) {
  const [filter, setFilter] = useState<Filter>("All");
  const rows = view.families.flatMap((f) => f.series);
  const families = view.families.map(f => ({ ...f, series: f.series.filter(filters[filter]) }))
    .filter(f => f.series.length > 0);
  const newest = rows.map((r) => r.newest_retrieved_at).filter((t): t is string => t !== null).sort().pop() ?? null;
  return (
    <article className="dh-page" data-page="data">
      <header>
        <p className="kicker">Data · every figure the site holds</p>
        <h1>Data</h1>
        <p className="dh-lede">Every figure the site holds: where it came from, how fresh it is, what is missing and why,
          and where it is used.</p>
        <p className="dh-facts"><b>{rows.length} series</b> in {plural(view.families.length, "family", "families")}, read from this machine's
          files at {showTime(view.read_at)} · {newest ? <>newest retrieval <b>{showTime(newest)}</b></> : "nothing retrieved yet"}{" "}
          · nothing on this page requests anything.</p>
      </header>
      {view.problems.length > 0 && (
        <div className="dh-fault" data-problems="catalog"><ul className="dh-plain">{view.problems.map((p) => <li key={p}>{p}</li>)}</ul></div>)}
      {rows.length > 0 && <section aria-label="Data quality">
        <h2>Data quality</h2>
        <div className="dh-filters" role="group" aria-label="Filter series by check">
          {(Object.keys(filters) as Filter[]).map(key =>
            <button key={key} data-quality={key} aria-pressed={filter === key} onClick={() => setFilter(key)}>
              {key} <b>{rows.filter(filters[key]).length}</b>
            </button>)}
        </div>
        <p className="dh-note">Counts are series and can overlap. Open a series to inspect its records and refresh options.</p>
        <details className="dh-group"><summary>How these checks work</summary>
          <ul className="dh-plain">
            <li>Missing means no usable local value or a gap in the latest file covering a period.
              Checks stop at the last listed period and skip known closures.</li>
            <li>Stale means the last usable period exceeds the series’ age limit. Refresh due tracks request age separately.</li>
            <li>Revised means comparable local records show different numbers for the same period.
              The date shown is the latest affected period. Publication times may be unknown.</li>
            <li>Unchecked includes restricted or unverifiable series. Checks use verified records under current terms.</li>
          </ul>
        </details>
        <p className="dh-small" role="status">{filter !== "All" &&
          `Showing ${rows.filter(filters[filter]).length} of ${rows.length} series`}</p>
      </section>}
      {families.map((f) => <FamilyBlock key={f.id} family={f} year={view.read_at.slice(0, 4)} />)}
    </article>
  );
}

/** The Data Hub overview (/data): one family per source, one row per series. Routed in a later task. */
export default function DataHubPage() {
  const [loaded] = useLoad(fetchDataOverview, "data-overview");
  useEffect(() => { document.title = "Data · Second Order"; }, []);
  if (loaded.state === "loading") return <Skeleton />;
  if (loaded.state !== "ready") {
    return (
      <section className="state-panel" role="alert">
        <p className="kicker">Data</p>
        <h1>The Data page could not be read</h1>
        <p>{loaded.message}</p>
      </section>
    );
  }
  return <Hub view={loaded.data} />;
}
