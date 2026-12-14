import { useEffect, useRef } from "react";
import { useLoad } from "../api";
import { ANALOGUES_SERIES } from "../analogues";
import { formatDay } from "../format";
import { REFRESH_COMMAND as COMMAND } from "../fuelsFreshness";
import { fetchFuelsWeekly, longDay, retrievedDay, weeklyLinePath, type WeeklySeries, type WeeklyView } from "../fuelsWeekly";
import { changeText, datesParts, DISTILLATE_NAME, KIND_LINE, KIND_TEXT, positionText, RANGE_NOTE, stockWord, tileRetrieved } from "../fuelsWeeklyText";
import { markFor, type EventLink, type TileMark } from "../fuelsEvent";
import type { RoundsGroup } from "../round";
import { roundStateShort } from "../roundText";
import { Link } from "../router";
import { Kind, SectionHead } from "./CopperBits";
import { CitedMark } from "./FuelsBits";
import "../fuelsWeekly.css";

const SPARK_WIDTH = 200;
const SPARK_HEIGHT = 36;
const HISTORY_ROWS = 8;
const RANGE_ROLES = ["gasoline_stocks", "distillate_stocks"];
const PART_ROLES = ["gross_inputs", "capacity", "crude_input", "finished_gasoline", "blending_components",
  "distillate_0_15", "distillate_15_500", "distillate_over_500"];
const UNIT_NAME: Record<string, string> = {
  percent: "% of operable capacity", kb_per_day: "thousand bbl/day", kb_per_calendar_day: "thousand bbl/calendar day",
  kb: "thousand bbl",
};
const TILE_UNIT: Record<string, string> = {
  percent: "% of capacity", kb_per_day: "thousand bbl/day", kb_per_calendar_day: "thousand bbl/calendar day",
  kb: "thousand bbl",
};
const METHOD: [string, string][] = [
  ["Three kinds of figure.", "A stock is a level at the end of the report week; its change is a build or a draw, a "
    + "direction only, not use and not demand. Inputs are averages per day over the week. Utilization is EIA's share: gross "
    + "inputs divided by the latest reported monthly operable capacity."],
  ["Utilization and capacity.", "Capacity comes from lagged monthly data, so a refinery that has closed can still "
    + "count; EIA notes this can overstate capacity and understate utilization until the monthly data show it. When "
    + "capacity changes in a week, utilization can move without any change in runs. The percent shown is EIA's and is "
    + "never recomputed here."],
  ["Gasoline.", "Total motor gasoline is finished motor gasoline plus blending components. Fuel ethanol is reported "
    + "apart and is not in it."],
  ["Distillate fuel oil.", `EIA's general class for ${DISTILLATE_NAME} (No. 1, 2 and 4 grades), used in engines, for `
    + "heating and in power generation. EIA splits the stocks by sulfur content, not by use."],
  ["Coverage.", "Stocks at refineries, bulk terminals and in pipelines, including stocks in transit to them. Not "
    + "included: retail outlets and small bulk plants, fuel held by end users, and the Northeast Heating Oil Reserve."],
  ["Estimates and revisions.", "The weekly figures are estimates from a sample of the largest reporters, about 90 "
    + "percent of each item, scaled by the latest monthly data. The monthly survey, about two months later, is "
    + "definitive. EIA revises a weekly figure only when it judges the revision substantive."],
  ["Dates.", "The week ending is EIA's period. EIA's API gives no publication date, so none is shown. The retrieval "
    + "date is when the refresh read the figures."],
  ["The five-year range.", "The lowest and highest level across five weeks, one in each of the five prior years: the "
    + "Friday nearest the same date in that year, and only that exact week. This matching of weeks is this project's "
    + "method. EIA draws five-year ranges in its stock charts but does not publish how it matches weeks, so this is "
    + "not a reconstruction of EIA's chart and can differ from it."],
  ["Missing values.", "A week the snapshot does not hold, and a week for which EIA gave no value, are told apart "
    + "and named. A value that is not a number makes the whole series refused at retrieval."],
  ["The change on the week.", "Computed here from two published figures seven days apart. EIA's own difference, from "
    + "unrounded figures, can differ by one unit."],
];

