import { useEffect } from "react";
import { useLoad } from "../api";
import { Skeleton } from "../components/Chrome";
import { CopperCrumbs } from "../components/CopperCrumbs";
import { fetchDecisionSheet, LOSS_HEADING, lossLabelRepeatsHeading, type DecisionSheet, type Filled, type Line, type SheetReading } from "../decisionSheet";
import { dayText } from "../thesis";
import type { ChainReading } from "../thesisChain";
import { Link } from "../router";
import "../library.css";
import "../policyResearch.css";
import "../thesis.css";
import "../decisionSheet.css";

export const NO_STANCE = "No stance is recorded on this sheet.";
const NO_READINGS = "This thesis version states no readings.";

/**
 * The copper decision sheet (/theses/copper/decision): the two readings of the copper thesis side by side, with the
 * magnitudes that bear on them. Read only: the page's one request is the GET of the sheet; it has no form, records no
 * stance and shows numbers exactly as the server sends them. A line the server withheld shows its problem.
 */
export function DecisionSheetPage() {
  const [loaded, retry] = useLoad(fetchDecisionSheet, "copper-decision-sheet");
  useEffect(() => { document.title = "Copper decision sheet · Second Order"; }, []);
  if (loaded.state === "loading") return <Skeleton />;
  if (loaded.state !== "ready") {
    return (
      <section className="state-panel" role="alert">
        <p>The decision sheet could not be read: {loaded.state === "missing" || loaded.state === "error"
          || loaded.state === "not-prepared" ? loaded.message : ""}</p>
        <button type="button" className="button" onClick={retry}>Try again</button>
      </section>
    );
  }
  return <Sheet sheet={loaded.data} />;
}

/** A filled line: its text, or the problem that withheld it in its place. */
function Text({ filled }: { filled: Filled }) {
  return filled.text !== null ? <>{filled.text}</>
    : <span className="ds-withheld" data-withheld="">{filled.problem}</span>;
}

function LineText({ line }: { line: Line }) {
  if (line.display === null) return <span className="ds-withheld" data-withheld="">{line.problem}</span>;
  return <>{line.measure !== null ? <>{line.measure}: </> : null}<strong>{line.display}</strong> {line.unit}{line.period_end ? <>, period ending {dayText(line.period_end)}</> : null}</>;
}

function Sheet({ sheet }: { sheet: DecisionSheet }) {
  const { thesis, magnitudes } = sheet;
  return (
    <article className="library-case ds-page" data-page="copper-decision">
      <CopperCrumbs page="Decision sheet" />
      <header className="library-case-header ds-header" aria-labelledby="ds-title">
        <p className="thesis-draft" role="note">AI-prepared draft · not reviewed</p>
        <p className="kicker">Copper thesis · decision sheet</p>
        <h1 id="ds-title">Copper decision sheet</h1>
        <p className="ds-facts">
          <span>Thesis version {thesis.version}{thesis.draft ? " (draft)" : ""}</span>
          {sheet.watch_until !== null && <span>Horizon: to {dayText(sheet.watch_until)}</span>}
          {magnitudes.state === "available" && magnitudes.sha256 !== null && (
            <span>Magnitudes version {magnitudes.version}{magnitudes.draft ? " (draft)" : ""}, SHA-256{" "}
              <code>{magnitudes.sha256.slice(0, 12)}</code></span>)}
        </p>
        {thesis.newer !== null && <p className="ds-newer" role="note">{thesis.newer}</p>}
        {magnitudes.state === "refused" && <p className="ds-refused" role="alert">{magnitudes.problem}</p>}
      </header>
      <Price sheet={sheet} />
      <Tc sheet={sheet} />
      <Readings sheet={sheet} />
      <Grasberg sheet={sheet} />
      <Watch sheet={sheet} />
      <section className="ds-section" data-section="stance" aria-labelledby="ds-stance">
        <h2 id="ds-stance">My stance</h2>
        <p data-stance="none">{NO_STANCE}</p>
      </section>
    </article>
  );
}

function Price({ sheet }: { sheet: DecisionSheet }) {
  const { price } = sheet;
  return (
    <section className="ds-section" data-section="price" aria-labelledby="ds-price">
      <h2 id="ds-price">Latest retained price</h2>
      <p className="ds-lead"><LineText line={price.headline} /></p>
      {price.through !== null && price.days_old !== null && (
        <p className="ds-note">through {dayText(price.through)}, {price.days_old} {price.days_old === 1 ? "day" : "days"} before
          this sheet</p>)}
      {price.others.length > 0 && (
        <>
          <h3>Other prices</h3>
          <ul className="ds-list">{price.others.map((line, index) => (
            <li key={line.ref ?? index}><LineText line={line} /></li>))}</ul>
        </>)}
      <h3>The thesis's own price record</h3>
      <p><LineText line={price.thesis_record} /></p>
    </section>
  );
}

