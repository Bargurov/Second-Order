import { seriesPath } from "../dataHub";
import { cpiSeries, type CpiCode, type IsraelView } from "../israel";
import { faultFor, nextReleaseLine, nextReleaseQuote, STATE_TEXT, WORDS } from "../israelText";
import { IsraelChart } from "./IsraelFigures";

const PANELS: { code: CpiCode; title: string }[] = [{ code: "120010", title: "General" },
  { code: "110045", title: "Excluding energy" }, { code: "140690", title: "Vehicle fuel" }];

export function IsraelCpiPanels({ view }: { view: IsraelView }) {
  const quote = nextReleaseQuote(view.next_cbs_release);
  return (
    <section className="il-section" aria-labelledby="il-cpi">
      <h2 id="il-cpi">{WORDS.cpiHeading}</h2>
      <p className="il-sub">{WORDS.cpiSub} {WORDS.targetUnrecorded}</p>
      <div className="il-panels il-three">
        {PANELS.map(({ code, title }) => {
          const part = view.cpi[code];
          return (
            <figure className="il-figure" key={code} data-state={part.state}>
              <figcaption>{title} <small>· <a href={seriesPath(`cbs:${code}`)}>CBS {code}</a></small></figcaption>
              {part.months.length === 0 ? <p className="il-empty">{STATE_TEXT[part.state]}</p>
                : <IsraelChart title={`CBS ${code} ${title}`} axis={WORDS.cpiAxis} series={[cpiSeries(part)]} />}
            </figure>
          );
        })}
      </div>
      <p className="il-next">{nextReleaseLine(view.next_cbs_release, faultFor(view, "calendar"))}</p>
      {quote === null ? null : (
        <p className="il-next il-quote">{WORDS.cbsHeading} {quote.quote} (<a href={quote.url}>{quote.attribution}</a>)</p>
      )}
    </section>
  );
}
