import { linear, monthStarts, niceTicks, paddedExtent } from "../chart";
import type { Observation, ObservationsBasis, VintageView } from "../dataHub";
import { periodTime, shortId } from "../dataHubShow";
import { termsMark } from "../dataHubText";
import { monthLabel } from "../format";
import "../dataHub.css";

const W = 720;
const H = 260;
const PAD = { left: 62, right: 16, top: 14, bottom: 30 };

interface Point { time: number; value: number | null }

const toPoints = (rows: { period: string; value: string | null }[]): Point[] => rows
  .map((row) => ({ time: periodTime(row.period), value: row.value === null ? null : Number(row.value) }))
  .filter((point) => Number.isFinite(point.time))
  .map((point) => ({ time: point.time, value: point.value !== null && Number.isFinite(point.value) ? point.value : null }))
  .sort((a, b) => a.time - b.time);

/** A line broken wherever a value is null: runs of points, each drawn as one path, a lone point as a dot. */
function runs(points: Point[]): Point[][] {
  const out: Point[][] = [];
  let run: Point[] = [];
  for (const point of points) {
    if (point.value === null) { if (run.length) out.push(run); run = []; } else run.push(point);
  }
  if (run.length) out.push(run);
  return out;
}

function xTicks(start: number, end: number): { time: number; text: string }[] {
  const years = (end - start) / (365 * 864e5);
  const months = monthStarts(start, end);
  if (years > 2.5) return months.filter((t) => new Date(t).getUTCMonth() === 0)
    .filter((_, i, all) => i % Math.ceil(all.length / 8) === 0).map((time) => ({ time, text: monthLabel(time, true) }));
  const stride = Math.max(1, Math.ceil(months.length / 7));
  return months.filter((_, i) => i % stride === 0).map((time) => ({ time, text: monthLabel(time, true) }));
}

/** A plain SVG line of the selected vintage (solid), with the compared vintage dashed. Numbers in the mono face. A line
 * whose vintage was held under an earlier source-terms record says so in the caption, from that vintage's own flag. */
export function HubSeriesChart({ observations, compared, basis, selectedId, againstId, unit, vintages }: {
  observations: Observation[]; compared: Observation[]; basis: ObservationsBasis; selectedId: string;
  againstId: string | null; unit: string; vintages: VintageView[];
}) {
  const main = toPoints(observations);
  const other = toPoints(compared);
  const numbers = [...main, ...other].filter((p) => p.value !== null).map((p) => p.value as number);
  if (numbers.length === 0) return <p className="dh-note" data-chart="none">No figure is held for a chart.</p>;
  const times = [...main, ...other].map((p) => p.time);
  let t0 = Math.min(...times);
  let t1 = Math.max(...times);
  if (t0 === t1) { t0 -= 864e5 * 15; t1 += 864e5 * 15; }
  const [lo, hi] = paddedExtent(numbers, 0.08);
  const x = linear([t0, t1], [PAD.left, W - PAD.right]);
  const y = linear([lo, hi], [H - PAD.bottom, PAD.top]);
  const path = (run: Point[]) => run.map((p, i) => `${i ? "L" : "M"}${x(p.time).toFixed(1)},${y(p.value as number).toFixed(1)}`).join(" ");
  const yTicks = niceTicks(lo, hi, 4);
  const solidMark = basis === "newest_version_per_period" ? null : termsMark(vintages, selectedId);
  const dashedMark = termsMark(vintages, againstId);
  const draw = (points: Point[], className: string) => runs(points).map((run, i) => run.length === 1
    ? <circle key={`${className}-${i}`} className={className} cx={x(run[0].time)} cy={y(run[0].value as number)} r={2.6} />
    : <path key={`${className}-${i}`} className={className} d={path(run)} fill="none" />);
  return (
    <figure className="dh-chart" data-chart="line">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Line of ${observations.length} periods, ${unit}`}>
        <rect x="0" y="0" width={W} height={H} className="dh-chart-bg" />
        {yTicks.map((tick) => (
          <g key={tick}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(tick)} y2={y(tick)} className="dh-grid" />
            <text x={PAD.left - 8} y={y(tick) + 4} textAnchor="end" className="dh-axis">{tick}</text>
          </g>
        ))}
        {xTicks(t0, t1).map((tick) => {
          const at = x(tick.time);  // an edge tick is anchored inward so its text is not clipped
          const anchor = at < PAD.left + 24 ? "start" : at > W - PAD.right - 24 ? "end" : "middle";
          return <text key={tick.time} x={at} y={H - 10} textAnchor={anchor} className="dh-axis">{tick.text}</text>;
        })}
        {other.length > 0 && draw(other, "dh-line dh-line-compared")}
        {draw(main, "dh-line dh-line-main")}
      </svg>
      <figcaption>
        {basis === "newest_version_per_period"
          ? <>Solid: each month's newest version.</>
          : <>Solid: the selected vintage <code>{shortId(selectedId)}</code>
            {solidMark && <span data-terms="selected"> ({solidMark})</span>}.</>}{" "}
        {againstId !== null && other.length > 0 && (
          <>Dashed: the compared vintage <code>{shortId(againstId)}</code>, as that retrieval held it
            {dashedMark && <span data-terms="compared"> ({dashedMark})</span>}. </>)}
        The line breaks where a period has no value.
      </figcaption>
    </figure>
  );
}