const grouped = (value: string): string => {
  const [whole, fraction] = value.replace(/^-/, "").split(".");
  const text = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (fraction === undefined ? "" : `.${fraction}`);
  return value.startsWith("-") ? `−${text}` : text;
};
/** A change in its unit; capacity is per calendar day, not per day of the week. */
const perDay = (row: WeeklySeries, value: string): string => {
  const text = changeText(row.kind, value);
  return row.role === "capacity" ? text.replace("kb/d", "kb/calendar day") : text;
};
const friday = (iso: string) => `Fri ${formatDay(iso)}`;
const tileTitle = (row: WeeklySeries) => `${row.label} · ${TILE_UNIT[row.unit] ?? row.unit}`;

function Spark({ row }: { row: WeeklySeries }) {
  const path = weeklyLinePath(row.history, SPARK_WIDTH, SPARK_HEIGHT);
  if (path === "" || row.history.length === 0) return null;
  return (
    <figure className="fu-spark fw-spark">
      <svg viewBox={`0 -2 ${SPARK_WIDTH} ${SPARK_HEIGHT + 4}`} preserveAspectRatio="none" aria-hidden="true">
        <path d={path} />
      </svg>
      <figcaption>last {row.history.length} weeks held, since {formatDay(row.history[0][0])}</figcaption>
    </figure>
  );
}

function RangeBox({ row }: { row: WeeklySeries }) {
  const range = row.range;
  if (!range) return null;
  if (range.state !== "computed" || range.low === null || range.high === null || range.position === null) {
    return <p className="fw-problem" data-range="unavailable">Five-year range not available: {range.problem}</p>;
  }
  return (
    <p className="fw-range" data-range={range.position}><b>5-year range, same week</b><br />
      {grouped(range.low)} – {grouped(range.high)} kb<span className="fw-pos">{positionText(range.position)}</span></p>
  );
}

function BehindLine({ row, week }: { row: WeeklySeries; week: string }) {
  if (!row.behind) return null;
  return (
    <p className="fw-flag" data-behind={row.behind.days}>Behind: its latest week ended {formatDay(week)},{" "}
      {row.behind.days} days before this retrieval. At least one weekly release is missing here.</p>
  );
}

/** "Your rounds on this series" under the distillate figure (the expectation trial, spec 8.5), or below the section's
 * own sentence when no tile is shown (no weekly figures held, or the weekly read failed: spec 5.3, the rest renders):
 * each round with its week and state, linking to its page; the group's sentence when it cannot be read; nothing while
 * the trial holds no round. It shows no figure of its own. */
function RoundsLine({ rounds }: { rounds: RoundsGroup | undefined }) {
  if (rounds === undefined || (rounds.state === "ready" && rounds.items.length === 0)) return null;
  return (
    <div className="fw-rounds" aria-label="Your rounds on this series" data-rounds="">
      <p className="fw-rounds-head">Your rounds on this series</p>
      {rounds.state === "unreadable" ? <p className="fw-problem" data-rounds-problem="">{rounds.problem}</p> : (
        <ul>{rounds.items.map((item) => (
          <li key={item.id} data-round={item.id} data-round-state={item.state}>
            <span>{item.round === null ? "A round" : <b>Round {item.round}</b>} · week ending{" "}
              {formatDay(item.week_ending)} · {roundStateShort(item)}</span>
            <Link to={item.path}>Open {item.round === null ? "the round" : `round ${item.round}`}</Link>
          </li>))}</ul>)}
    </div>
  );
}

