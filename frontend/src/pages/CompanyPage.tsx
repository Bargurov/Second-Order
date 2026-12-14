import { FcxPage } from "../components/CompanyFcx";
import { ValeroPage } from "../components/CompanyValero";
import "../library.css";
import "../metals.css";
import "../copperTools.css";
import "../company.css";

/** Each company's page on the shared skeleton: FCX's copper page, Valero's refiner page. */
const PAGES: Record<string, () => JSX.Element> = { fcx: FcxPage, valero: ValeroPage };

/**
 * A company page (/companies/<id>), admin only, on the shared skeleton (components/CompanySkeleton.tsx): each company
 * gives its tabs, its crumbs, how its records read and its own blocks, and reads only its own reply. The route
 * (src/companies.ts) sends only a known company here.
 */
export function CompanyPage({ id }: { id: string }) {
  const Page = PAGES[id];
  return Page ? <Page /> : null;
}
