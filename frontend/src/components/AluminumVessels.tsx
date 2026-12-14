// The three vessels of the engraved figure, drawn from the approved sketch. Colour comes only from classes in
// aluminum.css; `top` is the fill's top edge in vessel units (the floor is 300), or null for an outline.
import { FLOOR_Y } from "../aluminumFigure";

export interface PatternIds { ore: string; alumina: string; metal: string; carbon: string; gold: string; lining: string }

const L = (x1: number, y1: number, x2: number, y2: number, cls: string, w = 1, extra: object = {}) =>
  <line x1={x1} y1={y1} x2={x2} y2={y2} className={cls} strokeWidth={w} {...extra} />;

export function VesselDefs({ ids }: { ids: PatternIds }) {
  return (
    <defs>
      <pattern id={ids.ore} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <rect width="6" height="6" className="al-ore-ground" />
        <line x1="0" y1="0" x2="0" y2="6" className="al-st-ink" strokeWidth="3" />
      </pattern>
      <pattern id={ids.alumina} width="6" height="6" patternUnits="userSpaceOnUse">
        <rect width="6" height="6" className="al-fill-sunk" />
        <circle cx="1.5" cy="1.5" r="0.8" className="al-fill-ink3" />
        <circle cx="4.5" cy="4.5" r="0.8" className="al-fill-ink3" />
      </pattern>
      <pattern id={ids.metal} width="4" height="4" patternUnits="userSpaceOnUse">
        <rect width="4" height="4" className="al-fill-sunk" />
        <line x1="0" y1="1" x2="4" y2="1" className="al-st-ink" strokeWidth="1.1" />
      </pattern>
      <pattern id={ids.carbon} width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
        <rect width="4" height="4" className="al-fill-ink2" />
        <line x1="0" y1="0" x2="0" y2="4" className="al-st-ink3" strokeWidth="0.8" />
      </pattern>
      <pattern id={ids.gold} width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
        <rect width="5" height="5" className="al-power al-power-ground" />
        <line x1="0" y1="0" x2="0" y2="5" className="al-power al-power-hatch" strokeWidth="1.6" />
      </pattern>
      <pattern id={ids.lining} width="7" height="7" patternUnits="userSpaceOnUse">
        <rect width="7" height="7" className="al-fill-sunk" />
        <line x1="0" y1="0" x2="0" y2="7" className="al-st-rule2" strokeWidth="1" />
      </pattern>
    </defs>
  );
}

const STEPS: [number, number][] = [[10, -3], [14, 4], [14, -4], [12, 3], [14, -3], [14, 4], [12, -4], [14, 3], [14, -3], [12, 4], [14, -4], [16, 3]];
const LUMPS: [number, string][] = [
  [144, "M92,150 l10,-6 l9,5 l-3,9 l-12,2 Z"], [186, "M170,190 l12,-4 l8,8 l-6,9 l-13,-2 Z"],
  [238, "M120,245 l9,-7 l11,4 l-2,10 l-14,3 Z"], [123, "M186,128 l8,-5 l9,6 l-5,8 l-10,0 Z"],
  [268, "M100,272 l10,-4 l7,7 l-8,7 l-10,-3 Z"], [157, "M150,160 l9,-3 l6,7 l-7,6 l-9,-2 Z"],
  [249, "M196,255 l8,-6 l10,5 l-4,9 l-11,1 Z"], [200, "M84,205 l9,-5 l8,6 l-5,8 l-10,-1 Z"],
];

function Ground({ ticks }: { ticks?: boolean }) {
  const xs = [45, 75, 105, 135, 165, 195, 225, 255];
  return (
    <>
      {L(30, 328.5, 270, 328.5, "al-st-ink", 1.2)}
      {ticks && xs.map((x) => <g key={x}>{L(x, 329, x, 334, "al-st-ink", 1)}</g>)}
    </>
  );
}

export function Wagon({ ids, top }: { ids: PatternIds; top: number | null }) {
  const filled = top !== null;
  const edge = filled ? `M70,${top} ` + STEPS.map(([dx, dy]) => `l${dx},${dy}`).join(" ") : "";
  return (
    <g>
      <rect x="66" y="84" width="168" height="220" className="al-fill-raised" />
      {filled && (
        <>
          <path d={`${edge} L230,${FLOOR_Y} L70,${FLOOR_Y} Z`} fill={`url(#${ids.ore})`} />
          {LUMPS.filter(([y]) => y >= top + 20).map(([, d]) => <path key={d} d={d} className="al-lump" strokeWidth="1" />)}
          <path d={edge} className="al-line-only al-st-ink" strokeWidth="1" />
          {L(52, top, 66, top, "al-st-ink")}
        </>
      )}
      {[110, 190].map((x) => (
        <g key={x}>
          {L(x, 84, x, 97, "al-st-ink", 1)}
          {L(x, 103, x, 304, filled ? "al-seam" : "al-st-rule2", 1)}
        </g>
      ))}
      <path d="M66,84 L66,304 L234,304 L234,84" className="al-line-only al-st-ink" strokeWidth="1.5" />
      <path d="M58,84 L74,84 M226,84 L242,84" className="al-line-only al-st-ink" strokeWidth="1.5" />
      <rect x="58" y="304" width="184" height="6" className="al-fill-ink" />
      {[104, 196].map((cx) => (
        <g key={cx}>
          <circle cx={cx} cy="319" r="9" className="al-fill-raised al-st-ink" strokeWidth="1.5" />
          <circle cx={cx} cy="319" r="2.2" className="al-fill-ink" />
        </g>
      ))}
      <Ground ticks />
    </g>
  );
}