function WeeklyTile({ row, view, link, rounds }: { row: WeeklySeries; view: WeeklyView; link: EventLink | null;
                      rounds?: RoundsGroup }) {
  // The tile's own file (fuels-weekly-view-0.2): an event's cite is compared with it, and a file retrieved on another day
  // than the dates line's is named under the figure.
  const mark: TileMark | null = markFor(link, row.series_id, row.snapshot?.id ?? null, row.latest?.week ?? null);
  const head = <p className="fu-tile-label">{tileTitle(row)}<CitedMark mark={mark} /></p>;
  const line = row.role === "distillate_stocks" ? <RoundsLine rounds={rounds} /> : null;
  const retrieved = tileRetrieved(row, retrievedDay(view));
  const file = retrieved && <p className="fw-retrieved" data-retrieved={row.snapshot?.retrieved_on}>{retrieved}</p>;
  if (row.state === "refused") {
    return <li className="fu-tile fw-tile" data-tile={row.role} data-state="refused">{head}
      <p className="fw-problem">Refused at retrieval: {row.problem} No figure is shown until the record and EIA
        agree.</p>{file}{line}</li>;
  }
  if (row.state === "terms_changed") {
    return <li className="fu-tile fw-tile" data-tile={row.role} data-state="terms_changed">{head}
      <p className="fw-problem">{row.problem} Refresh to apply it: <code>{COMMAND}</code></p>{file}{line}</li>;
  }
  if (row.state === "missing") {
    return <li className="fu-tile fw-tile" data-tile={row.role} data-state="missing">{head}
      <p className="fw-problem">{row.problem}</p>{file}{line}</li>;
  }
  const latest = row.latest;
  if (latest === null || latest.value === null) {
    return <li className="fu-tile fw-tile" data-tile={row.role} data-state="no-value">{head}
      <p className="fw-problem">{row.latest_problem ?? "No figure is held for the latest week."} No figure or change is
        shown for it, and no earlier week is shown in its place.</p>
      {file}{latest && <BehindLine row={row} week={latest.week} />}{line}</li>;
  }
  const word = row.change ? stockWord(row.change.word) : "";
  const own = view.week_ending !== null && latest.week !== view.week_ending;
  const capacity = row.capacity;
  return (
    <li className="fu-tile fw-tile" data-tile={row.role} data-state="verified">
      {head}
      <p className="fw-value">{grouped(latest.value)}{row.unit === "percent" && <small>%</small>}
        <span className="fw-mark" title={`Published by EIA · ${row.series_id}`}>EIA</span></p>
      {own && <p className="fw-week" data-own-week={latest.week}>week ending {friday(latest.week)}</p>}
      {file}
      {row.change ? (
        <>
          <p className="fw-change" data-change={row.change.value}>{changeText(row.kind, row.change.value)}
            {word && " "}{word && <span className="fw-word">{word}</span>}</p>
          <p className="fw-when">on the week · computed here <Kind kind="computed" title="Computed here from two weekly figures" /></p>
        </>
      ) : <p className="fw-problem" data-change="withheld">Change withheld: {row.change_problem}</p>}
      <p className="fw-kind">{KIND_TEXT[row.kind]}{KIND_LINE[row.role] ? `. ${KIND_LINE[row.role]}` : ""}</p>
      {row.change !== null && capacity?.state === "changed" && capacity.change !== null && (
        <p className="fw-flag" data-capacity="changed">Operable capacity also changed between the weeks ending{" "}
          {formatDay(capacity.weeks[0].week)} and {formatDay(capacity.weeks[1].week)}
          {" "}({changeText("rate", capacity.change).replace("kb/d", "kb/calendar day")}), so utilization moved partly
          because capacity did. Detail below.</p>
      )}
      {capacity?.state === "unavailable" && <p className="fw-problem" data-capacity="unavailable">{capacity.problem}</p>}
      <BehindLine row={row} week={latest.week} />
      <RangeBox row={row} />
      <Spark row={row} />
      {row.role === "distillate_stocks" && row.series_id === ANALOGUES_SERIES && (
        <p className="ct-note"><Link to={`/fuels/analogues?week=${encodeURIComponent(latest.week)}`}>
          Historical analogues for this week
        </Link></p>
      )}
      {line}
    </li>
  );
}

function cell(value: string | null | undefined): string {
  return value === undefined ? "not held" : value === null ? "no value" : grouped(value);
}

/** A value with its own week named whenever the row's week is not the section's. */
function WeekCell({ point, shared }: { point: { week: string; value: string | null } | null; shared: string | null }) {
  if (point === null) return <>—</>;
  return <>{cell(point.value)}{point.week !== shared && <small className="fw-cell-week" data-row-week={point.week}>
    {" "}week ending {longDay(point.week)}</small>}</>;
}

const prior = (week: string): string => new Date(Date.parse(`${week}T00:00:00Z`) - 7 * 86_400_000).toISOString().slice(0, 10);

