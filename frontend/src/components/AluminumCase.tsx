import { useId, type Ref } from "react";
import type { AluminumView } from "../aluminum";
import type { StageGeometry } from "../aluminumFigure";
import { caseCell, listView, quoteView, type CaseCells } from "../aluminumPage";
import { Fold, Quote, RecordBody, WithheldWhy } from "./AluminumBits";
import { Cell, VesselDefs } from "./AluminumVessels";

interface Props {
  view: AluminumView;
  geometry: StageGeometry;
  headingRef: Ref<HTMLHeadingElement>;
}

/** A small copy of the reduction cell with its gold bus bar: the tie from the case back to the figure. */
function Echo({ top }: { top: number | null }) {
  const uid = useId().replace(/:/g, "");
  const ids = { ore: `${uid}o`, alumina: `${uid}a`, metal: `${uid}m`, carbon: `${uid}c`, gold: `${uid}g`, lining: `${uid}l` };
  return (
    <svg className="al-echo" viewBox="20 14 270 326" aria-hidden="true">
      <VesselDefs ids={ids} />
      <Cell ids={ids} top={top} />
    </svg>
  );
}

/** One cell of a case row in the page's words, or Withheld and why. */
function CaseText({ cells, at }: { cells: CaseCells; at: number }) {
  return cells.cells === null ? <WithheldWhy reasons={cells.reasons} /> : <>{cells.cells[at]}</>;
}

/**
 * The one documented case (#case): Century's two US smelters side by side in the filings' terms, never compared and
 * never scored, with no outcome attributed to how a plant bought its power. Wide, a table of two columns; on a phone,
 * two plant cards (the other layout is not displayed). A row's cells are withheld when a record it rests on is. Under
 * it, five folds (spec 4.5), each rendering its records only while open: the timeline; Century's three statements of
 * the cause, verbatim and apart; the outlook against the outcome; the checks; and what stays open.
 */
export function AluminumCase({ view, geometry, headingRef }: Props) {
  const c = view.page.case;
  const rows = c.rows.map((row) => ({ row, cells: caseCell(row, view) }));
  return (
    <section id="case" className="al-case" aria-labelledby="al-case-title">
      <div className="al-case-head">
        <Echo top={geometry.fills ? geometry.fills.aluminum.top : null} />
        <div>
          <p className="kicker">{c.kicker}</p>
          <h2 id="al-case-title" ref={headingRef} tabIndex={-1}>{c.title}</h2>
        </div>
      </div>

      <table className="al-case-table">
        <thead>
          <tr><td />{c.columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map(({ row, cells }) => (
            <tr key={row.label} data-state={cells.cells === null ? "withheld" : "shown"}>
              <th scope="row">{row.label}</th>
              {c.columns.map((column, at) => <td key={column}><CaseText cells={cells} at={at} /></td>)}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="al-case-cards">
        {c.columns.map((column, at) => (
          <div key={column} className="al-plant" data-plant={at}>
            <h3>{column}</h3>
            <dl>
              {rows.map(({ row, cells }) => (
                <div key={row.label}><dt>{row.label}</dt><dd><CaseText cells={cells} at={at} /></dd></div>))}
            </dl>
          </div>
        ))}
      </div>
      <p className="al-closing">{c.closing}</p>

      <div className="al-folds">
        <Fold id="timeline" title={c.timeline_title} teaser={c.timeline_teaser}>
          <ol className="al-timeline">
            {c.timeline.map((step, at) => (
              <li key={at} className="al-step-row">
                <span className="al-when">{step.when}</span>
                <span className="al-tags">
                  {step.tags.map((tag) => (
                    <span key={tag} className={`al-tag${tag === "POWER" ? " al-power" : ""}`} data-tag={tag}>{tag}</span>))}
                </span>
                <RecordBody row={listView(step.records, view)} />
              </li>
            ))}
          </ol>
        </Fold>
        <Fold id="causes" title={c.causes_title} teaser={c.causes_teaser}>
          <p className="al-after al-causes-lead">{c.causes_lead}</p>
          {c.causes.map((id) => <Quote key={id} quote={quoteView(id, view)} />)}
        </Fold>
        {Object.entries(c.folds).map(([key, ids]) => (
          <Fold key={key} id={key} title={c.fold_words[key]?.title ?? key} teaser={c.fold_words[key]?.teaser ?? ""}>
            {ids.map((id) => <div key={id} className="al-item"><RecordBody row={listView([id], view)} /></div>)}
          </Fold>
        ))}
      </div>
    </section>
  );
}
