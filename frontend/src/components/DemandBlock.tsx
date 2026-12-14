import { DemandOpener as Opener } from "./DemandOpener";
import { useId, useState } from "react";
import type { Mineral } from "../metals";
import { DRAWING_ALT, DRAWING_IDS, type DrawingId } from "../demandDrawings";
import { DRAWING_URL } from "../demandDrawingUrls";
import { rangeBar, rangeStyle, upperBar } from "../demandFigure";
import {
  AI_TAG, arrowLine, arrowSymbol, BLOCK_TEASER, caption, CHANGE, CHANGE_HEADING, changeSource, cutsTeaser, DT_KIND,
  DT_OUT_OF, DT_SOURCE, DT_YEAR, DT_YEARS, enlarged, FIGURE_CAPTION, FIGURES_CAPTION, fill, FIRST_EXAMPLE, FOLD_CUTS,
  FOLD_ENERGY, FOLD_FIGURES, FOLD_FIGURES_TEASER, formula, IEA_STAMP, ILLUSTRATION, INTRO, KEY_HEADING,
  KEY_MARKS, kindLine, kt, LEAD_HEADING, leadCloser, LEGEND_DASHED, LEGEND_GOLD, LEGEND_SOLID, lowerHead, lowerRight,
  MARKS, MARKS_HEADING, MOVES, NOT_CHECKED, NOT_SHOWN, NOT_SHOWN_HEADING, NOT_STATED_TAG, NO_RISE_CHIP, noRise, num,
  NUMBERS_FULL_HEADING,
  NUMBERS_HEADING, numbersSource, ofKt, OTHER_STAMP, otherCloser, OTHERS_HEADING, OTHERS_ORDER, PART_BAR, PART_BAR_FALL,
  PART_TILE, partFormula, partKind, partOutOf, partSource, partsLine, partTileLine, plateCloser, quoteWithheld, rangeLine,
  READ_APART, readApart, readApartNoRise, REASON_HEADING, REASON_INTRO, ROW_KT, ROW_NAMED, SCENARIO_LABEL, SHARE_BAR,
  SHARE_KIND, SHARE_TILE, shareFormula, shareOutOf, shareSource, shareTileLine, SHEET_ROW, signed, SMALLER_LINE,
  SMALLER_PART, SMALLER_SHARE, smallerHeading, standing, STEPS_AFTER, STEPS_BEFORE, STEPS_HEADING, summaryPart,
  summaryShare, TITLE, TOTAL_ROW, TOTALS_INTRO, TOTALS_ONE, totalsTwo, TWO_TOTALS_HEADING, underLower, underUpper,
  UNCHECKED, UNCHECKED_PLATE, upperHead, upperRight, VERIFIED, YEAR_LABEL, years,
} from "../demandCopy";
import { changeOf, excessSign, twoTotals, type CopperDemand, type DemandPassage, type DemandRecord } from "../metalsDemand";
import { DEMAND_YEARS, SCENARIOS, type MetalParts } from "../metalsSections";
import { Passages, QUOTED_LABEL, QUOTED_NOTE, SourceBlock, Withheld } from "./MetalsBlocks";
import { Fold, items, Scroll, str, strings, YearCell, YearHead } from "./MetalsBits";
import type { Picked } from "./MetalsCompare";
import { UsesBody, usesTeaser } from "./MetalUses";

type Figures = CopperDemand["figures"];
type Arrow = "up" | "down" | "mixed";
type Text = Record<string, unknown>;
const LEAD = "Electric vehicles";
const OTHER = "Other uses";
const DEFAULT_SCENARIO = "steps";

/** The chosen column of the IEA's sheet: a scenario key, its name as the IEA prints it, and an end year. */
interface Column { scenario: string; name: string; year: string }

/** One use's figures in 2025 and in the chosen column, as the reply holds them (the change is exact, metalsDemand). */
interface UseFigures {
  use: string; row: number; base: string; end: string; change: string; share: string; part: string | null; falls: boolean;
}

const scenarioName = (id: string) => SCENARIOS.find(([key]) => key === id)?.[1] ?? id;
const recordOf = (f: Figures, use: string): DemandRecord => f.rows.find((row) => row.label === use) as DemandRecord;
function figuresOf(f: Figures, use: string, { scenario, year }: Column): UseFigures {
  const record = recordOf(f, use);
  const column = f.columns[scenario][year];
  const end = record.columns[scenario][year];
  return { use, row: record.row, base: record.base, end, change: changeOf(record.base, end), share: f.shares[use],
    part: column.parts?.[use] ?? null, falls: column.falls.includes(use) };
}
const drawingOf = (value: unknown): DrawingId | null =>
  (DRAWING_IDS as readonly string[]).includes(str(value)) ? (str(value) as DrawingId) : null;
