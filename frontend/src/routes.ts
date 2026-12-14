// Pure route parsing. A malformed address is a Not Found page, never an exception.
import { COMPANIES } from "./companies.ts";
import { analoguesLocation } from "./analogues.ts";

export type Route =
  /** The Events home: the feed of everything published, with My tracking and the sources. */
  | { page: "home" }
  /** Forwards to the home (forwardedEvents). */
  | { page: "events" }
  /** Analyze an event and the saved drafts, apart from the Event Inbox: empty, from one entry, or with a draft open. */
  | { page: "events-analyze" }
  /** The general event chains: one list by domain. */
  | { page: "chains" }
  | { page: "mechanism"; anchor: "distillate" | "unctad-hormuz-2026-03-10" }
  | { page: "physical-balance" }
  | { page: "issuer-engine" }
  | { page: "israel-analogues" }
  /** One general event chain: its links, the owner's review and reading, and what changed since. */
  | { page: "chain"; id: string }
  /** One manual fuels event: its blocks read against what this machine holds, at its latest or a named version. */
  | { page: "manual-event"; id: string }
  | { page: "sectors" }
  | { page: "tracker" }
  | { page: "method" }
  | { page: "dossier"; id: string }
  | { page: "israel" }
  | { page: "library" }
  | { page: "library-case"; id: string }
  | { page: "historical-case"; id: string }
  | { page: "research"; id: string }
  | { page: "analyses" }
  | { page: "bis-snapshot" }
  | { page: "market-context" }
  | { page: "market-context-event"; kind: "inbox" | "capture"; id: string }
  | { page: "event-overview"; kind: "inbox" | "capture"; id: string }
  | { page: "research-analysis"; captureId: string }
  | { page: "hypotheses" }
  | { page: "hypothesis"; id: string }
  | { page: "hypothesis-assessment"; id: string; evaluationId: string }
  | { page: "hypothesis-dossier"; id: string; evaluationId: string }
  | { page: "findings" }
  | { page: "findings-occasion"; day: string }
  | { page: "findings-g17" }
  | { page: "thesis"; id: string; version: number | null }
  /** The copper tools: the coverage calculator and the producer comparison, beside the copper thesis. */
  | { page: "copper-tools" }
  /** The copper event chains: past events, the sources' own words, and the owner's review and reading. Admin only. */
  | { page: "copper-events" }
  | { page: "copper-decision" }
  /** The copper desk: the copper pages, the publication comparisons and the owner's research notes. Admin only. */
  | { page: "copper-desk" }
  /** One comparison of two retained publications, with the owner's notes on it. Admin only. */
  | { page: "copper-comparison"; id: string }
  /** The metals comparison: production, reserves and their concentration for the metals the reader picks. */
  | { page: "metals" }
  /** The aluminium page: the engraved stage figure, its details, the Century case and the uses. Admin only. */
  | { page: "metals-aluminum" }
  /** The fuels reference page: Brent spot, the NY Harbor 3-2-1 crack and their sources; personal and educational. */
  | { page: "fuels" }
  | { page: "fuels-analogues"; week: string | null }
  /** The company index: one card per company page; private, admin only. */
  | { page: "companies" }
  /** One company page (src/companies.ts): FCX or Valero; private, admin only. */
  | { page: "company"; id: string }
  /** One round of the EIA weekly expectation trial: its times, the owner's expectation and notes, the figure. */
  | { page: "round"; id: string }
  /** The call record: every expectation the owner saved, read-only, with the counts of the EIA rounds. */
  | { page: "record" }
  /** The owner's review of one report's link cards, one card at a time. Admin only; only the owner saves. */
  | { page: "link-cards"; anchor: string }
  /** The Data Hub: every figure the site holds, one row per series. Admin only; read-only. */
  | { page: "data" }
  /** One Data Hub series, by its hub id (family, colon, source id). */
  | { page: "data-series"; hubId: string }
  | { page: "not-found"; reason: "unknown" | "malformed" };

