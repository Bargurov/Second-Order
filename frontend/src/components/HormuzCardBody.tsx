import type { Card, Exposure, Figure, Source } from "../hormuzReviews";
import { LABEL_TEXT } from "../hormuzReviews";

/** The element id of one item of a card, so a step's or exposure's evidence can link to it on the same page. */
export const itemAnchor = (cardId: string, itemId: string) => `${cardId}--${itemId}`;

const ROLE_TEXT: Record<string, string> = {
  regional_producer: "Producer in the region", producer_elsewhere: "Producer outside the region",
  distributor: "Distributor", user: "User", substitute: "Substitute",
};

function EvidenceLinks({ cardId, ids, empty }: { cardId: string; ids: string[]; empty: string }) {
  if (ids.length === 0) return <span className="hr-missing">{empty}</span>;
  return (
    <span className="hr-refs">
      {ids.map((id, at) => (
        <span key={id}>{at > 0 && ", "}<a href={`#${itemAnchor(cardId, id)}`} className="hr-ref">{id}</a></span>))}
    </span>
  );
}

export function SourceBlock({ source }: { source: Source }) {
  return (
    <div className="hr-source" data-source="">
      <p className="hr-source-line">
        <a href={source.url} rel="noreferrer noopener" target="_blank">{source.title}</a>
        {" · "}{source.publisher}{" · "}{source.date}
      </p>
      <p className="hr-locator"><strong>Locator:</strong> {source.locator}</p>
      <p className="hr-check">{source.checked_on === null ? "Not checked at the locator."
        : `Checked at the locator on ${source.checked_on}.`}</p>
    </div>
  );
}

function shownValue(figure: Figure): string {
  return `${figure.value} ${figure.unit}`;
}

function FigureBlock({ card, figure }: { card: Card; figure: Figure }) {
  const byId = (id: string | null) => card.figures.find((item) => item.id === id);
  const denominator = figure.denominator;
  const denominatorFigure = byId(denominator?.figure ?? null);
  const calculation = figure.calculation;
  return (
    <li className="hr-item" id={itemAnchor(card.id, figure.id)} data-figure={figure.id}>
      <p className="hr-item-title">{figure.label}</p>
      <p className="hr-value">{shownValue(figure)}</p>
      <dl className="hr-facts">
        <dt>Kind</dt><dd>{figure.kind === "reported" ? "Reported by the source" : "Calculated by this project"}</dd>
        <dt>Period</dt><dd>{figure.period ?? "No period stated by the source"}</dd>
        <dt>Scope</dt><dd>{figure.scope}</dd>
        <dt>Basis</dt><dd>{figure.basis === "share" ? "A share of the denominator"
          : "Descriptive: not a share of anything, so it measures no exposure"}</dd>
        <dt>Denominator</dt>
        <dd data-denominator="">{denominator === null ? "None: a descriptive figure has no denominator"
          : <>{denominator.label}{denominatorFigure !== undefined
            ? <> (<a href={`#${itemAnchor(card.id, denominatorFigure.id)}`}>{shownValue(denominatorFigure)}</a>)</>
            : " (left blank: the source gives no figure for it)"}</>}</dd>
        {calculation !== null && (
          <>
            <dt>Calculation</dt>
            <dd data-calculation="">
              {byId(calculation.numerator)?.label ?? calculation.numerator} divided by the denominator, times 100,
              rounded half to even to {calculation.places} decimal places{calculation.approximate ? "; approximate" : ""}.
              {" "}{calculation.note}
            </dd>
          </>)}
        <dt>Figure id</dt><dd className="hr-id">{figure.id}</dd>
      </dl>
      {figure.source !== null && <SourceBlock source={figure.source} />}
    </li>
  );
}