export function Tank({ ids, top }: { ids: PatternIds; top: number | null }) {
  const filled = top !== null;
  const surface = filled ? `M70,${top + 3} Q150,${top - 5} 230,${top + 3}` : "";
  return (
    <g>
      <rect x="66" y="70" width="168" height="234" className="al-fill-raised" />
      {filled && (
        <>
          <path d={`${surface} L230,${FLOOR_Y} L70,${FLOOR_Y} Z`} fill={`url(#${ids.alumina})`} />
          <path d={surface} className="al-line-only al-st-ink" strokeWidth="0.9" />
          {L(52, top, 66, top, "al-st-ink")}
        </>
      )}
      {[128, 133].map((y) => <path key={y} d={`M66,${y} Q150,${y + 12} 234,${y}`} className="al-line-only al-st-ink" strokeWidth="1.2" />)}
      {[258, 263].map((y) => <path key={y} d={`M66,${y} Q150,${y + 12} 234,${y}`} className="al-line-only al-st-ink al-faint" strokeWidth="1" />)}
      <path d="M66,70 L66,304 L234,304 L234,70" className="al-line-only al-st-ink" strokeWidth="1.5" />
      <ellipse cx="150" cy="70" rx="84" ry="11" className="al-fill-raised al-st-ink" strokeWidth="1.5" />
      <ellipse cx="186" cy="68" rx="10" ry="3" className="al-line-only al-st-ink" strokeWidth="1" />
      {[78, 210].map((x) => <rect key={x} x={x} y="304" width="12" height="24" className="al-fill-raised al-st-ink" strokeWidth="1.2" />)}
      <Ground />
    </g>
  );
}

export function Cell({ ids, top }: { ids: PatternIds; top: number | null }) {
  const filled = top !== null;
  const wave = (y: number) => `M70,${y} q10,-4 20,0 ` + "t20,0 ".repeat(7);
  return (
    <g>
      <rect x="56" y="150" width="188" height="162" fill={`url(#${ids.lining})`} className="al-st-ink" strokeWidth="1.5" />
      <rect x="70" y="162" width="160" height="138" className="al-fill-raised al-st-ink" strokeWidth="1" />
      {filled && (
        <>
          <rect x="70" y={top} width="160" height={FLOOR_Y - top} fill={`url(#${ids.metal})`} />
          {L(70, top, 230, top, "al-st-ink", 1)}
          {L(42, top, 56, top, "al-st-ink")}
        </>
      )}
      {[216, 227, 238].map((y) => <path key={y} d={wave(y)} className="al-line-only al-st-ink3" strokeWidth="0.8" />)}
      {L(70, 206, 230, 206, "al-st-ink", 0.8, { strokeDasharray: "3 2" })}
      {[84, 160].map((x) => <rect key={x} x={x} y="176" width="56" height="56" fill={`url(#${ids.carbon})`} className="al-st-ink" strokeWidth="1.2" />)}
      <g className="al-power">
        {[108, 184].map((x) => <rect key={x} x={x} y="114" width="8" height="62" className="al-power al-power-solid" strokeWidth="1.2" />)}
        <rect x="40" y="100" width="220" height="14" fill={`url(#${ids.gold})`} className="al-power al-power-edge" strokeWidth="1.4" />
        <rect x="244" y="288" width="32" height="7" fill={`url(#${ids.gold})`} className="al-power al-power-edge" strokeWidth="1.2" />
        <path d="M160,26 L132,64 L149,64 L141,90 L171,48 L154,48 Z" className="al-power al-power-solid" strokeWidth="1.5" strokeLinejoin="round" />
        {L(146, 88, 146, 100, "al-power al-power-edge", 1.4)}
      </g>
      {[70, 200].map((x) => <rect key={x} x={x} y="312" width="30" height="16" className="al-fill-raised al-st-ink" strokeWidth="1.2" />)}
      <Ground />
    </g>
  );
}
