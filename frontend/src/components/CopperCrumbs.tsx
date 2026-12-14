import { Link } from "../router";

/**
 * The crumbs of every copper page: Metals › Copper, then the page's own name. The copper pages are reached from the
 * Metals page, so the trail starts there. On the desk itself Copper is the current page and ends the trail.
 */
export function CopperCrumbs({ page }: { page?: string }) {
  return (
    <nav className="library-crumbs crumb-trail" aria-label="Breadcrumb" data-crumbs="copper">
      <ol>
        <li><Link to="/metals">Metals</Link></li>
        <li>{page === undefined ? <span aria-current="page">Copper</span> : <Link to="/copper">Copper</Link>}</li>
        {page !== undefined && <li><span aria-current="page">{page}</span></li>}
      </ol>
    </nav>
  );
}