const DOSSIER_PATH = /^\/h\/([^/]+)\/?$/;
const LIBRARY_CASE_PATH = /^\/library\/([^/]+)\/?$/;
/** A historical case of Related Cases, listed in the case library apart from its release cases. */
const HISTORICAL_CASE_PATH = /^\/library\/historical\/([^/]+)\/?$/;
/** A research view: a retrospective comparison of selected retained publications, listed in the case library. */
const RESEARCH_PATH = /^\/library\/research\/([^/]+)\/?$/;
const CONTEXT_EVENT_PATH = /^\/market-context\/(inbox|capture)\/([^/]+)\/?$/;
const HYPOTHESIS_PATH = /^\/hypotheses\/([^/]+)\/?$/;
/** One recorded assessment of a frozen hypothesis, or its prepared Dossier (not the research Dossier at /h/:id). */
/** One dated occasion of the Treasury findings pilot. */
const OCCASION_PATH = /^\/findings\/(\d{4}-\d{2}-\d{2})\/?$/;
const RECORD_PATH = /^\/hypotheses\/([^/]+)\/(assessments|dossiers)\/([^/]+)\/?$/;
/** The private event overview; not the research Dossier at /h/:id. */
export const OVERVIEW_PATH = /^\/events\/(inbox|capture)\/([^/]+)\/?$/;
/** A saved event's evidence-first research analysis: its own request, result and review. */
const RESEARCH_ANALYSIS_PATH = /^\/events\/capture\/([^/]+)\/research\/?$/;
/** A committed thesis at its latest version, or at one named version (1 to 9999, ASCII digits, no leading zero). */
const THESIS_PATH = /^\/theses\/([^/]+)(?:\/versions\/([^/]+))?\/?$/;
const THESIS_VERSION = /^[1-9][0-9]{0,3}$/;
/** One publication comparison under the copper desk; its id is lower-case words joined by single hyphens. */
const COMPARISON_PATH = /^\/copper\/comparisons\/([^/]+)\/?$/;
const COMPARISON_ID = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
/** One manual fuels event (?version=N names a version), with or without a trailing slash like its sibling routes; its
 * id is lower-case letters, digits and hyphens. */
export const MANUAL_EVENT_PATH = /^\/events\/event\/([a-z0-9-]+)\/?$/;
/** One general event chain, matched before OVERVIEW_PATH; its id is lower-case words joined by single hyphens. */
const CHAIN_PATH = /^\/events\/chains\/([^/]+)\/?$/;
/** One round of the expectation trial, matched before OVERVIEW_PATH; its id names a series and a week ending. */
const ROUND_PATH = /^\/events\/watch\/([^/]+)\/?$/;
const ROUND_ID = /^eia-weekly:[A-Z0-9]+:\d{4}-\d{2}-\d{2}$/;
/** One Data Hub series, by its encoded hub id. */
const DATA_SERIES_PATH = /^\/data\/series\/([^/]+)\/?$/;
/** One report's link cards, named by the report's anchor id (lower-case words joined by single hyphens). */
const LINK_CARDS_PATH = /^\/link-cards\/([^/]+)\/?$/;

/** decodeURIComponent, except that invalid percent escapes or UTF-8 sequences return null. */
export function safeDecode(segment: string): string | null {
  try {
    return decodeURIComponent(segment);
  } catch (error) {
    if (error instanceof URIError) return null;
    throw error;
  }
}

