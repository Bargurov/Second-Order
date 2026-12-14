import { useState } from "react";
import { DataTable, Figure, Fold, Line, Lines, Scroll, SOURCE_SHORT, useCompany, type Reading } from "./CompanyBits";
import { CALC_HASH, calcOf, Scenarios } from "./CompanyScenarios";
import { CompanyComparison } from "./CompanyComparison";
import { Chain, CompanyLoad, CompanyShell, Method, Overview, QuoteFold, Questions, type Go } from "./CompanySkeleton";
import { TabList } from "./MetalsBits";
import {
  basisWords, cellText, figureKind, figureText, isFigure, unitWords, type CompanyView, type FigureRecord,
} from "../companyResearch";
import { formatDay } from "../format";
import { Link } from "../router";

// FCX's company page (/companies/fcx) on the shared skeleton (CompanySkeleton.tsx): its tabs, its crumbs, how its 0.2
// records read, and the blocks that are FCX's own: the key assets, the Numbers views with every figure, the copper
// price chain with the published sensitivities and the Bagdad card, and the Scenarios tab (CompanyScenarios.tsx).

const TABS = [
  { id: "overview", label: "Overview" }, { id: "business", label: "Business" }, { id: "numbers", label: "Numbers" },
  { id: "mechanisms", label: "Mechanisms" }, { id: "scenarios", label: "Scenarios" },
  { id: "questions", label: "Open questions" }, { id: "method", label: "Method & sources" }];
const WITH_SUB = ["numbers", "scenarios"];

/** FCX's figures in its 0.2 units and its short source names. */
const FCX_READING: Reading = {
  figure: figureText, cell: cellText, units: unitWords, basis: basisWords, short: (id) => SOURCE_SHORT[id],
};

/**
 * The FCX company page (/companies/fcx), admin only: how the copper price reaches Freeport-McMoRan's cash flow, from
 * the committed research package and its four retained documents, verified by the server on every read. The first
 * screen holds the summary, six figures and what changed; the business, the full tables, the mechanisms, the open
 * questions and the sources open by choice. Every number comes from a record: a reported figure (P), a company estimate
 * (F) or this project's computation (C), and clicking it opens its source, page and quote, or its formula. The reply is
 * shown only after the fail-closed reader (companyResearch.ts) has recomputed every computed figure; a figure resting on
 * a document that is missing or changed is withheld, and so is every line that names it. No valuation, no share price.
 */
export function FcxPage() {
  return (
    <CompanyLoad id="fcx" name="Freeport-McMoRan" short="FCX">
      {(view, reload) => <CompanyShell company="fcx" view={view} reload={reload} reading={FCX_READING}
        tabs={TABS} withSub={WITH_SUB} withheldNote="Figures that rest on the others are not shown."
        crumbs={<>
          <Link to="/sectors">← Sectors</Link>
          <Link to="/copper" className="desk-link" data-desk-link="">Copper</Link>
          <span>{view.page.company.name}</span>
        </>}
        panel={(tab, sub, go) => <FcxPanel tab={tab} sub={sub} go={go} />} />}
    </CompanyLoad>
  );
}

function FcxPanel({ tab, sub, go }: { tab: string; sub: string | null; go: Go }) {
  if (tab === "overview") return <Overview summaryTeaser="Business, costs, cash flow and FCX's share"
    changesSub="Third quarter of 2026 against a year earlier"
    guideTeaser="Periods, bases and the one-off insurance gain" />;
  if (tab === "business") return <Business />;
  if (tab === "numbers") return <Numbers view={sub} onView={(id) => go("numbers", id)} />;
  if (tab === "mechanisms") return <Mechanisms />;
  if (tab === "scenarios") return <Scenarios mode={calcOf(sub)} onMode={(mode) => go("scenarios", CALC_HASH[mode])} />;
  if (tab === "questions") return <Questions />;
  return <Method />;
}

// ---------------------------------------------------------------- business

function Business() {
  const { view } = useCompany();
  return (
    <>
      <h2 className="co-h2">The business</h2>
      {view.page.business.map((section) => (
        <Fold key={section.id} part={section.id} title={section.title} teaser={section.teaser}
              open={section.open === "yes" ? true : undefined}>
          {section.assets && <Assets assets={section.assets} />}
          <Lines blocks={section.blocks} />
        </Fold>))}
    </>
  );
}

