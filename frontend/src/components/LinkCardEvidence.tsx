import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import {
  chainNames, mechanismSteps, shareFacts, shownDate, shownValue, sourceLabel, sourcesLabel, uncertainty, wholesNote,
  type KeyBlock, type KeyEvidence,
} from "../linkCardLayout";
import type { Card, Figure, Passage, Source } from "../linkCardReviews";
import { itemAnchor } from "./LinkCardBody";

type ShareBlock = Extract<KeyBlock, { kind: "share" }>;

/** The publishers of several sources, each once, for the Source control's tooltip. */
const publishers = (sources: Source[]) => [...new Set(sources.map((item) => item.publisher))].join("; ");
const aboutFigure = (figure: Figure) => `${figure.label}: ${shownValue(figure)}${figure.period ? `, ${figure.period}` : ""}`;

/** One cited source in full: what it supports, the publication, the exact locator, the check date and a link. */
function SourceRow({ source, about }: { source: Source; about?: string }) {
  return (
    <div className="lc-src-row" data-source-row="">
      {about !== undefined && <p className="lc-src-about">{about}</p>}
      <p className="lc-src-pub">{source.publisher}, <cite>{source.title}</cite>,{" "}
        <span className="lc-date">{shownDate(source.date)}</span></p>
      <p className="lc-src-loc"><span className="lc-kicker">Locator</span>{source.locator}</p>
      <p className="lc-src-check">{source.checked_on === null ? "Not checked at the locator."
        : `Checked at the locator on ${source.checked_on}.`}{" "}
        <a href={source.url} rel="noreferrer noopener" target="_blank" data-source-link="">Open the source at this
          place<span aria-hidden="true"> ↗</span></a></p>
    </div>
  );
}

/** A passage as its source states it: the card's summary, attributed in its own words, never set in quotation marks. */
function PassageSummary({ passage, className = "lc-states" }: { passage: Passage; className?: string }) {
  return <p className={className} data-states={passage.id}>{passage.states}</p>;
}

/**
 * A discreet Source control and the place it opens, in line under its row: the button sits in the row's head, the panel
 * after the row's content, and Close returns the focus to the button once the panel has closed, so the button is
 * brought into view after the page below it has moved up.
 */
function useSource(name: string, label: string, title: string) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const returning = useRef(false);
  const panel = useId();
  useEffect(() => {
    if (open || !returning.current) return;
    returning.current = false;
    button.current?.focus();
  }, [open]);
  return {
    button: (
      <button ref={button} type="button" className="lc-src" aria-expanded={open} aria-controls={panel}
              data-source-toggle={name} title={title} onClick={() => setOpen(!open)}>
        <span className="lc-src-k">Source</span><span className="lc-src-name">{label}</span>
      </button>),
    panel: (children: ReactNode) => (
      <div id={panel} className="lc-src-panel" data-source-panel={name} hidden={!open} role="region"
           aria-label={`Source: ${label}`}>
        {children}
        <button type="button" className="lc-src-close" data-source-close={name}
                onClick={() => { returning.current = true; setOpen(false); }}>Close the source</button>
      </div>),
  };
}

/** One path step: its words, then a link to each evidence row that shows what it cites and a Source for the rest. */
function Step({ card, step }: { card: Card; step: ReturnType<typeof mechanismSteps>[number] }) {
  const passages = step.others.flatMap((ref) => card.passages.filter((item) => item.id === ref));
  const figures = step.others.flatMap((ref) => card.figures.filter((item) => item.id === ref && item.source !== null));
  const sources = [...passages.map((item) => item.source), ...figures.map((item) => item.source!)];
  const source = useSource(step.id, sourcesLabel(sources), publishers(sources));
  return (
    <li className="lc-step" id={itemAnchor(card.id, step.id)} data-step={step.id}>
      <span className="lc-step-n">{step.number}</span>
      <p className="lc-step-text">{step.step}</p>
      <span className="lc-step-ev">
        {step.open && <a className="lc-step-open" href={`#uncertain-${card.id}`} data-step-open="">Open · no evidence</a>}
        {/* The link's words sit in one span: on a phone the link is a flex box, which lays out no lone space. */}
        {step.rows.map((row) => (
          <a key={row.figure.id} className="lc-step-ref" href={`#${itemAnchor(card.id, `row-${row.figure.id}`)}`}
             data-step-row={row.figure.id}><span><span className="lc-src-k">Evidence</span> {row.shown}
            <span aria-hidden="true"> ↓</span></span></a>))}
        {sources.length > 0 && source.button}
      </span>
      {sources.length > 0 && source.panel(<>
        {passages.map((item) => (
          <div key={item.id} data-source-step={step.id}>
            <p className="lc-src-about">Step {step.number}</p>
            <PassageSummary passage={item} />
            <SourceRow source={item.source} />
          </div>))}
        {figures.map((item) => <SourceRow key={item.id} source={item.source!} about={aboutFigure(item)} />)}
      </>)}
    </li>
  );
}