export function matchRoute(pathname: string, search = ""): Route {
  if (pathname === "/") return { page: "home" };
  if (pathname === "/events" || pathname === "/events/") return { page: "events" };
  if (pathname === "/events/analyze" || pathname === "/events/analyze/") return { page: "events-analyze" };
  if (pathname === "/events/chains" || pathname === "/events/chains/") return { page: "chains" };
  const plain = pathname.replace(/\/$/, "");
  if (plain === "/fuels/balance") return { page: "physical-balance" };
  if (plain === "/companies/exposure") return { page: "issuer-engine" };
  if (plain === "/israel/analogues") return { page: "israel-analogues" };
  if (plain === "/events/mechanisms/distillate") return { page: "mechanism", anchor: "distillate" };
  if (plain === "/events/mechanisms/unctad-hormuz-2026-03-10") return { page: "mechanism", anchor: "unctad-hormuz-2026-03-10" };
  const chain = CHAIN_PATH.exec(pathname);
  if (chain) {
    const chainId = safeDecode(chain[1]);
    if (chainId === null) return { page: "not-found", reason: "malformed" };
    return COMPARISON_ID.test(chainId) ? { page: "chain", id: chainId } : { page: "not-found", reason: "unknown" };
  }
  const manual = MANUAL_EVENT_PATH.exec(pathname);
  if (manual) return { page: "manual-event", id: manual[1] };
  if (pathname === "/events/record" || pathname === "/events/record/") return { page: "record" };
  const round = ROUND_PATH.exec(pathname);
  if (round) {
    const roundId = safeDecode(round[1]);
    if (roundId === null) return { page: "not-found", reason: "malformed" };
    return ROUND_ID.test(roundId) ? { page: "round", id: roundId } : { page: "not-found", reason: "unknown" };
  }
  if (pathname === "/sectors" || pathname === "/sectors/") return { page: "sectors" };
  if (pathname === "/tracker" || pathname === "/tracker/") return { page: "tracker" };
  if (pathname === "/method" || pathname === "/method/") return { page: "method" };
  if (pathname === "/library" || pathname === "/library/") return { page: "library" };
  if (pathname === "/analyses" || pathname === "/analyses/") return { page: "analyses" };
  /** The retained BIS snapshot, browsed and imported into the Event Inbox; not a live feed. */
  if (pathname === "/inbox/bis-snapshot" || pathname === "/inbox/bis-snapshot/") return { page: "bis-snapshot" };
  if (pathname === "/market-context" || pathname === "/market-context/") return { page: "market-context" };
  if (pathname === "/fuels" || pathname === "/fuels/") return { page: "fuels" };
  const analogues = analoguesLocation(pathname, search);
  if (analogues === "not-found") return { page: "not-found", reason: "unknown" };
  if (analogues) return analogues;
  if (pathname === "/hypotheses" || pathname === "/hypotheses/") return { page: "hypotheses" };
  if (pathname === "/findings" || pathname === "/findings/") return { page: "findings" };
  if (pathname === "/findings/g17" || pathname === "/findings/g17/") return { page: "findings-g17" };
  const occasion = OCCASION_PATH.exec(pathname);
  if (occasion) return { page: "findings-occasion", day: occasion[1] };
  if (pathname === "/theses/copper/tools" || pathname === "/theses/copper/tools/") return { page: "copper-tools" };
  if (pathname === "/theses/copper/events" || pathname === "/theses/copper/events/") return { page: "copper-events" };
  if (pathname === "/theses/copper/decision" || pathname === "/theses/copper/decision/") return { page: "copper-decision" };
  if (pathname === "/copper" || pathname === "/copper/") return { page: "copper-desk" };
  const comparison = COMPARISON_PATH.exec(pathname);
  if (comparison) {
    const comparisonId = safeDecode(comparison[1]);
    if (comparisonId === null) return { page: "not-found", reason: "malformed" };
    return COMPARISON_ID.test(comparisonId) ? { page: "copper-comparison", id: comparisonId }
      : { page: "not-found", reason: "unknown" };
  }
  if (pathname === "/israel" || pathname === "/israel/") return { page: "israel" };
  if (pathname === "/data" || pathname === "/data/") return { page: "data" };
  const dataSeries = DATA_SERIES_PATH.exec(pathname);
  if (dataSeries) {
    const hubId = safeDecode(dataSeries[1]);
    return hubId === null ? { page: "not-found", reason: "malformed" } : { page: "data-series", hubId };
  }
  const linkCards = LINK_CARDS_PATH.exec(pathname);
  if (linkCards) {
    const anchor = safeDecode(linkCards[1]);
    if (anchor === null) return { page: "not-found", reason: "malformed" };
    return COMPARISON_ID.test(anchor) ? { page: "link-cards", anchor } : { page: "not-found", reason: "unknown" };
  }
  if (pathname === "/metals" || pathname === "/metals/") return { page: "metals" };
  if (pathname === "/metals/aluminum" || pathname === "/metals/aluminum/") return { page: "metals-aluminum" };
  if (pathname === "/companies" || pathname === "/companies/") return { page: "companies" };
  const company = COMPANIES.find((entry) => pathname === entry.path || pathname === `${entry.path}/`);
  if (company) return { page: "company", id: company.id };
  const thesis = THESIS_PATH.exec(pathname);
  if (thesis) {
    const thesisId = safeDecode(thesis[1]);
    const version = thesis[2] === undefined ? null : safeDecode(thesis[2]);
    if (thesisId === null || (thesis[2] !== undefined && (version === null || !THESIS_VERSION.test(version)))) {
      return { page: "not-found", reason: "malformed" };
    }
    return { page: "thesis", id: thesisId, version: version === null ? null : Number(version) };
  }
  const record = RECORD_PATH.exec(pathname);
  if (record) {
    const hypothesisId = safeDecode(record[1]);
    const evaluationId = safeDecode(record[3]);
    if (hypothesisId === null || evaluationId === null) return { page: "not-found", reason: "malformed" };
    return { page: record[2] === "assessments" ? "hypothesis-assessment" : "hypothesis-dossier", id: hypothesisId,
             evaluationId };
  }
  const frozen = HYPOTHESIS_PATH.exec(pathname);
  if (frozen) {
    const hypothesisId = safeDecode(frozen[1]);
    return hypothesisId === null ? { page: "not-found", reason: "malformed" } : { page: "hypothesis", id: hypothesisId };
  }
  const contextEvent = CONTEXT_EVENT_PATH.exec(pathname);
  if (contextEvent) {
    const eventId = safeDecode(contextEvent[2]);
    return eventId === null ? { page: "not-found", reason: "malformed" }
      : { page: "market-context-event", kind: contextEvent[1] as "inbox" | "capture", id: eventId };
  }
  const analysis = RESEARCH_ANALYSIS_PATH.exec(pathname);
  if (analysis) {
    const captureId = safeDecode(analysis[1]);
    return captureId === null ? { page: "not-found", reason: "malformed" } : { page: "research-analysis", captureId };
  }
  const overview = OVERVIEW_PATH.exec(pathname);
  if (overview) {
    const eventId = safeDecode(overview[2]);
    return eventId === null ? { page: "not-found", reason: "malformed" }
      : { page: "event-overview", kind: overview[1] as "inbox" | "capture", id: eventId };
  }
  const research = RESEARCH_PATH.exec(pathname)?.[1];
  if (research !== undefined) {
    const researchId = safeDecode(research);
    return researchId === null ? { page: "not-found", reason: "malformed" } : { page: "research", id: researchId };
  }
  const historical = HISTORICAL_CASE_PATH.exec(pathname)?.[1];
  if (historical !== undefined) {
    const caseId = safeDecode(historical);
    return caseId === null ? { page: "not-found", reason: "malformed" } : { page: "historical-case", id: caseId };
  }
  const caseSegment = LIBRARY_CASE_PATH.exec(pathname)?.[1];
  if (caseSegment !== undefined) {
    const caseId = safeDecode(caseSegment);
    return caseId === null ? { page: "not-found", reason: "malformed" } : { page: "library-case", id: caseId };
  }
  const segment = DOSSIER_PATH.exec(pathname)?.[1];
  if (segment === undefined) return { page: "not-found", reason: "unknown" };
  const id = safeDecode(segment);
  return id === null ? { page: "not-found", reason: "malformed" } : { page: "dossier", id };
}

