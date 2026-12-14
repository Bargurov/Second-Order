import { Fragment, useMemo } from "react";
import { DataTable, Fold, Lines, useCompany, type CompanyCore, type Reading } from "./CompanyBits";
import {
  Chain, CompanyLoad, CompanyShell, LINK_WORDS, Method, Overview, Questions, type Go,
} from "./CompanySkeleton";
import { TabList } from "./MetalsBits";
import {
  DealCard, Differences, MeasuresCard, MeasuresTable, RecordTable, Refineries, References, Regions,
} from "./ValeroSections";
import type { FigureRecord, Step } from "../companyResearch";
import {
  NON_GAAP_BADGE, REFERENCE_CAPTION, directionText, nonGaapText, type CompanyView03,
} from "../companySections";
import { cellText03, figureText03, unitWords03 } from "../companyUnits";
import {
  VALERO_SUBS, VALERO_TABS, basisWords03, checkLines, differencesUsing, isBridge, sourceShort,
} from "../companyValeroPage";
import { ValeroAnswers } from "./ValeroAnswers";
import { CompanyComparison } from "./CompanyComparison";
import { Link } from "../router";
import "../valero.css";

/**
 * The Valero company page (/companies/valero), admin only: what changed in Valero's refining margin, operating income
 * and cash flow in 2026, and what the company said were the drivers, from the committed research package (research/valero) and its five retained
 * documents, verified by the server on every read (company-research-0.4), on the shared skeleton (CompanySkeleton.tsx).
 * The first screen holds what changed (three answers with their details, ValeroAnswers.tsx), the summary, four figures
 * and the three measures that are not the same; the
 * business with the refineries and the Houston card, the Numbers views (quarter, nine months, year) with the regions,
 * the bridges and the company's market references, the path from prices to cash, the open questions with the
 * differences recorded, and the sources open by choice. Every number is a record's, shown only after the fail-closed
 * reader has accepted the reply; the company's market references appear only in Numbers and in From prices to cash,
 * each under its caption; this project's crack is a definition and a link, never a value. No valuation or advice.
 */
export function ValeroPage() {
  return (
    <CompanyLoad id="valero" name="Valero Energy" short="Valero">
      {(view, reload) => <Valero view={view as unknown as CompanyView03} reload={reload} />}
    </CompanyLoad>
  );
}

function Valero({ view, reload }: { view: CompanyView03; reload: () => void }) {
  const reading = useMemo((): Reading => {
    return {
      figure: figureText03, cell: cellText03, units: unitWords03, basis: basisWords03,
      short: (id) => { const source = view.sources.find((item) => item.id === id); return source && sourceShort(source); },
      mark: (record) => {
        const badge = nonGaapText(record);
        return badge && <span className="co-nongaap" data-non-gaap="">{badge}</span>;
      },
    };
  }, [view]);
  return (
    <CompanyShell company="valero" view={view as CompanyCore} reload={reload} reading={reading} tabs={VALERO_TABS}
      withSub={VALERO_SUBS}
      crumbs={<>
        <Link to="/sectors">← Sectors</Link>
        <Link to="/companies">Companies</Link>
        <span>{view.page.company.name}</span>
      </>}
      panel={(tab, sub, go) => <ValeroPanel tab={tab} sub={sub} go={go} />}
      detail={(record) => <ValeroDetail record={record} />} />
  );
}

function ValeroPanel({ tab, sub, go }: { tab: string; sub: string | null; go: Go }) {
  if (tab === "overview") return <ValeroOverview go={go} />;
  if (tab === "business") return <Business />;
  if (tab === "numbers") return <Numbers chosen={sub} onView={(id) => go("numbers", id)} />;
  if (tab === "mechanisms") return <Mechanisms />;
  if (tab === "questions") return <ValeroQuestions />;
  return <Method kinds={<>
    <div><dt><span className="co-nongaap">{NON_GAAP_BADGE}</span></dt><dd>A measure the company defines and lists as
      non-GAAP, also per barrel; a per-barrel amount of a GAAP figure carries no mark</dd></div>
    <div><dt><span className="co-ref-mark">Market reference</span></dt><dd>{REFERENCE_CAPTION}</dd></div>
  </>} />;
}

