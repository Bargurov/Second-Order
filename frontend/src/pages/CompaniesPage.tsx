import { useEffect } from "react";
import { COMPANIES } from "../companies";
import { Link } from "../router";
import "../sectors.css";

/**
 * The company index (/companies): one card per company page (src/companies.ts), each with its name, kind, the question
 * its page answers and one link. Fixed words: nothing is read or fetched here; a page verifies its own documents when
 * it is opened.
 */
export function CompaniesPage() {
  useEffect(() => {
    document.title = "Companies · Second Order";
  }, []);
  return (
    <article className="sectors-page sx-page" aria-labelledby="sx-title" data-companies-index="">
      <header className="tracker-header sx-header">
        <p className="kicker">Sectors · Companies</p>
        <h1 id="sx-title">Company research</h1>
        <p className="sx-lead">Each company page is built from the company's own filings. Choose one to begin.</p>
      </header>
      <p><Link to="/companies/exposure">Compare company results and commodity exposure →</Link></p>
      <ul className="sx-grid" role="list">
        {COMPANIES.map((company) => (
          <li key={company.id} className="sx-card" data-company-card={company.id}>
            <h2 className="sx-name">{company.name} ({company.short})</h2>
            <p className="sx-line">{company.kind}. {company.question}</p>
            <Link to={company.path} className="sx-action">Open {company.short}</Link>
          </li>
        ))}
      </ul>
    </article>
  );
}