/**
 * The mechanism: where a drawing was made for this card version (linkCardDrawings.ts, bound to its SHA-256), the names
 * the drawn steps connect, as a flow; then every path step as the card words it. Any other version shows the steps
 * alone.
 */
export function LinkCardMechanism({ card, cardSha256, keyItems }: { card: Card; cardSha256: string; keyItems: KeyEvidence }) {
  const chain = keyItems.blocks.find((block): block is Extract<KeyBlock, { kind: "chain" }> => block.kind === "chain");
  const names = chain === undefined ? null : chainNames(card, chain, cardSha256);
  return (
    <section className="lc-section lc-mech" aria-labelledby={`mech-${card.id}`} data-slot="mechanism">
      <h3 id={`mech-${card.id}`}>The mechanism</h3>
      {names !== null && chain !== undefined && (
        <figure className="lc-flow" data-key-chain="" data-chain-drawn="" aria-label={names.join(", then ")}>
          <ol>
            {names.map((name, at) => (
              <li key={name} className="lc-flow-item">
                {at > 0 && (
                  <span className="lc-flow-link" aria-hidden="true"><span className="lc-flow-arrow" />
                    <span className="lc-flow-step">Step {chain.steps[at - 1].number}</span></span>)}
                <span className="lc-flow-name" data-chain-name={name}>{name}</span>
              </li>))}
          </ol>
        </figure>)}
      <ol className="lc-steps" aria-label="The path, step by step">
        {mechanismSteps(card, keyItems).map((step) => <Step key={step.id} card={card} step={step} />)}
      </ol>
    </section>
  );
}

/**
 * One share as an evidence row: the figure large, what it measures (the card's label and period), a thin bar whose
 * length is the share alone with no number in it, what it is a share of, its period and scope, and its Source.
 */
function ShareRow({ card, block }: { card: Card; block: ShareBlock }) {
  const { figure } = block;
  const rows = figure.source !== null ? [{ source: figure.source, about: aboutFigure(figure) }]
    : block.parts.filter((part) => part.source !== null).map((part) => ({ source: part.source!, about: aboutFigure(part) }));
  const source = useSource(figure.id, sourcesLabel(rows.map((row) => row.source)), publishers(rows.map((row) => row.source)));
  const percent = Math.round(block.fraction * 1000) / 10;
  return (
    <div className="lc-row" id={itemAnchor(card.id, `row-${figure.id}`)} data-key-share={figure.id}>
      <p className="lc-fig" data-key-value="">{block.shown.startsWith("about ")
        ? <><span className="lc-fig-about">about </span>{block.shown.slice(6)}</> : block.shown}</p>
      <p className="lc-what" data-caption="">{block.caption}</p>
      <span className="lc-row-src">{source.button}</span>
      <span className="lc-fig-kind">{block.calculated ? "Calculated here" : "Reported"} · step {block.step}</span>
      <div className="lc-row-body">
        {block.parts.length === 2 && (
          <p className="lc-parts" data-parts="">{block.parts.map((part, at) => (
            <span key={part.id}>{at > 0 && " "}<b>{part.scope}</b> {shownValue(part)}</span>))}</p>)}
        <div className="lc-meter" role="img" aria-label={`${block.shown}: ${block.caption}`} data-bar={figure.id}>
          <span className="lc-meter-fill" style={{ width: `${percent}%` }} data-bar-fill={percent} />
          <span className={`lc-meter-rest${block.wholeGiven ? "" : " is-unknown"}`} data-whole-given={block.wholeGiven} />
        </div>
        <dl className="lc-facts" data-share-facts="">
          {shareFacts(card, block).map(([term, value]) => [<dt key={`t-${term}`}>{term}</dt>, <dd key={`d-${term}`}>{value}</dd>])}
        </dl>
        {block.calculated && block.note !== null && <p className="lc-note" data-bar-note="">{block.note}</p>}
      </div>
      {source.panel(<>
        {rows.map((row) => <SourceRow key={row.about} source={row.source} about={row.about} />)}
        {figure.calculation !== null && (
          <p className="lc-src-calc" data-source-calculation="">How {block.shown} is computed: {figure.calculation.note}</p>)}
      </>)}
    </div>
  );
}

