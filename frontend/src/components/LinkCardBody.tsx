import { useEffect, type ReactNode } from "react";
import { shownDate, shownValue, type Question } from "../linkCardLayout";
import type { Card, Exposure, Figure } from "../linkCardReviews";
import { LABEL_TEXT } from "../linkCardReviews";

/** The element id of one item of a card, so a step's or exposure's evidence can link to it on the same page. */
export const itemAnchor = (cardId: string, itemId: string) => `${cardId}--${itemId}`;

const ROLE_TEXT: Record<string, string> = {
  regional_producer: "Producer in the region", producer_elsewhere: "Producer outside the region",
  distributor: "Distributor", user: "User", substitute: "Substitute",
};

/** Who prepared the card, without the bracketed note the AI-draft mark already shows: "Claude (AI-prepared)" is Claude. */
const preparer = (preparedBy: string) => preparedBy.replace(/\s*\([^)]*\)\s*$/, "") || preparedBy;

const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

/** A link to an item inside a closed part of the details opens that part first, then shows the item. */
function useOpenLinkedItem() {
  useEffect(() => {
    const show = () => {
      const id = decodeURIComponent(window.location.hash.slice(1));
      const target = id === "" ? null : document.getElementById(id);
      const part = target?.closest("details");
      if (target === null || target === undefined || part === null || part === undefined) return;
      if (!part.open) part.open = true;
      target.scrollIntoView({ block: "start" });
    };
    const onClick = (event: MouseEvent) => {
      const link = (event.target as Element | null)?.closest?.("a[href^='#']");
      if (link !== null && link !== undefined) window.setTimeout(show, 0);
    };
    show();
    window.addEventListener("hashchange", show);
    document.addEventListener("click", onClick);
    return () => { window.removeEventListener("hashchange", show); document.removeEventListener("click", onClick); };
  }, []);
}

function EvidenceLinks({ cardId, ids, empty }: { cardId: string; ids: string[]; empty: string }) {
  if (ids.length === 0) return <span className="lc-missing">{empty}</span>;
  return (
    <span className="lc-refs">
      {ids.map((id, at) => (
        <span key={id}>{at > 0 && ", "}<a href={`#${itemAnchor(cardId, id)}`} className="lc-id">{id}</a></span>))}
    </span>
  );
}

type Fact = { term: string; value: ReactNode; data?: string };

function Facts({ items }: { items: Fact[] }) {
  return (
    <dl className="lc-facts">
      {items.map(({ term, value, data }) => [<dt key={`t-${term}`}>{term}</dt>,
        <dd key={`d-${term}`} {...(data !== undefined ? { [`data-${data}`]: "" } : {})}>{value}</dd>])}
    </dl>
  );
}

function calculationText(card: Card, figure: Figure): string {
  const calculation = figure.calculation!;
  const numerator = card.figures.find((item) => item.id === calculation.numerator)?.label ?? calculation.numerator;
  return `${numerator} divided by the denominator, times 100, rounded half to even to ${calculation.places} decimal `
    + `places${calculation.approximate ? "; approximate" : ""}. ${calculation.note}`;
}

function FigureItem({ card, figure }: { card: Card; figure: Figure }) {
  const denominator = figure.denominator;
  const whole = card.figures.find((item) => item.id === denominator?.figure);
  const facts: Fact[] = [
    { term: "Kind", value: figure.kind === "reported" ? "Reported by the source" : "Calculated by this project" },
    { term: "Period", value: figure.period ?? "No period stated by the source" },
    { term: "Scope", value: figure.scope },
    { term: "Basis", value: figure.basis === "share" ? "A share of the denominator"
      : "Descriptive: not a share of anything, so it measures no exposure" },
    { term: "Denominator", data: "denominator", value: denominator === null
      ? "None: a descriptive figure has no denominator"
      : <>{denominator.label}{whole !== undefined
        ? <> (<a href={`#${itemAnchor(card.id, whole.id)}`}>{shownValue(whole)}</a>)</>
        : " (left blank: the source gives no figure for it)"}</> },
  ];
  if (figure.calculation !== null) facts.push({ term: "Calculation", data: "calculation", value: calculationText(card, figure) });
  if (figure.source !== null) {
    const source = figure.source;
    facts.push({ term: "Source", value: <>{source.publisher}, <cite>{source.title}</cite>, {shownDate(source.date)}
      {" · "}<a href={source.url} rel="noreferrer noopener" target="_blank">{source.locator}</a>{" · "}
      {source.checked_on === null ? "not checked at the locator" : `checked at the locator on ${source.checked_on}`}</> });
  }
  facts.push({ term: "Figure id", value: <span className="lc-id">{figure.id}</span> });
  return (
    <li className="lc-item" id={itemAnchor(card.id, figure.id)} data-figure={figure.id}>
      <p className="lc-item-title">{figure.label}: {shownValue(figure)}</p>
      <Facts items={facts} />
    </li>
  );
}

