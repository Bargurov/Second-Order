import type { Revisions, VintageView } from "../dataHub";
import { brief, plural, shortId, showPeriod } from "../dataHubShow";
import { revisionsNote, revisionsTermsNote } from "../dataHubText";
import "../dataHub.css";

const cell = (value: unknown): string => (typeof value === "string" ? value : value === null ? "no value" : String(value));

function Rows({ rows, columns, label }: { rows: unknown[][]; columns: string[]; label: string }) {
  if (rows.length === 0) return null;
  return (
    <div className="dh-wrap">
      <table className="dh-table" aria-label={label}>
        <thead><tr>{columns.map((c, i) => <th key={c} scope="col" className={i ? "num" : ""}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((row, i) => (
          <tr key={i}><td>{showPeriod(cell(row[0]))}</td>
            {row.slice(1).map((v, j) => <td key={j} className="num">{cell(v)}</td>)}</tr>))}</tbody>
      </table>
    </div>
  );
}

/** Revisions between two retrievals: a changed number, and a move between a provider-reported null and a number. The
 * two are never mixed, and a null is never called a revision. A period only the older retrieval holds is not removed.
 * A side held under an earlier source-terms record is named, from that vintage's own flag. With none to show, the note
 * counts the stored retrievals (CBS: its month versions). */
export function HubRevisions({ revisions, vintages, cbs }: {
  revisions: Revisions | null; vintages: VintageView[]; cbs: "composite" | "version" | null;
}) {
  if (revisions === null) {
    const stored = vintages.filter((v) => v.state === "stored").length;
    return <p className="dh-note" data-revisions="none">{revisionsNote(stored, cbs)}</p>;
  }
  const newer = vintages.find((v) => v.vintage_id === revisions.newer);
  const [w0, w1] = newer?.window ?? [null, null];
  const outside = revisions.only_older.filter((p) => (w0 !== null && p < w0) || (w1 !== null && p > w1));
  const inside = revisions.only_older.filter((p) => !outside.includes(p));
  const terms = revisionsTermsNote(vintages, revisions.older, revisions.newer);
  return (
    <div className="dh-revisions" data-revisions="shown">
      <p>From <code>{shortId(revisions.older)}</code> to <code>{shortId(revisions.newer)}</code>:{" "}
        <b>{plural(revisions.common, "period")} in both</b>, {revisions.changed.length} with a changed number,{" "}
        {revisions.null_to_value.length} from no value to a number, {revisions.value_to_null.length} from a number to no
        value. Numbers are compared as numbers, so a change of written form alone is not a revision.</p>
      {terms !== null && <p className="dh-fault" data-terms="revisions">{terms}</p>}
      <Rows rows={revisions.changed} columns={["Period", "Older number", "Newer number"]} label="Changed numbers" />
      <Rows rows={revisions.null_to_value} columns={["Period", "Newer number (the older retrieval had no value)"]}
            label="From no value to a number" />
      <Rows rows={revisions.value_to_null} columns={["Period", "Older number (the newer retrieval has no value)"]}
            label="From a number to no value" />
      {revisions.only_newer.length > 0 && (
        <p>{revisions.only_newer.length} {revisions.only_newer.length === 1 ? "period" : "periods"} only in the newer retrieval: {brief(revisions.only_newer.map(showPeriod))}.</p>)}
      {outside.length > 0 && (
        <p data-only-older="outside">{outside.length} {outside.length === 1 ? "period" : "periods"} only in the older retrieval {outside.length === 1 ? "lies" : "lie"} outside the newer
          retrieval's window ({brief(outside.map(showPeriod))}). They stay held from the older retrieval.</p>)}
      {inside.length > 0 && (
        <p data-only-older="inside">{inside.length} {inside.length === 1 ? "period" : "periods"} the older retrieval lists {inside.length === 1 ? "is" : "are"} not listed by the newer
          retrieval, which covers them ({brief(inside.map(showPeriod))}). They stay held from the older retrieval.</p>)}
    </div>
  );
}
