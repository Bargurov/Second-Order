// The chain's history: its versions, and the owner's reviews and readings, each with the basis it was saved on. A history
// that cannot be verified says so and lists nothing (the reader refuses records it could not verify).
import { approvalLabel, judgmentWord, plainWord } from "../chainWords";
import type { ChainView } from "../chains";
import { PERSONAL_MARK } from "../personalMark";
import { BasisSummary } from "./ChainBases";

export function ChainHistory({ view }: { view: ChainView }) {
  const { history } = view;
  if (history.state === "invalid") {
    return <p className="ch-problem" role="alert" data-history="invalid">The history cannot be verified: {history.problem}</p>;
  }
  return (
    <div data-history="valid">
      <h3 className="ch-ex">Versions</h3>
      <ul className="ch-rows">
        {[...history.versions].reverse().map((version) => (
          <li key={version.sha256} data-version={version.version} data-version-state={version.state}>
            <p className="ch-title-line" dir="auto">Version {version.version} · {version.state} · published {version.published_on}: {version.title}</p>
            <details className="ch-details"><summary>Basis it was pinned on</summary><BasisSummary basis={version.basis} /></details>
          </li>))}
      </ul>
      <h3 className="ch-ex">Reviews</h3>
      {history.reviews.length === 0 ? <p className="ch-meta">No review is saved.</p> : (
        <ul className="ch-rows">
          {[...history.reviews].reverse().map((review) => (
            <li key={review.review_id} data-review={review.review_id}>
              <div className="ch-owner"><p className="ch-mark" data-mark="personal">{PERSONAL_MARK}</p>
                <p className="ch-meta">Review {review.sequence} · {review.status === "approved" ? approvalLabel("approved") : "needs revision"}
                  {" "}· version {review.chain.version} · {review.saved_at} by {review.account.username} · {plainWord(review.state)}</p>
                <p className="ch-own" dir="auto">{review.notes}</p></div>
            </li>))}
        </ul>)}
      <h3 className="ch-ex">Readings</h3>
      {history.readings.length === 0 ? <p className="ch-meta">No reading is saved.</p> : (
        <ul className="ch-rows">
          {[...history.readings].reverse().map((reading) => (
            <li key={reading.reading_id} data-reading={reading.reading_id} data-reading-state={reading.state}>
              <div className="ch-owner"><p className="ch-mark" data-mark="personal">{PERSONAL_MARK}</p>
                <p className="ch-meta">Reading {reading.sequence} · {reading.saved_at} by {reading.account.username} · {reading.state === "current" ? "current basis" : "earlier basis"}</p>
                <p className="ch-line">{Object.entries(reading.judgments).map(([id, pair]) => (
                  `${view.exposures.find((one) => one.id === id)?.name ?? id}: ${judgmentWord(pair.short_term)} / ${judgmentWord(pair.long_term)}`)).join(" · ")}</p>
                {reading.masked && <p className="ch-withheld" data-masked="">{reading.mask_reason}</p>}
                <p className="ch-own" dir="auto">{reading.line}</p></div>
              <details className="ch-details"><summary>What this reading saw</summary><BasisSummary basis={reading.seen} /></details>
            </li>))}
        </ul>)}
    </div>
  );
}
