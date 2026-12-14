import { fxSeries, FX_SERIES, type FxSeriesId, type IsraelView } from "../israel";
import { boiShown, fxStripNote, fxSubLine, permissionLine, scopeLabel, STATE_TEXT, WORDS } from "../israelText";
import { IsraelChart, ScopeBadge } from "./IsraelFigures";

const TITLES: Record<FxSeriesId, string> = { RER_USD_ILS: "USD/ILS", RER_EUR_ILS: "EUR/ILS" };

export function IsraelFxStrip({ view }: { view: IsraelView }) {
  // the BoI scope and permission wording belongs only with BoI rates that are shown
  const shown = boiShown(view);
  const note = fxStripNote(view);
  const sub = fxSubLine(view);
  return (
    <section className="il-section" aria-labelledby="il-fx">
      <h2 id="il-fx">{WORDS.fxHeading}</h2>
      {sub === null ? null : <p className="il-sub">{sub} <ScopeBadge>{scopeLabel(view.fx.RER_USD_ILS.scope)}</ScopeBadge></p>}
      {note === null ? null : <p className="il-sub">{note}</p>}
      {shown ? <p className="il-sub il-permission">{permissionLine(view.fx)}</p> : null}
      <div className="il-panels il-two">
        {FX_SERIES.map((series) => {
          const part = view.fx[series];
          return (
            <figure className="il-figure" key={series} data-state={part.state}>
              <figcaption>{TITLES[series]} <small>· BoI {series}</small></figcaption>
              {part.days.length === 0 ? <p className="il-empty">{STATE_TEXT[part.state]}</p>
                : <IsraelChart title={`BoI ${series}`} axis={WORDS.fxAxis} series={[fxSeries(part)]} />}
            </figure>
          );
        })}
      </div>
    </section>
  );
}