function ExposureBlock({ card, exposure }: { card: Card; exposure: Exposure }) {
  const target = card.figures.find((item) => item.id === exposure.exposure_figure);
  return (
    <li className="hr-item" id={itemAnchor(card.id, exposure.id)} data-exposure={exposure.id}>
      <p className="hr-item-title">{exposure.name}</p>
      <p className="hr-tags">
        <span className="hr-tag">{exposure.type === "company" ? "Company" : "Sector"}</span>
        <span className="hr-tag">{ROLE_TEXT[exposure.role] ?? exposure.role}</span>
        <span className="hr-tag">{exposure.direction}</span>
        <span className="hr-tag">{LABEL_TEXT[exposure.effect_state]}</span>
      </p>
      <dl className="hr-facts">
        <dt>Reason</dt><dd>{exposure.reason}</dd>
        <dt>Flip condition</dt><dd>{exposure.flip_condition}</dd>
        <dt>Evidence</dt><dd><EvidenceLinks cardId={card.id} ids={exposure.evidence}
                                            empty="None cited; an open question names it" /></dd>
        <dt>Exposure figure</dt>
        <dd data-exposure-figure="">{target === undefined
          ? "Empty: no figure in a source measures this exposure"
          : <a href={`#${itemAnchor(card.id, target.id)}`}>{target.label}: {shownValue(target)}</a>}</dd>
      </dl>
    </li>
  );
}

/** One card revision as the assistant wrote it: every field the validator checked, in reading order. */
export function HormuzCardBody({ card, revisions }: { card: Card; revisions: number }) {
  return (
    <div className="hr-card" data-card={card.id}>
      <p className="hr-tags">
        <span className={`hr-label is-${card.effect_state}`} data-label={card.effect_state}>
          {LABEL_TEXT[card.effect_state]}</span>
        <span className="hr-tag">Proposed by the assistant on {card.prepared_on}</span>
        <span className="hr-tag">Revision {card.version} of {revisions}</span>
      </p>
      <section className="hr-part" aria-label="Claim">
        <h3>Claim</h3>
        <p className="hr-claim">{card.claim}</p>
      </section>
      <section className="hr-part" aria-label="Path">
        <h3>Path</h3>
        <ol className="hr-list">
          {card.path.map((step) => (
            <li key={step.id} id={itemAnchor(card.id, step.id)} data-step={step.id}>
              <p className="hr-step">{step.step}</p>
              <p className="hr-meta">Evidence: <EvidenceLinks cardId={card.id} ids={step.evidence}
                                                              empty="none; an open question names this step" /></p>
            </li>))}
        </ol>
      </section>
      <section className="hr-part" aria-label="Conditional reasoning">
        <h3>Conditional reasoning</h3>
        <ol className="hr-list">{card.conditional_reasoning.map((line) => <li key={line}>{line}</li>)}</ol>
      </section>
      <section className="hr-part" aria-label="Falsifier">
        <h3>Falsifier</h3>
        <p>{card.falsifier}</p>
        {card.transmission_refs.length > 0 && (
          <p className="hr-meta">Background in the fuels transmission notes: {card.transmission_refs.join(", ")}</p>)}
      </section>
      <section className="hr-part" aria-label="Figures">
        <h3>Figures</h3>
        <ol className="hr-items">{card.figures.map((figure) => <FigureBlock key={figure.id} card={card} figure={figure} />)}</ol>
      </section>
      <section className="hr-part" aria-label="Passages">
        <h3>Passages</h3>
        <ol className="hr-items">
          {card.passages.map((passage) => (
            <li key={passage.id} className="hr-item" id={itemAnchor(card.id, passage.id)} data-passage={passage.id}>
              <p>{passage.states}</p>
              <p className="hr-meta hr-id">{passage.id}</p>
              <SourceBlock source={passage.source} />
            </li>))}
        </ol>
      </section>
      <section className="hr-part" aria-label="Exposures">
        <h3>Exposures</h3>
        <ol className="hr-items">
          {card.exposures.map((exposure) => <ExposureBlock key={exposure.id} card={card} exposure={exposure} />)}
        </ol>
      </section>
      <section className="hr-part" aria-label="Open questions">
        <h3>Open questions</h3>
        <ol className="hr-list">
          {card.open_questions.map((question) => (
            <li key={question.id} id={itemAnchor(card.id, question.id)} data-question={question.id}>
              <p>{question.question}</p>
              <p className="hr-meta">About: <EvidenceLinks cardId={card.id} ids={question.about} empty="nothing" /></p>
            </li>))}
        </ol>
      </section>
    </div>
  );
}
