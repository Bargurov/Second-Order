import { useEffect } from "react";
import { useLoad } from "../api";
import { formatDay } from "../format";
import { changeText, fetchExposure, type DocumentPin, type Exposure, type ExposureRow, type Issuer } from "../issuerEngine";
import { Link, useLocation } from "../router";
import "../issuerEngine.css";

const questions: Record<string, string> = {
  "refining-margin-per-bbl": "A flat or lower margin would weaken a claim of improvement. Even a rise could reflect gasoline prices or cheaper feedstocks. Check the product mix before attributing it to distillates.",
  "throughput-total": "Lower throughput would weaken a claim that processing more barrels lifted earnings. Check downtime and the regional mix before drawing conclusions about fuel demand.",
  "rec-refining-oi": "If income falls while margin per barrel rises, check operating costs, depreciation and unusual charges. The two measures can move in opposite directions.",
  "cu-production": "A fall in output would weaken a claim of higher production. Check mine schedules and processing constraints separately. A single mine cannot establish a group-wide explanation.",
  "cu-sales": "If sales fall faster than output, check shipment timing, processing and inventory. The difference between production and sales alone cannot measure a stock build.",
  "operating-income": "If income rises while copper sales volumes fall, compare realized prices, other metals and costs. Consolidated income cannot isolate copper or a single mine.",
};

function Source({ doc, label }: { doc: DocumentPin; label: string }) {
  return (
    <details className="ie-source">
      <summary>{label} · {formatDay(doc.date)} <span data-state={doc.state}>{doc.state}</span></summary>
      <p><a href={doc.url} target="_blank" rel="noreferrer">{doc.title} ↗</a></p>
      <p>{doc.date_kind}</p>
      <div>Retrieved <code>{doc.retrieved_at}</code></div>
      <div>Expected SHA-256 <code>{doc.sha256}</code></div>
    </details>
  );
}

function Measure({ row }: { row: ExposureRow }) {
  return (
    <details className="ie-measure" data-measure={row.id}>
      <summary>
        <span className="ie-measure-name">
          <strong>{row.metric}</strong>
          <small>{row.unit}{row.non_gaap && " · Non-GAAP"}</small>
        </span>
        <span className="ie-cell"><small>Q3 2025</small>{row.prior?.display ?? "—"}</span>
        <span className="ie-cell"><small>Q3 2026</small>{row.current?.display ?? "—"}</span>
        <span className="ie-cell ie-delta"><small>Change</small>{changeText(row.delta)}</span>
        {row.problem && <span className="ie-problem">{row.problem}</span>}
      </summary>
      <div className="ie-expanded">
        <div>
          <p className="kicker">What could challenge the claim?</p>
          <p>{questions[row.id]}</p>
          {row.candidates.length > 0 && <p>Candidate records <code>{row.candidates.join(", ")}</code></p>}
        </div>
        {[row.prior, row.current].map(cell => cell && (
          <div key={cell.id}>
            <p className="kicker">{cell.period.label} · File page {cell.page}</p>
            <p>{cell.location} · {cell.printed_page}</p>
            <p><b>{cell.row}</b> · {cell.column}</p>
            <code>{cell.id}</code>
          </div>
        ))}
      </div>
    </details>
  );
}