/** A card whose path rests on text: its key passage, attributed and never quoted, with its exact locator. */
function PassageRow({ block }: { block: Extract<KeyBlock, { kind: "passage" }> }) {
  const { passage } = block;
  const source = useSource(passage.id, sourceLabel(passage.source), passage.source.publisher);
  return (
    <div className="lc-row is-passage" data-key-passage={passage.id}>
      <PassageSummary passage={passage} className="lc-what lc-passage" />
      <span className="lc-row-src">{source.button}</span>
      <div className="lc-row-body">
        <p className="lc-attrib" data-attribution="">{passage.source.publisher}, <cite>{passage.source.title}</cite>,
          {" "}<span className="lc-date">{shownDate(passage.source.date)}</span>
          {block.step !== null && <> · supports path step {block.step}</>}</p>
        <dl className="lc-facts lc-locator" data-key-locator=""><dt>Locator</dt><dd>{passage.source.locator}</dd></dl>
      </div>
      {source.panel(<SourceRow source={passage.source} />)}
    </div>
  );
}

/** The key evidence: a row per charted share (two with different wholes are never combined), or the key passage. */
export function LinkCardKeyEvidence({ card, keyItems }: { card: Card; keyItems: KeyEvidence }) {
  const rows = keyItems.blocks.filter((block) => block.kind !== "chain");
  const note = wholesNote(keyItems);
  const noChart = keyItems.charted ? null : card.figures.length === 0
    ? "No figure in this card measures the link, so no chart is drawn."
    : "No figure the path cites is a share of a whole, so no chart is drawn; every figure is in the details below.";
  return (
    <section className="lc-section lc-evidence" aria-labelledby={`key-${card.id}`} data-slot="evidence">
      <h3 id={`key-${card.id}`}>Key evidence</h3>
      <div className="lc-rows">
        {rows.map((block) => block.kind === "share" ? <ShareRow key={block.figure.id} card={card} block={block} />
          : block.kind === "passage" ? <PassageRow key={block.passage.id} block={block} /> : null)}
      </div>
      {note !== null && <p className="lc-wholes" data-two-wholes=""><strong>Two different wholes.</strong> {note}</p>}
      {noChart !== null && <p className="lc-note" data-no-chart="">{noChart}</p>}
    </section>
  );
}

/** What remains uncertain: the card's own open questions about its path and its shown figures, set apart by a rule. */
export function LinkCardUncertain({ card, keyItems }: { card: Card; keyItems: KeyEvidence }) {
  const { shown } = uncertainty(card, keyItems);
  if (shown.length === 0) return null;
  return (
    <section className="lc-section lc-uncertain" id={`uncertain-${card.id}`} aria-labelledby={`unc-${card.id}`}
             data-slot="uncertain">
      <h3 id={`unc-${card.id}`}>What remains uncertain</h3>
      {shown.map((item) => (
        <div key={item.question.id} className="lc-q" id={itemAnchor(card.id, item.question.id)}
             data-key-question={item.question.id}>
          <p className="lc-q-ask">{item.ask}</p>
          {item.more !== "" && <p className="lc-q-more">{item.more}</p>}
          {item.about !== "" && <p className="lc-q-about">{item.about}</p>}
        </div>))}
    </section>
  );
}
