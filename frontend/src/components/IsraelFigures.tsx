import { useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { linear, monthStarts, niceTicks, paddedExtent } from "../chart";
import { monthLabel } from "../format";
import { nearestIndex, type ChartSeries, type IsraelView } from "../israel";
import { tileLines } from "../israelText";

const W = 560;
const H = 210;
const M = { top: 12, right: 74, bottom: 24, left: 44 };
const LABEL_GAP = 13;

/** The scope as a small label, beside the figure it covers. */
export const ScopeBadge = ({ children }: { children: ReactNode }) => <span className="il-scope">{children}</span>;

export function IsraelTiles({ view }: { view: IsraelView }) {
  return (
    <div className="il-tiles" data-testid="israel-tiles">
      {tileLines(view).map((tile) => (
        <div className="il-tile" key={tile.key} data-state={tile.state}>
          <div className="il-mono">{tile.label}</div>
          <div className="il-tile-figure">{tile.figure}</div>
          <div className="il-tile-sub">{tile.sub}</div>
          {tile.note === null ? null : <div className="il-tile-note">{tile.note}</div>}
          <div className="il-tile-meta">{tile.meta.join(" · ")}</div>
          {tile.dates.length === 0 ? null : (
            <ul className="il-dates">
              {tile.dates.map((date) => <li key={date.kind} data-kind={date.kind}>{date.text}</li>)}
            </ul>
          )}
          {tile.scope === null ? null : <ScopeBadge>{tile.scope}</ScopeBadge>}
        </div>
      ))}
    </div>
  );
}

const digitsFor = (step: number): number => [0, 1, 2, 3].find((one) => Math.abs(step * 10 ** one - Math.round(step * 10 ** one)) < 1e-9) ?? 3;

/** End labels set apart so that two close values stay legible. */
function spread(positions: number[]): number[] {
  const order = positions.map((position, at) => ({ position, at })).sort((a, b) => a.position - b.position);
  for (let i = 1; i < order.length; i += 1) {
    if (order[i].position - order[i - 1].position < LABEL_GAP) order[i].position = order[i - 1].position + LABEL_GAP;
  }
  const out = [...positions];
  order.forEach((one) => { out[one.at] = one.position; });
  return out;
}

type ChartProps = { title: string; axis: string; series: ChartSeries[] };

/** One chart, one axis: lines of the series' own text, a legend when there are two, end labels, and a hover crosshair
 * with a tooltip (arrow keys move it). */
export function IsraelChart({ title, axis, series }: ChartProps) {
  const [hover, setHover] = useState<number | null>(null);
  const first = series[0];
  if (first === undefined || first.points.length === 0) return <p className="il-empty">No values are held for this chart.</p>;
  const points = series.flatMap((one) => one.points);
  const times = points.map((point) => point.time);
  const [t0, t1] = [Math.min(...times), Math.max(...times)];
  const [low, high] = paddedExtent(points.map((point) => point.value), 0.08);
  const x = linear([t0, t1], [M.left, W - M.right]);
  const y = linear([low, high], [H - M.bottom, M.top]);
  const ticks = niceTicks(low, high, 4);
  const digits = ticks.length > 1 ? digitsFor(ticks[1] - ticks[0]) : 0;
  const months = monthStarts(t0, t1);
  const every = Math.max(1, Math.ceil(months.length / 6));
  const ends = spread(series.map((one) => y(one.points[one.points.length - 1].value)));
  const refTimes = first.points.map((point) => point.time);
  const move = (pointer: PointerEvent<SVGRectElement>) => {
    const bounds = pointer.currentTarget.ownerSVGElement?.getBoundingClientRect();
    if (!bounds || bounds.width === 0) return;
    const at = t0 + ((((pointer.clientX - bounds.left) / bounds.width) * W - M.left) / (W - M.left - M.right)) * (t1 - t0);
    setHover(nearestIndex(refTimes, at));
  };
  const key = (event: KeyboardEvent<SVGSVGElement>) => {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (step === 0) return;
    event.preventDefault();
    setHover((hover ?? first.points.length - 1) + step < 0 ? 0 : Math.min(first.points.length - 1, (hover ?? first.points.length - 1) + step));
  };
  const hoverTime = hover === null ? null : first.points[hover].time;
  const marks = hoverTime === null ? [] : series.map((one) => ({ series: one, point: one.points[nearestIndex(one.points.map((p) => p.time), hoverTime)] }));
  return (
    <div className="il-chart">
      {series.length > 1 ? (
        <div className="il-legend">
          {series.map((one) => <span key={one.key}><i style={{ background: one.color }} />{one.label}</span>)}
        </div>
      ) : null}
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}. ${axis}.`} tabIndex={0} onKeyDown={key}
           onBlur={() => setHover(null)}>
        <text className="il-axis" x={M.left} y={8}>{axis}</text>
        {ticks.map((tick) => (
          <g key={tick}>
            <line className="il-grid" x1={M.left} x2={W - M.right} y1={y(tick)} y2={y(tick)} />
            <text className="il-axis" x={M.left - 6} y={y(tick) + 3} textAnchor="end">{tick.toFixed(digits)}</text>
          </g>
        ))}
        {months.map((time, at) => (at % every === 0 ? (
          <text className="il-axis" key={time} x={x(time)} y={H - 6} textAnchor="middle">{monthLabel(time, new Date(time).getUTCMonth() === 0)}</text>
        ) : null))}
        {series.map((one) => (
          <path key={one.key} d={one.points.map((p, at) => `${at === 0 ? "M" : "L"} ${x(p.time).toFixed(1)} ${y(p.value).toFixed(1)}`).join(" ")}
                fill="none" stroke={one.color} strokeWidth={1.8} strokeLinejoin="round" />
        ))}
        {series.map((one, at) => (
          <g key={one.key}>
            <circle cx={W - M.right} cy={y(one.points[one.points.length - 1].value)} r={2.6} fill={one.color} />
            <text className="il-vlabel" x={W - M.right + 7} y={ends[at] + 4}>{one.points[one.points.length - 1].text}</text>
          </g>
        ))}
        {hoverTime === null ? null : (
          <g pointerEvents="none">
            <line className="il-cross" x1={x(hoverTime)} x2={x(hoverTime)} y1={M.top} y2={H - M.bottom} />
            {marks.map((mark) => <circle key={mark.series.key} cx={x(mark.point.time)} cy={y(mark.point.value)} r={3.4} fill={mark.series.color} stroke="#fbf9f3" />)}
          </g>
        )}
        <rect x={M.left} y={M.top} width={W - M.left - M.right} height={H - M.top - M.bottom} fill="transparent" onPointerMove={move}
              onPointerLeave={() => setHover(null)} />
      </svg>
      {hoverTime === null ? null : (
        <div className="il-tip" role="status" style={{ left: `${(x(hoverTime) / W) * 100}%` }}>
          <b>{marks[0].point.when}</b>
          {marks.map((mark) => <span key={mark.series.key}>{series.length > 1 ? `${mark.series.label}: ` : ""}{mark.point.text}</span>)}
        </div>
      )}
    </div>
  );
}
