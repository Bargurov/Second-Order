import { DemandOpener as Opener } from "./DemandOpener";
import { Fragment } from "react";
import type { AluminumPage } from "../aluminum";
import { AL_DRAWING_ALT, type AlDrawingId } from "../aluminumDrawings";
import { AL_DRAWING_URL } from "../aluminumDrawingUrls";
import { VERIFIED } from "../demandCopy";
import {
  AI_DRAFT, WITHHELD, type DemandView, type LeadView, type PassageView, type PlateView, type ShareView,
} from "../aluminumPage";
import { WithheldWhy } from "./AluminumBits";

/** The words a plate reads: the block's own (page.demand) and the uses' basis (page.uses). */
interface Words { d: AluminumPage["demand"]; u: AluminumPage["uses"] }

/** The key's marks, set in bold where a key line holds one (spec 6.3); the lines themselves are the page file's. */
const KEY_MARKS = ["General illustration", "Not marked as aluminium"];

const unique = (items: string[]) => [...new Set(items)];

/** A general illustration: the lead's wide drawing, or a plate's. Its alt text begins "General illustration". */
function Drawing({ id, lead = false }: { id: AlDrawingId; lead?: boolean }) {
  return <img className={`dm-drawing ${lead ? "dm-drawing-lead" : "dm-drawing-plate"}`} src={AL_DRAWING_URL[id]}
              alt={AL_DRAWING_ALT[id]} width={lead ? 640 : 320} height={lead ? 350 : 160} data-demand-drawing={id} />;
}

/** The tag, the backing line when every record it names is shown on this read, and the plate's own words after it. */
function ReasonLine({ plate }: { plate: PlateView }) {
  return (
    <p className="dm-reason-line">
      <span className="dm-tag" data-demand-tag="">{AI_DRAFT}</span>
      {plate.backing !== null && <>{" "}<span data-demand-backing="">{plate.backing}</span></>}
      {plate.after !== null && <>{" "}<span>{plate.after}</span></>}
    </p>
  );
}

/** The one tile (spec 6.2): the share as printed and what it is out of, or Withheld and why, never a figure; the four
 * rows; the basis stamp. */
function ShareTile({ use, share, words: { d, u } }: { use: string; share: ShareView; words: Words }) {
  const values = [share.year ?? WITHHELD, d.tile.out_of, share.source ?? share.quote.source ?? WITHHELD, d.tile.kind];
  return (
    <div className="dm-tile dm-tile-solid" data-demand-tile="share" role="group" aria-label={`${use}: ${d.tile.head}`}>
      <p className="dm-tile-head">{d.tile.head}</p>
      {share.text !== null ? (
        <>
          <p className="dm-tile-value" data-demand-share="">{share.text}</p>
          <p className="dm-tile-of">{d.tile.line}</p>
        </>
      ) : <p className="al-dm-tile-withheld" data-demand-withheld=""><WithheldWhy reasons={share.reasons} /></p>}
      <dl className="dm-tile-rows">
        {d.tile.labels.map((label, at) => <Fragment key={label}><dt>{label}</dt><dd>{values[at]}</dd></Fragment>)}
      </dl>
      <span className="al-dm-stamp" data-demand-basis-note="">{u.basis_note}</span>
    </div>
  );
}

/** Passages in groups: consecutive passages read from one place under one label share a box and a source line, which
 * states the passages' state on this read (spec 6.2): a shown passage verified on this read ("<source> · verified on
 * this read", copper's words); a withheld one gives way to Withheld and why, never its quote, and claims no state.
 * `substitute` marks each quote as a substitute sentence USGS names, one element per quote. */
