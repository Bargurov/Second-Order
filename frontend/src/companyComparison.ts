// Private company reader, Q3 2026 mapping v1. Inputs have passed companyRefusal and the server's retained-file
// checks. Match inside one document first. The only cross-document matches are the explicitly paired definitions
// below, never a substitute for a missing release. No market references, outlook, adjusted income or research scores.
import type { AnyRecord, CompanyView, Published, Source } from "./companyResearch.ts";
import type { CompanyView03 } from "./companySections.ts";
import { MINUS, periodDays, printedRat } from "./companyNumbers.ts";
import { add, div, equal, halfEven, int, mul, ofPlain, sub, type Rat } from "./copperNumbers.ts";

type View = CompanyView | CompanyView03;
type Company = "valero" | "fcx";
type Measure = "rate" | "throughput" | "margin" | "income" | "production" | "sales" | "revenue";
interface Definition {
  key: Measure; stem: string; metric: string; unit: string; page: number; location: string;
  row?: string; nonGaap?: true;
}
const highlights = "Refining segment operating highlights > ";
const reconciliation = "Reconciliation of non-GAAP measures > Reconciliation of operating income (loss) by segment to segment margin and to adjusted operating income > Refining segment";
const refining = "MD&A > Results of Operations > Third Quarter Results > Refining Segment Results";
const operating = "Summary Operating Data (page 3)";
const financial = "Summary Financial Data (page 2)";
const usd = "USD millions";
const pounds = "million recoverable pounds";

// The server verifies the retained bytes against the acquisition manifest on each read. Pin the accession
// and exhibit as well as the issuer and reporting date so later amendments need their own mapping.
const documents = {
  valero: {
    issuer: "Valero Energy Corporation (SEC CIK 1035002)",
    release: { date: "2026-10-22", path: "1035002/000162828026066795/a9302026exh9901earningsrel.htm" },
    filing: { date: "2026-10-28", path: "1035002/000162828026067679/vlo-20260930.htm" },
  },
  fcx: {
    issuer: "Freeport-McMoRan Inc. (SEC CIK 831259)",
    release: { date: "2026-10-27", path: "831259/000083125926000045/a3q2026exhibit991.htm" },
    filing: { date: "2026-11-06", path: "831259/000083125926000051/fcx-20260930.htm" },
  },
};

// Both refining tables reconcile the entire segment, with margin explicitly non-GAAP and income unadjusted.
// FCX's overlap is consolidated revenue. Its filing's volume effects in dollars are not production or sales.
const definitions: Record<Company, { release: Definition[]; filing: Definition[] }> = {
  valero: {
    release: [
      { key: "rate", stem: "r3-refining-margin-per-bbl", metric: "Refining margin per barrel of throughput",
        unit: "USD per barrel", page: 13, location: highlights + "Operating statistics", nonGaap: true },
      { key: "throughput", stem: "r3-throughput-total", metric: "Total throughput volumes",
        unit: "thousand barrels per day", page: 13, location: highlights + "Throughput volumes and yields" },
      { key: "margin", stem: "r3-refining-margin", metric: "Refining margin",
        unit: usd, page: 10, location: reconciliation, nonGaap: true },
      { key: "income", stem: "r3-rec-refining-oi", metric: "Refining operating income",
        unit: usd, page: 10, location: reconciliation },
    ],
    filing: [
      { key: "margin", stem: "q3-mda-ref-margin", metric: "Refining margin", row: "Refining margin (see note (d))",
        unit: usd, page: 49, location: refining, nonGaap: true },
      { key: "income", stem: "q3-mda-ref-operating-income", metric: "Refining operating income",
        row: "Operating income", unit: usd, page: 49, location: refining },
    ],
  },
  fcx: {
    release: [
      { key: "production", stem: "r3-cu-production", metric: "Copper production",
        row: "Copper (millions of recoverable pounds) Production", unit: pounds, page: 3, location: operating },
      { key: "sales", stem: "r3-cu-sales", metric: "Copper sales, excluding purchases",
        row: "Sales, excluding purchases", unit: pounds, page: 3, location: operating },
      { key: "income", stem: "r3-operating-income", metric: "Operating income",
        row: "Operating incomea,c", unit: usd, page: 2, location: financial },
      { key: "revenue", stem: "r3-revenues", metric: "Revenues", row: "Revenuesa,b",
        unit: usd, page: 2, location: financial },
    ],
    filing: [
      { key: "revenue", stem: "q3-revenues", metric: "Revenues", unit: usd, page: 4,
        location: "Part I, Item 1 > Consolidated Statements of Income (Unaudited)" },
    ],
  },
};

