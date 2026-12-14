// The three bases (spec 5.5): what you approved (fixed), what your reading saw (kept with it) and what is held now (moves
// with each refresh). The chain's state and approval compare the first with the third; Since your reading compares the
// second with the third. They stack below 760 pixels (chains.css).
import { entriesFrom, plainWord, withheldLine } from "../chainWords";
import type { ChainView, ServedBasis } from "../chains";

/** One basis in words: its snapshot, entry version, documents, thesis and the watched sources with their counts. */
export function BasisSummary({ basis }: { basis: ServedBasis }) {
  return (
    <ul className="ch-basis" data-basis-facts="">
      {basis.snapshot !== null && <li data-fact="snapshot">The snapshot of {basis.snapshot.retrieved_on ?? "an unknown day"}
        {basis.snapshot.through === null ? "" : ` (prices through ${basis.snapshot.through})`}</li>}
      {basis.entry !== null && <li data-fact="entry">{basis.entry.version !== null && basis.entry.versions !== null
        ? `Entry version ${basis.entry.version} of ${basis.entry.versions}` : "Entry version not numbered"}</li>}
      {basis.documents.map((item) => <li key={item.ref} data-fact="document">Document {item.ref}: {plainWord(item.state)}</li>)}
      {basis.thesis !== null && <li data-fact="thesis">Thesis version {basis.thesis.version}</li>}
      {basis.watch.map((item) => <li key={item.source} data-fact="watch">{item.count === null
        ? `The archive of ${item.label} cannot be read` : entriesFrom(item.count, item.label)}</li>)}
      {basis.saved_at !== null && <li className="ch-meta">Held {basis.saved_at}</li>}
    </ul>
  );
}

export function ChainBases({ view }: { view: ChainView }) {
  const { approved, reading, now } = view.bases;
  return (
    <>
      <div className="ch-bases" data-bases="">
        <div data-basis="approved">
          <span className="ch-h">{approved.label === "approved" ? "What you approved · fixed" : "What this version was pinned on · fixed"}</span>
          <BasisSummary basis={approved} />
          {approved.computed.length > 0 && <ul className="ch-basis" data-pinned-figures="">
            {approved.computed.map((figure) => <li key={figure.id} data-computed={figure.id}>{figure.text ?? withheldLine(figure.problem)}</li>)}
          </ul>}
        </div>
        <div data-basis="reading">
          <span className="ch-h">What your reading saw{reading?.saved_at ? ` · ${reading.saved_at}` : ""}</span>
          {reading === null ? <p className="ch-meta">No reading is saved yet.</p> : <BasisSummary basis={reading} />}
        </div>
        <div className="ch-now" data-basis="now">
          <span className="ch-h ch-h-now">Held now</span>
          <BasisSummary basis={now} />
        </div>
      </div>
      <p className="ch-meta">The chain's state and your approval compare the first with the third. Since your reading
        compares the second with the third.</p>
    </>
  );
}
