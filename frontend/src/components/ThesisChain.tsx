import type { ReactNode } from "react";
import { dayText } from "../thesis";
import {
  cellId, coverageCounts, unverifiedCounts, type ChainCell, type ChainParts, type ChainReading, type ChainStatement,
  type CoveredCell, type Observation, type Reference,
} from "../thesisChain";
import { Placeholder, StatementBlock, Withheld, short, sourceName, type Reading } from "./ThesisSections";

/**
 * A thesis-0.2 version's own parts (thesisChain.ts): the supply chain table (a coverage map with its three counts,
 * then each stage's five cells), the two readings of low treatment charges side by side with their economic logic, the
 * dated short-term observations with the line saying how far they reach and the links shown apart from them, and the
 * sources outside the retained set. Every part is shown as served: a covered or partial cell, a reading or an
 * observation shows its content only when the server found it available, and its problems otherwise; a partial cell
 * always says what is missing; a cell that is not covered shows its reason. A link is never fetched: its note is the
 * author's record of what its original states.
 */

export const CHAIN_SECTIONS = [
  ["chain", "The supply chain, stage by stage"],
  ["readings", "Two readings of low treatment charges"],
  ["observations", "Short-term observations"],
  ["outside", "Sources outside the retained set"],
] as const;
type ChainKey = (typeof CHAIN_SECTIONS)[number][0];
const KICKER: Record<ChainKey, string> = { chain: "Supply chain · added in version 2", readings: "Structural view",
  observations: "Short-term · each dated and sourced", outside: "Links and source decisions" };
const SHORT_QUESTION: Record<string, string> = { quantity: "Qty", price: "Price", control: "Ctrl",
  rigidity: "Rigid", inventories: "Stock" };  // The map's column heads on a phone, with a key below the map.

function ChainSectionFrame({ id, plain, children }: { id: ChainKey; plain?: string; children: ReactNode }) {
  const title = CHAIN_SECTIONS.find(([key]) => key === id)![1];
  return (
    <section id={id} className="library-section-block thesis-section thesis-chain-section" data-thesis-section={id}
             aria-labelledby={`${id}-title`}>
      <p className="kicker">{KICKER[id]}</p>
      <h2 id={`${id}-title`}>{title}</h2>
      {plain && (
        <p className="thesis-plain">
          <span className="thesis-plain-label">In plain words</span>{" "}
          <span className="thesis-plain-text">{plain}</span>
        </p>
      )}
      {children}
    </section>
  );
}

/** A map square's look: open (not covered), the cell's state while withheld (its class kept beside it), else covered
 * or partial. */
const stateOf = (cell: ChainCell) => (cell.coverage === "not_covered" ? "open"
  : cell.state !== "available" ? cell.state : cell.coverage === "partial" ? "partial" : "available");
const COVERAGE_WORD = { covered: "Covered", partial: "Partial", not_covered: "Not covered" } as const;
const UNVERIFIED = "Not verified on this read";

/** The 5 x 5 map: one square per cell, filled when covered and checked, half filled when partial, dashed (full or half)
 * when its evidence is not verified on this read, empty when not covered; each square links to its cell. The counts are
 * taken from the cells shown: the three classes the version states, and apart from them the cells not verified now. */
