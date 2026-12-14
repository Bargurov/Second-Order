// The four panels of the analogue report (design section 8), ported from the prototype's analogues_chart.py: inline
// SVG in the site's paper and ink tokens, the two data colours that passed the palette validator (episodes #007f9e,
// now #a33a20), a hover title on every mark and every value also in a table on the page. A week without a gap breaks
// its line and is marked as a gap; no line is drawn through it.
import type { ReactNode } from "react";
import {
  absentWeeks, AFTER_CAPTION, calendarDomain, calendarSegments, dayNumber, envelopeRuns, HORIZONS, missingWeeks,
  niceTicks, numberOf, scale, segments, yDomain, type Episode, type PathRow, type Report, WORDS,
} from "../analogues.ts";

export const EPISODE = "#007f9e";
export const TARGET = "#a33a20";
export const SEASON = "#b8ad95";
export const LEVEL = "#6e695e";
export const BAND = "#efeadf";
export const MIDDLE = "#e2d9c6";
const AFTER = "#e3ecec";
const GRID = "#e4ddcc";
const TICKS_X = [-13, -8, -4, 0, 4, 8, 13, 26];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** A date as the report writes it: "26 Nov 55", "27 Nov 2026". */
export const dayText = (iso: string) => {
  const [year, month, day] = iso.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]} ${year}`;
};
const signedText = (value: number) => `${value >= 0 ? "+" : ""}${Number(value.toFixed(2))}`;
const f1 = (value: number) => value.toFixed(1);

function Pieces({ pieces, sx, sy, color, width, opacity = 1, title }: {
  pieces: [number, number][][]; sx: (v: number) => number; sy: (v: number) => number; color: string; width: number;
  opacity?: number; title: string;
}) {
  return <>{pieces.map((piece, i) => piece.length === 1  // a week held between two gaps: a dot, never a bridge
    ? <circle key={i} cx={f1(sx(piece[0][0]))} cy={f1(sy(piece[0][1]))} r={Math.max(width, 1.6)} fill={color}
      opacity={opacity}><title>{title}</title></circle>
    : <polyline key={i} points={piece.map(([k, v]) => `${f1(sx(k))},${f1(sy(v))}`).join(" ")} fill="none" stroke={color}
      strokeWidth={width} strokeLinejoin="round" strokeLinecap="round" opacity={opacity}><title>{title}</title></polyline>
  )}</>;
}

function Line({ path, ...rest }: { path: PathRow[]; sx: (v: number) => number; sy: (v: number) => number;
  color: string; width: number; opacity?: number; title: string }) {
  return <Pieces pieces={segments(path)} {...rest} />;
}

/** A cross on the axis with its title: a place where no value is held, never a value. */
function Cross({ x, y, color, title }: { x: number; y: number; color: string; title: string }) {
  return <g className="an-gap-mark">
    <path d={`M${f1(x - 4)},${f1(y - 4)} l8,8 M${f1(x + 4)},${f1(y - 4)} l-8,8`} stroke={color} strokeWidth={1.6} />
    <rect x={f1(x - 6)} y={f1(y - 6)} width={12} height={12} fill="transparent"><title>{title}</title></rect>
  </g>;
}

/** A visible mark at each week a path lacks, on the axis, never a value. */
function Gaps({ path, sx, y, color, who }: { path: PathRow[]; sx: (v: number) => number; y: number; color: string;
  who: string }) {
  return <>{missingWeeks(path).map((k) => <Cross key={k} x={sx(k)} y={y} color={color}
    title={`${who}, week ${k}: no gap is held for this week; the line is broken here, never drawn through`} />)}</>;
}

function Axes({ sx, sy, ticks, x0, x1, y1, labels = true }: { sx: (v: number) => number; sy: (v: number) => number;
  ticks: number[]; x0: number; x1: number; y1: number; labels?: boolean }) {
  return <g>
    {ticks.map((t) => <g key={`y${t}`}>
      <line x1={x0} x2={x1} y1={f1(sy(t))} y2={f1(sy(t))} stroke={GRID} strokeWidth={1} />
      {labels && <text x={x0 - 6} y={f1(sy(t) + 3.5)} textAnchor="end">{signedText(t)}</text>}
    </g>)}
    {TICKS_X.map((k) => <g key={`x${k}`}>
      <line x1={f1(sx(k))} x2={f1(sx(k))} y1={y1} y2={y1 + 4} stroke={SEASON} />
      {labels && <text x={f1(sx(k))} y={y1 + 16} textAnchor="middle" className={k === 0 ? "strong" : undefined}>
        {k === 0 ? "0" : k > 0 ? `+${k}` : `${k}`}</text>}
    </g>)}
    <line x1={x0} x2={x1} y1={y1} y2={y1} stroke={SEASON} />
  </g>;
}

const band = (rows: [number, number, number][], sx: (v: number) => number, sy: (v: number) => number) =>
  [...rows.map(([k, , high]) => `${f1(sx(k))},${f1(sy(high))}`),
    ...[...rows].reverse().map(([k, low]) => `${f1(sx(k))},${f1(sy(low))}`)].join(" ");

/** Panel 1 (or, with `only`, one small multiple): aligned on the matched week, -13 to +26. */
export function EventPanel({ report, only, width = 1040, height = 380 }: { report: Report; only?: Episode;
  width?: number; height?: number }) {
  const small = only !== undefined;
  const m = small ? { l: 30, r: 6, t: 8, b: 22 } : { l: 52, r: 18, t: 26, b: 40 };
  const [x0, x1, y0, y1] = [m.l, width - m.r, m.t, height - m.b];
  const sx = scale(-13, 26, x0, x1);
  const [low, high] = yDomain(report);
  const sy = scale(low, high, y1, y0);
  const season = report.references?.season;
  const outer = season ? envelopeRuns(season.paths.map((row) => row.path)) : [];
  const inner = season ? envelopeRuns(season.paths.map((row) => row.path), true) : [];
  const episodes = small ? [only] : report.result.episodes;
  const nearest = small ? null : report.result.nearest;
  const now = report.target.path ?? [];
  const end = numberOf(now.at(-1)?.[1] ?? null);
  return <svg viewBox={`0 0 ${width} ${height}`} role="img"
    aria-label={small ? `Week ending ${only.label} against now` : "Gap to the five-year average, aligned on the matched week"}>
    <rect x={f1(sx(0))} y={y0} width={f1(sx(26) - sx(0))} height={y1 - y0} fill={AFTER} opacity={0.55} />
    {outer.map((run, i) => <polygon key={`o${i}`} points={band(run, sx, sy)} fill={BAND} opacity={0.9}>
      <title>{`Range of every year at this season (${season!.years.length} years)`}</title></polygon>)}
    {inner.map((run, i) => <polygon key={`i${i}`} points={band(run, sx, sy)} fill={MIDDLE}>
      <title>Middle half of those years</title></polygon>)}
    <Axes sx={sx} sy={sy} ticks={niceTicks(low, high, small ? 3 : 5)} x0={x0} x1={x1} y1={y1} />
    <line x1={x0} x2={x1} y1={f1(sy(0))} y2={f1(sy(0))} stroke={LEVEL} strokeWidth={1.5} strokeDasharray="6 4">
      <title>The five-year average (gap 0)</title></line>
    <line x1={f1(sx(0))} x2={f1(sx(0))} y1={y0 - 6} y2={y1} stroke="#45423b" strokeWidth={1} />
    {episodes.map((episode) => <g key={episode.week}>
      <Line path={episode.path} sx={sx} sy={sy} color={EPISODE} width={small ? 2 : 1.6}
        opacity={small ? 1 : episode.core ? 0.9 : 0.5}
        title={`Week ending ${episode.label} (${episode.core ? "core" : "edge"}, ${WORDS.reconstructed}): gap `
          + `${episode.state.A} pp at week 0; +13 weeks: ${episode.subsequent["13"].held
            ? `${episode.subsequent["13"].gap_change} pp` : WORDS.notHeld}`} />
      <Gaps path={episode.path} sx={sx} y={y1} color={EPISODE} who={`Week ending ${episode.label}`} />
    </g>)}
    {nearest && <>
      <Line path={nearest.path} sx={sx} sy={sy} color={LEVEL} width={1.6} opacity={0.9}
        title={`Nearest week, outside the bands: ${nearest.label}`} />
      <Gaps path={nearest.path} sx={sx} y={y1} color={LEVEL} who={`Nearest week ${nearest.label}`} />
      {(() => {
        const last = segments(nearest.path).flat().at(-1);
        return last && <text x={f1(sx(last[0]) - 4)} y={f1(sy(last[1]) - 7)} textAnchor="end" className="ink2">
          {`${WORDS.nearest}: ${nearest.label}`}</text>;
      })()}
    </>}
    <Line path={now} sx={sx} sy={sy} color={TARGET} width={small ? 2.2 : 2.6}
      title={`Now, week ending ${report.target.label}`} />
    <Gaps path={now} sx={sx} y={y1 - (small ? 0 : 10)} color={TARGET} who="Now" />
    {end !== null && <circle cx={f1(sx(0))} cy={f1(sy(end))} r={small ? 3.5 : 4.5} fill={TARGET} stroke="#fbf9f3"
      strokeWidth={2}><title>{`Now: ${now.at(-1)![1]} pp`}</title></circle>}
    {!small && <>
      {end !== null && <text x={f1(sx(0) - 8)} y={f1(sy(end) - 10)} textAnchor="end" className="strong halo">
        {`now ${now.at(-1)![1]} pp`}</text>}
      <text x={f1(sx(0) + 6)} y={y0 - 10} className="ink2">{AFTER_CAPTION}</text>
      <text x={f1(sx(0) - 6)} y={y0 - 10} textAnchor="end" className="ink2">before</text>
      <text x={x0 + 6} y={f1(sy(0) + 14)} className="halo">five-year average</text>
      <text x={f1((x0 + x1) / 2)} y={height - 4} textAnchor="middle">weeks from the matched week (week 0)</text>
      <text x={12} y={f1((y0 + y1) / 2)} textAnchor="middle" transform={`rotate(-90 12 ${f1((y0 + y1) / 2)})`}>
        gap to five-year average, pp</text>
    </>}
  </svg>;
}

/** Panel 3: per horizon, every season year and the same-level years as ticks, the episodes as dots, medians heavy. */
export function HorizonPanel({ report, width = 1040 }: { report: Report; width?: number }) {
  const refs = report.references;
  if (!refs) return null;
  const rows = [["season", "Every year at this season", SEASON], ["level", "Same level gap, any direction", LEVEL]] as const;
  const values: number[] = [];
  for (const h of HORIZONS) {
    for (const [key] of rows) refs[key].horizons[h].values.forEach((v) => values.push(Number(v)));
    report.result.episodes.forEach((e) => { const s = e.subsequent[h]; if (s.held) values.push(Number(s.gap_change)); });
  }
  if (!values.length) {
    return <p className="an-note">No past week at this season has a full state and 26 weeks after it, so nothing
      followed that can be shown.</p>;
  }
  const low = Math.min(...values, 0);
  const high = Math.max(...values, 0);
  const pad = (high - low) * 0.05 + 0.3;
  const [x0, x1] = [230, width - 64];
  const sx = scale(low - pad, high + pad, x0, x1);
  const block = 20 * 3 + 30;
  const height = 30 + block * HORIZONS.length + 26;
  const summary = report.result.summary;
  const tick = (x: number, y: number, color: string, w: number, key: string, title: string, span = 6, o = 0.8) =>
    <line key={key} x1={f1(x)} x2={f1(x)} y1={y - span} y2={y + span} stroke={color} strokeWidth={w} opacity={o}>
      <title>{title}</title></line>;
  return <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Change in the gap after the matched week">
    {niceTicks(low - pad, high + pad, 8).map((t) => <g key={t}>
      <line x1={f1(sx(t))} x2={f1(sx(t))} y1={24} y2={height - 26} stroke={GRID} />
      <text x={f1(sx(t))} y={height - 10} textAnchor="middle">{signedText(t)}</text></g>)}
    <line x1={f1(sx(0))} x2={f1(sx(0))} y1={24} y2={height - 26} stroke={LEVEL} strokeWidth={1.5} strokeDasharray="6 4" />
    <text x={x1} y={14} textAnchor="end">change in the gap from week 0, pp</text>
    {HORIZONS.map((h, i) => {
      const top = 30 + i * block;
      const held = report.result.episodes.filter((e) => e.subsequent[h].held);
      const y = top + 28 + 2 * 20;
      const parts: ReactNode[] = [<text key="h" x={0} y={top + 10} className="strong">{`+${h} weeks`}</text>];
      rows.forEach(([key, name, color], j) => {
        const entry = refs[key].horizons[h];
        const ry = top + 28 + j * 20;
        parts.push(<text key={`n${key}`} x={14} y={ry + 4}>{name}</text>);
        entry.values.forEach((v, n) => parts.push(tick(sx(Number(v)), ry, color, 1.5, `${key}${n}`, `${name}: ${v} pp`)));
        if (entry.median !== undefined) {
          parts.push(tick(sx(Number(entry.median)), ry, "#1c1b18", 2.5, `${key}m`, `median ${entry.median} pp`, 8, 1));
        }
        parts.push(<text key={`c${key}`} x={x1 + 8} y={ry + 4}>{`n ${entry.n}`}</text>);
      });
      parts.push(<text key="e" x={14} y={y + 4} className="ink2">Analogue episodes</text>);
      held.forEach((e) => {
        const s = e.subsequent[h];
        if (s.held) {
          parts.push(<circle key={e.week} cx={f1(sx(Number(s.gap_change)))} cy={y} r={4.5} fill={EPISODE} stroke="#fbf9f3"
            strokeWidth={2} opacity={e.core ? 0.95 : 0.6}><title>{`Week ending ${e.label}: ${s.gap_change} pp`}</title>
          </circle>);
        }
      });
      if (summary?.[h].median !== undefined) {
        parts.push(tick(sx(Number(summary[h].median)), y, "#1c1b18", 2.5, "em",
          `median of the episodes ${summary[h].median} pp`, 8, 1));
      }
      parts.push(<text key="ec" x={x1 + 8} y={y + 4}>{`n ${held.length}`}</text>);
      return <g key={h}>{parts}</g>;
    })}
  </svg>;
}

/** Panel 4: the gap over the whole history, each episode's run marked, now as a diamond; a week without a gap
 * breaks the line. */
export function CalendarPanel({ report, gaps, width = 1040, height = 150 }: { report: Report;
  gaps: [string, string | null][]; width?: number; height?: number }) {
  const domain = calendarDomain(gaps);
  if (!domain) return <p className="an-note">No two weeks of this history have a computable gap, so there is no line
    to draw.</p>;
  const [x0, x1, y0, y1] = [52, width - 18, 26, height - 30];
  const { first, last, low, high } = domain;
  const sx = scale(dayNumber(first), dayNumber(last), x0, x1);
  const sy = high > low ? scale(low, high, y1, y0) : () => (y0 + y1) / 2;
  const firstYear = Number(first.slice(0, 4));
  const lastYear = Number(last.slice(0, 4));
  const years: number[] = [];
  for (let year = firstYear + ((5 - (firstYear % 5)) % 5); year <= lastYear; year += 5) years.push(year);
  const target = report.target;
  const tx = sx(dayNumber(target.week));
  const labels: number[] = [];
  for (const t of [0, low, high]) if (labels.every((u) => Math.abs(sy(t) - sy(u)) >= 12)) labels.push(t);
  return <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="The gap over the whole history">
    <line x1={x0} x2={x1} y1={f1(sy(0))} y2={f1(sy(0))} stroke={LEVEL} strokeWidth={1} strokeDasharray="6 4" />
    {report.result.episodes.map((e) => {
      const a = sx(dayNumber(e.run.first));
      const b = sx(dayNumber(e.run.last));
      return <g key={e.week}>
        <rect x={f1(a - 1.5)} y={y0 - 14} width={f1(Math.max(b - a, 0) + 3)} height={y1 - y0 + 14} fill={EPISODE}
          opacity={0.18} />
        <rect x={f1(a - 1.5)} y={y0 - 14} width={f1(Math.max(b - a, 0) + 3)} height={6} rx={1.5} fill={EPISODE}>
          <title>{`Episode: week ending ${e.label} (run ${dayText(e.run.first)} to ${dayText(e.run.last)})`}</title></rect>
      </g>;
    })}
    <Pieces pieces={calendarSegments(gaps)} sx={sx} sy={sy} color="#45423b" width={1} opacity={0.9}
      title="Gap to the five-year average, pp; a break is a week without a computable gap or a week not listed" />
    {absentWeeks(gaps).map((iso) => <Cross key={iso} x={sx(dayNumber(iso))} y={y1} color={LEVEL}
      title={`Week ending ${dayText(iso)}: the file does not list this Friday; it is never filled in`} />)}
    {years.map((year) => {
      const x = sx(dayNumber(`${String(year).padStart(4, "0")}-01-01`));
      return <g key={year}><line x1={f1(x)} x2={f1(x)} y1={y1} y2={y1 + 4} stroke={SEASON} />
        <text x={f1(x)} y={y1 + 16} textAnchor="middle">{year}</text></g>;
    })}
    {target.state
      ? <path d={`M${f1(tx)},${f1(sy(Number(target.state.A)) - 6)} l6,6 l-6,6 l-6,-6 z`} fill={TARGET} stroke="#fbf9f3"
        strokeWidth={1.5}><title>{`Now: week ending ${target.label}`}</title></path>
      : <Cross x={tx} y={y1 - 10} color={TARGET} title={WORDS.noState} />}
    {labels.map((t) => <text key={t} x={x0 - 6} y={f1(sy(t) + 3.5)} textAnchor="end">{signedText(Math.round(t))}</text>)}
  </svg>;
}
