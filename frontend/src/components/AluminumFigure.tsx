import { Fragment, useId, type MouseEvent } from "react";
import type { AluminumPage, DetailId } from "../aluminum";
import { FLOOR_Y, FULL, PARTS, type Part, type StageGeometry } from "../aluminumFigure";
import { Cell, Tank, VesselDefs, Wagon } from "./AluminumVessels";

interface Props {
  page: AluminumPage["figure"];
  geometry: StageGeometry;
  onChoose: (id: DetailId) => void;
  onCase: () => void;
}

const VESSELS = { bauxite: "Ore wagon", alumina: "Refinery tank", aluminum: "Reduction cell" };
const DRAW = { bauxite: Wagon, alumina: Tank, aluminum: Cell };

/** The same viewBox on every plate keeps the fill heights comparable, even in a single column. */
export function AluminumStage({ page, geometry, part }: Pick<Props, "page" | "geometry"> & { part: Part }) {
  const uid = useId().replace(/:/g, "");
  const ids = { ore: uid + "ore", alumina: uid + "alumina", metal: uid + "metal",
    carbon: uid + "carbon", gold: uid + "gold", lining: uid + "lining" };
  const Vessel = DRAW[part];
  const stage = page.stages.find(s => s.id === part);
  const unit = geometry.unit;
  // Omit a scale finer than the drawing can resolve.
  const marks = unit && unit >= 5 ? Array.from({ length: Math.floor(FULL / unit) }, (_, i) => FLOOR_Y - (i + 1) * unit) : [];
  return (
    <span className="al-plate" data-stage={part}>
      <svg viewBox="-30 14 360 336" role="img" aria-label={VESSELS[part]}>
        <VesselDefs ids={ids} />
        {marks.map(y => <line key={y} x1="-20" y1={y} x2="320" y2={y} className="al-st-rule2" strokeWidth="2" strokeDasharray="1 5" />)}
        <Vessel ids={ids} top={geometry.fills?.[part].top ?? null} />
      </svg>
      {stage && (
        <span className="al-stage-text">
          <span className="al-step">{stage.step}</span>
          <span className="al-product">{stage.product}</span>
          <span className="al-stage-line">{stage.line} · {stage.input}</span>
        </span>
      )}
    </span>
  );
}

export function AluminumFigure({ page, geometry, onChoose, onCase }: Props) {
  const choose = (id: DetailId) => ({
    type: "button" as const, "aria-haspopup": "dialog" as const, "data-part": id,
    onClick: (event: MouseEvent<HTMLButtonElement>) => {
      event.currentTarget.focus({ preventScroll: true });
      onChoose(id);
    },
  });

  return (
    <figure className="al-figure" data-drawable={String(geometry.drawable)}>
      <div className="al-stages">
        {PARTS.map((part, i) => (
          <Fragment key={part}>
            {i > 0 && (
              <button {...choose("stages")} className="al-arrow"
                      aria-label={`${i === 1 ? "Refined" : "Smelted"}: through the stages, the rule and its source`}>
                <span>{i === 1 ? "refined" : "smelted"}</span>
                <svg viewBox="0 0 52 10" aria-hidden="true">
                  <path d="M1 5H50M44 1L50 5L44 9" stroke="currentColor" fill="none" strokeWidth="1.25" />
                </svg>
              </button>
            )}
            <button {...choose(part)} className="al-stage">
              <AluminumStage page={page} geometry={geometry} part={part} />
              <span className="al-open" aria-hidden="true">↗</span>
            </button>
          </Fragment>
        ))}
        <button {...choose("electricity")} className="al-power-label">
          <span className="al-power-word">{page.electricity.label}</span>
          <span>{page.electricity.line}</span>
        </button>
        <button {...choose("scrap")} className="al-scrap">
          <span className="al-scrap-label">{page.scrap.label}</span>
          <span>{page.scrap.line}</span>
        </button>
      </div>
      {geometry.note && <p className="al-note" role="note">{geometry.note}</p>}
      <figcaption className="al-caption">
        <span className="al-caption-text">{page.caption}</span>
        <span className="al-links">
          <button {...choose("stages")} className="al-rule-control">Why these proportions?</button>
          <button type="button" className="al-pin" onClick={onCase}>{page.case_pin} <span aria-hidden="true">↓</span></button>
        </span>
      </figcaption>
    </figure>
  );
}