function CoverageMap({ parts }: { parts: ChainParts }) {
  const { stages, questions, cells } = parts.chain;
  const counts = coverageCounts(cells);
  const unverified = unverifiedCounts(cells);
  const notVerified = unverified.covered + unverified.partial;
  return (
    <figure className="thesis-coverage" aria-labelledby="coverage-caption">
      <figcaption id="coverage-caption" data-covered={counts.covered} data-partial={counts.partial}
                  data-not-covered={counts.not_covered} data-unverified-covered={unverified.covered}
                  data-unverified-partial={unverified.partial}>
        <strong>{counts.covered} covered</strong> · <strong>{counts.partial} partial</strong> ·{" "}
        <strong>{counts.not_covered} not covered</strong>, of {cells.length} cells, counted from the cells below.
        Covered answers for the whole stage; partial for one company, one country or part of the question.{" "}
        {notVerified === 0 ? "Every covered and partial cell is verified on this read."
          : <span className="thesis-coverage-unverified"><strong>{notVerified} not verified on this read</strong>{" "}
            ({unverified.covered} covered, {unverified.partial} partial): a source they cite is missing or changed, so
            their evidence is withheld; how far it reaches is unchanged.</span>}
      </figcaption>
      <div className="thesis-coverage-grid" role="table" aria-label="Coverage of the supply chain table">
        <div role="row" className="thesis-coverage-row">
          <span role="columnheader" className="thesis-coverage-corner">Stage</span>
          {questions.map((question) => (
            <span key={question.id} role="columnheader" className="thesis-coverage-question" title={question.label}>
              <span className="thesis-long">{question.label}</span>
              <span className="thesis-short" aria-hidden="true">{SHORT_QUESTION[question.id]}</span>
            </span>
          ))}
        </div>
        {stages.map((stage) => (
          <div key={stage.id} role="row" className="thesis-coverage-row">
            <span role="rowheader" className="thesis-coverage-stage">{stage.label}</span>
            {questions.map((question) => {
              const cell = cells.find((item) => item.id === cellId(stage.id, question.id))!;
              const label = cell.coverage === "not_covered" || cell.state === "available" ? COVERAGE_WORD[cell.coverage]
                : `${COVERAGE_WORD[cell.coverage]}, ${UNVERIFIED.toLowerCase()}`;
              return (
                <span key={question.id} role="cell" className="thesis-coverage-cell">
                  <a href={`#${cell.id}`} className="thesis-coverage-mark" data-coverage={stateOf(cell)}
                     data-class={cell.coverage} aria-label={`${stage.label}, ${question.label}: ${label}`}
                     title={label} />
                </span>
              );
            })}
          </div>
        ))}
      </div>
      <p className="thesis-coverage-key">
        {questions.map((question) => `${SHORT_QUESTION[question.id]}: ${question.label}`).join(" · ")}
      </p>
      <p className="thesis-coverage-legend">
        <span><i className="thesis-coverage-mark" data-coverage="available" data-class="covered" /> Covered and
          checked</span>
        <span><i className="thesis-coverage-mark" data-coverage="partial" data-class="partial" /> Partial and
          checked</span>
        <span><i className="thesis-coverage-mark" data-coverage="unavailable" data-class="covered" /> Covered, not
          verified on this read</span>
        <span><i className="thesis-coverage-mark" data-coverage="unavailable" data-class="partial" /> Partial, not
          verified on this read</span>
        <span><i className="thesis-coverage-mark" data-coverage="open" data-class="not_covered" /> Not covered</span>
      </p>
    </figure>
  );
}

/** Where a covered cell's items come from, by publisher and edition, in citation order. */
function sourcesOf(cell: CoveredCell, r: Reading): string {
  return [...new Set(cell.items.map((item) => sourceName(r.sources.get(item.source)!, r)))].join("; ");
}

function LinkNote({ reference, parts }: { reference: Reference; parts: ChainParts }) {
  return (
    <li className="thesis-link-note" data-reference={reference.id} data-use={reference.use}>
      <span className={`thesis-tag thesis-use-${reference.use}`}>{short(parts.chain.use_labels[reference.use])}</span>{" "}
      <a className="library-external" href={reference.url} target="_blank" rel="noreferrer">{reference.publisher}</a>
      {reference.published_on && <>, {dayText(reference.published_on)}</>}.{" "}
      {reference.note ? <span className="thesis-link-direction">{reference.note}</span>
        : reference.use === "link" ? <span className="thesis-link-direction is-open">Not checked in the original: its
          figure and direction are not shown.</span> : null}{" "}
      <a href={`#reference-${reference.id}`} className="thesis-link-more">Why</a>
    </li>
  );
}

function CellCard({ cell, label, links, parts, r }: { cell: ChainCell; label: string; links: Reference[];
                                                      parts: ChainParts; r: Reading }) {
  const open = cell.coverage === "not_covered";
  const partial = cell.coverage === "partial";
  const unverified = !open && cell.state !== "available";
  const missing = partial && <div className="thesis-cell-missing"><dt>Missing</dt><dd>{cell.missing}</dd></div>;
  return (
    <article id={cell.id} className="thesis-card thesis-cell" data-cell={cell.id} data-coverage={cell.coverage}
             data-state={open ? undefined : cell.state}>
      <header className="thesis-cell-head">
        <h4>{label}</h4>
        <span className="thesis-cell-tags">
          <span className={`thesis-tag thesis-coverage-${open ? "open" : cell.coverage}`}>
            {short(parts.chain.coverage_labels[cell.coverage])}</span>
          {unverified && <span className="thesis-tag thesis-unverified" data-unverified="">{UNVERIFIED}</span>}
        </span>
      </header>
      {open ? <p className="thesis-cell-reason">{cell.reason}</p>
        : cell.state !== "available" ? (
          <>
            <Withheld element={cell} r={r} />
            {partial && <dl className="thesis-cell-facts">{missing}</dl>}
          </>
        ) : (
          <>
            <StatementBlock statement={cell.statement!} r={r} fold />
            <dl className="thesis-cell-facts">
              <div><dt>Period</dt><dd>{cell.period}</dd></div>
              <div><dt>{partial ? "Measured" : "Scope"}</dt><dd>{cell.scope}</dd></div>
              {missing}
              <div><dt>Source</dt><dd>{sourcesOf(cell, r)}</dd></div>
            </dl>
          </>
        )}
      {links.length > 0 && (
        <ul className="thesis-link-notes" aria-label="Sources outside the retained set beside this cell">
          {links.map((reference) => <LinkNote key={reference.id} reference={reference} parts={parts} />)}
        </ul>
      )}
    </article>
  );
}