/** The passages a use or a step names, in its order; one the reply does not hold reads as missing. */
const passagesOf = (part: CopperDemand, ids: string[]): DemandPassage[] => ids.map((id) => part.passages[id] ?? {
  id, source: id, title: null, publisher: null, edition: null, edition_date: null, page: 0, paragraph: 0, label: null,
  note: null, quote: null, state: "missing", problem: "The passage is not in the reply",
});
const verified = (passage: DemandPassage) => passage.state === "verified" && passage.quote !== null;

/** The text with `strong` set in bold where it first occurs. */
function Bold({ text, strong }: { text: string; strong: string }) {
  const at = text.indexOf(strong);
  if (strong === "" || at < 0) return <>{text}</>;
  return <>{text.slice(0, at)}<strong>{strong}</strong>{text.slice(at + strong.length)}</>;
}
/** "1" in a solid frame, "2" in a dashed one, matching the two tiles (never a circled digit). */
function Badge({ kind }: { kind: "solid" | "dashed" }) {
  return <span className={`dm-badge dm-badge-${kind}`} aria-hidden="true">{kind === "solid" ? "1" : "2"}</span>;
}

/**
 * What drives demand: copper's main uses as plates, each with a drawing, one sentence on why it takes copper, and two
 * numbers kept apart, its share of all copper demand in 2025 and its part of the IEA's projected rise (spec 2026-11-24,
 * sections 2 to 5, with round two). Electric vehicles lead with the two-totals figure; Other uses follows; then the
 * other main uses, the smaller ones, the caption and three folds that carry what "Industrial uses" showed. The
 * scenario and end-year selects change the projected figures only; the 2025 numbers stay the same.
 */