function DetailTable({ view }: { view: WeeklyView }) {
  const before = view.week_ending === null ? null : prior(view.week_ending);
  return (
    <>
      <h3>Detail{view.week_ending && <>: week ending {formatDay(view.week_ending)} beside the week before</>}</h3>
      <div className="ct-table-wrap fw-table-wrap" data-table="detail" tabIndex={0} role="region" aria-label="Detail table">
        <table className="ct-table fw-table">
          <thead><tr><th scope="col">Series</th><th scope="col" className="fw-num">Latest</th>
            <th scope="col" className="fw-num">Week before</th><th scope="col">Change</th>
            <th scope="col">Unit</th></tr></thead>
          <tbody>
            {view.series.map((row) => {
              const change = row.change ? `${perDay(row, row.change.value)}${stockWord(row.change.word)
                ? ` ${stockWord(row.change.word)}` : ""}` : (row.change_problem ?? row.latest_problem ?? "—");
              return (
                <tr key={row.series_id} data-series={row.series_id} data-state={row.state}
                    className={PART_ROLES.includes(row.role) ? "fw-part" : "fw-group"}>
                  <th scope="row">{row.label}</th>
                  <td data-cell="latest" className="fw-num">{row.state !== "verified" ? "—" : <WeekCell point={row.latest} shared={view.week_ending} />}</td>
                  <td data-cell="previous" className="fw-num">{row.state !== "verified" ? "—" : <WeekCell point={row.previous} shared={before} />}</td>
                  <td className="fw-wrap">{row.state !== "verified" ? (row.problem ?? "—") : change}</td>
                  <td className="fw-unit">{UNIT_NAME[row.unit] ?? row.unit}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="ct-note">Components may not add to the total: EIA rounds each figure on its own. Capacity is shown
        beside utilization because utilization can move when capacity does.</p>
    </>
  );
}

function StockRange({ row }: { row: WeeklySeries }) {
  const range = row.range;
  if (range === null) return null;
  const latest = row.latest;
  return (
    <div data-range-table={row.role}>
      <p className="fw-range-name">{row.label}</p>
      {range.weeks.length === 0 ? <p className="ct-note">{range.problem ?? "No five-year range is computed."}</p> : (
        <div className="ct-table-wrap fw-table-wrap" data-table="range" tabIndex={0} role="region"
             aria-label={`Five-year range table: ${row.label}`}>
          <table className="ct-table fw-table">
            <thead><tr><th scope="col">Reference year</th><th scope="col">Target date</th>
              <th scope="col">Observation used</th><th scope="col" className="fw-num">kb</th></tr></thead>
            <tbody>
              {range.weeks.map((week) => (
                <tr key={week.year}>
                  <th scope="row">{week.year}</th><td>{formatDay(week.target)}</td><td>{friday(week.week)}</td>
                  <td className="fw-num">{week.held ? cell(week.value) : "not held"}</td>
                </tr>
              ))}
              <tr className="fw-group"><th scope="row">Low – high</th><td /><td />
                <td className="fw-num">{range.low !== null && range.high !== null ? `${grouped(range.low)} – ${grouped(range.high)}`
                  : "not computed"}</td></tr>
              <tr><th scope="row">{latest ? `Week ending ${formatDay(latest.week)}` : "Latest week"}</th><td /><td />
                <td className="fw-num">{latest?.value != null ? `${grouped(latest.value)}${range.position ? ` · ${range.position}` : ""}` : "—"}</td></tr>
            </tbody>
          </table>
        </div>
      )}
      {range.state !== "computed" && range.weeks.length > 0 && <p className="fw-problem">{range.problem}</p>}
    </div>
  );
}

function RangeTable({ view }: { view: WeeklyView }) {
  const rows = RANGE_ROLES.map((role) => view.series.find((s) => s.role === role))
    .filter((s): s is WeeklySeries => s !== undefined && s.range !== null);
  return (
    <>
      <h3>Five-year range: the same week in the five prior years</h3>
      {rows.length === 0 ? <p className="ct-note">No five-year range is computed.</p>
        : rows.map((row) => <StockRange key={row.role} row={row} />)}
      <p className="ct-note">The observation used is the Friday nearest the target date; it can fall in the year before or
        after. Only that exact week is used, and a range needs all five years. It is {RANGE_NOTE}.</p>
    </>
  );
}

function HistoryTable({ view }: { view: WeeklyView }) {
  const visible = view.series.filter((s) => s.visible && s.state === "verified");
  const weeks = [...new Set(visible.flatMap((s) => s.history.map(([week]) => week)))].sort().reverse().slice(0, HISTORY_ROWS);
  return (
    <>
      <h3>History: the last eight weeks held (the lines on the tiles cover up to 52)</h3>
      {weeks.length === 0 ? <p className="ct-note">No weekly history is held.</p> : (
        <div className="ct-table-wrap fw-table-wrap" data-table="history" tabIndex={0} role="region" aria-label="Eight-week table">
          <table className="ct-table fw-table">
            <thead><tr><th scope="col">Week ending</th>{visible.map((s) => <th scope="col" className="fw-num" key={s.role}>{s.label}</th>)}</tr></thead>
            <tbody>
              {weeks.map((week) => (
                <tr key={week}><th scope="row">{formatDay(week)}</th>
                  {visible.map((s) => {
                    const found = s.history.find(([w]) => w === week);
                    return <td key={s.role} className="fw-num">{cell(found === undefined ? undefined : found[1])}</td>;
                  })}</tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function DatesLine({ view }: { view: WeeklyView }) {
  const parts = datesParts(view.week_ending, retrievedDay(view));
  return (
    <p className="fu-dates fw-dates">{parts.week && <>Week ending {parts.week} · </>}{parts.dates}
      {parts.retrieved && <> · retrieved {parts.retrieved}</>}</p>
  );
}

function Weekly({ view, link, rounds }: { view: WeeklyView; link: EventLink | null; rounds?: RoundsGroup }) {
  const missing = view.snapshot.state !== "verified";
  const tiles = view.series.filter((row) => row.visible);
  return (
    <section id="weekly" className="ct-section fu-section fw-section" aria-labelledby="weekly-title" data-snapshot={view.snapshot.state}>
      <SectionHead id="weekly" kicker="Refining and stocks · weekly, as EIA estimates" title="Refinery runs and product stocks" />
      <p className="fw-lede">EIA's weekly estimates for the United States: how much refineries ran and how much
        gasoline and distillate were held. Refreshed only by the operator's command, with the prices.</p>
      {!missing && <DatesLine view={view} />}
      {missing ? (
        <>
          <div className="fu-problem fw-state" data-snapshot={view.snapshot.state}>
            <p>{view.snapshot.problem ?? "No weekly figures are held on this machine yet."}</p>
            {!(view.snapshot.problem ?? "").includes(COMMAND) && <pre><code>{COMMAND}</code></pre>}
          </div>
          <RoundsLine rounds={rounds} />
        </>
      ) : (
        <>
          <ul className="fw-tiles">{tiles.map((row) => <WeeklyTile key={row.series_id} row={row} view={view} link={link}
                                                                    rounds={rounds} />)}</ul>
          <p className="ct-note fw-reading">Stocks are levels at the end of the week; inputs are averages per day over it;
            utilization is a share of capacity. Each change is computed here from two weekly figures EIA published.</p>
          <p className="fw-season" data-note="range">Each five-year range is {RANGE_NOTE}. "Below" or "within" says where the
            level sits, nothing more.</p>
          <details className="fu-more fw-more">
            <summary>Detail, history and method</summary>
            <DetailTable view={view} />
            <RangeTable view={view} />
            <HistoryTable view={view} />
            <h3>Method</h3>
            <div className="fw-method">
              {METHOD.map(([head, text]) => <p key={head}><b>{head}</b> {text}</p>)}
            </div>
            <p className="fw-ids">{view.series.map((row, index) => (
              <span key={row.series_id}>{index > 0 && " · "}<a className="library-external" href={row.url} target="_blank"
                rel="noreferrer">{row.series_id}</a></span>
            ))}</p>
            <p className="fu-credit fw-credit" data-notice="credit">{view.credit}</p>
          </details>
        </>
      )}
    </section>
  );
}

/** The Weekly section: EIA's weekly refinery and stock figures, its own load so a weekly failure never blanks the page.
 * `link` is the manual event the page was opened from, marking the tiles it cites. `rounds` is the fuels view's rounds
 * group, shown under the distillate tile. An address ending in #weekly (a round's "See it in Fuels") brings the section
 * into view once, when it has loaded. */
export function FuelsWeekly({ link, rounds }: { link: EventLink | null; rounds?: RoundsGroup }) {
  const [loaded] = useLoad(fetchFuelsWeekly, "fuels-weekly");
  const scrolled = useRef(false);
  useEffect(() => {
    if (loaded.state === "loading" || scrolled.current) return;
    scrolled.current = true;
    if (window.location.hash === "#weekly") document.getElementById("weekly")?.scrollIntoView();
  }, [loaded.state]);
  if (loaded.state === "loading") {
    return <section id="weekly" className="ct-section fu-section fw-section" aria-busy="true">
      <p className="kicker">Refining and stocks · weekly, as EIA estimates</p><p className="ct-note">Reading the weekly figures…</p></section>;
  }
  if (loaded.state !== "ready") {
    return (
      <section id="weekly" className="ct-section fu-section fw-section" aria-labelledby="weekly-title" data-snapshot="unreadable">
        <SectionHead id="weekly" kicker="Refining and stocks · weekly, as EIA estimates" title="Refinery runs and product stocks" />
        <div className="fu-problem fw-state" role="alert"><p>{loaded.message}</p></div>
        <RoundsLine rounds={rounds} />
      </section>
    );
  }
  return <Weekly view={loaded.data} link={link} rounds={rounds} />;
}