export function ChainSection({ parts, r }: { parts: ChainParts; r: Reading }) {
  const { stages, questions, cells } = parts.chain;
  return (
    <ChainSectionFrame id="chain" plain={parts.chain.plain}>
      <CoverageMap parts={parts} />
      <details className="thesis-legend">
        <summary>How cells are filled</summary>
        <dl>{Object.entries(parts.chain.coverage_labels).map(([key, text]) => (
          <div key={key}><dt><span className="thesis-tag">{short(text)}</span></dt><dd>{text}</dd></div>))}</dl>
      </details>
      {stages.map((stage) => (
        <div key={stage.id} className="thesis-stage" data-stage={stage.id}>
          <h3>{stage.label}</h3>
          <div className="thesis-stage-cells">
            {questions.map((question) => {
              const cell = cells.find((item) => item.id === cellId(stage.id, question.id))!;
              const links = parts.references.filter((item) => item.cells.includes(`${stage.id}.${question.id}`));
              return <CellCard key={question.id} cell={cell} label={question.label} links={links} parts={parts} r={r} />;
            })}
          </div>
        </div>
      ))}
    </ChainSectionFrame>
  );
}

/** A weakener's refs as links to the parts of this thesis that track them. */
function Tracked({ refs, r }: { refs: string[]; r: Reading }) {
  if (refs.length === 0) return null;
  const named = (id: string): [string, string] => {
    const reason = r.view.reasons.find((item) => item.id === id);
    if (reason) return ["#reasons", `reason: ${reason.title ?? id}`];
    const risk = r.view.risks.find((item) => item.id === id);
    if (risk) return ["#risks", `risk: ${risk.title ?? id}`];
    return ["#conditions", `condition ${r.view.conditions.findIndex((item) => item.id === id) + 1}`];
  };
  return (
    <span className="thesis-tracked"> · tracked here as {refs.map((id, index) => {
      const [href, text] = named(id);
      return <span key={id}>{index > 0 && ", "}<a href={href}>{text}</a></span>;
    })}</span>
  );
}

function ReadingCard({ reading, parts, r }: { reading: ChainReading; parts: ChainParts; r: Reading }) {
  return (
    <article id={reading.id} className="thesis-card thesis-reading" data-reading={reading.id} data-state={reading.state}>
      <h3>{reading.title ?? <Placeholder what="Title" />}</h3>
      {reading.state === "available" ? <StatementBlock statement={reading.statement!} r={r} fold />
        : <Withheld element={reading} r={r} />}
      <p className="thesis-part">Economic logic</p>
      <ul className="thesis-logic">
        {reading.logic.map((item) => (
          <li key={item.topic} data-logic={item.topic}>
            <span className="thesis-tag thesis-logic-tag" title={parts.readings.logic_label}>
              {short(parts.readings.logic_label)}</span>{" "}
            <strong>{parts.readings.topics[item.topic]}.</strong> {item.text}
          </li>
        ))}
      </ul>
      <p className="thesis-part">What would weaken it</p>
      <ul className="thesis-weakeners">
        {reading.weakened_by.map((item, index) => (
          <li key={index}>{item.text}<Tracked refs={item.refs} r={r} /></li>))}
      </ul>
    </article>
  );
}

function TogetherBlock({ together, r }: { together: ChainStatement; r: Reading }) {
  return (
    <div className="thesis-together" data-element={together.id} data-state={together.state}>
      <p className="thesis-part">How the two readings relate</p>
      {together.state === "available" ? <StatementBlock statement={together.statement!} r={r} lead fold />
        : <Withheld element={together} r={r} />}
    </div>
  );
}

export function ReadingsSection({ parts, r }: { parts: ChainParts; r: Reading }) {
  return (
    <ChainSectionFrame id="readings" plain={parts.readings.plain}>
      <p className="library-section-note">{parts.readings.logic_label}. A reading is the author's interpretation of
        the sources it cites; the economic logic beside it cites nothing.</p>
      <div className="thesis-readings">
        {parts.readings.items.map((item) => <ReadingCard key={item.id} reading={item} parts={parts} r={r} />)}
      </div>
      <TogetherBlock together={parts.readings.together} r={r} />
    </ChainSectionFrame>
  );
}