function Passages({ list, substitute = false }: { list: PassageView[]; substitute?: boolean }) {
  const groups: PassageView[][] = [];
  for (const passage of list) {
    const first = groups[groups.length - 1]?.[0];
    if (first !== undefined && (first.reason === null) === (passage.reason === null) && first.source === passage.source
        && first.label === passage.label) groups[groups.length - 1].push(passage);
    else groups.push([passage]);
  }
  return (
    <>
      {groups.map((group, at) => {
        const [first] = group;
        const shown = first.reason === null;
        return (
          <div key={at} className={`dm-passage${shown ? "" : " is-withheld"}`}
               data-demand-passage={shown ? "shown" : "withheld"}>
            {first.label !== null && <p className="dm-passage-label">{first.label}</p>}
            {shown ? group.map((passage) => passage.quote !== null ? (
              <blockquote key={passage.id} className="dm-quote" data-demand-quote="" data-record={passage.id}
                          data-demand-substitute={substitute ? "" : undefined}><p>{passage.quote}</p></blockquote>
            ) : passage.summary !== null && (
              <p key={passage.id} className="dm-passage-summary" data-record={passage.id}>{passage.summary}</p>))
              : <p className="dm-passage-withheld">
                <WithheldWhy reasons={unique(group.map((p) => p.reason ?? WITHHELD))} /></p>}
            {(shown || first.source !== null) && (
              <p className="dm-passage-source" data-demand-source="">
                {[first.source, shown ? VERIFIED : null].filter((part) => part !== null).join(" · ")}</p>)}
            {shown && group.filter((passage) => passage.note !== null).map((passage) => (
              <p key={`note-${passage.id}`} className="dm-passage-note">{passage.note}</p>))}
          </div>
        );
      })}
    </>
  );
}

/** "The share as printed": the share's record in USGS's words, with the basis the source does not state. */
function ShareAsPrinted({ share, words: { d, u } }: { share: ShareView; words: Words }) {
  return (
    <>
      <h5 className="dm-opened-head">{d.opened.share}</h5>
      <Passages list={[{ ...share.quote, note: share.quote.note ?? `${u.basis_note}: ${u.basis_detail}.` }]} />
    </>
  );
}

/** "What may change it": the substitutes USGS names, quoted, and what they do not say (only when at least one is shown:
 * the line speaks of the sentences, so with every one withheld it has nothing to speak of); or that none is named. */
function Substitutes({ list, words: { d } }: { list: PassageView[]; words: Words }) {
  return (
    <>
      <h5 className="dm-opened-head">{d.opened.substitutes}</h5>
      {list.length === 0 ? <p className="dm-opened-text">{d.no_substitute}</p> : (
        <>
          <Passages list={list} substitute />
          {list.some((passage) => passage.reason === null) && <p className="dm-opened-text">{d.substitutes_after}</p>}
        </>)}
    </>
  );
}

/** A key line with its mark ("General illustration", "Not marked as aluminium") in bold. */
function KeyLine({ line }: { line: string }) {
  const mark = KEY_MARKS.find((item) => line.includes(item));
  if (mark === undefined) return <>{line}</>;
  const at = line.indexOf(mark);
  return <>{line.slice(0, at)}<strong>{mark}</strong>{line.slice(at + mark.length)}</>;
}

// --- The lead plate: Transportation (spec 6.3) ---------------------------------------------------------------------

/** Closed: the label, the drawing, one sentence with its tag and backing line, then the tile, beside the drawing on a
 * computer and under the sentence on a phone. Opened: the steps, the key, the share, the substitutes, what is not
 * shown. */
export function LeadPlate({ lead, words }: { lead: LeadView; words: Words }) {
  const { d } = words;
  return (
    <article className="dm-plate dm-lead" data-demand-plate={lead.use} data-demand-lead="">
      <div className="dm-plate-head">
        <h4 className="dm-plate-name">{lead.use}</h4>
        <span className="dm-stamp">{lead.stamp}</span>
        <span className="dm-row-named">{d.row_named}</span>
      </div>
      <h5 className="dm-lead-heading">{lead.heading}</h5>
      <div className="dm-lead-top">
        <figure className="dm-drawing-frame">
          <figcaption className="dm-illustration" data-demand-illustration-label="">{d.illustration}</figcaption>
          <Drawing id={lead.drawing} lead />
        </figure>
        <div className="dm-lead-words">
          <p className="dm-sentence" data-demand-sentence="">{lead.sentence}</p>
          <ReasonLine plate={lead} />
          <div className="dm-tiles al-dm-lead-tile"><ShareTile use={lead.use} share={lead.share} words={words} /></div>
        </div>
      </div>
      <Opener title={lead.use} drawing={AL_DRAWING_URL[lead.drawing]} sentence={lead.sentence}
              qualification={<ReasonLine plate={lead} />} closer={lead.closed}>{() => <LeadOpened lead={lead} words={words} />}</Opener>
    </article>
  );
}

