// Since your reading (spec 7): what differs between what the reading saw and what is held now, or, before a first
// reading, between the pinned basis and now. A same-data refresh is a quiet line that is not counted; an archive that
// cannot be read is listed uncounted; entries are listed because their source is watched, never matched to the chain.
import { citedChangeLine, type ChainView, type SinceItem } from "../chains";
import { eventPath } from "../desk";
import { Link } from "../router";

function Entries({ item }: { item: Extract<SinceItem, { kind: "watched" }> }) {
  if (item.state === "unreadable") {
    return <p className="ch-title-line">The archive of {item.label} cannot be read now; its entries are not listed or counted.</p>;
  }
  return (
    <>
      <p className="ch-title-line">{item.entries.length} new {item.entries.length === 1 ? "entry" : "entries"} from {item.label}</p>
      {item.entries.length > 0 && <p className="ch-meta">Listed because they come from a source this chain watches.
        Nothing matched them to it.</p>}
      <ul className="ch-entries">
        {item.entries.map((entry) => (
          <li key={entry.id} data-entry={entry.id}><span dir="auto">{entry.title || "An entry without a title"}</span>{" "}
            <span className="ch-meta">first seen {entry.first_seen_at}</span>{" "}
            <Link to={eventPath(entry.id)} data-open-event="">Open event</Link>{" "}
            <Link to={`${eventPath(entry.id)}#follow-up`} data-follow="">Follow</Link></li>))}
      </ul>
    </>
  );
}

function Item({ item }: { item: SinceItem }) {
  switch (item.kind) {
    case "prices": return (
      <>
        {/* The server words each case (new, revised, same data, not comparable, gone): the page shows its lines. */}
        {item.lines.length === 0 ? <p className="ch-title-line">See the computed links above for the prices.</p>
          : item.lines.map((line, at) => <p key={line} className={at === 0 ? "ch-title-line" : "ch-line"} data-since-line="">{line}</p>)}
      </>);
    case "entry": return <p className="ch-title-line">{item.from !== null && item.to !== null
      ? `The entry changed from version ${item.from} to version ${item.to}.`
      : "The entry changed; this machine cannot number its versions."}</p>;
    case "watched": return <Entries item={item} />;
    case "document": return <p className="ch-title-line">A document this chain cites has another acquisition: {item.ref}</p>;
    case "thesis": return <p className="ch-title-line">The thesis changed from version {item.from} to version {item.to}.</p>;
    default: return <p className="ch-title-line">{citedChangeLine(item.state, item.step)}</p>;
  }
}

export function ChainSince({ view }: { view: ChainView }) {
  const { against, items, counted } = view.since;
  return (
    <div data-since={against} data-counted={counted}>
      <p className="ch-meta">{against === "reading" && view.reading !== null
        ? `Compared with what your reading of ${view.reading.saved_at} saw.`
        : "Before a first reading this compares the pinned basis with what is held now."}
        {` ${counted} counted.`}</p>
      {items.length === 0 ? <p className="ch-meta" data-since-none="">Nothing has changed.</p> : (
        <ul className="ch-rows">
          {items.map((item, at) => (
            <li key={`${item.kind}:${at}`} data-since-kind={item.kind} data-counted={item.counted ? "yes" : "no"}>
              <Item item={item} />
              {!item.counted && <p className="ch-meta" data-not-counted="">not counted</p>}
            </li>))}
        </ul>)}
    </div>
  );
}
