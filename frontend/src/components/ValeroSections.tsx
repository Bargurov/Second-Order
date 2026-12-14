import { useId } from "react";
import { Figure, firstFigure, Line, Lines, Scroll, useCompany, Words } from "./CompanyBits";
import { QuoteFold } from "./CompanySkeleton";
import type { QuestionGroup } from "../companyResearch";
import type { CompanyView03, Refinery, Table03 } from "../companySections";
import {
  FOUND_WORDS, columnUnits, decisionSource, differenceOf, estimateGroups, isCheckRow, tablesFor, whyWithheld,
} from "../companyValeroPage";
import { unitWords03 } from "../companyUnits";
import { formatDay } from "../format";
import { Link } from "../router";

// Valero's typed sections (company-page-0.3, spec 2026-11-16 sections 5 and 7.3), on the shared parts of CompanyBits:
// tables of records (a bridge's check rows marked, and each withheld cell of a bridge saying why; the company's market
// references each row under the fixed caption), the region tables (region × measure, with the regions added as a check
// row), the refinery table, the three-measures card and table (words only, and the link to the fuels page), the
// Houston card (the decision apart from the company's estimates, each under the date it was stated), and the
// differences recorded as found. Every number is a record's; nothing here computes one.

const dash = <span className="co-dash" aria-label="not given">—</span>;

/** A table of records, one basis and one unit a row. A bridge marks its check rows and says in each withheld cell why
 * it is withheld; a references table puts every row under the reference caption, shown beneath the frame. */
export function RecordTable({ table, bridge = false, caption }: { table: Table03; bridge?: boolean; caption?: string }) {
  const { view, reading } = useCompany<CompanyView03>();
  const captionId = useId();
  return (
    <>
      <Scroll label={table.title}>
        <table className={`mt-table co-table${bridge ? " co-bridge" : ""}`} data-bridge={bridge ? "" : undefined}
               data-references={caption ? "" : undefined}>
          <caption>{table.title}</caption>
          <thead>
            <tr>
              <th scope="col">Line</th>
              {table.columns.map((column) => <th key={column} scope="col" className="mt-num">{column}</th>)}
              <th scope="col">Unit and basis</th>
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row) => {
              const first = firstFigure(view, row);
              const check = bridge && isCheckRow(row, view.records);
              return [
                <tr key={row.label} data-row={row.label} className={check ? "co-check-row" : undefined}
                    data-check={check ? "" : undefined} data-caption={caption}>
                  <th scope="row" aria-describedby={caption ? captionId : undefined}>{row.label}</th>
                  {row.ids.map((id, at) => {
                    const why = bridge && id ? whyWithheld(id, view.records) : null;
                    return <td key={at} className="mt-num">{id ? <><Figure id={id} tone="cell" />
                      {why && <span className="co-cell-why" data-why="">{why}</span>}</> : dash}</td>;
                  })}
                  <td className="co-unit-cell">{first ? `${reading.units(first.unit)} · ${reading.basis(first.basis)}` : ""}</td>
                </tr>,
                row.note ? (
                  <tr key={`${row.label}-note`} className="co-row-note" data-note={row.label}>
                    <td colSpan={row.ids.length + 2}><Words block={row.note} /></td>
                  </tr>) : null,
              ];
            })}
          </tbody>
        </table>
      </Scroll>
      {caption && <p id={captionId} className="co-ref-caption" data-caption="">{caption}</p>}
    </>
  );
}

/** A region table: the regions, the segment as printed and the regions added (the check row), each column a measure
 * in its own unit, each row one basis. */
export function RegionTable({ table }: { table: Table03 }) {
  const { view, reading } = useCompany<CompanyView03>();
  const units = columnUnits(table, view.records);
  return (
    <Scroll label={table.title}>
      <table className="mt-table co-table co-regions" data-regions={table.view}>
        <caption>{table.title}</caption>
        <thead>
          <tr>
            <th scope="col">Region</th>
            {table.columns.map((column, at) => <th key={column} scope="col" className="mt-num">{column}
              <span className="mt-sub">{units[at]}</span></th>)}
            <th scope="col">Basis</th>
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row) => {
            const first = firstFigure(view, row);
            const check = isCheckRow(row, view.records);
            return [
              <tr key={row.label} data-row={row.label} className={check ? "co-check-row" : undefined}
                  data-check={check ? "" : undefined}>
                <th scope="row">{row.label}</th>
                {row.ids.map((id, at) => <td key={at} className="mt-num">{id ? <Figure id={id} tone="cell" /> : dash}</td>)}
                <td className="co-unit-cell">{first ? reading.basis(first.basis) : ""}</td>
              </tr>,
              row.note ? (
                <tr key={`${row.label}-note`} className="co-row-note" data-note={row.label}>
                  <td colSpan={row.ids.length + 2}><Words block={row.note} /></td>
                </tr>) : null,
            ];
          })}
        </tbody>
      </table>
    </Scroll>
  );
}