function ExposureItem({ card, exposure }: { card: Card; exposure: Exposure }) {
  const target = card.figures.find((item) => item.id === exposure.exposure_figure);
  return (
    <li className="lc-item" id={itemAnchor(card.id, exposure.id)} data-exposure={exposure.id}>
      <p className="lc-item-title">{exposure.name}</p>
      <p className="lc-item-tags">{[exposure.type === "company" ? "Company" : "Sector", ROLE_TEXT[exposure.role]
        ?? exposure.role, exposure.direction, LABEL_TEXT[exposure.effect_state]].join(" · ")}</p>
      <Facts items={[
        { term: "Reason", value: exposure.reason },
        { term: "Flip condition", value: exposure.flip_condition },
        { term: "Evidence", value: <EvidenceLinks cardId={card.id} ids={exposure.evidence}
                                                  empty="None cited; an open question names it" /> },
        { term: "Exposure figure", data: "exposure-figure", value: target === undefined
          ? "Empty: no figure in a source measures this exposure"
          : <a href={`#${itemAnchor(card.id, target.id)}`}>{target.label}: {shownValue(target)}</a> },
      ]} />
    </li>
  );
}

/**
 * Who prepared the card, when, its revision and the way to the decision history. It follows the claim on a wide screen
 * and the reading layer on a phone (place "top" or "after"; the style shows one), so the key item reaches the first
 * screen.
 */
export function LinkCardByline({ card, revisions, historyId, place }: {
  card: Card; revisions: number; historyId: string; place: "top" | "after";
}) {
  return (
    <p className={`lc-by is-${place}`} data-byline={place}>
      <span data-revision="">Prepared by {preparer(card.prepared_by)} on {shownDate(card.prepared_on)} · Revision
        {" "}{card.version} of {revisions}</span>
      <a href={`#${historyId}`} className="lc-jump" data-history-link="">History<span aria-hidden="true">{" "}↓</span></a>
    </p>
  );
}

/** The hypothesis, first under the tabs: the AI-draft mark and the label right above the claim as written. */
export function LinkCardHypothesis({ card, revisions, historyId }: { card: Card; revisions: number; historyId: string }) {
  return (
    <div className="lc-hyp" data-slot="hypothesis">
      <p className="lc-marks">
        {card.status === "proposed_by_ai" && <span className="lc-ai" data-ai-draft="">AI draft</span>}
        <span className="lc-label" data-label={card.effect_state}>{LABEL_TEXT[card.effect_state]}</span>
      </p>
      <p className="lc-claim" data-claim="">{card.claim}</p>
      <LinkCardByline card={card} revisions={revisions} historyId={historyId} place="top" />
    </div>
  );
}

/** What would weaken the hypothesis: the card's falsifier, in the reading layer. */
export function LinkCardWeaken({ card }: { card: Card }) {
  return (
    <section className="lc-section lc-weaken" aria-labelledby={`weak-${card.id}`} data-slot="weaken">
      <h3 id={`weak-${card.id}`}>What would weaken it</h3>
      <p className="lc-prose" data-falsifier="">{card.falsifier}</p>
    </section>
  );
}