type Identity = Pick<Published, "source" | "metric" | "unit" | "basis">;

// Count before checking the pinned id or table. Never take the first candidate.
export function quarterCandidates(records: AnyRecord[], key: Identity, year: number): Published[] {
  return records.filter((r): r is Published => r.kind === "published" && r.source === key.source
    && r.metric === key.metric && r.unit === key.unit && r.basis === key.basis
    && r.period.kind === "quarter" && r.period.label === "Q3 " + year);
}

interface Cell { id: string; value: Rat; days: number }
interface Pair { prior: Cell; current: Cell }
interface Row extends Definition {
  pair: Pair | null; change: string | null; reason: string | null; agreement: string | null;
}
export interface Report { source: Source | null; rows: Row[] }

function cell(view: View, def: Definition, source: Source, basis: string, year: number): Cell | string {
  const rows = quarterCandidates(Object.values(view.records), { ...def, source: source.id, basis }, year);
  const primary = readCell(view, def, source, basis, year);
  // The full release explicitly points back to Table Page 5. The 10-Q's results row explicitly points
  // to note (d). In either case require the named repeat to pass the same checks and agree exactly.
  if (def.key === "margin") {
    const repeat: Definition = source.id === "release-2026q3"
      ? { ...def, stem: "r3-stat-refining-margin", page: 13, location: highlights + "Operating statistics",
          row: "Refining margin (from Table Page 5)" }
      : { ...def, stem: "q3-recon-refining-margin", page: 59, row: "Refining margin",
          location: "MD&A > Results of Operations > Notes to the results tables > note (d) Non-GAAP measures" };
    if (view.records[repeat.stem + "-q3-" + year]) {
      const copy = readCell(view, repeat, source, basis, year);
      if (typeof primary === "string" || typeof copy === "string" || !equal(primary.value, copy.value)) {
        return "Cannot reconcile the two reported margin rows for Q3 " + year;
      }
      if (rows.length === 2) return primary;
    }
  }
  if (rows.length > 1) return "Multiple candidates for Q3 " + year + " · " + rows.map(r => r.id).join(", ");
  return primary;
}

function readCell(view: View, def: Definition, source: Source, basis: string, year: number): Cell | string {
  const id = def.stem + "-q3-" + year;
  const r = view.records[id];
  if (!r || r.kind !== "published" || r.id !== id || r.source !== source.id || r.state !== "available") {
    return "Missing published row for Q3 " + year;
  }
  if (r.metric !== def.metric || r.basis !== basis || r.unit !== def.unit) return "Metric, basis or unit differs in " + year;
  if (r.non_gaap !== def.nonGaap || r.direction !== undefined || r.reference !== undefined || "assumptions" in r) {
    return "Classification differs in " + year;
  }
  const days = periodDays(r.period);
  if (r.period.kind !== "quarter" || r.period.label !== "Q3 " + year || r.period.start !== year + "-07-01"
      || r.period.end !== year + "-09-30" || days === null) {
    return "Period differs in " + year;
  }
  if (r.location !== def.location || r.row !== (def.row ?? def.metric) || r.page !== def.page
      || r.column !== "Three Months Ended September 30, " + year) return "Table, row or column differs in " + year;
  const value = ofPlain(r.value);
  const printed = r.display && printedRat(r.display);
  if (!value || !printed || !equal(value, printed) || !r.quote || r.display?.includes("%")
      || (value.n * (def.key === "rate" ? 100n : 1n)) % value.d !== 0n) return "Unconfirmed value in " + year;
  return { id, value, days };
}

function signed(value: Rat, places = 0) {
  const text = halfEven(value, places);
  return text.startsWith("-") ? MINUS + text.slice(1) : /^0(\.0+)?$/.test(text) ? text : "+" + text;
}