function LeadOpened({ lead, words }: { lead: LeadView; words: Words }) {
  const { d } = words;
  return (
    <>
      <h5 className="dm-opened-head">{d.opened.steps}</h5>
      <p className="dm-opened-text">{d.opened.steps_intro}</p>
      <ol className="dm-steps">
        {lead.steps.map((step, at) => (
          <li key={step.label} className="dm-step" data-demand-step="">
            <div className="al-dm-step-head">
              <p className="dm-step-label" data-demand-step-label="">{at + 1} · {step.label}</p>
              <span className="dm-tag">{AI_DRAFT}</span>
            </div>
            <p className="dm-step-sentence">{step.sentence}</p>
            <Passages list={step.passages} />
            {step.unchecked && <p className="dm-unchecked" data-demand-unchecked="">{d.unchecked_step}</p>}
          </li>))}
      </ol>
      <h5 className="dm-opened-head">{d.opened.marks}</h5>
      <p className="dm-key-head">{d.opened.key}</p>
      <ul className="dm-key" data-demand-key="">
        {lead.key.map((item) => (
          <li key={item.line}><span className={`al-dm-key-mark ${item.mark}`} aria-hidden="true" />
            <span><KeyLine line={item.line} /></span></li>))}
      </ul>
      <ShareAsPrinted share={lead.share} words={words} />
      <Substitutes list={lead.substitutes} words={words} />
      <h5 className="dm-opened-head">{d.not_shown_title}</h5>
      <ul className="dm-marks">{d.not_shown.map((line) => <li key={line}>{line}</li>)}</ul>
    </>
  );
}

// --- The other plates (spec 6.4) and Other (spec 6.5) --------------------------------------------------------------

/** A standard plate: name, drawing, sentence, tag and backing line, the tile; opened, the reason quoted, the share as
 * printed and the substitutes USGS names. A passage that is withheld takes the backing line with it, and says so. */
export function Plate({ plate, words }: { plate: PlateView; words: Words }) {
  const { d } = words;
  return (
    <article className="dm-plate dm-standard" data-demand-plate={plate.use}>
      <div className="dm-plate-head">
        <h5 className="dm-plate-name">{plate.use}</h5>
        <span className="dm-row-named">{d.row_named}</span>
      </div>
      <Drawing id={plate.drawing} />
      <p className="dm-sentence" data-demand-sentence="">{plate.sentence}</p>
      <ReasonLine plate={plate} />
      <div className="dm-tiles"><ShareTile use={plate.use} share={plate.share} words={words} /></div>
      <Opener title={plate.use} drawing={AL_DRAWING_URL[plate.drawing]} sentence={plate.sentence}
              qualification={<ReasonLine plate={plate} />} closer={plate.closed}>
        {() => (
          <>
            <h5 className="dm-opened-head">{d.opened.reason}</h5>
            <Passages list={plate.passages} />
            {plate.unchecked && <p className="dm-unchecked" data-demand-unchecked="">{d.unchecked_plate}</p>}
            <ShareAsPrinted share={plate.share} words={words} />
            <Substitutes list={plate.substitutes} words={words} />
          </>)}
      </Opener>
    </article>
  );
}

/** Other: one combined row, the crate with nothing drawn inside it, no reason given; opened, the share as printed. */
export function OtherPlate({ other, words }: { other: DemandView["other"]; words: Words }) {
  const qualification = (
    <p className="dm-reason-line"><span className="dm-tag dm-tag-quiet" data-demand-tag="">{other.tag}</span></p>
  );
  return (
    <article className="dm-plate dm-standard dm-other" data-demand-plate={other.use}>
      <div className="dm-plate-head">
        <h5 className="dm-plate-name">{other.use}</h5>
        <span className="dm-stamp dm-stamp-quiet">{other.stamp}</span>
      </div>
      <Drawing id={other.drawing} />
      <p className="dm-sentence" data-demand-sentence="">{other.sentence}</p>
      {qualification}
      <div className="dm-tiles"><ShareTile use={other.use} share={other.share} words={words} /></div>
      <Opener title={other.use} drawing={AL_DRAWING_URL[other.drawing]} sentence={other.sentence}
              qualification={qualification} closer={other.closed}>{() => <ShareAsPrinted share={other.share} words={words} />}</Opener>
    </article>
  );
}