function More({ name, title, count, children }: { name: string; title: string; count: string; children: ReactNode }) {
  return (
    <details className="lc-more" data-more={name}>
      <summary><span className="lc-more-title">{title}</span><span className="lc-more-count">{count}</span></summary>
      <div className="lc-more-body">{children}</div>
    </details>
  );
}

/**
 * The details, in closed ruled rows: the conditional reasoning, every exposure, every figure (with its calculation) and
 * passage with its source, and the open questions the reading layer does not show. No row is drawn for a part the card
 * leaves empty.
 */
export function LinkCardBody({ card, moreQuestions }: { card: Card; moreQuestions: Question[] }) {
  useOpenLinkedItem();
  const sectors = card.exposures.filter((exposure) => exposure.type === "sector").length;
  const companies = card.exposures.length - sectors;
  const calculated = card.figures.filter((figure) => figure.calculation !== null).length;
  const label = (id: string) => {
    const step = card.path.findIndex((item) => item.id === id);
    if (step >= 0) return `path step ${step + 1}`;
    return card.figures.find((item) => item.id === id)?.label ?? card.exposures.find((item) => item.id === id)?.name ?? id;
  };
  return (
    <section className="lc-section lc-details" aria-labelledby={`full-${card.id}`} data-slot="full">
      <h3 id={`full-${card.id}`}>Details and sources</h3>
      {card.conditional_reasoning.length > 0 && (
        <More name="reasoning" title="The full reasoning" count={plural(card.conditional_reasoning.length, "condition")}>
          <ol className="lc-list" aria-label="Conditional reasoning">
            {card.conditional_reasoning.map((line) => <li key={line}>{line}</li>)}</ol>
          {card.exposures.length > 0 && <p className="lc-note">Each exposure also names what would flip it.</p>}
          {card.transmission_refs.length > 0 && (
            <p className="lc-note">Background in the fuels transmission notes: {card.transmission_refs.join(", ")}</p>)}
        </More>)}
      {card.exposures.length > 0 && (
        <More name="exposures" title="Who may be exposed" count={[sectors > 0 ? plural(sectors, "sector") : "",
          companies > 0 ? plural(companies, "company", "companies") : ""].filter((part) => part !== "").join(", ")}>
          <ol className="lc-items">
            {card.exposures.map((exposure) => <ExposureItem key={exposure.id} card={card} exposure={exposure} />)}</ol>
        </More>)}
      <More name="figures" title="Figures, passages and calculations" count={[plural(card.figures.length, "figure"),
        plural(card.passages.length, "passage"), calculated > 0 ? plural(calculated, "calculation") : ""]
        .filter((part) => part !== "").join(", ")}>
        {card.figures.length > 0 && <>
          <h4>Figures</h4>
          <ol className="lc-items" aria-label="Figures">
            {card.figures.map((figure) => <FigureItem key={figure.id} card={card} figure={figure} />)}</ol>
        </>}
        {card.passages.length > 0 && <>
          <h4>Passages</h4>
          <ol className="lc-items" aria-label="Passages">
            {card.passages.map((passage) => (
              <li key={passage.id} className="lc-item" id={itemAnchor(card.id, passage.id)} data-passage={passage.id}>
                <p className="lc-states">{passage.states}</p>
                <p className="lc-item-tags">{passage.source.publisher}, <cite>{passage.source.title}</cite>,
                  {" "}{shownDate(passage.source.date)}{" · "}<a href={passage.source.url} rel="noreferrer noopener"
                  target="_blank">{passage.source.locator}</a>{" · "}{passage.source.checked_on === null
                  ? "not checked at the locator" : `checked at the locator on ${passage.source.checked_on}`}</p>
                <p className="lc-id">{passage.id}</p>
              </li>))}
          </ol>
        </>}
      </More>
      {moreQuestions.length > 0 && (
        <More name="questions" title="More open questions" count={String(moreQuestions.length)}>
          <ol className="lc-list">
            {moreQuestions.map((question) => (
              <li key={question.id} id={itemAnchor(card.id, question.id)} data-question={question.id}>
                <p>{question.question}</p>
                <p className="lc-item-tags">About {question.about.map(label).join(", ")}</p>
              </li>))}
          </ol>
        </More>)}
    </section>
  );
}
