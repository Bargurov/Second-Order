import { useState } from "react";
import { ALUMINUM_RESEARCH, COPPER_RESEARCH } from "../metalsResearch";
import { Link } from "../router";

/**
 * The Metals page's entries to deep research: copper and aluminum, each with one line on what it holds, in a strip
 * under the header. Each copper page, and the note that copper and aluminum have deep research, wait behind a fold
 * closed on arrival, so the picker and the comparison stay near the top. As with the page's tabs, what is hidden is not
 * rendered: the fold's links exist only while it is open. Fixed words: nothing is read or fetched.
 */
export function MetalsDeepResearch() {
  const [open, setOpen] = useState(false);
  return (
    <aside className="mt-deep" aria-labelledby="mt-deep-title" data-deep-research="">
      <div className="mt-deep-head">
        <h2 className="kicker" id="mt-deep-title">Deep research</h2>
      </div>
      {/* Each entry in a row of its own, its link and its line together, on a computer and on a phone. */}
      {([["copper", COPPER_RESEARCH], ["aluminum", ALUMINUM_RESEARCH]] as const).map(([id, entry]) => (
        <div key={id} className="mt-deep-row" data-deep-row={id}>
          <p className="mt-deep-entry"><Link to={entry.path} data-deep-entry={id}>{entry.name}</Link></p>
          <p className="mt-deep-line">{entry.line}</p>
        </div>))}
      <details className="mt-deep-more" onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary>What the copper research holds</summary>
        {open && <>
          <ul>
            {COPPER_RESEARCH.pages.map((page) => (
              <li key={page.path} data-deep-page={page.path}>
                <Link to={page.path}>{page.label}</Link>
                <span>{page.line}</span>
              </li>))}
          </ul>
          <p className="mt-deep-only">{COPPER_RESEARCH.only}</p>
        </>}
      </details>
    </aside>
  );
}
