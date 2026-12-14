import { useId, useState, type ReactNode } from "react";
import { Figure, Fold, Scroll, Tag, Withheld, Words, useCompany } from "./CompanyBits";
import { ChangeItem, QuoteList, type Go } from "./CompanySkeleton";
import { isFigure, type FigureRecord } from "../companyResearch";
import {
  NON_GAAP_BADGE, directionText, type Answer, type AnswerTable, type BarRole, type Bars, type Block03, type Box,
  type CompanyView03, type Part,
} from "../companySections";
import {
  answerSource, barLayout, barsReasons, periodShort, signedByDirection, whyWithheld,
} from "../companyValeroPage";

// What changed on the Valero Overview (spec
// docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)
// §4): three
// answers, each with its two period rows against 2025, its source line, its lines and a link to its fold; the pointer to
// the market references, which opens them and shows no value; and the three folds, closed until opened. Every number
// is a record's (Figure), shown or withheld; a fold's bars are drawn only when every record of the part is shown, and
// only as barLayout places them. The frontend's own words are the sub-line, "Period", "Line", "Open questions", "Open
// question", "about" and the bars legend.

export const VALERO_ANSWERS_SUB = "Two periods of 2026, each against the same months of 2025: the third quarter (Q3, "
  + "July to September) and the first nine months (9M, January to September). US dollars, millions, unless a line says "
  + "otherwise.";

const ROLE_WORDS: Record<BarRole, string> = {
  driver: "A driver the company quantified: solid adds, outlined takes away",
  part: "A line of the bridge: solid adds, outlined takes away",
  open: "Left over, an open question",
  rounding: "Left over, within rounding",
  total: "The change, drawn from zero",
};

/** The section: the cards, the pointer, the folds. A card's link opens its fold, then scrolls to it and focuses it. */
export function ValeroAnswers({ go, toReferences }: { go: Go; toReferences: () => void }) {
  const { view } = useCompany<CompanyView03>();
  const answers = view.page.answers;
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const toggle = (id: string, now: boolean) => setOpen((before) => {
    if (before.has(id) === now) return before;
    const next = new Set(before);
    if (now) next.add(id); else next.delete(id);
    return next;
  });
  const toFold = (id: string) => {
    toggle(id, true);
    window.setTimeout(() => {
      const fold = document.getElementById(`co-fold-${id}`);
      fold?.scrollIntoView({ block: "start" });
      fold?.querySelector("summary")?.focus({ preventScroll: true });
    }, 0);
  };
  return (
    <section aria-labelledby="co-answers-title" className="co-answers-part" data-answers="">
      <div className="co-section-head">
        <h2 id="co-answers-title">What changed</h2>
      </div>
      <p className="co-sub co-answers-sub">{VALERO_ANSWERS_SUB}</p>
      <div className="co-answers">
        {answers.items.map((item, at) => <AnswerCard key={item.id} item={item} number={at + 1} go={go}
          onMore={() => toFold(item.id)} />)}
      </div>
      <ul className="co-changes co-pointer">
        <ChangeItem change={answers.pointer} link={<button type="button" className="co-more" data-pointer=""
          onClick={toReferences}>Open the market references</button>} />
      </ul>
      <div className="co-answer-folds">
        {answers.items.map((item) => (
          <div key={item.id} id={`co-fold-${item.id}`} className="co-answer-fold" data-fold={item.id}>
            <Fold part={`answer-${item.id}`} title={item.detail.title} teaser={item.detail.teaser}
                  open={open.has(item.id)} onToggle={(now) => toggle(item.id, now)}>
              <Parts parts={item.detail.parts} go={go} />
            </Fold>
          </div>))}
      </div>
    </section>
  );
}

function AnswerCard({ item, number, go, onMore }: { item: Answer; number: number; go: Go; onMore: () => void }) {
  const titleId = `co-answer-${item.id}`;
  return (
    <article className="co-answer" data-answer={item.id} aria-labelledby={titleId}>
      <p id={titleId} className="co-answer-kicker">{number} · {item.title}</p>
      <p className="co-answer-text" data-state={item.answer.state}><Words block={item.answer} /></p>
      <AnswerTableView table={item.table} />
      <SourceLineView table={item.table} />
      {item.lines.map((line, at) => <AnswerLine key={at} block={line} go={go} />)}
      <button type="button" className="co-answer-more" data-more={item.id} onClick={onMore}>
        {item.more} <span aria-hidden="true">↓</span></button>
    </article>
  );
}

