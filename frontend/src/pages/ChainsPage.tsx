import { useEffect } from "react";
import { useLoad } from "../api";
import { fetchChains } from "../chainFetch";
import { CHAINS_LEDE, rowMarks, stateLabel, STATE_LABEL } from "../chainWords";
import { Skeleton } from "../components/Chrome";
import { Link } from "../router";
import "../desk.css";
import "../chains.css";

export const LEDE = `From an event to who it may reach. ${CHAINS_LEDE} None enters a research score.`;
export const EMPTY = "No chain is published yet.";

/** The Chains index (/events/chains, spec 8.3): one list by domain; the copper chains are listed and open their own page. */
export function ChainsPage() {
  const [loaded, retry] = useLoad(fetchChains, "chains");
  useEffect(() => { document.title = "Chains · Second Order"; }, []);
  if (loaded.state === "loading") return <Skeleton />;
  if (loaded.state !== "ready") {
    return (
      <section className="state-panel" role="alert" data-chains-error="">
        <p>The chains could not be read: {loaded.message}</p>
        <button type="button" className="desk-button" onClick={retry}>Try again</button>
      </section>
    );
  }
  const index = loaded.data;
  const none = index.groups.length === 0 && index.refused.length === 0 && index.copper.chains.length === 0
    && index.copper.state === "ready" && index.general.state === "ready";
  return (
    <article className="ch-page desk-page" data-page="chains">
      <header className="ch-header">
        <p className="kicker">Events</p>
        <h1>Chains</h1>
        <p className="lede">{LEDE}</p>
      </header>
      <p><Link to="/events/mechanisms/unctad-hormuz-2026-03-10">Explore the Hormuz mechanism →</Link> · <Link to="/events/mechanisms/distillate">Distillate and Valero →</Link></p>
      {none && <p className="desk-empty" data-chains-empty="">{EMPTY}</p>}
      {index.general.state === "unreadable" && (
        <section className="ch-group" data-general="unreadable">
          <h2 className="ch-group-name">General chains</h2>
          <p className="desk-problem" role="alert">{index.general.problem}</p>
        </section>)}
      {index.groups.map((group) => (
        <section key={group.domain} className="ch-group" data-domain={group.domain}>
          <h2 className="ch-group-name">{group.domain}</h2>
          <ul className="ch-rows">
            {group.chains.map((row) => (
              <li key={row.id} className="ch-index-row" data-chain-row={row.id} data-state={row.state}>
                <div>
                  <p className="desk-title" dir="auto"><Link to={row.path}>{row.title}</Link></p>
                  <p className="ch-meta" dir="auto">Event: {row.event_title}</p>
                </div>
                <div><span className="ch-pill" data-pill={row.state}>{STATE_LABEL[row.state]}</span></div>
                <ul className="desk-marks ch-wide">{rowMarks(row).map((mark) => <li key={mark} data-mark-text={mark}>{mark}</li>)}</ul>
              </li>))}
          </ul>
        </section>))}
      {index.refused.length > 0 && (
        <section className="ch-group" data-refused="">
          <h2 className="ch-group-name">Not read</h2>
          <ul className="ch-rows">
            {index.refused.map((item) => <li key={item.id} data-refused-chain={item.id}>
              <p className="desk-title">{item.id}</p><p className="desk-problem">This chain was not read: {item.problem}</p></li>)}
          </ul>
        </section>)}
      {(index.copper.state === "unreadable" || index.copper.chains.length > 0) && (
      <section className="ch-group" data-domain="copper" data-copper={index.copper.state}>
        <h2 className="ch-group-name">Metals › Copper</h2>
        {index.copper.state === "unreadable"
          ? <p className="desk-problem" role="alert">The copper chains could not be read: {index.copper.problem}</p> : (
          <ul className="ch-rows">
            {index.copper.chains.map((row) => (
              <li key={row.id} className="ch-index-row" data-chain-row={row.id} data-copper-chain="">
                <div>
                  <p className="desk-title" dir="auto"><Link to={row.path}>{row.title}</Link></p>
                  <p className="ch-meta">Copper chain · opens the copper page</p>
                </div>
                <div><span className="ch-pill">{stateLabel(row.state)}</span></div>
              </li>))}
          </ul>)}
      </section>)}
    </article>
  );
}