function agreement(a: Pair, b: Pair): string {
  const prior = equal(a.prior.value, b.prior.value);
  const current = equal(a.current.value, b.current.value);
  if (prior && current) return "Both quarters match";
  return prior ? "Q3 2026 differs" : current ? "Q3 2025 differs" : "Both quarters differ";
}

function report(view: View, company: Company, release?: Report): Report {
  const version = release ? "filing" : "release";
  const id = release ? "10q-2026q3" : "release-2026q3";
  const sources = view.sources.filter(s => s.id === id);
  const source = sources.length === 1 ? sources[0] : null;
  const { date, path } = documents[company][version];
  const basis = company === "valero" ? "segment:refining" : "consolidated";
  const valid = source && source.state === "verified" && source.issuer === documents[company].issuer
    && source.url === "https://www.sec.gov/Archives/edgar/data/" + path && source.date === date
    && source.form === (release ? "10-Q" : "news release") && source.period_end === "2026-09-30"
    && typeof source.retrieved_at === "string" && /^[a-f0-9]{64}$/.test(source.sha256);
  const rows = definitions[company][version].map((def): Row => {
    const blocked = (reason: string): Row => ({ ...def, pair: null, change: null, reason, agreement: null });
    if (!valid) return blocked("No unique verified document for this issuer and date");
    const prior = cell(view, def, source, basis, 2025);
    if (typeof prior === "string") return blocked(prior);
    const current = cell(view, def, source, basis, 2026);
    if (typeof current === "string") return blocked(current);
    const pair = { prior, current };
    const earlier = release?.rows.find(row => row.key === def.key)?.pair;
    return { ...def, pair, change: signed(sub(current.value, prior.value), def.key === "rate" ? 2 : 0),
      reason: null, agreement: earlier ? agreement(earlier, pair) : null };
  });
  return { source: valid ? source : null, rows };
}

function refiningBridge(rate: Pair, throughput: Pair, margin: Pair) {
  const days = rate.current.days;
  const a = rate.prior.value, b = rate.current.value, x = throughput.prior.value, y = throughput.current.value;
  if ([a, b, x, y].some(v => v.n <= 0n)) return null;
  const scaled = (v: Rat) => mul(v, div(int(days), int(1000)));
  const average = (l: Rat, r: Rat) => div(add(l, r), int(2));
  const rateEffect = scaled(mul(sub(b, a), average(x, y)));
  const volumeEffect = scaled(mul(sub(y, x), average(a, b)));
  const combined = add(rateEffect, volumeEffect);
  const reported = sub(margin.current.value, margin.prior.value);
  return { days, rate: signed(rateEffect, 2), volume: signed(volumeEffect, 2), combined: signed(combined, 2),
    residual: signed(sub(reported, combined), 2), requiredVolume: halfEven(div(mul(a, x), b), 2),
    requiredRate: halfEven(div(mul(a, x), y), 2) };
}

function copperGap(production: Pair, sales: Pair) {
  const prior = sub(production.prior.value, sales.prior.value);
  const current = sub(production.current.value, sales.current.value);
  return { prior: signed(prior), current: signed(current), change: signed(sub(current, prior)) };
}

export function companyComparison(view: View) {
  const company = view.page.company.short === "VLO" && "company" in view && view.company === "valero"
    && view.view_version === "company-research-0.4" ? "valero"
    : view.page.company.short === "FCX" && !("company" in view) && view.view_version === "company-research-0.2"
      ? "fcx" : null;
  if (!company) return null;
  const release = report(view, company);
  const filing = report(view, company, release);
  const pair = (key: Measure) => release.rows.find(row => row.key === key)?.pair;
  const rate = pair("rate"), volume = pair("throughput"), margin = pair("margin");
  const production = pair("production"), sales = pair("sales");
  const bridge = rate && volume && margin ? refiningBridge(rate, volume, margin) : null;
  const gap = production && sales ? copperGap(production, sales) : null;
  const reasons = gap ? ["r3-p-prod-vs-sales", "r3-p-cu-sales-reason"].map(id => view.passages[id])
    .filter(p => p?.source === release.source?.id && p?.state === "available" && p.page === 3
      && p.location === "Consolidated Production and Sales Volumes > Copper") : [];
  return { company, release, filing, bridge, gap, reasons };
}