function ObservationRow({ observation, r }: { observation: Observation; r: Reading }) {
  return (
    <li className="thesis-observation" data-observation={observation.id} data-state={observation.state}>
      {observation.state === "available" ? (
        <>
          <p className="thesis-observation-when">{observation.as_of}</p>
          <StatementBlock statement={observation.statement!} r={r} fold />
        </>
      ) : <Withheld element={observation} r={r} />}
    </li>
  );
}

export function ObservationsSection({ parts, r }: { parts: ChainParts; r: Reading }) {
  const { through, separate } = parts.observations;
  const apart = separate.map((id) => parts.references.find((item) => item.id === id)!);
  return (
    <ChainSectionFrame id="observations" plain={parts.observations.plain}>
      <div className="thesis-through" data-element={through.id} data-state={through.state}>
        <p className="thesis-part">How far the saved observations reach</p>
        {through.state === "available" ? <StatementBlock statement={through.statement!} r={r} fold />
          : <Withheld element={through} r={r} />}
      </div>
      <ul className="thesis-observations">
        {parts.observations.items.map((item) => <ObservationRow key={item.id} observation={item} r={r} />)}
      </ul>
      {apart.length > 0 && (
        <div className="thesis-apart" data-separate={separate.join(" ")}>
          <p className="thesis-part">Shown apart: not an observation</p>
          <p className="library-section-note">A later publication, linked and not retained. Only its direction, checked
            in the original and attributed, is shown; none of its figures is.</p>
          <ul className="thesis-link-notes" aria-label="Links shown apart from the observations">
            {apart.map((reference) => <LinkNote key={reference.id} reference={reference} parts={parts} />)}
          </ul>
        </div>
      )}
    </ChainSectionFrame>
  );
}

function ReferenceEntry({ reference, parts, r }: { reference: Reference; parts: ChainParts; r: Reading }) {
  const beside = reference.cells.map((key) => {
    const [stage, question] = key.split(".");
    return `${parts.chain.stages.find((item) => item.id === stage)!.label} · ${
      parts.chain.questions.find((item) => item.id === question)!.label}`;
  });
  return (
    <li id={`reference-${reference.id}`} className="thesis-card thesis-reference" data-reference={reference.id}
        data-use={reference.use}>
      <p className="thesis-source-name">
        <span className={`thesis-tag thesis-use-${reference.use}`}>{short(parts.chain.use_labels[reference.use])}</span>{" "}
        <strong>{reference.publisher}</strong> · {reference.title}
      </p>
      <dl className="thesis-source-facts">
        <div><dt>Address</dt><dd><a className="library-external" href={reference.url} target="_blank"
          rel="noreferrer">{reference.url}</a></dd></div>
        <div><dt>Published</dt><dd>{reference.published_on ? dayText(reference.published_on) : "Not checked"}</dd></div>
        <div><dt>Beside</dt><dd>{beside.join("; ")}</dd></div>
        <div><dt>What it covers</dt><dd>{reference.scope}</dd></div>
        <div><dt>Direction</dt><dd>{reference.note ?? (reference.use === "link" ? "Open: not checked in the original"
          : "None: not used")}</dd></div>
        {reference.checked && (
          <div><dt>Checked</dt><dd>{dayText(reference.checked.on)}: {reference.checked.what}; SHA-256{" "}
            <span className="thesis-hash">{reference.checked.sha256.slice(0, 16)}…</span></dd></div>
        )}
        <div><dt>Decision</dt><dd>{reference.reason}</dd></div>
      </dl>
      {reference.contrast && (
        <div className="thesis-reference-contrast" data-element={reference.contrast.id}
             data-state={reference.contrast.state}>
          <p className="thesis-part">Beside what this thesis cites</p>
          {reference.contrast.state === "available" ? <StatementBlock statement={reference.contrast.statement!} r={r}
            fold /> : <Withheld element={reference.contrast} r={r} />}
        </div>
      )}
    </li>
  );
}

export function ReferencesSection({ parts, r }: { parts: ChainParts; r: Reading }) {
  return (
    <ChainSectionFrame id="outside">
      <p className="library-section-note">Never read by this app and never retained. A link's direction is shown only
        when its original was checked, attributed to its publisher, and without its quantities.</p>
      <ol className="thesis-references">
        {parts.references.map((item) => <ReferenceEntry key={item.id} reference={item} parts={parts} r={r} />)}
      </ol>
    </ChainSectionFrame>
  );
}
