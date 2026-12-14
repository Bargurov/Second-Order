import { useEffect, useState, type ReactNode } from "react";
import { useLoad } from "../api";
import { fetchChain } from "../chainFetch";
import { approvalLabel, CHAIN_LEDE, readingLabel, STATE_LABEL } from "../chainWords";
import { horizonLine, type ChainView } from "../chains";
import { Skeleton } from "../components/Chrome";
import { ChainBases } from "../components/ChainBases";
import { ChainHistory } from "../components/ChainHistory";
import { ChainLinks } from "../components/ChainLinks";
import { ExposureMap } from "../components/ExposureMap";
import { ChainReadingForm } from "../components/ChainReadingForm";
import { ChainReviewForm } from "../components/ChainReviewForm";
import { ChainSince } from "../components/ChainSince";
import { EventFollowUp } from "../components/EventFollowUp";
import { Link } from "../router";
import "../desk.css";
import "../chains.css";

const INBOX_REF = /^inbox:(.+)$/;

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return <section className="ch-area" id={id} data-section={id}><h2>{title}</h2>{children}</section>;
}

/** The Inbox entry the chain starts from (its first link), or null for another kind of event. */
const entryOf = (view: ChainView): string | null => {
  const first = view.links[0];
  return first.kind === "event" ? INBOX_REF.exec(first.ref)?.[1] ?? null : null;
};

/**
 * One general chain (/events/chains/<id>, spec 8.4), in the spec's order. The last accepted view stays on screen while a
 * reload runs, so the forms' unsent text is never lost to one; the reading form holds its own draft.
 */
export function ChainPage({ id }: { id: string }) {
  const [loaded, reload] = useLoad((signal) => fetchChain(id, signal), `chain:${id}`);
  const [shown, setShown] = useState<ChainView | null>(null);
  useEffect(() => { if (loaded.state === "ready") setShown(loaded.data); }, [loaded]);
  const view = loaded.state === "ready" ? loaded.data : shown;
  useEffect(() => { document.title = `${view?.chain.title ?? "Chain"} · Second Order`; }, [view?.chain.title]);

  if (view === null) {
    if (loaded.state === "loading") return <Skeleton />;
    return (
      <section className="state-panel" role="alert" data-chain-error="">
        <p>{loaded.state === "ready" ? "" : loaded.message}</p>
        <p className="desk-actions"><button type="button" className="desk-button" onClick={reload}>Try again</button>{" "}
          <Link to="/events/chains" className="desk-button is-quiet">All chains</Link></p>
      </section>
    );
  }
  const { chain } = view;
  const entry = entryOf(view);
  const failed = loaded.state === "error" || loaded.state === "missing" ? loaded.message : null;
  return (
    <article className="ch-page desk-page" data-page="chain" data-chain={chain.id} data-state={chain.state}
             data-approval={view.approval.state ?? "unverified"} data-reading={view.reading?.state ?? "none"}>
      <nav className="library-crumbs" aria-label="Chains"><Link to="/events/chains">Chains</Link><span>{chain.title}</span></nav>
      <header className="ch-header">
        <p className="kicker" data-chain-marks="">Chain · {chain.domain} · {chain.provenance.ai_assisted ? "AI draft" : chain.provenance.prepared_by}
          {" "}· version {chain.version} · {approvalLabel(view.approval.state)} · {readingLabel(view.reading?.state ?? null)}</p>
        <h1 dir="auto">{chain.title}</h1>
        <p className="lede">{CHAIN_LEDE}</p>
      </header>
      {failed !== null && <p className="ch-problem" role="alert">The chain could not be refreshed: {failed}{" "}
        <button type="button" className="desk-button" onClick={reload}>Try again</button></p>}
      <div className="ch-state" data-chain-state={chain.state}>
        <b>Rests on now</b> <span className="ch-pill" data-pill={chain.state}>{STATE_LABEL[chain.state]}</span>
        {chain.reasons.map((reason) => <span key={reason} className="ch-line" data-reason="">{reason}</span>)}
      </div>
      <p className="ch-horizon" data-horizon-line="">{horizonLine(chain.horizon)}</p>
      {failed === null && <ExposureMap key={chain.sha256} view={view} />}
      <ChainLinks view={view} />
      <Section id="review" title="Your review"><ChainReviewForm view={view} onReload={reload} /></Section>
      <Section id="reading" title="Your reading"><ChainReadingForm view={view} onReload={reload} /></Section>
      <Section id="follow-up" title="Your follow-up">
        {entry === null ? <p className="ch-meta" data-follow-up="none">This chain's event is not an Inbox entry, so no follow-up is kept here.</p>
          : <EventFollowUp itemId={entry} />}
      </Section>
      <Section id="since" title="Since your reading"><ChainSince view={view} /></Section>
      <Section id="bases" title="Bases"><ChainBases view={view} /></Section>
      <Section id="history" title="History"><ChainHistory view={view} /></Section>
    </article>
  );
}