export function DemandBlock({ pick, part, parts, mineral, ieaProblem, iea }: {
  pick: Picked; part: CopperDemand; parts: MetalParts; mineral: Mineral | null; ieaProblem: string; iea: boolean;
}) {
  const [scenario, setScenario] = useState(DEFAULT_SCENARIO);
  const [year, setYear] = useState(DEMAND_YEARS[0]);
  const id = useId();
  const f = part.figures;
  const column: Column = { scenario, name: scenarioName(scenario), year };
  const standard = f.order.filter((use) => use !== LEAD && use !== OTHER);
  return (
    <section className="dm-block" data-demand="" aria-label={`${pick.name}: ${TITLE}`}>
      <details className="mt-fold dm-fold" open>
        <summary>
          <span className="mt-fold-title">{TITLE}</span>
          <span className="mt-fold-teaser">{BLOCK_TEASER}</span>
        </summary>
        <div className="dm-body">
          <p className="dm-intro">{INTRO}</p>
          <ul className="dm-legend">
            <li><span className="dm-swatch dm-swatch-solid" aria-hidden="true" />{LEGEND_SOLID}</li>
            <li><span className="dm-swatch dm-swatch-dashed" aria-hidden="true" />{LEGEND_DASHED}</li>
            <li><span className="dm-swatch dm-swatch-gold" aria-hidden="true" />{LEGEND_GOLD}</li>
          </ul>
          <div className="dm-controls">
            <label className="dm-control" htmlFor={`${id}-scenario`}>{SCENARIO_LABEL}
              <select id={`${id}-scenario`} data-demand-scenario="" value={scenario}
                      onChange={(event) => setScenario(event.target.value)}>
                {SCENARIOS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            <label className="dm-control" htmlFor={`${id}-year`}>{YEAR_LABEL}
              <select id={`${id}-year`} data-demand-year="" value={year} onChange={(event) => setYear(event.target.value)}>
                {DEMAND_YEARS.map((item) => <option key={item} value={item}>{item}</option>)}
              </select>
            </label>
            <p className="dm-moves">{MOVES}</p>
          </div>
          {f.order.includes(LEAD) && <LeadPlate part={part} column={column} />}
          {f.order.includes(OTHER) && <OtherUsesPlate part={part} column={column} />}
          {standard.length > 0 && (
            <>
              <div className="dm-others-head"><h4>{OTHERS_HEADING}</h4><span>{OTHERS_ORDER}</span></div>
              <div className="dm-grid">
                {standard.map((use) => <Plate key={use} use={use} part={part} column={column} />)}
              </div>
            </>)}
          <SmallerUses f={f} column={column} />
          <p className="dm-caption">{caption(f.base_excess, excessSign(f), f.columns[scenario][year].excess,
            excessSign(f, column), year, column.name)}</p>
          <DemandFolds pick={pick} f={f} column={column} parts={parts} mineral={mineral} ieaProblem={ieaProblem}
                       iea={iea} />
        </div>
      </details>
    </section>
  );
}

/** The tag, and the backing line when every passage it names verified on this read. */
function ReasonLine({ text, part }: { text: Text; part: CopperDemand }) {
  const backed = passagesOf(part, strings(text.backs)).every(verified);
  const line = str(text.backing_line);
  return (
    <p className="dm-reason-line">
      <span className="dm-tag" data-demand-tag="">{AI_TAG}</span>
      {backed && line !== "" && <span data-demand-backing="">{line}</span>}
    </p>
  );
}

// --- The lead plate: electric vehicles (spec 3) --------------------------------------------------------------------

function LeadPlate({ part, column }: { part: CopperDemand; column: Column }) {
  const f = part.figures;
  const text = (part.text[LEAD] ?? {}) as Text;
  const ev = figuresOf(f, LEAD, column);
  const rise = f.columns[column.scenario][column.year].rise;
  const drawing = drawingOf(text.drawing);
  const rising = ev.part !== null;
  const share = summaryShare(num(ev.share), kt(ev.base), kt(f.total.base));
  const partLine = rising ? summaryPart(num(ev.part as string), signed(ev.change), signed(rise), column.year, column.name)
    : noRise(column.year);
  return (
    <article className="dm-plate dm-lead" data-demand-plate={LEAD}>
      <div className="dm-plate-head">
        <h4 className="dm-plate-name">{LEAD}</h4>
        <span className="dm-stamp">{FIRST_EXAMPLE}</span>
        <span className="dm-row-named">{ROW_NAMED}</span>
      </div>
      <h5 className="dm-lead-heading">{LEAD_HEADING}</h5>
      <div className="dm-lead-top">
        {drawing !== null && (
          <figure className="dm-drawing-frame">
            <figcaption className="dm-illustration" data-demand-illustration-label="">{ILLUSTRATION}</figcaption>
            <img className="dm-drawing dm-drawing-lead" src={DRAWING_URL[drawing]} alt={DRAWING_ALT[drawing]}
                 width={640} height={350} data-demand-drawing={drawing} />
          </figure>)}
        <div className="dm-lead-words">
          {str(text.sentence) !== "" && <p className="dm-sentence" data-demand-sentence="">{str(text.sentence)}</p>}
          <ReasonLine text={text} part={part} />
          <div className="dm-summary" data-demand-summary="">
            <p data-demand-summary-line="share"><Badge kind="solid" />{" "}
              <Bold text={share} strong={`${num(ev.share)}%`} /></p>
            <p data-demand-summary-line="part"><Badge kind="dashed" />{" "}
              <Bold text={partLine} strong={rising ? `${num(ev.part as string)}%` : ""} /></p>
          </div>
        </div>
      </div>
      <div className="dm-two">
        <h5 className="dm-two-heading">{TWO_TOTALS_HEADING}</h5>
        <p className="dm-two-intro">{TOTALS_INTRO} <Badge kind="solid" /> {TOTALS_ONE} <Badge kind="dashed" />{" "}
          {rising ? totalsTwo(column.year, column.name) : noRise(column.year)}</p>
        <TwoTotals f={f} ev={ev} rise={rise} column={column} />
        <div className="dm-tiles">
          <ShareTile f={f} n={ev} lead />
          <PartTile n={ev} rise={rise} column={column} lead />
        </div>
        <p className="dm-apart"><strong>{READ_APART}</strong>{" "}
          {rising ? readApart(num(ev.share), num(ev.part as string), column.year)
            : readApartNoRise(num(ev.share), column.year)}</p>
      </div>
      <Opener title={LEAD} drawing={drawing && DRAWING_URL[drawing]} sentence={str(text.sentence)}
              qualification={<ReasonLine text={text} part={part} />} closer={leadCloser(arrowLine(f.arrows[LEAD] as Arrow, LEAD))}>
        {() => <LeadOpened part={part} text={text} ev={ev} rise={rise} column={column} />}
      </Opener>
    </article>
  );
}

/** Spec 3.3: the upper bar spans 2025 plus the chosen rise, to one scale; a funnel opens its end piece into the lower
 * bar, the rise alone at the figure's full width, so the drawing enlarges the end piece by the stated factor. */
function TwoTotals({ f, ev, rise, column }: { f: Figures; ev: UseFigures; rise: string; column: Column }) {
  const g = upperBar(f.total.base, rise, ev.base, ev.change, ev.share, ev.part, ev.falls);
  const rising = g.factor !== null && ev.part !== null;
  const under = underUpper(LEAD, kt(ev.base), num(ev.share));
  const lower = rising ? underLower(LEAD, signed(ev.change), num(ev.part as string)) : "";
  return (
    <figure className="dm-figure" data-demand-figure="">
      <p className="dm-bar-head"><Badge kind="solid" />{upperHead(kt(f.total.base))}</p>
      <div className="dm-upper" aria-hidden="true">
        <span className="dm-upper-solid" style={{ width: `${g.solid}%` }}>
          <span className="dm-fill dm-fill-solid" style={{ width: g.useInSolid }} />
        </span>
        {rising && (
          <span className="dm-upper-end" data-demand-upper-end="" style={{ left: `${g.solid}%`, width: `${g.end}%` }}>
            {g.changeInEnd !== null && <span className="dm-fill dm-fill-dashed" style={{ width: g.changeInEnd }} />}
          </span>)}
      </div>
      <p className="dm-under">
        <span data-demand-under-upper=""><span aria-hidden="true">↑ </span>
          <Bold text={under} strong={`${num(ev.share)}% of all copper demand in 2025`} /></span>
        {rising && (
          <span className="dm-under-right">{upperRight(column.year, signed(rise)).replace(/ kt$/, "\u00a0kt")}
            <span aria-hidden="true">{"\u00a0"}↑</span></span>)}
      </p>
      {rising ? (
        <>
          <div className="dm-funnel">
            <svg viewBox="0 0 1000 60" preserveAspectRatio="none" aria-hidden="true" focusable="false">
              <polygon className="dm-funnel-fill" points={`${g.funnel},0 1000,0 1000,60 0,60`} />
              <line className="dm-funnel-edge" x1={g.funnel as number} y1="0" x2="0" y2="60" />
              <line className="dm-funnel-edge" x1="1000" y1="0" x2="1000" y2="60" />
              {g.guide !== null && <line className="dm-funnel-guide" x1={g.guide[0]} y1="0" x2={g.guide[1]} y2="60" />}
            </svg>
            <p className="dm-enlarged" data-demand-enlarged="">{enlarged(g.factor as string)}</p>
          </div>
          <p className="dm-bar-head"><Badge kind="dashed" />{lowerHead(signed(rise), column.year, column.name)}</p>
          <RangeBar kind="lower" shown={ev.part as string} falls={ev.falls} />
          <p className="dm-under">
            <span data-demand-under-lower=""><span aria-hidden="true">↑ </span>
              <Bold text={lower} strong={`${num(ev.part as string)}% of the projected rise`} /></span>
            <span className="dm-under-right">{lowerRight(signed(rise))}</span>
          </p>
        </>
      ) : <p className="dm-no-rise" data-demand-no-rise="">{noRise(column.year)}</p>}
      <figcaption className="dm-figure-caption">{FIGURE_CAPTION}</figcaption>
    </figure>
  );
}

/** A bar from 0 to 100% (of all demand, or of the rise), drawn from rangeBar: a fall left of its zero mark, to the same
 * scale; "under 0.1" 1 px wide. `falls` is the sign from the stored figures (the reply's falls), which "under 0.1"
 * cannot carry. The lower bar of the figure is marked so its width can be measured. */
function RangeBar({ kind, shown, falls = false }: { kind: "solid" | "dashed" | "lower"; shown: string; falls?: boolean }) {
  const bar = rangeBar(shown, falls || shown.startsWith("-"));
  const style = rangeStyle(bar);
  const fill = kind === "solid" ? "dm-fill-solid" : "dm-fill-dashed";
  return (
    <div className={`dm-range dm-range-${kind}`} aria-hidden="true" data-demand-lower-bar={kind === "lower" ? "" : undefined}>
      {!bar.empty && (
        <span className={`dm-fill ${fill}${bar.fall ? " is-fall" : ""}`} style={{ left: style.left, width: style.width }} />)}
      {style.zero !== null && <span className="dm-range-zero" style={{ left: style.zero }} />}
    </div>
  );
}

/** Tile 1, solid: one year, out of all demand (spec 3.4). */
function ShareTile({ f, n, lead = false }: { f: Figures; n: UseFigures; lead?: boolean }) {
  return (
    <div className="dm-tile dm-tile-solid" data-demand-tile="share" role="group" aria-label={`${n.use}: ${SHARE_TILE}`}>
      <p className="dm-tile-head">{lead && <Badge kind="solid" />}{SHARE_TILE}</p>
      {lead && <p className="dm-tile-line">{shareTileLine(n.use)}</p>}
      <p className="dm-tile-value">{num(n.share)}%</p>
      {!lead && <RangeBar kind="solid" shown={n.share} />}
      <p className="dm-tile-of">{ofKt(kt(n.base), kt(f.total.base))}{!lead && <> · {SHARE_BAR}</>}</p>
      <dl className="dm-tile-rows">
        <dt>{DT_YEAR}</dt><dd>2025</dd>
        <dt>{DT_OUT_OF}</dt><dd>{shareOutOf(kt(f.total.base))}</dd>
        <dt>{DT_SOURCE}</dt><dd>{shareSource(n.row)}</dd>
        <dt>{DT_KIND}</dt><dd>{SHARE_KIND}</dd>
      </dl>
    </div>
  );
}

/** Tile 2, dashed: a projected change, out of the projected rise; the chosen column (spec 3.4). */
function PartTile({ n, rise, column, lead = false }: {
  n: UseFigures; rise: string; column: Column; lead?: boolean;
}) {
  const rising = n.part !== null;
  return (
    <div className="dm-tile dm-tile-dashed" data-demand-tile="part" role="group" aria-label={`${n.use}: ${PART_TILE}`}>
      <p className="dm-tile-head">{lead && <Badge kind="dashed" />}{PART_TILE}</p>
      {lead && rising && <p className="dm-tile-line">{partTileLine(column.year, n.use)}</p>}
      {rising ? (
        <>
          <p className="dm-tile-value">{num(n.part as string)}%</p>
          {!lead && <RangeBar kind="dashed" shown={n.part as string} falls={n.falls} />}
          <p className="dm-tile-of">{ofKt(signed(n.change), signed(rise))}
            {!lead && <> · {n.falls ? PART_BAR_FALL : PART_BAR}</>}</p>
        </>
      ) : <p className="dm-tile-norise" data-demand-no-rise="">{noRise(column.year)}</p>}
      <dl className="dm-tile-rows">
        <dt>{DT_YEARS}</dt><dd>{years(column.year)}</dd>
        <dt>{DT_OUT_OF}</dt><dd>{partOutOf(signed(rise))}</dd>
        <dt>{DT_SOURCE}</dt><dd>{partSource(n.row)}</dd>
        <dt>{DT_KIND}</dt><dd className="dm-kind">{kindLine(column.name)}</dd>
      </dl>
    </div>
  );
}

/** The opened lead plate (ruling R17): the steps, what the drawing marks, the numbers computed, what may change it, and
 * what is not shown. */
function LeadOpened({ part, text, ev, rise, column }: {
  part: CopperDemand; text: Text; ev: UseFigures; rise: string; column: Column;
}) {
  const steps = items<{ label?: unknown; sentence?: unknown; backs?: unknown }>(text.steps);
  return (
    <>
      <h5 className="dm-opened-head">{STEPS_HEADING}</h5>
      <p className="dm-opened-text">{STEPS_BEFORE} <span className="dm-tag" data-demand-tag="">{AI_TAG}</span>
        {STEPS_AFTER}</p>
      <ol className="dm-steps">
        {steps.map((step, at) => {
          const passages = passagesOf(part, strings(step.backs));
          return (
            <li key={at} className="dm-step" data-demand-step="">
              <p className="dm-step-label" data-demand-step-label="">{at + 1} · {str(step.label)}</p>
              <p className="dm-step-sentence">{str(step.sentence)}</p>
              <QuoteGroups list={passages} />
              {!passages.every(verified) && <p className="dm-unchecked" data-demand-unchecked="">{UNCHECKED}</p>}
            </li>
          );
        })}
      </ol>
      <h5 className="dm-opened-head">{MARKS_HEADING}</h5>
      <p className="dm-key-head">{KEY_HEADING}</p>
      <ul className="dm-key" data-demand-key="">
        {strings(text.key).map((line, at) => (
          <li key={at}><span className={`dm-key-mark dm-key-mark-${at}`} aria-hidden="true">{at === 3 ? "▸" : ""}</span>
            <span><KeyLine line={line} /></span></li>))}
      </ul>
      <ul className="dm-marks">
        {MARKS.map((mark, at) => (
          <li key={at}>{mark.before}{mark.strong && <strong>{mark.strong}</strong>}{mark.after}</li>))}
      </ul>
      <NumbersInFull f={part.figures} n={ev} rise={rise} column={column} heading={NUMBERS_HEADING} enlargement />
      <MayChange f={part.figures} use={LEAD} column={column} />
      <h5 className="dm-opened-head">{NOT_SHOWN_HEADING}</h5>
      <ul className="dm-marks">{NOT_SHOWN.map((line) => <li key={line}>{line}</li>)}</ul>
    </>
  );
}

/** A key line with its marks ("General illustration", "Not marked as copper") in bold. */
function KeyLine({ line }: { line: string }) {
  const mark = KEY_MARKS.find((item) => line.includes(item));
  return mark === undefined ? <>{line}</> : <Bold text={line} strong={mark} />;
}

/** Passages in groups: consecutive passages of one source page under one label share a box and a source line. A
 * passage that did not verify shows its problem, never its quote. */
function QuoteGroups({ list }: { list: DemandPassage[] }) {
  const groups: { ok: boolean; passages: DemandPassage[] }[] = [];
  for (const passage of list) {
    const last = groups[groups.length - 1];
    const first = last?.passages[0];
    if (last && last.ok === verified(passage) && first.source === passage.source && first.page === passage.page
        && first.label === passage.label) last.passages.push(passage);
    else groups.push({ ok: verified(passage), passages: [passage] });
  }
  const place = (passage: DemandPassage, state: string) => passage.publisher !== null && passage.title !== null
    ? `${passage.publisher}, ${passage.title}, p. ${passage.page} · ${state}`
    : `${passage.source}, p. ${passage.page} · ${state}`;
  return (
    <>
      {groups.map(({ ok, passages }, at) => (
        <div key={at} className={`dm-passage${ok ? "" : " is-withheld"}`}>
          {passages[0].label !== null && <p className="dm-passage-label">{passages[0].label}</p>}
          {ok ? passages.map((passage) => (
            <blockquote key={passage.id} className="dm-quote" data-demand-quote="" data-passage={passage.id}>
              <p>{passage.quote}</p></blockquote>))
            : [...new Set(passages.map((passage) => passage.problem ?? passage.state))].map((problem) => (
              <p key={problem} className="dm-passage-withheld">{quoteWithheld(problem)}</p>))}
          <p className="dm-passage-source">{place(passages[0], ok ? VERIFIED : NOT_CHECKED)}</p>
          {ok && passages.filter((passage) => passage.note !== null).map((passage) => (
            <p key={`note-${passage.id}`} className="dm-passage-note">{passage.note}</p>))}
        </div>))}
    </>
  );
}

/** The use and the total in 2025 and the chosen column, and the share and the part computed in full; for the lead
 * plate, the enlargement too (spec 3.5 part 4). */
function NumbersInFull({ f, n, rise, column, heading, enlargement = false }: {
  f: Figures; n: UseFigures; rise: string; column: Column; heading: string; enlargement?: boolean;
}) {
  const t = twoTotals(f.total.base, rise, n.base, n.change);
  const totalEnd = f.total.columns[column.scenario][column.year];
  const factorLine = t.factor === null ? "" : formula(kt(f.total.base), kt(rise), t.factor);
  return (
    <>
      <h5 className="dm-opened-head">{heading}</h5>
      <Scroll label={`${n.use} and total demand, kt`} year={column.year}>
        <table className="mt-table dm-numbers">
          <thead>
            <tr><th scope="col">{ROW_KT}</th><YearHead year="2025" />
              <YearHead year={column.year} extra={column.name} />
              <th scope="col" className="mt-num">{CHANGE}</th></tr>
          </thead>
          <tbody>
            <tr><th scope="row">{n.use}</th><YearCell year="2025">{kt(n.base)}</YearCell>
              <YearCell year={column.year}>{kt(n.end)}</YearCell><td className="mt-num">{signed(n.change)}</td></tr>
            <tr className="mt-total"><th scope="row">{TOTAL_ROW}</th><YearCell year="2025">{kt(f.total.base)}</YearCell>
              <YearCell year={column.year}>{kt(totalEnd)}</YearCell><td className="mt-num">{signed(rise)}</td></tr>
          </tbody>
        </table>
      </Scroll>
      <div className="dm-formulas">
        <p className="dm-formula dm-formula-solid"><Badge kind="solid" />{shareFormula(kt(n.base), kt(f.total.base))}
          <strong>{num(n.share)}%</strong></p>
        {n.part !== null ? (
          <p className="dm-formula dm-formula-dashed"><Badge kind="dashed" />
            {partFormula(kt(n.end), kt(n.base), kt(totalEnd), kt(f.total.base), num(kt(n.change)), kt(rise))}
            <strong>{num(n.part)}%</strong> <span className="dm-kind">· {partKind(column.name)}</span></p>
        ) : <p className="dm-formula dm-formula-dashed"><Badge kind="dashed" />{noRise(column.year)}</p>}
        {enlargement && t.factor !== null && (
          <p className="dm-formula" data-demand-formula=""><Bold text={factorLine} strong={`${t.factor} times`} /></p>)}
      </div>
      <p className="dm-source">{numbersSource(n.row, f.total.row, column.year, column.name)}</p>
    </>
  );
}

/** The engine's arrow for the use, its 2025 figure against every column, the chosen year's range and the parts of the
 * rise in the three scenarios (ruling R16: the IEA's arrow only). */
function MayChange({ f, use, column }: { f: Figures; use: string; column: Column }) {
  const record = recordOf(f, use);
  const arrow = f.arrows[use] as Arrow;
  const range = f.range[use][column.year];
  const parts = SCENARIOS.map(([key, name]) => ({ scenario: name, part: f.columns[key][column.year].parts?.[use] ?? null }));
  return (
    <>
      <h5 className="dm-opened-head">{CHANGE_HEADING}</h5>
      <p className="dm-arrow-line"><span aria-hidden="true">{arrowSymbol(arrow)}</span> {use}{" "}
        <span className="dm-iea-stamp">{IEA_STAMP}</span></p>
      <p className="dm-opened-text">{standing(arrow, kt(record.base))}{" "}
        {rangeLine(column.year, kt(range.low[1]), scenarioName(range.low[0]), kt(range.high[1]), scenarioName(range.high[0]))}
        {" "}{partsLine(column.year, parts)}</p>
      <p className="dm-source">{changeSource(record.row)}</p>
    </>
  );
}

// --- Other uses (spec 4) -------------------------------------------------------------------------------------------

function OtherUsesPlate({ part, column }: { part: CopperDemand; column: Column }) {
  const f = part.figures;
  const text = (part.text[OTHER] ?? {}) as Text;
  const n = figuresOf(f, OTHER, column);
  const rise = f.columns[column.scenario][column.year].rise;
  const drawing = drawingOf(text.drawing);
  const [before, after] = str(text.lead).split("{share}");
  const clause = f.checks.adds_up ? fill(str(text.subtotal_clause),
    { subtotal: kt(f.subtotal.base), other: kt(n.base), total: kt(f.total.base) }) : "";
  const qualification = <p className="dm-reason-line"><span className="dm-tag dm-tag-quiet" data-demand-tag="">{NOT_STATED_TAG}</span>
            {[clause, str(text.after)].filter((item) => item !== "").join(" ")}</p>;
  return (
    <article className="dm-plate dm-other" data-demand-plate={OTHER}>
      <div className="dm-plate-head">
        <h4 className="dm-plate-name">{OTHER}</h4>
        <span className="dm-stamp dm-stamp-quiet">{OTHER_STAMP}</span>
        <span className="dm-row-named">{ROW_NAMED}</span>
      </div>
      <div className="dm-other-body">
        <div className="dm-other-words">
          <div className="dm-other-lead">
            {drawing !== null && <img className="dm-drawing dm-drawing-crate" src={DRAWING_URL[drawing]}
                                      alt={DRAWING_ALT[drawing]} width={320} height={160} data-demand-drawing={drawing} />}
            {str(text.lead) !== "" && (
              <p className="dm-other-line">{after === undefined ? fill(str(text.lead), { share: num(n.share) }) : (
                <>{before}<strong>{num(n.share)}{after.startsWith("%") ? "%" : ""}</strong>
                  {after.startsWith("%") ? after.slice(1) : after}</>)}</p>)}
          </div>
          <p className="dm-other-explanation">{str(text.explanation)}</p>
          {qualification}
        </div>
        <div className="dm-tiles dm-other-tiles">
          <ShareTile f={f} n={n} />
          <PartTile n={n} rise={rise} column={column} />
        </div>
      </div>
      <Opener title={OTHER} drawing={drawing && DRAWING_URL[drawing]} sentence={str(text.explanation)}
              qualification={qualification} closer={otherCloser(arrowLine(f.arrows[OTHER] as Arrow, OTHER))}>
        {() => (
          <>
            <NumbersInFull f={f} n={n} rise={rise} column={column} heading={NUMBERS_FULL_HEADING} />
            <MayChange f={f} use={OTHER} column={column} />
          </>)}
      </Opener>
    </article>
  );
}

// --- The other main uses (spec 5) ----------------------------------------------------------------------------------

function Plate({ use, part, column }: { use: string; part: CopperDemand; column: Column }) {
  const f = part.figures;
  const text = (part.text[use] ?? {}) as Text;
  const n = figuresOf(f, use, column);
  const rise = f.columns[column.scenario][column.year].rise;
  const drawing = drawingOf(text.drawing);
  const passages = passagesOf(part, strings(text.backs));
  return (
    <article className="dm-plate dm-standard" data-demand-plate={use}>
      <div className="dm-plate-head">
        <h5 className="dm-plate-name">{use}</h5>
        <span className="dm-row-named">{ROW_NAMED}</span>
      </div>
      {drawing !== null && <img className="dm-drawing dm-drawing-plate" src={DRAWING_URL[drawing]} alt={DRAWING_ALT[drawing]}
                                width={320} height={160} data-demand-drawing={drawing} />}
      {str(text.sentence) !== "" && <p className="dm-sentence" data-demand-sentence="">{str(text.sentence)}</p>}
      <ReasonLine text={text} part={part} />
      <div className="dm-tiles">
        <ShareTile f={f} n={n} />
        <PartTile n={n} rise={rise} column={column} />
      </div>
      <Opener title={use} drawing={drawing && DRAWING_URL[drawing]} sentence={str(text.sentence)}
              qualification={<ReasonLine text={text} part={part} />} closer={plateCloser(arrowLine(f.arrows[use] as Arrow, use))}>
        {() => (
          <>
            <h5 className="dm-opened-head">{REASON_HEADING}</h5>
            <p className="dm-opened-text">{REASON_INTRO}</p>
            <QuoteGroups list={passages} />
            {!passages.every(verified) && <p className="dm-unchecked">{UNCHECKED_PLATE}</p>}
            <NumbersInFull f={f} n={n} rise={rise} column={column} heading={NUMBERS_FULL_HEADING} />
            <MayChange f={f} use={use} column={column} />
          </>)}
      </Opener>
    </article>
  );
}

// --- The rest (spec 2) ---------------------------------------------------------------------------------------------

/** The uses under both thresholds, on one line with both figures for the chosen column and no drawing. */
function SmallerUses({ f, column }: { f: Figures; column: Column }) {
  if (f.smaller.length === 0) return null;
  return (
    <div className="dm-smaller">
      <p className="dm-smaller-head">{smallerHeading(f.smaller.length)}</p>
      <p className="dm-smaller-line">{SMALLER_LINE}</p>
      <ul>
        {f.smaller.map((use) => {
          const n = figuresOf(f, use, column);
          return (
            <li key={use}>{use}{" "}
              <span className="dm-chip dm-chip-solid"><span className="mt-sr">{SMALLER_SHARE}: </span>
                {num(n.share)}%</span>{" "}
              <span className="dm-chip dm-chip-dashed"><span className="mt-sr">{SMALLER_PART}: </span>
                {n.part === null ? NO_RISE_CHIP : `${num(n.part)}%`}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** The three folds (rulings R15, R18, R20): every row behind the plates; everything "Industrial uses" shows but its
 * end-use passages, whole, in its own fold ("uses", with its own selects); and those passages. Nothing new is read. */
function DemandFolds({ pick, f, column, parts, mineral, ieaProblem, iea }: {
  pick: Picked; f: Figures; column: Column; parts: MetalParts; mineral: Mineral | null; ieaProblem: string; iea: boolean;
}) {
  const { uses, research } = parts;
  const passages = research.shown ? research.value?.uses ?? [] : [];
  const records = [...f.rows, f.subtotal, f.total].sort((a, b) => a.row - b.row);
  return (
    <div className="dm-folds">
      <Fold part="demand-figures" title={FOLD_FIGURES} teaser={FOLD_FIGURES_TEASER}>
        <Scroll label={`${pick.name}, ${FIGURES_CAPTION}`} year={column.year}>
          <table className="mt-table dm-figures-table">
            <caption>{FIGURES_CAPTION}</caption>
            <thead>
              <tr><th scope="col">{ROW_KT}</th><th scope="col" className="mt-num">{SHEET_ROW}</th><YearHead year="2025" />
                <YearHead year={column.year} extra={column.name} />
                <th scope="col" className="mt-num">{CHANGE}</th></tr>
            </thead>
            <tbody>
              {records.map((record) => {
                const end = record.columns[column.scenario][column.year];
                return (
                  <tr key={record.row} className={record === f.subtotal || record === f.total ? "mt-total" : undefined}>
                    <th scope="row">{record.label}</th><td className="mt-num">{record.row}</td>
                    <YearCell year="2025">{kt(record.base)}</YearCell><YearCell year={column.year}>{kt(end)}</YearCell>
                    <td className="mt-num">{signed(changeOf(record.base, end))}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Scroll>
      </Fold>
      <Fold part="uses" title={FOLD_ENERGY} teaser={usesTeaser(uses)}>
        <UsesBody pick={pick} parts={parts} mineral={mineral} ieaProblem={ieaProblem} iea={iea} quoted={false} />
      </Fold>
      <Fold part="demand-cuts" title={FOLD_CUTS} teaser={cutsTeaser(passages.length)}>
        <SourceBlock source="quoted" label={`${QUOTED_LABEL} · end uses`} note={QUOTED_NOTE}>
          {!research.shown ? <Withheld problem={research.problem} />
            : <Passages list={passages} none="No retained source states end uses for this metal." />}
        </SourceBlock>
      </Fold>
    </div>
  );
}
