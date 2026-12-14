import "../israel.css";
import { Link } from "../router";
import { CPI_CODES, shortMonth, type IsraelView } from "../israel";
import { CPI_LABELS, WORDS } from "../israelText";
import { IsraelCase } from "./IsraelCase";
import { IsraelCpiPanels } from "./IsraelCpiPanels";
import { IsraelTiles } from "./IsraelFigures";
import { IsraelFxStrip } from "./IsraelFxStrip";
import { IsraelNotConnected, IsraelSources, IsraelUncertainties } from "./IsraelSources";

/** The Israel overview, top to bottom (spec section 6): header, five tiles, consumer prices, the shekel, the case, what the
 * page cannot tell, sources and access, and what is researched but not connected. */
export function IsraelOverview({ view }: { view: IsraelView }) {
  return (
    <div className="il-page" data-testid="israel-overview">
      {view.synthetic ? <p className="il-synthetic">{WORDS.synthetic}</p> : null}
      <h1>{WORDS.title}</h1>
      <p className="il-lede">{WORDS.lede}</p>
      <p><Link to="/israel/analogues">Compare historical inflation episodes →</Link></p>
      {view.faults.length === 0 ? null : (
        <div className="il-faults" role="status">
          <b>{WORDS.faultsHeading}</b>
          <ul>{view.faults.map((fault) => <li key={fault.part}>{fault.text}</li>)}</ul>
        </div>
      )}
      <IsraelTiles view={view} />
      <IsraelCpiPanels view={view} />
      {view.history && <IsraelHistory history={view.history} />}
      <IsraelFxStrip view={view} />
      <IsraelCase view={view} />
      <IsraelUncertainties view={view} />
      <IsraelSources view={view} />
      <IsraelNotConnected />
    </div>
  );
}

function IsraelHistory({ history }: { history: NonNullable<IsraelView["history"]> }) {
  return <section aria-labelledby="il-history">
    <h2 id="il-history">CBS price history</h2>
    <p className="il-sub">These local archives are separate from the current monitor above. A gap is a month
      missing between the first and last records, including intervals never requested.</p>
    <div className="il-panels il-three">
      {CPI_CODES.map(code => {
        const h = history[code];
        return <div key={code} className="il-tile-sub">
          <b>{CPI_LABELS[code]}</b> <span className="il-mono">CBS {code}</span>
          {h.state === "failed" && <div className="il-tile-note">Last history request failed.</div>}
          {h.first && h.last ? <>
            <div>{shortMonth(h.first)} – {shortMonth(h.last)}</div>
            <div>{h.held} months held · {h.revised} revised · {h.gaps} gaps</div>
            {h.omissions > 0 && <div>Months omitted in some files · {h.omissions}</div>}
            {h.conflicts > 0 && <div>Months with conflicting bases · {h.conflicts}</div>}
            <div className="il-tile-meta">{h.compared
              ? `Monitor agrees on ${h.agree} of ${h.compared} months` : "No comparable monitor months"}
              {h.excluded > 0 && ` · ${h.excluded} overlaps excluded`}</div>
            {h.differences.length > 0 && <div className="il-tile-note">Differences · {h.differences.map(shortMonth).join(", ")}</div>}
          </> : <div>{h.state === "unreadable" ? "History could not be verified." : "No historical months held."}</div>}
        </div>;
      })}
    </div>
    <p className="il-next">Comparisons use the latest stored index and printed changes for months with a single
      matching base. Historical coverage does not establish when a figure was published or first available here.</p>
  </section>;
}