/** The ?leg= selection; URLSearchParams never throws on malformed escapes. */
export function requestedLeg(search: string): string | null {
  return new URLSearchParams(search).get("leg");
}

export type SectionId = "events" | "sectors" | "hypotheses" | "library" | "israel" | "data";

/** The sections of the bar, each with the items of its second row. */
export const SECTIONS: readonly { id: SectionId; label: string; path: string;
  items: readonly { label: string; path: string }[] }[] = [
  { id: "events", label: "Events", path: "/", items: [
    { label: "Feed", path: "/" }, { label: "Analyze an event", path: "/events/analyze" },
    { label: "My analyses", path: "/analyses" },
    { label: "Chains", path: "/events/chains" }, { label: "Market context", path: "/market-context" }] },
  { id: "sectors", label: "Sectors", path: "/sectors", items: [
    { label: "Metals", path: "/metals" },
    { label: "Fuels", path: "/fuels" }, { label: "Companies", path: "/companies" }] },
  { id: "hypotheses", label: "Hypotheses", path: "/hypotheses", items: [
    { label: "Tracker", path: "/tracker" }, { label: "Journal and freeze", path: "/hypotheses" },
    { label: "Findings", path: "/findings" }, { label: "Method", path: "/method" }] },
  { id: "library", label: "Library", path: "/library", items: [{ label: "Case library", path: "/library" }] },
  { id: "israel", label: "Israel", path: "/israel", items: [{ label: "Overview", path: "/israel" }] },
  { id: "data", label: "Data", path: "/data", items: [{ label: "Overview", path: "/data" }] },
];

