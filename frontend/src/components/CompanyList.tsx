import type { CSSProperties } from "react";
import { COMPANIES, libraryMeta } from "../companies";
import { Link } from "../router";
import "../library.css";

/**
 * The case library's company research: one card per company page. The list is static and reads nothing, so the
 * library never loads a company's research; the page itself verifies its documents when it is opened. Only the
 * admin build has the library, and the page's data route is admin only, as every /api route.
 */
export function CompanyList({ style }: { style?: CSSProperties }) {
  return (
    <section id="companies" className="card policy-views reveal" style={style} aria-labelledby="companies-title"
             data-companies="">
      <div className="tracker-section-head">
        <h2 id="companies-title">Company research</h2>
        <span className="tracker-count">Two companies</span>
      </div>
      <p className="library-selection">
        Each page checks the saved company documents when it opens. No valuation or recommendation.
      </p>
      <ol className="policy-view-list">
        {COMPANIES.map((company) => (
          <li key={company.id} className="policy-view-entry" data-company-card={company.id}>
            <p className="library-entry-meta">
              <span className="library-category">Company</span>
              <span>{libraryMeta(company)}</span>
            </p>
            <Link to={company.path} className="library-entry-title">{company.name} ({company.short})</Link>
            <p className="library-entry-summary">{company.librarySummary}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
