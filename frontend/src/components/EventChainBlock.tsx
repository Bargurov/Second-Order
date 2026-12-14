// The event page's chain block (spec 8.2), under Your follow-up: the chains that start from this Inbox entry, joined by
// the entry's identity alone. It loads through a read of its own, so the event overview and the follow-up are unchanged.
// A chain that could not be read is never taken for "no chain": the block says whether one starts here is not known.
import { useLoad } from "../api";
import { fetchEntryChains } from "../chainFetch";
import { entryUnknown, rowMarks, STATE_LABEL } from "../chainWords";
import type { EntryChains } from "../chains";
import { Link } from "../router";
import "../desk.css";
import "../chains.css";

export const NONE_HERE = "No chain analysis starts from this entry.";
export const NONE_NOTE = "A chain is prepared as reviewed content in a work session; it will be listed here and on the Desk.";

export function EventChainBlock({ itemId }: { itemId: string }) {
  const [loaded, retry] = useLoad((signal) => fetchEntryChains(itemId, signal), `entry-chains:${itemId}`);
  if (loaded.state === "loading") return <p className="desk-loading" role="status">Reading the chain analysis…</p>;
  if (loaded.state !== "ready") {
    return (
      <div role="alert" data-entry-chains="error">
        <p className="desk-problem">The chain analysis could not be read: {loaded.message}</p>
        <button type="button" className="desk-button" onClick={retry}>Try again</button>
      </div>
    );
  }
  const { chains } = loaded.data;
  const unknown = entryUnknown(loaded.data);
  if (chains.length === 0 && unknown === null) {
    return (
      <div data-entry-chains="none">
        <p className="desk-line">{NONE_HERE}</p>
        <p className="desk-meta">{NONE_NOTE}</p>
        <p className="desk-actions"><Link to="/events/chains" className="desk-button is-quiet">All chains</Link></p>
      </div>
    );
  }
  return (
    <div data-entry-chains={chains.length > 0 ? "some" : "unknown"}>
      {chains.length > 0 && (
        <ul className="ch-rows">
          {chains.map((chain) => (
            <li key={chain.id} data-entry-chain={chain.id} data-state={chain.state}>
              <p className="desk-title" dir="auto">{chain.title}</p>
              <p className="ch-meta">Version {chain.version} · <span className="ch-pill" data-pill={chain.state}>{STATE_LABEL[chain.state]}</span></p>
              <ul className="desk-marks">{rowMarks(chain).map((mark) => <li key={mark}>{mark}</li>)}</ul>
              <p className="desk-actions"><Link to={chain.path} className="desk-button">Open chain</Link></p>
            </li>))}
        </ul>)}
      {unknown !== null && <Unread entry={loaded.data} sentence={unknown} />}
    </div>
  );
}

/** A chain that could not be read: the fixed sentence, what was not read and the link to every chain. */
function Unread({ entry, sentence }: { entry: EntryChains; sentence: string }) {
  return (
    <div role="alert" data-entry-chains-unread="">
      <p className="desk-problem">{sentence}</p>
      {entry.problem !== null && <p className="desk-meta">{entry.problem}</p>}
      {entry.refused.map((item) => <p key={item.id} className="desk-meta" data-refused-chain={item.id}>Not read:
        {" "}{item.id}: {item.problem}</p>)}
      <p className="desk-actions"><Link to="/events/chains" className="desk-button is-quiet">All chains</Link></p>
    </div>
  );
}
