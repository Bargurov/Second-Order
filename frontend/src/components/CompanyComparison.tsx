import { Figure, Fold, KindBadge, Quote, useCompany } from "./CompanyBits";
import { companyComparison, type Report } from "../companyComparison";
import type { CompanyView } from "../companyResearch";
import type { CompanyView03 } from "../companySections";
import { formatDay } from "../format";
import "../companyComparison.css";

type Comparison = NonNullable<ReturnType<typeof companyComparison>>;

function PublishedRows({ report, title }: { report: Report; title: string }) {
  const { source, rows } = report;
  return (
    <section>
      <h3 className="co-h3">{title}{source && <> · {formatDay(source.date)}</>}</h3>
      {!source ? <p className="co-plain">Comparison unavailable. This document could not be uniquely verified
        for the company and reporting date.</p> : <>
        {rows.map(row => (
          <div key={row.key} className="co-comparison-row">
            <div>
              <strong>{row.metric}</strong>{row.nonGaap && <> <span className="co-nongaap">Non-GAAP</span></>}
              <div className="co-sub">{row.unit} · File page {row.page}</div>
              {row.agreement && <div className="co-sub">{row.agreement}</div>}
            </div>
            {row.pair ? <dl>
              <div><dt>Q3 2025</dt><dd><Figure id={row.pair.prior.id} tone="cell" /></dd></div>
              <div><dt>Q3 2026</dt><dd><Figure id={row.pair.current.id} tone="cell" /></dd></div>
              <div><dt>Change</dt><dd>{row.change} <KindBadge kind="computed" /></dd></div>
            </dl> : <p className="co-withheld">No comparison. {row.reason}.</p>}
          </div>
        ))}
        <details className="co-sub co-comparison-source">
          <summary>Document and verification</summary>
          {source.title} · {source.date_kind}<br />
          Retrieved {source.retrieved_at}<br />SHA-256 {source.sha256}
        </details>
      </>}
    </section>
  );
}

function Refining({ bridge }: Pick<Comparison, "bridge">) {
  if (!bridge) return <p className="co-plain">Break-even calculation unavailable. It needs matching release
    rows for both quarters, with positive throughput and margin per barrel and a reported segment margin.</p>;
  return (
    <section className="co-comparison-analysis">
      <h3 className="co-h3">How much throughput would preserve the prior margin?</h3>
      <p className="co-plain">At the Q3 2026 margin per barrel, matching the estimated Q3 2025 total would
        take about <strong>{bridge.requiredVolume} thousand barrels a day</strong>. At the Q3 2026 throughput,
        the equivalent margin would be <strong>${bridge.requiredRate} per barrel</strong>.</p>
      <p className="co-sub">Project calculation · Change in estimated refining margin, USD millions</p>
      <dl className="co-comparison-effects">
        <div><dt>Margin per barrel</dt><dd>{bridge.rate}</dd></div>
        <div><dt>Throughput</dt><dd>{bridge.volume}</dd></div>
        <div><dt>Combined</dt><dd>{bridge.combined}</dd></div>
        <div><dt>Reported less combined</dt><dd>{bridge.residual}</dd></div>
      </dl>
      <p className="co-caption">We multiply Valero’s rounded margin per barrel by daily throughput and {bridge.days} days
        in each quarter, then divide by 1,000 for USD millions. Each contribution uses the change in one input and the
        average of the other. The thresholds hold the Q3 2025 product constant. The residual stays separate.
        This calculation covers the full refining segment before operating expenses. Operating income is shown separately.</p>
    </section>
  );
}

function Copper({ gap, reasons }: Pick<Comparison, "gap" | "reasons">) {
  if (!gap) return <p className="co-plain">The gap requires both consolidated production and sales excluding
    purchases in both release periods.</p>;
  return (
    <section className="co-comparison-analysis">
      <h3 className="co-h3">The gap between production and sales</h3>
      <p className="co-plain">Production less sales excluding purchases went from <strong>{gap.prior}</strong> in Q3 2025
        to <strong>{gap.current}</strong> in Q3 2026, a calculated change of <strong>{gap.change} million recoverable
        pounds</strong>. A negative gap means sales exceeded production.</p>
      <p className="co-caption">Shipment timing and inventory can both matter. The gap alone cannot measure an inventory
        change or isolate one mine’s contribution to consolidated earnings.</p>
      {reasons.length > 0 && <details>
        <summary>FCX’s explanation of production and sales</summary>
        {reasons.map(p => <Quote key={p.id} passage={p} />)}
      </details>}
    </section>
  );
}

/** Only on Numbers → Quarter, inside the existing private, validated company view. */
export function CompanyComparison() {
  const { view } = useCompany<CompanyView | CompanyView03>();
  const result = companyComparison(view);
  if (!result) return null;
  const valero = result.company === "valero";
  return (
    <Fold part="report-comparison" title={valero ? "Refining margin and throughput" : "Copper production and sales"}
          teaser="Q3 2026 vs Q3 2025 · Results release and later 10-Q" open>
      <div className="co-comparison">
        <p className="co-plain">{valero ? "Valero’s entire refining segment across all regions." : "FCX consolidated operations."}
          {" "}Each document supplies its own July–September figures for both years. Open a reported figure for
          the table, row and column. We calculate the year-over-year changes from those figures.</p>
        <PublishedRows report={result.release} title="Results release" />
        {valero ? <Refining bridge={result.bridge} /> : <Copper gap={result.gap} reasons={result.reasons} />}
        <PublishedRows report={result.filing} title="Later Form 10-Q" />
        <p className="co-caption">The filing check covers {valero ? "segment margin and operating income" : "consolidated revenue"}
          {" "}only. Differences between documents can have several explanations. We keep the release as published.</p>
      </div>
    </Fold>
  );
}
