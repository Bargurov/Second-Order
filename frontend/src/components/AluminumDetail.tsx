import type { AluminumView } from "../aluminum";
import { rowQuote, rowView, WITHHELD } from "../aluminumPage";
import { KindLegend, QuoteBody, RecordBody } from "./AluminumBits";

interface Props {
  view: AluminumView;
  detail: AluminumView["page"]["details"][number];
}

/** Quotes keep their original wording. A withheld row keeps only the reason and its provenance. */
export function AluminumDetail({ view, detail }: Props) {
  const plate = view.page.figure.stages.find(stage => stage.id === detail.id);
  return (
    <section id="al-detail" className="al-detail" data-detail={detail.id} aria-labelledby="al-detail-title">
      <p className="kicker">{detail.kicker}</p>
      <h2 id="al-detail-title" className={plate?.product === detail.title ? "visually-hidden" : undefined}>{detail.title}</h2>
      <p className="al-detail-lead">{detail.lead}</p>
      <div className="al-rows">
        {detail.rows.map((row, at) => {
          const shown = rowView(row, view);
          const quote = rowQuote(row, view);
          return (
            <div key={at} className="al-row" data-row="" data-state={shown.withheld ? "withheld" : "shown"}
                 data-show={row.show}>
              <span className="al-row-figure">{shown.withheld ? WITHHELD : shown.figure ?? ""}</span>
              {quote === null ? <RecordBody row={shown} figureColumn /> : <QuoteBody row={shown} quote={quote} />}
            </div>
          );
        })}
      </div>
      <div className="al-caveats" role="note">
        <p className="al-caveats-title">Read with care</p>
        <ul>{detail.caveats.map((caveat) => <li key={caveat}>{caveat}</li>)}</ul>
      </div>
      <KindLegend />
    </section>
  );
}