function Assets({ assets }: { assets: NonNullable<CompanyView["page"]["business"][number]["assets"]> }) {
  return (
    <Scroll label="Key assets and ownership">
      <table className="mt-table co-table">
        <caption>Key assets and ownership</caption>
        <thead><tr><th scope="col">Asset</th><th scope="col">Where</th><th scope="col">What it is</th>
          <th scope="col" className="mt-num">FCX's interest</th><th scope="col">How it is reported</th></tr></thead>
        <tbody>{assets.map((asset) => (
          <tr key={asset.name}><th scope="row">{asset.name}</th><td>{asset.place}</td><td>{asset.what}</td>
            <td className="mt-num">{asset.record ? <Figure id={asset.record} tone="cell" /> : "Wholly owned"}</td>
            <td>{asset.reported}</td></tr>))}</tbody>
      </table>
    </Scroll>
  );
}

// ---------------------------------------------------------------- numbers

function Numbers({ view: chosen, onView }: { view: string | null; onView: (id: string) => void }) {
  const { view } = useCompany();
  const numbers = view.page.numbers;
  const active = numbers.views.find((item) => item.id === chosen) ?? numbers.views[0];
  const [register, setRegister] = useState(false);
  return (
    <>
      <h2 className="co-h2">Numbers</h2>
      <p className="co-plain">Quarter, nine months and year are separate views; a change is shown only between periods of
        the same length. Each row holds one basis.</p>
      <TabList label="Period" className="mt-chooser co-chooser" tabs={numbers.views.map((item) => ({ id: item.id,
        label: item.label }))} active={active.id} onSelect={onView} idFor={(id) => `co-view-${id}`}
               panelFor={(id) => `co-view-panel-${id}`} />
      <div role="tabpanel" id={`co-view-panel-${active.id}`} aria-labelledby={`co-view-${active.id}`}
           className="co-view" data-view={active.id}>
        {active.id === "quarter" && <CompanyComparison />}
        <DataTable table={active.main} change />
        {active.more.map((table) => (
          <Fold key={table.title} part={`${active.id}-${table.title}`} title={table.title}>
            <DataTable table={table} change={table.columns[table.columns.length - 1] === "Change"} />
          </Fold>))}
      </div>
      <h3 className="co-h3">At dates, and the company's outlook</h3>
      {numbers.dated.map((table) => (
        <Fold key={table.title} part={table.title} title={table.title}><DataTable table={table} /></Fold>))}
      <Fold part="difference" title="Where the release and the 10-Q differ" teaser="Operating cash flows for 2025">
        <Lines blocks={numbers.difference} />
      </Fold>
      <Fold part="register" title="Every figure" teaser={`All ${Object.keys(view.records).length} records, filterable`}
            onToggle={setRegister}>
        {register && <Register />}
      </Fold>
    </>
  );
}

function Register() {
  const { view } = useCompany();
  const [source, setSource] = useState("all");
  const [kind, setKind] = useState("all");
  const [find, setFind] = useState("");
  const [limit, setLimit] = useState(100);
  const figures = Object.values(view.records).filter(isFigure);
  const matches = figures.filter((record) => (source === "all" || (record.kind === "published" ? record.source
    : "computed") === source) && (kind === "all" || figureKind(record) === kind)
    && (find === "" || `${record.metric} ${record.id} ${record.period.label}`.toLowerCase().includes(find.toLowerCase())));
  return (
    <div className="co-register" data-register="">
      <div className="co-filters">
        <label>Source <select value={source} onChange={(event) => setSource(event.target.value)}>
          <option value="all">All</option>
          {view.sources.map((item) => <option key={item.id} value={item.id}>{SOURCE_SHORT[item.id]}</option>)}
          <option value="computed">Computed by this project</option></select></label>
        <label>Kind <select value={kind} onChange={(event) => setKind(event.target.value)}>
          <option value="all">All</option><option value="published">Reported</option>
          <option value="estimate">Company estimate</option><option value="computed">Computed</option></select></label>
        <label>Find <input type="search" value={find} onChange={(event) => setFind(event.target.value)} /></label>
      </div>
      <p className="co-sub" role="status">{matches.length} of {figures.length} figures</p>
      <Scroll label="Every figure">
        <table className="mt-table co-table">
          <caption>Every figure</caption>
          <thead><tr><th scope="col">Figure</th><th scope="col">Period</th><th scope="col" className="mt-num">Value</th>
            <th scope="col">Unit and basis</th></tr></thead>
          <tbody>{matches.slice(0, limit).map((record) => (
            <tr key={record.id}><th scope="row">{record.metric}</th><td>{record.period.label}</td>
              <td className="mt-num"><Figure id={record.id} tone="cell" /></td>
              <td className="co-unit-cell">{unitWords(record.unit)} · {basisWords(record.basis)}</td></tr>))}</tbody>
        </table>
      </Scroll>
      {matches.length > limit && <button type="button" className="button co-show-all"
                                          onClick={() => setLimit(matches.length)}>Show all {matches.length}</button>}
    </div>
  );
}