/** The regions of one Numbers view, and the region note. */
export function Regions({ view: chosen }: { view: string }) {
  const { view } = useCompany<CompanyView03>();
  const regions = view.page.sections.regions;
  if (!regions) return null;
  return (
    <section aria-labelledby="co-regions-title" data-part="regions">
      <h3 id="co-regions-title" className="co-h3">Regions</h3>
      {tablesFor(regions.tables, chosen).map((table) => <RegionTable key={table.title} table={table} />)}
      {regions.note && <Line block={regions.note} tag={false} />}
    </section>
  );
}

/** The company's market references for one Numbers view: their own tables, never beside Valero's results. */
export function References({ view: chosen }: { view: string }) {
  const { view } = useCompany<CompanyView03>();
  const references = view.page.sections.references;
  if (!references) return null;
  return (
    <section aria-labelledby="co-references" data-part="references" className="co-references">
      <h3 id="co-references" className="co-h3" tabIndex={-1}>Market references (the company's)</h3>
      {tablesFor(references.tables, chosen).map((table) => (
        <RecordTable key={table.title} table={table} caption={references.caption} />))}
    </section>
  );
}

/** The refineries of the 10-K's table: region and country in words, throughput capacity, and the state. */
export function Refineries({ title, rows }: { title: string; rows: Refinery[] }) {
  const { view } = useCompany<CompanyView03>();
  const unit = rows.map((row) => (row.record ? view.records[row.record] : undefined))
    .find((record) => record && record.kind !== "assumption");
  return (
    <Scroll label={title}>
      <table className="mt-table co-table co-refineries">
        <caption>{title}</caption>
        <thead><tr><th scope="col">Refinery</th><th scope="col">Region</th><th scope="col">Country</th>
          <th scope="col" className="mt-num">Throughput capacity{unit && unit.kind !== "assumption" &&
            <span className="mt-sub">{unitWords03(unit.unit)}</span>}</th><th scope="col">State</th></tr></thead>
        <tbody>{rows.map((row) => (
          <tr key={row.name} data-refinery={row.name}>
            <th scope="row">{row.name}</th><td>{row.region}</td><td>{row.country}</td>
            <td className="mt-num">{row.record ? <Figure id={row.record} tone="cell" /> : dash}</td>
            <td className="co-refinery-state">{row.state}{row.passages && <> <QuoteFold ids={row.passages} /></>}</td>
          </tr>))}</tbody>
      </table>
    </Scroll>
  );
}

/** The overview's card: the three measures in words, no value, the rule, and the link to the fuels page. */
export function MeasuresCard() {
  const { view } = useCompany<CompanyView03>();
  const measures = view.page.sections.measures;
  if (!measures) return null;
  return (
    <section className="co-measures" aria-labelledby="co-measures-title" data-measures="">
      <h2 id="co-measures-title" className="co-measures-title">{measures.title}</h2>
      <div className="co-measures-grid">{measures.items.map((item) => (
        <div key={item.id} data-measure={item.id}>
          <h3>{item.title}</h3>
          <Lines blocks={item.blocks} tag={false} />
          {item.id === "crack" && <Link to={measures.link} className="co-measures-link" data-fuels-link="">
            The fuels page</Link>}
        </div>))}</div>
      {measures.rule && <div className="co-measures-rule"><Line block={measures.rule} tag={false} /></div>}
    </section>
  );
}

/** Mechanisms' table of the three measures, aspect by aspect, in words, with the rule and the link. */
export function MeasuresTable() {
  const { view } = useCompany<CompanyView03>();
  const measures = view.page.sections.measures;
  if (!measures?.aspects) return null;
  return (
    <section aria-labelledby="co-measures-table-title" data-measures-table="">
      <h3 id="co-measures-table-title" className="co-h3">{measures.title}</h3>
      <Scroll label={measures.title}>
        <table className="mt-table co-table co-aspects">
          <caption>{measures.title}, aspect by aspect</caption>
          <thead><tr><th scope="col">Aspect</th>{measures.items.map((item) => <th key={item.id} scope="col">
            {item.title}</th>)}</tr></thead>
          <tbody>{measures.aspects.map((aspect) => (
            <tr key={aspect.label} data-aspect={aspect.label}><th scope="row">{aspect.label}</th>
              {measures.items.map((item) => <td key={item.id}>{aspect[item.id]}</td>)}</tr>))}</tbody>
        </table>
      </Scroll>
      {measures.rule && <Line block={measures.rule} tag={false} />}
      <p className="co-plain"><Link to={measures.link} data-fuels-link="">The fuels page</Link></p>
    </section>
  );
}

/** The Houston card, as the Bagdad card's three parts: the decision quoted, the company's plans under the estimate
 * badge with the date each was stated, and what is computed from them (nothing is proposed). */
export function DealCard() {
  const { view } = useCompany<CompanyView03>();
  const deal = view.page.sections.deal;
  if (!deal) return null;
  const quoted = decisionSource(deal.decided, view.passages);
  const source = view.sources.find((item) => item.id === quoted);
  return (
    <section className="co-bagdad co-deal" aria-labelledby="co-deal-title" data-deal="">
      <h3 id="co-deal-title" className="co-h3">{deal.title}</h3>
      <div className="co-bagdad-part" data-part="decided">
        <p className="co-badge" data-badge="decision">Decision, as stated by the company{source
          ? ` on ${formatDay(source.date)}` : ""}</p>
        <Lines blocks={deal.decided} tag={false} />
      </div>
      <div className="co-bagdad-part" data-part="estimates">
        {estimateGroups(deal.estimates).map((group) => (
          <div key={group.stated} data-stated={group.stated}>
            <p className="co-badge" data-badge="estimate">Company estimate · stated {formatDay(group.stated)}. Not a
              result.</p>
            <dl className="co-estimates">{group.items.map((item) => (
              <div key={item.record} data-estimate={item.record}><dt>{item.label}</dt>
                <dd><Figure id={item.record} /></dd></div>))}</dl>
          </div>))}
        {deal.estimate_notes && <Lines blocks={deal.estimate_notes} tag={false} />}
      </div>
      <div className="co-bagdad-part" data-part="computed">
        {deal.computed.length === 0
          ? <p className="co-plain">Computed from the company's estimates: nothing proposed.</p>
          : <dl className="co-estimates">{deal.computed.map((item) => (
            <div key={item.record}><dt>{item.label}</dt><dd><Figure id={item.record} /></dd></div>))}</dl>}
      </div>
    </section>
  );
}

/** "Differences recorded": each line with the record it is about, the record's note, and that it is recorded as found;
 * no reading of the page's own. A withheld line shows only why it is withheld: no terms and no claim beside it. */
export function Differences({ group }: { group: QuestionGroup }) {
  const { view } = useCompany<CompanyView03>();
  return (
    <section aria-labelledby={`co-q-${group.id}`} data-questions={group.id}>
      <h3 id={`co-q-${group.id}`} className="co-h3">{group.title}</h3>
      <ul className="co-differences">{group.items.map((block, at) => {
        const id = differenceOf(block);
        const record = id ? view.records[id] : undefined;
        const shown = block.state === "available";  // then every record it names, its own included, is shown
        return (
          <li key={at} className="co-difference" data-difference={id ?? ""} data-state={block.state}>
            <p className="co-difference-text"><Words block={block} /></p>
            {shown && id && record && record.kind !== "assumption" && <dl className="co-difference-terms">
              <dt>The record</dt><dd>{record.metric}, {record.period.label}: <Figure id={id} /></dd>
              {record.note && <><dt>The record's note</dt><dd data-record-note="">{record.note}</dd></>}
            </dl>}
            {shown && <p className="co-found">{FOUND_WORDS}</p>}
          </li>);
      })}</ul>
    </section>
  );
}
