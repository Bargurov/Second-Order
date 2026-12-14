import { useMemo, useState } from "react";
import type { SeriesPage } from "../dataHub";
import { receipts, replayAt, type ReplayRow } from "../dataHubReplay";
import { observationUnit, plural, receiptLabel, shortId, showPeriod } from "../dataHubShow";
import { revisionsTermsNote, TERMS_NOTE } from "../dataHubText";
import { formatDay } from "../format";
import "../hubReplay.css";

const LIMIT = 50;
const stamp = (at: string) => `${formatDay(at)}, ${at.slice(11, -1).replace(/\.000000$/, "")} UTC`;
const figure = (value: ReplayRow["value"]) => value === undefined ? "—" : value ?? "No value";

function ReplayTable({ rows, compare }: { rows: ReplayRow[]; compare: boolean }) {
  const [changesOnly, setChangesOnly] = useState(false);
  const [limit, setLimit] = useState(LIMIT);
  const changes = rows.filter(row => row.change && row.change !== "Unchanged");
  const visible = changesOnly ? changes : rows;
  const [last, prior] = rows.filter(row => row.value !== undefined);
  if (!rows.length) return <p className="dh-note">No verified period is available for this receipt.</p>;
  return (
    <>
      <dl className="dh-replay-levels">
        {last && <div><dt>Latest period shown · {showPeriod(last.period)}</dt><dd>{figure(last.value)}</dd></div>}
        {prior && <div><dt>Previous period shown · {showPeriod(prior.period)}</dt><dd>{figure(prior.value)}</dd></div>}
        {compare && <div><dt>Changes since prior receipt</dt><dd>{changes.length}</dd></div>}
      </dl>
      <div className="dh-controls">
        <b>{plural(visible.length, "period")}</b>
        {compare && <label><input type="checkbox" checked={changesOnly}
          onChange={e => { setChangesOnly(e.target.checked); setLimit(LIMIT); }} /> Show changes only</label>}
        <span>A dash means the file did not list the period. “No value” means it listed a null.</span>
      </div>
      <div className="dh-wrap">
        <table className="dh-table" aria-label="Observations at the cutoff">
          <thead><tr><th scope="col">Period</th><th className="num" scope="col">At receipt</th>
            {compare && <><th className="num" scope="col">Prior receipt</th><th scope="col">Change</th></>}
            <th scope="col">Period first held</th></tr></thead>
          <tbody>{visible.slice(0, limit).map(row => (
            <tr key={row.period} data-replay-period={row.period}>
              <td className="dh-replay-period">{showPeriod(row.period)}</td>
              <td className="num" data-label="At receipt"><b>{figure(row.value)}</b></td>
              {compare && <><td className="num" data-label="Prior receipt">{figure(row.previous)}</td>
                <td className="dh-replay-change">{row.change === "Unchanged" ? row.change : <span className="dh-badge">{row.change}</span>}</td></>}
              <td className="dh-small" data-label="Period first held">{stamp(row.firstHeld)}</td>
            </tr>))}</tbody>
        </table>
      </div>
      {visible.length > limit && <button type="button" className="dh-replay-button"
        onClick={() => setLimit(limit + LIMIT)}>Show {Math.min(LIMIT, visible.length - limit)} more periods</button>}
    </>
  );
}

export function HubReplay({ page }: { page: SeriesPage }) {
  const files = useMemo(() => receipts(page), [page]);
  const [cutoff, setCutoff] = useState(() => files.find(file => file.observations)?.at ?? "");
  const replay = useMemo(() => replayAt(page, cutoff), [page, cutoff]);
  const { current, previous } = replay;
  if (!files.length) return <p className="dh-fault">Replay requires a stored vintage with a verified receipt time.</p>;
  const note = current && previous ? revisionsTermsNote(page.vintages, previous.id, current.id)
    : current?.earlierTerms ? TERMS_NOTE : null;
  return (
    <section className="dh-replay" aria-label="Point-in-time replay">
      <h2>What was held by the cutoff?</h2>
      {page.header.family_id === "cbs"
        ? <p className="dh-note">Only the selected month is shown. Each time marks when the project first received a
          distinct version of that month. Later requests returning the same version leave that time unchanged.
          This is neither the publication time nor a record of every request.</p>
        : <p className="dh-note">Replay shows the latest verified file received by the cutoff, using local files that verify today.
          Receipt tells us when the project held the figures. The provider may have published them earlier.</p>}
      <p className="dh-note">Each period is the day or month measured. First held marks its earliest listing, even without a value.</p>
      <div className="dh-controls">
        <label>Receipt
          <select data-replay-receipt="" value={files.some(f => f.at === cutoff) ? cutoff : ""}
            onChange={e => setCutoff(e.target.value)}>
            <option value="" disabled>Custom cutoff</option>
            {files.map(file => <option key={file.id} value={file.at}>{stamp(file.at)}{file.observations ? "" : " · not loaded"}</option>)}
          </select>
        </label>
        <label>Or through day (UTC)
          <input type="date" value={files.some(f => f.at === cutoff) ? "" : cutoff.slice(0, 10)}
            onChange={e => setCutoff(e.target.value ? e.target.value + "T23:59:59.999999Z" : "")} />
        </label>
      </div>
      <div role="status">
        {replay.status === "unavailable" && <p className="dh-fault">Choose a valid cutoff with an unambiguous receipt order.</p>}
        {replay.status === "before" && <p className="dh-note">No verified receipt by this cutoff.</p>}
        {current && <p className="dh-note"><b>{observationUnit(page.header)}</b> · {receiptLabel(page.header)} {stamp(current.at)} <code>{shortId(current.id)}</code>
          {previous && <> · Prior receipt {stamp(previous.at)} <code>{shortId(previous.id)}</code></>}</p>}
        {replay.status === "not-loaded" && <p className="dh-fault">This receipt’s observations are unavailable here.
          Exit replay and select that vintage to load its local record.</p>}
        {replay.status === "ready" && !previous && <p className="dh-small">No previous receipt is loaded for comparison at this cutoff.</p>}
        {replay.withheld > 0 && <p className="dh-fault">Withheld {plural(replay.withheld, "period")} with unverified listing times.</p>}
      </div>
      {note && <p className="dh-fault" data-terms="replay">{note}</p>}
      {replay.status === "ready" && <ReplayTable key={cutoff} rows={replay.rows} compare={!!previous} />}
    </section>
  );
}