/** A card's table: one row per period, its head the period without the year and its months; a withheld row says why. */
function AnswerTableView({ table }: { table: AnswerTable }) {
  const { view } = useCompany<CompanyView03>();
  return (
    <table className="co-mini" data-answer-table="">
      <thead>
        <tr><th scope="col">Period</th>{table.columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr>
      </thead>
      <tbody>
        {table.rows.map((row) => {
          const first = row.ids[0] ? view.records[row.ids[0]] : undefined;
          const period = isFigure(first) ? first.period : null;
          const why = row.ids.map((id) => (id ? whyWithheld(id, view.records) : null)).find((found) => found) ?? null;
          return [
            <tr key={row.label} data-row={row.label} data-period={period?.kind}>
              <th scope="row"><span aria-hidden="true">{period ? <PeriodHead text={periodShort(period)} /> : row.label}</span>
                <span className="visually-hidden">{row.label}</span></th>
              {row.ids.map((id, at) => <td key={at}>{id ? <Figure id={id} tone="cell" mode={at === 2 ? "signed" : null} />
                : <span className="co-dash" aria-label="not given">—</span>}</td>)}
            </tr>,
            why ? <tr key={`${row.label}-why`} className="co-row-why" data-why={row.label}>
              <td colSpan={row.ids.length + 1}><Withheld problem={why} /></td></tr> : null,
          ];
        })}
      </tbody>
    </table>
  );
}

/** A row head that breaks, on a phone, only after its period's dot ("Q3 ·" above "Jul–Sep"). */
function PeriodHead({ text }: { text: string }) {
  const [label, months] = text.split(" · ");
  if (months === undefined) return <>{text}</>;
  return <><span className="co-nowrap">{label} ·</span> <span className="co-nowrap">{months}</span></>;
}

/** The source line: the basis, GAAP or the Non-GAAP badge, and each row's period, source and page. */
function SourceLineView({ table }: { table: AnswerTable }) {
  const { view } = useCompany<CompanyView03>();
  const line = answerSource(table, view);
  return (
    <p className="co-answer-source" data-source-line="">
      {line.basis} · {line.nonGaap ? <span className="co-nongaap" data-non-gaap="">{NON_GAAP_BADGE}</span> : "GAAP"}
      {line.rows.map((row, at) => <span key={at}> · {row.period}: {row.source}, {row.page}</span>)}
    </p>
  );
}

/** One line of a card or a fold: its tag, the Non-GAAP badge when it names a non-GAAP figure, its words, a link to Open
 * questions when it goes there, and the company's words: behind "Source" in a card, open in a fold for a reason. */
function AnswerLine({ block, go, quotesOpen = false }: { block: Block03; go?: Go; quotesOpen?: boolean }) {
  const { view } = useCompany<CompanyView03>();
  const [shown, setShown] = useState(false);
  const id = useId();
  const quotes = block.state === "available" ? block.passages : [];
  const nonGaap = block.refs.some((ref) => {
    const record = view.records[ref];
    return isFigure(record) && record.non_gaap === true;
  });
  const behind = quotes.length > 0 && !quotesOpen;
  return (
    <div className="co-line co-answer-line" data-kind={block.kind} data-state={block.state} data-go={block.go}>
      <p>
        <Tag kind={block.kind} />{" "}
        {nonGaap && <><span className="co-nongaap" data-non-gaap="">{NON_GAAP_BADGE}</span>{" "}</>}
        <Words block={block} />
        {block.go === "questions" && go && <>{" "}<button type="button" className="co-more" data-go="questions"
          onClick={() => go("questions")}>Open questions</button></>}
        {behind && <>{" "}<button type="button" className="co-quote-button" aria-expanded={shown} aria-controls={id}
          onClick={() => setShown(!shown)}>{shown ? "Hide the source" : "Source"}</button></>}
      </p>
      {quotes.length > 0 && (quotesOpen ? <QuoteList ids={quotes} />
        : <div id={id} hidden={!shown}><QuoteList ids={quotes} /></div>)}
    </div>
  );
}

function Parts({ parts, go }: { parts: Part[]; go: Go }) {
  return <>{parts.map((part, at) => <PartView key={at} part={part} go={go} />)}</>;
}

function PartView({ part, go }: { part: Part; go: Go }): ReactNode {
  if ("kind" in part && "segments" in part) {
    return <AnswerLine block={part} go={go} quotesOpen={part.kind === "company_reason"} />;
  }
  if ("heading" in part) return <h3 className="co-h4 co-answer-heading">{part.heading}</h3>;
  if ("table" in part) return <DetailTable table={part.table} />;
  if ("bars" in part) return <BarsView bars={part.bars} go={go} />;
  if ("boxes" in part) return <Boxes boxes={part.boxes} go={go} />;
  if ("passages" in part) return <QuoteList ids={part.passages} />;
  return (
    <div className="co-open" data-open="">
      <p className="co-open-label">Open question</p>
      <AnswerLine block={part.open} go={go} />
    </div>
  );
}

/** A fold's table: its rows' roles (a group as a heading row, a subtotal ruled), each change or effect signed, a row's
 * note beneath it, and a withheld row's reason. In a box, each cell reads in its own unit, with the company's word. */
function DetailTable({ table, prose = false }: { table: AnswerTable; prose?: boolean }) {
  const { view } = useCompany<CompanyView03>();
  const signed = table.columns.map((column) => /^(?:Change|Effect)/.test(column));
  return (
    <Scroll label={table.columns.join(", ")}>
      <table className={`mt-table co-table co-detail-table${prose ? " co-box-table" : ""}`} data-detail-table="">
        <thead>
          <tr><th scope="col">Line</th>{table.columns.map((column) => <th key={column} scope="col"
            className="mt-num">{column}</th>)}</tr>
        </thead>
        <tbody>
          {table.rows.map((row) => {
            if (row.role === "group") {
              return <tr key={row.label} className="co-group" data-row={row.label}>
                <th scope="colgroup" colSpan={row.ids.length + 1}>{row.label}</th></tr>;
            }
            const why = row.ids.map((id) => (id ? whyWithheld(id, view.records) : null)).find((found) => found) ?? null;
            return [
              <tr key={row.label} data-row={row.label} data-role={row.role}
                  className={row.role === "subtotal" ? "co-subtotal" : undefined}>
                <th scope="row">{row.label}</th>
                {row.ids.map((id, at) => <td key={at} className="mt-num">{id ? <Cell id={id} prose={prose}
                  signed={signed[at]} /> : <span className="co-dash" aria-label="not given">—</span>}</td>)}
              </tr>,
              row.note ? <tr key={`${row.label}-note`} className="co-row-note" data-note={row.label}>
                <td colSpan={row.ids.length + 1}><Words block={row.note} /></td></tr> : null,
              why ? <tr key={`${row.label}-why`} className="co-row-why" data-why={row.label}>
                <td colSpan={row.ids.length + 1}><Withheld problem={why} /></td></tr> : null,
            ];
          })}
        </tbody>
      </table>
    </Scroll>
  );
}

function Cell({ id, prose, signed }: { id: string; prose: boolean; signed: boolean }) {
  const { view } = useCompany<CompanyView03>();
  if (!prose) return <Figure id={id} tone="cell" mode={signed ? "signed" : null} />;
  const record = view.records[id];
  const word = isFigure(record) && record.state === "available" ? directionText(record) : null;
  return <><Figure id={id} />{word && <span className="co-direction" data-direction={word}> {word}</span>}</>;
}

function Boxes({ boxes, go }: { boxes: Box[]; go: Go }) {
  return (
    <div className="co-boxes">
      {boxes.map((box) => (
        <section key={box.title} className="co-box" data-box={box.title} aria-label={box.title}>
          <p className="co-box-title">{box.title}</p>
          {box.parts.map((part, at) => "table" in part ? <DetailTable key={at} table={part.table} prose />
            : <PartView key={at} part={part} go={go} />)}
        </section>))}
    </div>
  );
}

/** A bars part: each panel's rows on one shared scale, each value in words beside its bar; when a record is withheld
 * no bar is drawn, each value reads as its figure ("Withheld"), and the part says every distinct reason. */
function BarsView({ bars, go }: { bars: Bars; go: Go }) {
  const { view } = useCompany<CompanyView03>();
  const layout = barLayout(bars, view.records);
  const reasons = layout ? [] : barsReasons(bars, view.records);
  const roles = [...new Set(bars.panels.flatMap((panel) => panel.rows.map((row) => row.role)))];
  return (
    <div className="co-bars" data-bars="" data-drawn={layout ? "yes" : "no"}>
      {bars.panels.map((panel, p) => (
        <section key={panel.title} className="co-bars-panel" data-bars-panel={p} aria-label={panel.title}>
          <p className="co-bars-title">{panel.title}</p>
          {panel.lead && <AnswerLine block={panel.lead} go={go} />}
          <ul className="co-bar-rows">
            {panel.rows.map((row, r) => {
              const look = layout?.[p][r];
              return (
                <li key={row.record} className="co-bar-row" data-role={row.role} data-record={row.record}>
                  <span className="co-bar-label">{row.label}</span>
                  {look && <span className="co-bar-track" aria-hidden="true">
                    <span className="co-bar" data-role={row.role} data-adds={look.adds ? "yes" : "no"}
                          style={{ left: `${look.left}%`, width: `${look.width}%` }} /></span>}
                  <span className="co-bar-value"><BarValue id={row.record} role={row.role} /></span>
                </li>);
            })}
          </ul>
          {panel.note && <AnswerLine block={panel.note} go={go} />}
        </section>))}
      {reasons.map((why) => <p key={why} className="co-bars-why" data-bars-why=""><Withheld problem={why} /></p>)}
      {layout && <p className="co-legend co-bars-legend" data-bars-legend="">
        {roles.map((role) => <span key={role}><i className="co-bar-sample" data-role={role} aria-hidden="true" />
          {ROLE_WORDS[role]}</span>)}</p>}
    </div>
  );
}

/** A bar's value in words: a driver as "about", the sign of the company's word and its size; any other row signed. */
function BarValue({ id, role }: { id: string; role: BarRole }) {
  const { view } = useCompany<CompanyView03>();
  const record = view.records[id] as FigureRecord;
  if (role !== "driver" || record.state !== "available") return <Figure id={id} mode="signed" />;
  return <>about {signedByDirection(record)}<Figure id={id} mode="size" /></>;
}
