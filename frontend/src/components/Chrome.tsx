import type { ReactNode } from "react";
import type { Loaded } from "../api";
import { caseStatus, formatDay } from "../format";
import { Link } from "../router";
import { SECTIONS, sectionOf, type Route } from "../routes";
import type { DossierIndex } from "../types";

export function TopBar({ index, route }: { index: Loaded<DossierIndex>; route: Route }) {
  const dossiers = index.state === "ready" ? index.data.dossiers : [];
  const { section, item } = sectionOf(route);
  const current = SECTIONS.find((candidate) => candidate.id === section);
  const currentId = route.page === "dossier" ? route.id : undefined;
  return (
    <div className="topbar">
      <div className="topbar-primary">
        <Link to="/" className="wordmark">
          <span className="wordmark-name">Second Order</span>
          {current && <span className="wordmark-section">{current.label}</span>}
        </Link>
        <nav className="site-nav admin-sections" aria-label="Sections">
          {SECTIONS.map((entry) => (
            <Link key={entry.id} to={entry.path} className="site-link"
                  aria-current={entry.id === section ? "page" : undefined}>{entry.label}</Link>
          ))}
        </nav>
      </div>
      {current && current.items.length > 0 && (
        <nav className="site-subnav" aria-label={`${current.label} pages`}>
          {current.items.map((entry) => (
            <Link key={entry.label} to={entry.path} className="site-link"
                  aria-current={entry.path === item ? "page" : undefined}>{entry.label}</Link>
          ))}
        </nav>
      )}
      {item === "/tracker" && dossiers.length > 0 && (
        <nav className="case-nav" aria-label="Showcase cases">
          {dossiers.map((row, i) => {
            const status = caseStatus(row);
            return (
              <Link
                key={row.id}
                to={`/h/${row.id}`}
                className={`case-link${row.id === currentId ? " is-current" : ""}`}
                aria-current={row.id === currentId ? "page" : undefined}
              >
                <span className="case-number">{String(i + 1).padStart(2, "0")}</span>
                <span className="case-date">{formatDay(row.published_at)}</span>
                <span className={`case-verdict ${status.className}`}>{status.label}</span>
              </Link>
            );
          })}
        </nav>
      )}
    </div>
  );
}

export function Page({ children }: { children: ReactNode }) {
  return <main className="page">{children}</main>;
}

export function NotPrepared({ message }: { message: string }) {
  return (
    <section className="state-panel" role="status">
      <p className="kicker">Not prepared</p>
      <h1>The Dossiers have not been prepared yet</h1>
      <p>{message}</p>
      <pre><code>python -m second_order prepare</code></pre>
      <p className="muted">
        Preparation is the explicit step that evaluates the committed offline fixtures and, with <code>--db</code>,
        reads frozen cases and their stored evaluations from a store. This page only reads its output; it never
        evaluates, calls a model or fetches market data.
      </p>
    </section>
  );
}

export function LoadError({ message, onRetry, subject = "Dossier" }: {
  message: string;
  onRetry: () => void;
  subject?: string;
}) {
  return (
    <section className="state-panel" role="alert">
      <p className="kicker">Could not load</p>
      <h1>The {subject} could not be loaded</h1>
      <p>{message}</p>
      <button type="button" className="button" onClick={onRetry}>Try again</button>
    </section>
  );
}

export function CaseList({ index }: { index: Loaded<DossierIndex> }) {
  if (index.state !== "ready") return null;
  return (
    <ol className="case-list">
      {index.data.dossiers.map((row) => {
        const status = caseStatus(row);
        return (
          <li key={row.id}>
            <Link to={`/h/${row.id}`} className="case-card">
              <span className="case-card-meta">
                {formatDay(row.published_at)} · {row.label}
              </span>
              <span className="case-card-headline">{row.headline}</span>
              <span className={`verdict-chip ${status.className}`}>{status.label}</span>
            </Link>
          </li>
        );
      })}
    </ol>
  );
}

export function Skeleton() {
  return (
    <div className="skeleton" role="status" aria-label="Loading the Dossier">
      <div className="sk sk-stamp" />
      <div className="sk sk-title" />
      <div className="sk sk-title short" />
      <div className="sk-grid">
        <div className="sk sk-block" />
        <div className="sk sk-block" />
      </div>
      <div className="sk sk-wide" />
    </div>
  );
}