// ---------------------------------------------------------------- overview

/** The first screen: the answers on top; the pointer to the market references gets a control that opens them, no
 * value. */
function ValeroOverview({ go }: { go: Go }) {
  const toReferences = () => {
    go("numbers", "q");
    window.setTimeout(() => {
      const heading = document.getElementById("co-references");
      heading?.scrollIntoView({ block: "start" });
      heading?.focus({ preventScroll: true });
    }, 0);
  };
  return (
    <Overview summaryTeaser="The margin's drivers, Benicia, cash, debt and the years before"
      guideTeaser="Periods, DGD's share, the regions and the market references" after={<MeasuresCard />}
      top={<ValeroAnswers go={go} toReferences={toReferences} />} />
  );
}

// ---------------------------------------------------------------- business

function Business() {
  const { view } = useCompany<CompanyView03>();
  const business = view.page.business;
  const listed = business.some((section) => section.refineries);
  return (
    <>
      <h2 className="co-h2">The business</h2>
      {business.map((section) => (
        <Fragment key={section.id}>
          <Fold part={section.id} title={section.title} teaser={section.teaser}
                open={section.open === "yes" ? true : undefined}>
            {section.refineries && <Refineries title={section.title} rows={section.refineries} />}
            <Lines blocks={section.blocks} />
          </Fold>
          {section.refineries && <DealCard />}
        </Fragment>))}
      {!listed && <DealCard />}
    </>
  );
}

// ---------------------------------------------------------------- numbers

function Numbers({ chosen, onView }: { chosen: string | null; onView: (id: string) => void }) {
  const { view } = useCompany<CompanyView03>();
  const numbers = view.page.numbers;
  const active = numbers.views.find((item) => item.id === chosen) ?? numbers.views[0];
  const plain = active.more.filter((table) => !isBridge(table));
  const bridges = active.more.filter(isBridge);
  return (
    <>
      <h2 className="co-h2">Numbers</h2>
      <p className="co-plain">Quarter, nine months and year are separate views, and no table holds periods of different
        lengths. Each row holds one basis. The company's market references sit in tables of their own.</p>
      <TabList label="Period" className="mt-chooser co-chooser" tabs={numbers.views.map((item) => ({ id: item.id,
        label: item.label }))} active={active.id} onSelect={onView} idFor={(id) => `co-view-${id}`}
               panelFor={(id) => `co-view-panel-${id}`} />
      <div role="tabpanel" id={`co-view-panel-${active.id}`} aria-labelledby={`co-view-${active.id}`}
           className="co-view" data-view={active.id}>
        {active.id === "q" && <CompanyComparison />}
        <RecordTable table={active.main} />
        <Regions view={active.id} />
        {plain.map((table) => (
          <Fold key={table.title} part={`${active.id}-${table.title}`} title={table.title}>
            <RecordTable table={table} />
          </Fold>))}
        <h3 className="co-h3">The bridges</h3>
        <p className="co-plain">Each bridge uses the company's own lines from one document and one period. A line computed
          by this project sits beside the printed one; a line that is not shown says why, and so does the line computed
          from it.</p>
        {bridges.map((table) => (
          <Fold key={table.title} part={`${active.id}-${table.title}`} title={table.title}>
            <RecordTable table={table} bridge />
          </Fold>))}
        <References view={active.id} />
      </div>
      <h3 className="co-h3">At dates, and the company's outlook</h3>
      {numbers.dated.map((table) => (
        <Fold key={table.title} part={table.title} title={table.title}><DataTable table={table} /></Fold>))}
      <Fold part="difference" title="A printed figure outside its rounding"
            teaser="Depreciation and amortization per barrel, nine months of 2025">
        <Lines blocks={numbers.difference} />
      </Fold>
    </>
  );
}

// ---------------------------------------------------------------- from prices to cash