function Tc({ sheet }: { sheet: DecisionSheet }) {
  return (
    <section className="ds-section" data-section="tc" aria-labelledby="ds-tc">
      <h2 id="ds-tc">Treatment charges and the IEA quote</h2>
      <p><Text filled={sheet.tc.text} /></p>
      {sheet.tc.quotes.map((quote) => (
        <blockquote key={quote.ref} className="ds-quote">
          {quote.quote !== null ? quote.quote : <span className="ds-withheld" data-withheld="">{quote.problem}</span>}
        </blockquote>))}
    </section>
  );
}

function ReadingColumn({ item, mark, extra }: { item: ChainReading; mark: string; extra: SheetReading | undefined }) {
  const shown = item.state === "available" && item.statement !== null;
  return (
    <div className="thesis-card ds-reading" data-reading={item.id}>
      <p className="ds-mark">Reading {mark}</p>
      <h3>{item.title ?? item.id}</h3>
      {shown ? <p>{item.statement!.text}</p>
        : <p className="ds-withheld" data-withheld="">{item.problems.join(" ") || "This reading is not shown."}</p>}
      {shown && item.weakened_by.length > 0 && (
        <>
          <h4>Weakened by</h4>
          <ul className="ds-list">{item.weakened_by.map((weak, index) => <li key={index}>{weak.text}</li>)}</ul>
        </>)}
      <h4>Thresholds (AI draft)</h4>
      {extra !== undefined && extra.thresholds.length > 0
        ? <ul className="ds-list">{extra.thresholds.map((line, index) => <li key={index}><Text filled={line} /></li>)}</ul>
        : <p className="ds-note">None on this sheet.</p>}
      <h4>Magnitude</h4>
      {extra !== undefined && extra.magnitude !== null ? <p><Text filled={extra.magnitude} /></p>
        : <p className="ds-note">None on this sheet.</p>}
    </div>
  );
}

function Readings({ sheet }: { sheet: DecisionSheet }) {
  const { readings } = sheet;
  return (
    <section className="ds-section" data-section="readings" aria-labelledby="ds-readings">
      <h2 id="ds-readings">The two readings</h2>
      {readings === null ? <p data-readings="none">{NO_READINGS}</p> : (
        <>
          <div className="ds-readings">
            {readings.items.map((item, index) => (
              <ReadingColumn key={item.id} item={item} mark={String.fromCharCode(65 + index)}
                             extra={sheet.sheet_readings.find((entry) => entry.reading === item.id)} />))}
          </div>
          <div className="ds-together" data-together="">
            <h3>Both can hold</h3>
            <p>{readings.together.state === "available" && readings.together.statement !== null
              ? readings.together.statement.text
              : <span className="ds-withheld" data-withheld="">{readings.together.problems.join(" ")}</span>}</p>
          </div>
        </>)}
    </section>
  );
}

function Grasberg({ sheet }: { sheet: DecisionSheet }) {
  const g = sheet.grasberg;
  return (
    <section className="ds-section" data-section="grasberg" aria-labelledby="ds-grasberg">
      <h2 id="ds-grasberg">Grasberg</h2>
      <p className="ds-lead"><Text filled={g.sentence} /></p>
      <p><Text filled={g.basis} /></p>
      <p><Text filled={g.scale_note} /></p>
      <details className="ds-method">
        <summary>Method note</summary>
        {g.method.length === 0 ? <p className="ds-note">No method note is shown.</p>
          : g.method.map((item, index) => <p key={index}><Text filled={item} /></p>)}
      </details>
      <h3>{LOSS_HEADING}</h3>
      {!lossLabelRepeatsHeading(g.loss.label) && <p><Text filled={g.loss.label} /></p>}
      <dl className="ds-loss">
        <div><dt>Why</dt><dd><Text filled={g.loss.why} /></dd></div>
        <div><dt>What is missing</dt><dd><Text filled={g.loss.missing} /></dd></div>
      </dl>
      {g.loss.examples.length > 0 && (
        <ul className="ds-list" aria-label="Examples">{g.loss.examples.map((item, index) => (
          <li key={index}><Text filled={item} /></li>))}</ul>)}
      <p className="ds-chain-note"><Text filled={g.chain_note} />{" "}
        <Link to="/theses/copper/events">Event chains</Link></p>
      <h3>Not measured</h3>
      <p><Text filled={g.not_measured} /></p>
    </section>
  );
}

const WATCH_COLUMNS = [["observation", "What to watch"], ["expected", "Expected"], ["expected_basis", "Basis"],
  ["held_now", "Held now"], ["against_a", "Counts against A"], ["against_b", "Counts against B"]] as const;

function Watch({ sheet }: { sheet: DecisionSheet }) {
  return (
    <section className="ds-section" data-section="watch" aria-labelledby="ds-watch">
      <h2 id="ds-watch">Watch list</h2>
      {sheet.watch.length === 0 ? <p className="ds-note">No watch list is shown.</p> : (
        <table className="ds-watch">
          <thead><tr>{WATCH_COLUMNS.map(([key, label]) => <th key={key} scope="col">{label}</th>)}</tr></thead>
          <tbody>{sheet.watch.map((row) => (
            <tr key={row.id} data-watch={row.id}>
              {WATCH_COLUMNS.map(([key, label]) => (
                <td key={key} data-label={label}><Text filled={row[key]} /></td>))}
            </tr>))}</tbody>
        </table>)}
    </section>
  );
}
