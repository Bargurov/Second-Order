// The exposures of a reading, one party each (spec 6.2, 8.5): its claim marked inside its sentence, its main mechanism,
// only its own offsets, its conditions and gaps, then the choices for the short and the long term with each meaning
// beside the claim. Refiners and oil producers are never merged: a party with no main mechanism is a not-held line in
// the chain, not an exposure here. The component holds no state: the reading form owns the draft.
import { judgmentWord, withheldReason } from "../chainWords";
import { HORIZONS, JUDGMENTS, MEANINGS, NOT_A_CAUSE, type ChainView, type Horizon, type Judgment, type ReadingRecord,
  type ServedExposure } from "../chains";
import { PERSONAL_MARK } from "../personalMark";
import { MarkedClaim } from "./ChainLinks";

export type Picks = Record<string, Partial<Record<Horizon, Judgment>>>;

const stepOf = (view: ChainView, id: string) => view.links.find((link) => link.id === id)?.step ?? 0;
const horizonHeading = (view: ChainView, horizon: Horizon) => (horizon === "short_term"
  ? `Short term · to ${view.chain.horizon.through}` : `Long term · after ${view.chain.horizon.through}`);

function Mechanisms({ view, ids, empty }: { view: ChainView; ids: string[]; empty: string }) {
  if (ids.length === 0) return <span className="ch-meta">{empty}</span>;
  return <>{ids.map((id) => {
    const link = view.links.find((one) => one.id === id);
    return <span key={id} className="ch-line" data-mechanism={id}>Step {stepOf(view, id)}:{" "}
      <span dir="auto">{link !== undefined && link.kind === "mechanism" ? link.words ?? `withheld: ${withheldReason(link)}` : id}</span></span>;
  })}</>;
}

function Meanings() {
  return (
    <ul className="ch-meanings" data-meanings="">
      {JUDGMENTS.map((judgment) => <li key={judgment} data-meaning={judgment}><b>{judgmentWord(judgment)}</b>: {MEANINGS[judgment]}.</li>)}
    </ul>
  );
}

function Choice({ exposure, horizon, view, picks, onPick, disabled }: { exposure: ServedExposure; horizon: Horizon;
  view: ChainView; picks: Picks; onPick: (id: string, horizon: Horizon, judgment: Judgment) => void; disabled: boolean }) {
  return (
    <fieldset className="ch-choice" data-horizon={horizon} disabled={disabled}>
      <legend>{horizonHeading(view, horizon)}</legend>
      {JUDGMENTS.map((judgment) => (
        <label key={judgment} className="ch-pick">
          <input type="radio" name={`${exposure.id}:${horizon}`} value={judgment} data-judgment={judgment}
                 checked={picks[exposure.id]?.[horizon] === judgment}
                 onChange={() => onPick(exposure.id, horizon, judgment)} />
          {" "}{judgmentWord(judgment)}
        </label>))}
    </fieldset>
  );
}

export function ChainExposures({ view, picks, onPick, disabled }: { view: ChainView; picks: Picks;
  onPick: (id: string, horizon: Horizon, judgment: Judgment) => void; disabled: boolean }) {
  return (
    <div data-exposures="">
      {view.exposures.map((exposure) => {
        const link = view.links.find((one) => one.id === exposure.id);
        return (
        <section key={exposure.id} className="ch-exposure" data-exposure={exposure.id}>
          <h3 className="ch-ex">{exposure.name}</h3>
          <MarkedClaim sentence={exposure.sentence} claim={exposure.claim} reason={withheldReason(link)} />
          {link !== undefined && <p className="ch-meta" data-rests-on="" dir="auto">{link.rests_on.text}</p>}
          {link !== undefined && link.kind === "exposure" && link.lag !== null && (
            <p className="ch-meta" data-lag="">Lag, for the channel as a whole: {link.lag.text}{link.lag.sourced ? "" : " (not sourced)"}</p>)}
          <div className="ch-bears">
            <div data-main=""><span className="ch-h">Main mechanism</span>
              <Mechanisms view={view} ids={exposure.main} empty="none reaches this party" /></div>
            <div data-offsets=""><span className="ch-h">Offsets for this party</span>
              <Mechanisms view={view} ids={exposure.offsets} empty="none listed" /></div>
          </div>
          {(exposure.conditions.length > 0 || exposure.missing.length > 0) && (
            <p className="ch-meta">{exposure.conditions.length > 0 ? `Conditions: ${exposure.conditions.join("; ")}. ` : ""}
              {exposure.missing.length > 0 ? `Missing: ${exposure.missing.join("; ")}.` : ""}</p>)}
          <div className="ch-owner" data-owner="judgment">
            <p className="ch-mark" data-mark="personal">{PERSONAL_MARK}</p>
            <div className="ch-choices">
              {HORIZONS.map((horizon) => <Choice key={horizon} exposure={exposure} horizon={horizon} view={view}
                                                 picks={picks} onPick={onPick} disabled={disabled} />)}
            </div>
            <p className="ch-meta" data-not-a-cause="">{NOT_A_CAUSE}</p>
          </div>
          <Meanings />
        </section>);
      })}
    </div>
  );
}

/** The reading the owner saved last, as the record holds it: the choices by party, the line as the owner wrote it. */
export function SavedReading({ view, reading }: { view: ChainView; reading: ReadingRecord & { current: boolean } }) {
  return (
    <div className="ch-owner" data-saved-reading={reading.reading_id} data-reading-state={reading.state}>
      <p className="ch-mark" data-mark="personal">{PERSONAL_MARK}</p>
      <p className="ch-meta">Reading {reading.sequence} saved {reading.saved_at} by {reading.account.username}
        {reading.current ? "" : "; saved on an earlier basis than the one held now"}.</p>
      <ul className="ch-saved-picks">
        {Object.entries(reading.judgments).map(([id, pair]) => (
          <li key={id} data-exposure={id}>{view.exposures.find((one) => one.id === id)?.name ?? id}: short term{" "}
            <b>{judgmentWord(pair.short_term)}</b>, long term <b>{judgmentWord(pair.long_term)}</b></li>))}
      </ul>
      {reading.masked
        ? <p className="ch-withheld" data-masked="">{reading.mask_reason}</p> : null}
      <p className="ch-own" dir="auto" data-reading-line="">{reading.line}</p>
    </div>
  );
}