function Evidence({ report }: { report: Exposure }) {
  const refinery = report.company === "valero";
  return (
    <>
      <header className="ie-intro">
        <div>
          <p className="kicker">Company exposure · Q3 2026</p>
          <h1>{report.name}</h1>
          <p>{refinery ? "Did refining margins and throughput move together? How did segment income change?"
            : "Did copper sales keep pace with production? How did consolidated income change?"}</p>
        </div>
        <aside>
          <p className="kicker">{refinery ? "U.S. distillates → Refining" : "Copper → Mining & sales"}</p>
          {refinery ? <>
            <p>A U.S. stock draw can reflect exports, demand or lower refinery output. Valero reports all regions.
              Check how many days of a given week fall in July–September. No specific week is linked here.</p>
            <Link to="/fuels/balance">U.S. fuel balance</Link>{" · "}
            <Link to="/events/mechanisms/distillate">Distillate mechanism</Link>
          </> : <>
            <p>A copper market move can reach sales through contract pricing. Shipment dates can differ from pricing dates.
              FCX reports across mines, countries and metals.</p>
            <Link to="/copper">Copper</Link>
          </>}
        </aside>
      </header>

      <section className="ie-section" aria-labelledby="ie-results">
        <div className="ie-head">
          <h2 id="ie-results">Results release</h2>
          <Source doc={report.release} label="Release source" />
        </div>
        <p className="ie-note">
          {refinery ? "All refining regions" : "Consolidated operations"} · July–September in both years.
          The 2026 release supplies both columns. The 2025 figures here establish a retrospective comparison only.
        </p>
        <div className="ie-rows">
          {report.rows.map(row => <Measure key={row.id} row={row} />)}
        </div>
        <p className="ie-note">Change subtracts the 2025 figure from the 2026 figure in the same unit.
          Open a row for its source cells and alternative explanations.</p>
      </section>

      <section className="ie-section" aria-labelledby="ie-filing">
        <div className="ie-head">
          <h2 id="ie-filing">What the company said later</h2>
          <Source doc={report.filing} label="10-Q source" />
        </div>
        {report.filing.state !== "verified" ? (
          <p className="ie-problem">The retained quarterly filing could not be verified. Its commentary is withheld.</p>
        ) : <>
          <p className="ie-note">{refinery
            ? "Valero discusses several contributions to refining margin. Its estimates cannot isolate the effect of a U.S. inventory week."
            : "FCX discusses pricing, processing and costs. Its outlook for Indonesia covers one operation and does not establish the reason for a consolidated change."}
            {" "}The comparison uses the original release figures only.</p>
          <div className="ie-passages">
            {report.passages.map(p => (
              <div key={p.id}>
                <h3>{p.title}</h3>
                {p.quote ? <>
                  <blockquote>“{p.quote}”</blockquote>
                  <details>
                    <summary>10-Q · p. {p.printed_page}</summary>
                    <p>{p.location} · File page {p.page}</p>
                    <code>{p.id}</code>
                  </details>
                </> : <p className="ie-problem">The filing passage could not be verified.</p>}
              </div>
            ))}
          </div>
        </>}
      </section>
      <footer className="ie-foot">
        <Link to={refinery ? "/companies/valero#numbers:q" : "/companies/fcx#numbers:quarter"}>
          {refinery ? "Explore Valero’s margin reconciliation" : "Explore FCX’s production and sales gap"} →
        </Link>
        <span>Read-only · No research score or causal assessment</span>
      </footer>
    </>
  );
}

function Report({ issuer }: { issuer: Issuer }) {
  const [result, retry] = useLoad(signal => fetchExposure(issuer, signal), "issuer-" + issuer);
  useEffect(() => {
    document.title = (issuer === "valero" ? "Valero" : "FCX") + " · Company exposure · Second Order";
  }, [issuer]);
  if (result.state === "loading") return <p role="status">Checking the retained release and quarterly filing…</p>;
  if (result.state !== "ready") return (
    <section role="alert" className="state-panel">
      <p>{result.message}</p>
      <button type="button" className="button" onClick={retry}>Try again</button>
    </section>
  );
  return <Evidence report={result.data} />;
}

export function IssuerEnginePage() {
  const { search } = useLocation();
  const id = new URLSearchParams(search).get("company") ?? "valero";
  return (
    <article className="ie-page">
      <nav aria-label="Company exposure" className="ie-nav">
        <Link to="/companies">← Companies</Link>
        <Link to="/companies/exposure?company=valero" aria-current={id === "valero" ? "page" : undefined}>Valero</Link>
        <Link to="/companies/exposure?company=fcx" aria-current={id === "fcx" ? "page" : undefined}>FCX</Link>
      </nav>
      {id === "valero" || id === "fcx" ? <Report key={id} issuer={id} />
        : <p role="alert">No exposure comparison is available for this company. Choose Valero or FCX above.</p>}
    </article>
  );
}