/**
 * The section a page belongs to and the item of its second row that is current. The copper pages have no item of
 * their own: they are reached from the Metals page, so Metals is current, and their crumbs read Metals › Copper.
 */
export function sectionOf(route: Route): { section: SectionId | null; item: string | null } {
  switch (route.page) {
    case "home": case "events": case "bis-snapshot": case "event-overview": case "manual-event": case "round":
    case "record":
      return { section: "events", item: "/" };
    case "events-analyze": return { section: "events", item: "/events/analyze" };
    case "mechanism":
    case "chains": case "chain": return { section: "events", item: "/events/chains" };
    case "analyses": case "research-analysis": return { section: "events", item: "/analyses" };
    case "market-context": case "market-context-event": return { section: "events", item: "/market-context" };
    case "link-cards": return { section: "events", item: null };
    case "sectors": return { section: "sectors", item: null };
    case "metals": case "metals-aluminum": return { section: "sectors", item: "/metals" };
    case "copper-desk": case "copper-comparison": case "copper-tools": case "copper-events":
    case "copper-decision":
      return { section: "sectors", item: "/metals" };
    case "thesis": return { section: "sectors", item: route.id === "copper" ? "/metals" : null };
    case "physical-balance":
    case "fuels": case "fuels-analogues": return { section: "sectors", item: "/fuels" };
    case "issuer-engine":
    case "companies": case "company": return { section: "sectors", item: "/companies" };
    case "tracker": case "dossier": return { section: "hypotheses", item: "/tracker" };
    case "hypotheses": case "hypothesis": case "hypothesis-assessment": case "hypothesis-dossier":
      return { section: "hypotheses", item: "/hypotheses" };
    case "findings": case "findings-occasion": case "findings-g17": return { section: "hypotheses", item: "/findings" };
    case "method": return { section: "hypotheses", item: "/method" };
    case "israel-analogues":
    case "israel": return { section: "israel", item: "/israel" };
    case "data": case "data-series": return { section: "data", item: "/data" };
    case "library": case "library-case": case "historical-case": case "research":
      return { section: "library", item: "/library" };
    default: return { section: null, item: null };
  }
}

/** Every builder of ?draft= starts here: the Analyze an event page. The old homes forward to it (forwardedDraft). */
export const DRAFT_BASE = "/events/analyze";

/** `/events` and `/events/` (the Events page the home replaced) go to the home with their query and hash, unless the
 * query holds ?draft=, which forwardedDraft sends to Analyze an event; any other address stays where it is. */
export function forwardedEvents(pathname: string, search: string, hash: string): string | null {
  return (pathname === "/events" || pathname === "/events/") && forwardedDraft(search) === null
    ? `/${search}${hash}` : null;
}

/** Whether the app is showing the Analyze an event page, which holds the form and the drafts. */
export const isAnalyzePath = (pathname: string): boolean => matchRoute(pathname).page === "events-analyze";

/** An old draft address (`/?draft=` or `/events?draft=`, the links the server builds among them) becomes the same query
 * on the Analyze an event page; an address without ?draft= stays where it is. */
export function forwardedDraft(search: string): string | null {
  return new URLSearchParams(search).has("draft") ? `${DRAFT_BASE}${search}` : null;
}

/** An Event Inbox entry id: its source key, a colon, then its key (a hash, or a snapshot record's key). */
const ENTRY_ID = /^[a-z0-9][a-z0-9-]*:[A-Za-z0-9._-]{1,128}$/;

/** Analyze an event, empty or filled from one Event Inbox entry (read again by its id, so a reload keeps it). */
export const analyzeHref = (entryId?: string): string =>
  entryId ? `${DRAFT_BASE}?inbox=${encodeURIComponent(entryId)}` : DRAFT_BASE;

/** The entry named by ?inbox=, or null when there is none or it is not an entry id. */
export function requestedEntry(search: string): string | null {
  const id = new URLSearchParams(search).get("inbox");
  return id !== null && ENTRY_ID.test(id) ? id : null;
}