function MapLegend() {
  return (
    <p className="co-legend co-map-legend" data-map-legend="">
      {(["stated", "conditional", "not_measured"] as Step["link"][]).map((link) => (
        <span key={link}><i className="co-line-sample" data-link={link} aria-hidden="true" />{LINK_WORDS[link]}</span>))}
    </p>
  );
}

function Mechanisms() {
  const { view } = useCompany<CompanyView03>();
  const m = view.page.mechanisms;
  return (
    <>
      <h2 className="co-h2">From crude and product prices to cash</h2>
      <MapLegend />
      <Chain steps={m.steps} />
      <section aria-labelledby="co-limits-title" data-limits="">
        <h3 id="co-limits-title" className="co-h3">Where the realized margin can part from a benchmark</h3>
        <Chain steps={m.limits} />
      </section>
      <MeasuresTable />
    </>
  );
}

// ---------------------------------------------------------------- questions

function ValeroQuestions() {
  const { view } = useCompany<CompanyView03>();
  const differences = view.page.questions.find((group) => group.id === "differences");
  if (!differences) return <Questions />;
  return (
    <>
      <h2 className="co-h2">Open questions</h2>
      {view.page.questions.map((group) => group === differences ? <Differences key={group.id} group={group} /> : (
        <section key={group.id} aria-labelledby={`co-q-${group.id}`} data-questions={group.id}>
          <h3 id={`co-q-${group.id}`} className="co-h3">{group.title}</h3>
          <Lines blocks={group.items} tag={false} />
        </section>))}
    </>
  );
}

// ---------------------------------------------------------------- the figure detail's own lines

/** The classification and cross-checks of a figure: the non-GAAP badge, the reference caption, the company's own
 * direction word and the figure as printed (never a direction read from a sign), each check (the record it pairs with,
 * the rounding of its inputs, on the published figure only, or why the check is not shown), and each difference
 * recorded that a published figure enters, linked. */
function ValeroDetail({ record }: { record: FigureRecord }) {
  const { view, open, reading } = useCompany<CompanyView03>();
  const badge = nonGaapText(record);
  const direction = directionText(record);
  const name = (id: string) => {
    const other = view.records[id];
    const figure = other && other.kind !== "assumption" ? other : null;
    return <><button type="button" className="co-link-button" onClick={() => open(id, null)}>{figure?.metric ?? id}, {
      figure?.period.label}</button>{figure && figure.state === "available" ? `: ${reading.cell(figure)}` : ""}</>;
  };
  return (
    <>
      {badge && <><dt>Measure</dt><dd><span className="co-nongaap" data-non-gaap="">{badge}</span></dd></>}
      {record.reference && <><dt>Reference</dt><dd className="co-ref-caption" data-caption="">{REFERENCE_CAPTION}</dd></>}
      {direction && <><dt>Direction</dt><dd data-direction={direction}>{direction}, in the company's words</dd></>}
      {record.kind === "published" && record.state === "available" && <><dt>As printed</dt>
        <dd><code data-printed="">{record.display}</code></dd></>}
      {checkLines(view, record.id).map((line, at) => (
        <Fragment key={at}><dt>Cross-check</dt><dd data-check={line.kind}>
          {line.kind === "pair" && <>The same figure as {name(line.other)}</>}
          {line.kind === "rounding" && <>{line.words}: <code>{line.formula}</code>
            <ul className="co-inputs">{Object.entries(line.inputs).map(([key, id]) => (
              <li key={key}><code>{key}</code> = {name(id)}</li>))}
              {line.days !== null && <li><code>days</code> = {line.days}, from the period's own dates</li>}</ul></>}
          {line.kind === "withheld" && <>{line.words}. {line.reasons.join(" ")}</>}
        </dd></Fragment>))}
      {differencesUsing(view, record.id).map((id) => (
        <Fragment key={id}><dt>Difference</dt><dd data-difference-link={id}>Part of a difference recorded as found: {
          name(id)}</dd></Fragment>))}
    </>
  );
}
