import { useMemo } from "react";
import type { AluminumView } from "../aluminum";
import { demandView } from "../aluminumPage";
import { Fold } from "./AluminumBits";
import { LeadPlate, OtherPlate, Plate } from "./AluminumDemandPlates";
import { UsesBody } from "./AluminumUses";

/**
 * What drives demand (#demand; spec 2026-11-24, section 6): each US use of aluminium as a plate, in USGS's order, with
 * a drawing, one sentence on why it takes aluminium where a retained source backs it, and the one share USGS prints for
 * it. Transportation leads, as the worked example; the rest stand three to a row on a computer, Other last. Under them
 * the caption, then two folds: "Uses and substitution", moved whole from the lower folds, and "Not shown, and why".
 * Every word is the page file's and every figure a share read through its record; nothing is computed.
 */
export function AluminumDemand({ view }: { view: AluminumView }) {
  const shown = useMemo(() => demandView(view), [view]);
  const d = view.page.demand;
  const u = view.page.uses;
  const words = { d, u };
  return (
    <section id="demand" className="al-dm dm-block" data-demand="" aria-labelledby="al-dm-title">
      <p className="kicker">{d.kicker}</p>
      <h2 id="al-dm-title">{d.title}</h2>
      <div className="dm-body">
        <p className="dm-intro">{d.intro}</p>
        <p className="al-dm-basis">{u.basis}<br /><span className="al-dm-stamp">{u.basis_note}</span></p>
        <p className="al-dm-oneyear">{d.single_year}</p>
        <ul className="dm-legend">
          <li><span className="dm-swatch dm-swatch-ruled" aria-hidden="true" />{d.legend}</li>
        </ul>
        <LeadPlate lead={shown.lead} words={words} />
        <div className="dm-others-head"><h4>{d.others_heading}</h4><span>{d.others_order}</span></div>
        <div className="dm-grid">
          {shown.plates.map((plate) => <Plate key={plate.use} plate={plate} words={words} />)}
          <OtherPlate other={shown.other} words={words} />
        </div>
        <p className="dm-caption">{d.caption}</p>
        <div className="dm-folds">
          <Fold id="uses" title={u.title} teaser={u.teaser}><UsesBody view={view} /></Fold>
          <Fold id="demand-not-shown" title={d.not_shown_title} teaser={d.not_shown_teaser}>
            <ul className="dm-marks">{d.not_shown.map((line) => <li key={line}>{line}</li>)}</ul>
          </Fold>
        </div>
      </div>
    </section>
  );
}