// ---------------------------------------------------------------- mechanisms

function Mechanisms() {
  const { view } = useCompany();
  const m = view.page.mechanisms;
  const first = m.sensitivities.slice(0, 2), rest = m.sensitivities.slice(2);
  return (
    <>
      <h2 className="co-h2">From the copper price to cash</h2>
      <Chain steps={m.steps} />

      <section aria-labelledby="co-sens-title" className="co-sens">
        <h3 id="co-sens-title" className="co-h3">The company's published sensitivities, as published</h3>
        <ul className="co-cards">{first.map((item) => <SensitivityCard key={item.id} item={item} />)}</ul>
        <Line block={m.sensitivity_note} />
        <Fold part="more-sensitivities" title="More published sensitivities" teaser="Gold, molybdenum, noncontrolling
          interests and provisional pricing">
          <ul className="co-cards">{rest.map((item) => <SensitivityCard key={item.id} item={item} />)}</ul>
        </Fold>
      </section>
      <BagdadCard />
    </>
  );
}

function SensitivityCard({ item }: { item: CompanyView["page"]["mechanisms"]["sensitivities"][number] }) {
  const { view } = useCompany();
  const record = view.records[item.record] as FigureRecord;
  return (
    <li className="co-card" data-sensitivity={item.id}>
      <p className="kicker">{item.measure}</p>
      <p className="co-card-value"><Figure id={item.record} /></p>
      <p className="co-card-per">{record.metric}</p>
      <dl className="co-card-terms">
        <dt>Price change</dt><dd>{item.period_text}</dd>
        <dt>Effect on</dt><dd>{item.effect_on}</dd>
      </dl>
      {item.passages && <QuoteFold ids={item.passages} />}
      <p className="co-caption">This is the company's figure for this measure under these conditions. It is not an
        earnings, EBITDA or share-price sensitivity.</p>
    </li>
  );
}

function BagdadCard() {
  const { view } = useCompany();
  const bagdad = view.page.mechanisms.bagdad;
  const news = view.sources.find((source) => source.id === "news-2026-11-04");
  const day = news ? formatDay(news.date) : "";
  return (
    <section className="co-bagdad" aria-labelledby="co-bagdad-title" data-bagdad="">
      <h3 id="co-bagdad-title" className="co-h3">The Bagdad expansion</h3>
      <div className="co-bagdad-part" data-part="decided">
        <p className="co-badge" data-badge="decision">Decision, as stated by the company on {day}</p>
        <Lines blocks={bagdad.decided} tag={false} />
      </div>
      <div className="co-bagdad-part" data-part="estimates">
        <p className="co-badge" data-badge="estimate">Company estimate · stated {day}. Not a result.</p>
        <dl className="co-estimates">{bagdad.estimates.map((item) => (
          <div key={item.record}><dt>{item.label}</dt><dd><Figure id={item.record} /></dd></div>))}</dl>
        <Lines blocks={bagdad.estimate_notes} tag={false} />
      </div>
      <Fold part="bagdad-computed" title="Computed from the company's estimates" teaser="Funding by year and size, as
        this project's arithmetic">
        <dl className="co-estimates">{bagdad.computed.map((item) => (
          <div key={item.record}><dt>{item.label}</dt><dd><Figure id={item.record} /></dd></div>))}</dl>
      </Fold>
      <Fold part="bagdad-changed" title="How the estimate changed" teaser="February, October and November">
        <DataTable table={{ title: "The company's Bagdad statements on four dates", columns: bagdad.change_columns,
          rows: bagdad.change_rows }} />
        <Line block={bagdad.change_note} />
      </Fold>
      <Fold part="bagdad-history" title="The mine"><Lines blocks={bagdad.history} tag={false} /></Fold>
    </section>
  );
}
