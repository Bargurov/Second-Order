import { Fragment, useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { useLoad } from "../api";
import { Skeleton } from "./Chrome";
import {
  BADGE_TITLE, CompanyContext, dateLine, Figure, Fold, KindBadge, Line, Lines, Tag, useCompany, Withheld, Words,
  type BadgeKind, type CompanyCore, type Reading,
} from "./CompanyBits";
import { TabList } from "./MetalsBits";
import { fetchCompany, figureKind, isFigure, type Change, type FigureRecord, type Step } from "../companyResearch";
import type { Block03, Tile03 } from "../companySections";
import { formatDay } from "../format";

// The company pages' shared skeleton (spec 2026-11-16 section 7.2): the loader, the header with crumbs, kicker, title,
// question and status line, the tabs kept in the hash, the overview's first screen (summary, key figures, what changed),
// the figure detail beside the value, the open questions and the sources. Each company gives its tabs, its crumbs, its
// reading of figures (CompanyBits' Reading) and its own panels; FCX's are in CompanyFcx.tsx, Valero's in
// CompanyValero.tsx. Moved from pages/CompanyPage.tsx without a change of behaviour for FCX.

export interface TabSpec<T extends string = string> { id: T; label: string }
export type Go = (tab: string, sub?: string | null) => void;

/** The tab and its view a hash opens: "#numbers:nine-months", "#scenarios:cash-flow"; anything else is the overview. */
export function fromHash(hash: string, tabs: readonly TabSpec[], withSub: readonly string[]):
  { tab: string; numbers: string | null } {
  const [tab, sub] = hash.replace(/^#/, "").split(":");
  return tabs.some((item) => item.id === tab) ? { tab, numbers: withSub.includes(tab) ? sub ?? null : null }
    : { tab: "overview", numbers: null };
}
export const hashFor = (tab: string, numbers: string | null, withSub: readonly string[]) =>
  tab === "overview" ? "" : `#${tab}${withSub.includes(tab) && numbers ? `:${numbers}` : ""}`;

/** A company's reply read once, with the loading skeleton and a refusal or an error in words, and a retry. */
export function CompanyLoad({ id, name, short, children }: {
  id: string; name: string; short: string; children: (view: CompanyCore, reload: () => void) => ReactNode;
}) {
  const [loaded, retry] = useLoad((signal) => fetchCompany(id, signal), `company-${id}`);
  useEffect(() => { document.title = `${name} · Second Order`; }, [name]);
  if (loaded.state === "loading") return <Skeleton />;
  if (loaded.state !== "ready") {
    return (
      <section className="state-panel" role="alert" data-company-error="">
        <p>The {short} research could not be shown: {loaded.message}</p>
        <button type="button" className="button" onClick={retry}>Try again</button>
      </section>
    );
  }
  return <>{children(loaded.data, retry)}</>;
}

/** The page: header and status line, the tabs (the panel of the open tab only is built), and the figure detail. */
export function CompanyShell({ company, view, reload, reading, crumbs, tabs, withSub, withheldNote, panel, detail }: {
  company: string; view: CompanyCore; reload: () => void; reading: Reading; crumbs: ReactNode;
  tabs: readonly TabSpec[]; withSub: readonly string[];
  /** Said after the count when a document is not verified (FCX's sentence); left out, the status line says nothing more. */
  withheldNote?: string;
  panel: (tab: string, sub: string | null, go: Go) => ReactNode;
  /** More lines for the figure detail, before its record id (Valero's classification and cross-checks). */
  detail?: (record: FigureRecord) => ReactNode;
}) {
  const [{ tab, numbers }, setPlace] = useState(() => fromHash(window.location.hash, tabs, withSub));
  const [shown, setShown] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const follow = () => setPlace(fromHash(window.location.hash, tabs, withSub));
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, [tabs, withSub]);
  const go: Go = (next, sub = null) => {
    setPlace({ tab: next, numbers: sub });
    window.history.replaceState(window.history.state, "",
      `${window.location.pathname}${window.location.search}${hashFor(next, sub, withSub)}`);
  };
  const open = useCallback((id: string, from: HTMLElement | null) => {
    if (from) opener.current = from;
    setShown(id);
  }, []);
  const close = useCallback(() => {
    setShown(null);
    window.requestAnimationFrame(() => opener.current?.focus());
  }, []);
  const context = useMemo(() => ({ view, open, reload, reading }), [view, open, reload, reading]);
  const page = view.page;
  const allShown = view.verified === view.sources.length;
  const props = (id: string) => ({ role: "tabpanel", id: `co-panel-${id}`, "aria-labelledby": `co-tab-${id}`,
    hidden: tab !== id, tabIndex: tab === id ? 0 : undefined, className: "mt-panel co-panel", "data-panel": id });
  return (
    <CompanyContext.Provider value={context}>
      <article className="library-case mt-page co-page" data-company={company}>
        <nav className="library-crumbs" aria-label="Sectors">{crumbs}</nav>
        <header className="library-case-header mt-header co-header" aria-labelledby="co-title">
          <p className="kicker">{page.company.kicker}</p>
          <h1 id="co-title">{page.company.name} ({page.company.short})</h1>
          <p className="mt-lead">{page.question}</p>
          <p className={`mt-status${allShown ? "" : " is-withheld"}`} data-read={allShown ? "available" : "withheld"}
             data-verified={view.verified}>
            <span className="mt-status-dot" aria-hidden="true" />
            {view.verified} of {view.sources.length} source files match their acquisition records.
            {!allShown && withheldNote && ` ${withheldNote}`} Figures to {formatDay(page.figures_to)}.{" "}
            <span className="mt-status-aside">No valuation, target price or advice.</span>
          </p>
          {!view.displayApprovedOn && <p className="co-stamp" data-review="draft">
            {page.review?.author === "Owner" ? "Owner draft" : "AI draft"} · Awaiting approval for display
          </p>}
        </header>

        <TabList label="Company page" className="mt-tabs co-tabs" tabs={tabs} active={tab} onSelect={(id) => go(id)}
                 idFor={(id) => `co-tab-${id}`} panelFor={(id) => `co-panel-${id}`} />
        {tabs.map((item) => <section key={item.id} {...props(item.id)}>{tab === item.id && panel(item.id, numbers, go)}</section>)}
      </article>
      {shown !== null && <FigureDetail id={shown} onClose={close} extra={detail} />}
    </CompanyContext.Provider>
  );
}

export function Legend() {
  return (
    <p className="co-legend" data-legend="">
      {([["published", "Reported"], ["estimate", "Company estimate"], ["computed", "Computed by this project"]] as
        [BadgeKind, string][]).map(([kind, words]) => <span key={kind}><KindBadge kind={kind} /> {words}</span>)}
      <span>Click a figure for its source and page</span>
    </p>
  );
}

// ---------------------------------------------------------------- overview: the first screen

/** The first screen: the short summary with its fold, the key figures, what changed; then `after` (Valero's
 * three-measures card) and the reading guide in a fold. `link` adds a control to a change line. `top` (Valero's
 * answers, spec 2026-12-03) is drawn first, in place of the what-changed list, which is then not drawn. */
export function Overview({ summaryTeaser, changesSub, guideTeaser, after, link, top }: {
  summaryTeaser: string; changesSub?: string; guideTeaser: string; after?: ReactNode;
  link?: (change: Change) => ReactNode; top?: ReactNode;
}) {
  const { view } = useCompany<CompanyCore>();
  const page = view.page;
  return (
    <>
      {top}
      <div className={`co-first${top ? " co-first-after-top" : ""}`}>
        <section className="co-summary" aria-labelledby="co-summary-title">
          <div className="co-section-head">
            <h2 id="co-summary-title">In brief</h2>
          </div>
          <div className="co-summary-text">
            {page.summary.map((block, at) => <Line key={at} block={block} tag={false} />)}
          </div>
          <Fold part="summary-more" title="The fuller summary" teaser={summaryTeaser}>
            <Lines blocks={page.summary_more} />
          </Fold>
        </section>
        <section aria-labelledby="co-figures-title" className="co-first-side">
          <div className="co-section-head"><h2 id="co-figures-title">Key figures</h2></div>
          <ul className="co-tiles">{page.tiles.map((tile) => <TileCard key={tile.id} tile={tile} />)}</ul>
          <Legend />
        </section>
        {!top && <section aria-labelledby="co-changes-title" className="co-changes-part">
          <div className="co-section-head">
            <h2 id="co-changes-title">What changed</h2>
            <p className="co-sub">{changesSub}</p>
          </div>
          <ul className="co-changes">{(page.changes ?? []).map((change) => <ChangeItem key={change.id} change={change}
            link={link?.(change)} />)}</ul>
        </section>}
      </div>
      {after}
      <Fold part="reading-guide" title="How to read these figures" teaser={guideTeaser}>
        <Lines blocks={page.reading_guide} tag={false} />
      </Fold>
    </>
  );
}

/** A key figure: its period, value, unit and basis, its comparison when it has one, and its note behind a button (an
 * AI reading there carries its tag, as every reading does). */
export function TileCard({ tile }: { tile: Tile03 }) {
  const { view, reading } = useCompany<CompanyCore>();
  const [open, setOpen] = useState(false);
  const noteId = useId();
  const record = view.records[tile.value] as FigureRecord;
  const compare = tile.compare === undefined ? null : view.records[tile.compare] as FigureRecord;
  return (
    <li className="co-tile" data-tile={tile.id} data-state={record.state}>
      <p className="co-tile-label">{tile.label}<span className="co-tile-period"> · {record.period.label}</span></p>
      <p className="co-tile-value"><Figure id={tile.value} tone="tile" /></p>
      <p className="co-tile-unit">{reading.units(record.unit)} · {reading.basis(record.basis)}{reading.mark?.(record)}</p>
      {compare && tile.compare && <p className="co-tile-compare">{tile.compare_label}: <Figure id={tile.compare} />
        <span className="co-sub"> · {compare.period.label}</span></p>}
      {tile.note && <>
        <button type="button" className="co-tile-note-button" aria-expanded={open} aria-controls={noteId}
                data-note-button={tile.id} onClick={() => setOpen(!open)}>{tile.note_label ?? "Note"}</button>
        <p id={noteId} className="co-tile-note" hidden={!open}>{tile.note.kind === "reading" && <><Tag kind="reading" />{" "}
          </>}<Words block={tile.note} /></p>
      </>}
    </li>
  );
}

/** A what-changed line: its tag and words, its fixed caption if it has one, and the why and how behind a button. */
export function ChangeItem({ change, link }: { change: Change; link?: ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = `co-change-${change.id}`;
  const caption = (change as Change & Block03).caption;
  return (
    <li className="co-change" data-change={change.id} data-state={change.state}>
      <p><Tag kind={change.kind} /> <Words block={change} />{" "}{link}{link && " "}
        <button type="button" className="co-more" aria-expanded={open} aria-controls={id}
                onClick={() => setOpen(!open)}>{open ? "Less" : "Why and how"}</button></p>
      {caption && <p className="co-ref-caption" data-caption="">{caption}</p>}
      <div id={id} className="co-change-detail" hidden={!open}>
        {change.passages.length > 0 && change.state === "available" && <QuoteList ids={change.passages} />}
        <Lines blocks={change.detail} />
      </div>
    </li>
  );
}

export function QuoteList({ ids }: { ids: string[] }) {
  const { view, reading } = useCompany<CompanyCore>();
  return <div className="co-quotes">{ids.map((pid) => {
    const passage = view.passages[pid];
    return passage.state === "available" ? <figure key={pid} className="co-quote" data-passage={pid}>
      <blockquote>“{passage.quote}”</blockquote>
      <figcaption>{reading.short(passage.source)}, page {passage.printed_page ?? passage.page}</figcaption>
    </figure> : <Withheld key={pid} problem={passage.problem} />;
  })}</div>;
}

export function QuoteFold({ ids }: { ids: string[] }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <>
      <button type="button" className="co-quote-button" aria-expanded={open} aria-controls={id}
              onClick={() => setOpen(!open)}>{open ? "Hide the company's words" : "The company's words"}</button>
      <div id={id} hidden={!open}><QuoteList ids={ids} /></div>
    </>
  );
}

// ---------------------------------------------------------------- the mechanism chain

export const LINK_WORDS: Record<Step["link"], string> = {
  stated: "Stated in a source", conditional: "Conditional mechanism", not_measured: "Not measured" };

/** The exposure map's chain: each step's line (solid, dashed, dotted, no arrowheads), its kind and its lines. */
export function Chain({ steps }: { steps: Step[] }) {
  return (
    <ol className="co-chain">{steps.map((step) => (
      <li key={step.id} className="co-step" data-link={step.link} data-step={step.id}>
        <h3>{step.title} <span className="co-link-tag" data-link={step.link}>{LINK_WORDS[step.link]}</span></h3>
        <Lines blocks={step.blocks} />
      </li>))}</ol>
  );
}

// ---------------------------------------------------------------- questions and method

export function Questions() {
  const { view } = useCompany<CompanyCore>();
  return (
    <>
      <h2 className="co-h2">Open questions</h2>
      {view.page.questions.map((group) => (
        <section key={group.id} aria-labelledby={`co-q-${group.id}`} data-questions={group.id}>
          <h3 id={`co-q-${group.id}`} className="co-h3">{group.title}</h3>
          <Lines blocks={group.items} tag={false} />
        </section>))}
    </>
  );
}

/** The sources with their date kinds and checks, refused requests, how figures are checked, the kinds, and what the
 * page does not do. `kinds` adds a company's own marks to the list of kinds. */
export function Method({ kinds }: { kinds?: ReactNode }) {
  const { view } = useCompany<CompanyCore>();
  return (
    <>
      <h2 className="co-h2">Method and sources</h2>
      {view.displayApprovedOn && <p className="co-stamp" data-review="approved">
        Drafted by AI · Approved for display by the owner on {formatDay(view.displayApprovedOn)}
      </p>}
      <ul className="co-sources">{view.sources.map((source) => (
        <li key={source.id} data-source={source.id} data-state={source.state}>
          <p className="co-source-title"><a className="library-external" href={source.url} target="_blank"
                                            rel="noreferrer">{source.title}</a></p>
          <p className="co-source-meta">{source.form} · period to {formatDay(source.period_end)} · {dateLine(source.date,
            source.date_kind)}</p>
          <p className="co-source-state" data-state={source.state}><strong>{source.state === "verified" ? "Verified"
            : source.state === "missing" ? "Missing" : "Changed"}:</strong> {source.detail}</p>
          <Fold part={`source-${source.id}`} title="Details">
            <dl className="co-source-details">
              <dt>Date</dt><dd>{source.date_kind}</dd>
              <dt>Host</dt><dd>{source.host}</dd>
              <dt>Retrieved</dt><dd>{source.retrieved_at}</dd>
              <dt>Size</dt><dd>{source.bytes.toLocaleString("en-US")} bytes</dd>
              <dt>SHA-256</dt><dd><code>{source.sha256}</code></dd>
              <dt>Acquisition</dt><dd>{source.acquisition}</dd>
              <dt>Terms</dt><dd>{source.terms}</dd>
            </dl>
          </Fold>
        </li>))}</ul>
      {view.requests.length > 0 && (
        <p className="co-plain" data-requests="">A request that was refused is kept as a record, not as a source:{" "}
          {view.requests.map((request) => `approval ${request.approval_id}, attempt ${request.n}, HTTP ${
            request.http_status ?? "none"} (${request.outcome})`).join("; ")}.</p>)}
      <h3 className="co-h3">How figures are checked</h3>
      <Lines blocks={view.page.method.checks} tag={false} />
      <h3 className="co-h3">Kinds</h3>
      <dl className="co-kinds">
        {(["published", "estimate", "computed", "withheld"] as BadgeKind[]).map((kind) => (
          <div key={kind}><dt><KindBadge kind={kind} /></dt><dd>{BADGE_TITLE[kind]}</dd></div>))}
        {(["observation", "company_reason", "estimate", "reading"] as const).map((kind) => (
          <div key={kind}><dt><Tag kind={kind} /></dt><dd>{kind === "reading"
            ? "How this analysis connects the reported facts"
            : kind === "observation" ? "What the documents report" : kind === "company_reason"
              ? "The company's own explanation, with its words behind the Source button"
              : "What the company plans or estimates; not a result"}</dd></div>))}
        {kinds}
      </dl>
      <h3 className="co-h3">What this page does not do</h3>
      <Lines blocks={view.page.method.not_doing} tag={false} />
    </>
  );
}

// ---------------------------------------------------------------- the figure detail

function FigureDetail({ id, onClose, extra }: { id: string; onClose: () => void;
  extra?: (record: FigureRecord) => ReactNode }) {
  const { view, open, reading } = useCompany<CompanyCore>();
  const record = view.records[id];
  const panel = useRef<HTMLElement | null>(null);
  useEffect(() => { panel.current?.focus(); }, [id]);
  useEffect(() => {
    const key = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [onClose]);
  if (!isFigure(record)) return null;
  const shown = record.state === "available";
  const kind: BadgeKind = shown ? figureKind(record) : "withheld";
  const source = record.kind === "published" ? view.sources.find((item) => item.id === record.source) : undefined;
  return (
    <aside className="co-detail" aria-labelledby="co-detail-title" tabIndex={-1} ref={panel} data-detail={id}>
      <header className="co-detail-head">
        <p className="kicker">Figure detail</p>
        <button type="button" className="co-detail-close" onClick={onClose}>Close</button>
      </header>
      <h2 id="co-detail-title">{record.metric}</h2>
      <p className="co-detail-value">{shown ? reading.figure(record) : "Not shown"} <KindBadge kind={kind} /></p>
      <dl className="co-detail-list">
        <dt>Kind</dt><dd>{BADGE_TITLE[kind]}</dd>
        <dt>Period</dt><dd>{record.period.label}{record.period.start ? ` (${record.period.start} to ${record.period.end})`
          : ` (to ${record.period.end})`}</dd>
        <dt>Unit</dt><dd>{record.unit}</dd>
        <dt>Basis</dt><dd>{reading.basis(record.basis)}</dd>
        {!shown && <><dt>Why it is not shown</dt><dd data-problem="">{record.problem}</dd></>}
        {record.kind === "published" && source && <>
          <dt>Source</dt><dd>{source.title}</dd>
          <dt>Date</dt><dd>{dateLine(source.date, source.date_kind)}</dd>
          <dt>Page</dt><dd>{record.printed_page ?? record.page} (file page {record.page})</dd>
          {record.location && <><dt>Where</dt><dd>{record.location}{shown && record.row ? `; row "${record.row}"` : ""}
            {shown && record.column ? `; column "${record.column}"` : ""}</dd></>}
          {shown && record.quote && <><dt>Quote</dt><dd><blockquote className="co-detail-quote">“{record.quote}”</blockquote></dd></>}
        </>}
        {record.kind === "computed" && <>
          <dt>Formula</dt><dd><code>{record.formula}</code></dd>
          <dt>Inputs</dt><dd><ul className="co-inputs">{Object.entries(record.inputs).map(([name, ref]) => {
            const input = view.records[ref] as FigureRecord | undefined;
            return <li key={name}><code>{name}</code> ={" "}
              <button type="button" className="co-link-button" onClick={() => open(ref, null)}>{input?.metric ?? ref}, {
                input?.period.label}</button>{input && input.state === "available" ? `: ${reading.cell(input)}` : ""}</li>;
          })}</ul></dd>
          <dt>Rounding</dt><dd>{record.decimals} decimal places, half to even, from exact inputs</dd>
          {shown && record.basis_mix && <><dt>Bases</dt><dd>{record.basis_mix}</dd></>}
          {shown && record.period_mix && <><dt>Periods</dt><dd>{record.period_mix}</dd></>}
          {shown && record.unit_mix && <><dt>Units</dt><dd>{record.unit_mix}</dd></>}
          {(record.assumptions ?? []).map((aid) => {
            const assumption = view.records[aid];
            if (assumption?.kind !== "assumption") return null;
            return <Fragment key={aid}><dt>Assumption</dt><dd className="co-assumption" data-assumption={aid}>{
              assumption.state === "available" && assumption.statement !== null ? assumption.statement
                : <Withheld problem={assumption.problem} />}</dd></Fragment>;
          })}
        </>}
        {shown && record.note && <><dt>Note</dt><dd>{record.note}</dd></>}
        {extra?.(record)}
        <dt>Record</dt><dd><code>{record.id}</code></dd>
      </dl>
    </aside>
  );
}
