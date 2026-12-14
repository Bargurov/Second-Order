import type { Loaded } from "./api";
import { printedRat } from "./companyNumbers.ts";
import { equal, ofPlain, sub } from "./copperNumbers.ts";

export type Issuer = "valero" | "fcx";
export interface DocumentPin {
  id: string; title: string; date: string; date_kind: string; url: string; sha256: string;
  period_end: string; state: "verified" | "missing" | "changed"; retrieved_at: string;
}
interface Cell {
  id: string; value: string; display: string; source: string;
  period: { kind: string; label: string; start: string; end: string };
  page: number; printed_page: string; location: string; row: string; column: string;
}
export interface ExposureRow {
  id: string; metric: string; unit: string; basis: string; non_gaap: boolean;
  prior: Cell | null; current: Cell | null; delta: string | null; problem: string | null; candidates: string[];
}
export interface Exposure {
  view_version: "issuer-exposure-1"; company: Issuer; name: string; provider_called: false;
  release: DocumentPin; filing: DocumentPin; rows: ExposureRow[];
  passages: { id: string; page: number; printed_page: string | null; location: string | null;
    title: string; quote: string | null }[];
}

const measures = {
  valero: [["refining-margin-per-bbl", "USD per barrel"], ["throughput-total", "thousand barrels per day"],
    ["rec-refining-oi", "USD millions"]],
  fcx: [["cu-production", "million recoverable pounds"], ["cu-sales", "million recoverable pounds"],
    ["operating-income", "USD millions"]],
};
const text = (v: unknown) => typeof v === "string" && v.length > 0;
function documentMatches(doc: DocumentPin, id: string, cik: string) {
  return doc.id === id && doc.period_end === "2026-09-30" && [doc.title, doc.date_kind, doc.retrieved_at].every(text)
    && ["verified", "changed", "missing"].includes(doc.state) && /^\d{4}-\d{2}-\d{2}$/.test(doc.date)
    && doc.url.startsWith("https://www.sec.gov/Archives/edgar/data/" + cik + "/") && /^[a-f0-9]{64}$/.test(doc.sha256);
}
function cellMatches(cell: Cell, year: number, id: string, release: DocumentPin) {
  const printed = printedRat(cell.display);
  const exact = ofPlain(cell.value);
  return release.state === "verified" && cell.source === release.id && cell.id === `r3-${id}-q3-${year}`
    && cell.period.kind === "quarter" && cell.period.label === "Q3 " + year
    && cell.period.start === year + "-07-01" && cell.period.end === year + "-09-30"
    && cell.column === "Three Months Ended September 30, " + year && Number.isInteger(cell.page)
    && [cell.printed_page, cell.location, cell.row].every(text)
    && printed && exact && !cell.display.includes("%") && equal(printed, exact);
}
function rowMatches(row: ExposureRow, index: number, report: Exposure) {
  const [id, unit] = measures[report.company][index];
  const { prior, current, delta } = row;
  if (row.id !== id || row.unit !== unit || !text(row.metric)
    || row.basis !== (report.company === "valero" ? "segment:refining" : "consolidated")
    || row.non_gaap !== (id === "refining-margin-per-bbl")
    || !Array.isArray(row.candidates) || !row.candidates.every(text)
    || (prior !== null && !cellMatches(prior, 2025, id, report.release))
    || (current !== null && !cellMatches(current, 2026, id, report.release))) return false;
  if (delta === null) return text(row.problem);
  const difference = ofPlain(delta);
  return prior && current && difference && row.problem === null && !row.candidates.length
    && current.row === prior.row && current.location === prior.location && current.page === prior.page
    && equal(sub(ofPlain(current.value)!, ofPlain(prior.value)!), difference);
}

/** Keep withheld sides separate and recheck exact arithmetic before showing any response. */
export function checkedExposure(value: unknown, company: Issuer): Exposure | null {
  const report = value as Exposure;
  const cik = company === "valero" ? "1035002" : "831259";
  try {
    if (report.view_version !== "issuer-exposure-1" || report.company !== company || !text(report.name)
      || report.provider_called !== false || !documentMatches(report.release, "release-2026q3", cik)
      || !documentMatches(report.filing, "10q-2026q3", cik) || report.release.date >= report.filing.date
      || report.rows.length !== 3 || !report.rows.every((row, i) => rowMatches(row, i, report))
      || report.passages.length !== 3 || !report.passages.every(p => text(p.id) && text(p.title)
        && (p.quote === null || (report.filing.state === "verified" && text(p.quote)
          && Number.isInteger(p.page) && text(p.location) && text(p.printed_page))))) return null;
    return report;
  } catch {
    return null;
  }
}

export function changeText(delta: string | null) {
  if (delta === null) return "—";
  const sign = /^-?0(\.0+)?$/.test(delta) ? "" : delta.startsWith("-") ? "−" : "+";
  const [whole, fraction] = delta.replace(/^-/, "").split(".");
  return sign + whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (fraction ? "." + fraction : "");
}

export async function fetchExposure(company: Issuer, signal: AbortSignal): Promise<Loaded<Exposure>> {
  try {
    const response = await fetch("/api/companies/exposure?company=" + company, {
      signal, cache: "no-store", headers: { Accept: "application/json" },
    });
    if (!response.ok) return { state: "error", message: "The local comparison is unavailable (" + response.status + ")." };
    const data = checkedExposure(await response.json(), company);
    return data ? { state: "ready", data }
      : { state: "error", message: "The document references or comparison figures could not be confirmed." };
  } catch (error) {
    if (signal.aborted) throw error;
    return { state: "error", message: "The local company service did not return a readable response." };
  }
}
