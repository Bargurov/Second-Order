import { useEffect } from "react";
import { Link } from "../router";
import { sectorCards } from "../sectors";
import "../sectors.css";

/**
 * The sectors as a catalogue: one card per destination (src/sectors.ts), each with its name, one sentence on what can
 * be researched there and one way in. Every card has the same structure and the grid fills by width, so another sector
 * is one more record, not another layout. Fixed words: nothing is read or fetched here.
 */
export function SectorsPage() {
  useEffect(() => {
    document.title = "Sectors · Second Order";
  }, []);
  const cards = sectorCards();
  return (
    <article className="sectors-page sx-page" aria-labelledby="sx-title">
      <header className="tracker-header sx-header">
        <p className="kicker">Sectors</p>
        <h1 id="sx-title">Research by sector</h1>
        <p className="sx-lead">Each sector has its own pages, sources and method. Choose one to begin.</p>
      </header>
      <ul className="sx-grid" role="list">
        {cards.map((card) => (
          <li key={card.row} className="sx-card" data-sector={card.row}>
            <h2 className="sx-name">{card.name}</h2>
            <p className="sx-line">{card.line}</p>
            <Link to={card.path} className="sx-action">{card.action}</Link>
          </li>
        ))}
      </ul>
    </article>
  );
}
