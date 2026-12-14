// The company pages: the one list the /companies index, the library card and the routes read. A new company is one
// record here, its page and its reply. Fixed words: nothing is read or fetched here.

export type CompanyEntry = {
  id: string;
  name: string;
  short: string;
  path: string;
  /** The question the company's page answers, as its page states it. */
  question: string;
  /** The kind of company, for the cards. */
  kind: string;
  /** The last day the page's figures cover, for the library card's line. */
  figuresTo: string;
  /** The library card's one sentence: each company's own words (FCX's as before the second company). */
  librarySummary: string;
};

export const COMPANIES: readonly CompanyEntry[] = [
  { id: "fcx", name: "Freeport-McMoRan", short: "FCX", path: "/companies/fcx", kind: "Copper producer",
    question: "How does the copper price reach Freeport-McMoRan's cash flow, and what held its volumes back in 2026?",
    figuresTo: "30 Sep 2026",
    librarySummary: "How the copper price reaches Freeport-McMoRan's cash flow, and what held its volumes back in 2026." },
  { id: "valero", name: "Valero Energy", short: "VLO", path: "/companies/valero", kind: "Petroleum refiner",
    question: "What changed in Valero's refining margin, operating income and cash flow in 2026, and what did the "
      + "company say were the drivers of those changes?",
    figuresTo: "30 Sep 2026",
    librarySummary: "What changed in Valero's refining margin, operating income and cash flow in 2026, and what the "
      + "company said were the drivers of those changes." },
];

/** The library card's line: the kind of company and the last day its figures cover. */
export const libraryMeta = (company: CompanyEntry): string => `${company.kind} · figures to ${company.figuresTo}`;
