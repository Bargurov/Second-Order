import { lazy, Suspense, useEffect, type ComponentType } from "react";
import { fetchIndex, useLoad } from "./api";
import { Page, TopBar } from "./components/Chrome";
import { AnalysesPage } from "./pages/AnalysesPage";
import { AnalyzePage } from "./pages/AnalyzePage";
import { AssessmentPage } from "./pages/AssessmentPage";
import { DossierPage } from "./pages/DossierPage";
import { EventOverviewPage } from "./pages/EventOverviewPage";
import { HomePage } from "./pages/HomePage";
import { HypothesesPage } from "./pages/HypothesesPage";
import { HypothesisPage } from "./pages/HypothesisPage";
import { LibraryCasePage } from "./pages/LibraryCasePage";
import { LibraryPage } from "./pages/LibraryPage";
import { LifecycleDossierPage } from "./pages/LifecycleDossierPage";
import { EventContextPage, MarketContextListPage } from "./pages/MarketContextPage";
import { MethodPage } from "./pages/MethodPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { CompaniesPage } from "./pages/CompaniesPage";
import { SectorsPage } from "./pages/SectorsPage";
import { TrackerPage } from "./pages/TrackerPage";
import { navigate, useLocation } from "./router";
import { forwardedDraft, forwardedEvents, matchRoute } from "./routes";

/** A page loaded on its first visit, kept out of the main bundle; a chunk that cannot be loaded (for example after a
 * rebuild while the page was open) says so instead of leaving the page blank. */
function deferred<P extends object>(load: () => Promise<ComponentType<P>>) {
  return lazy(() => load().then((page) => ({ default: page }), () => ({
    default: (() => <p role="alert">This page could not be loaded. Reload to try again.</p>) as ComponentType<P>,
  })));
}

const FindingsPage = deferred(() => import("./pages/FindingsPage").then((module) => module.FindingsPage));
const FindingsOccasionPage = deferred(() => import("./pages/FindingsOccasionPage")
  .then((module) => module.FindingsOccasionPage));
const G17TablesPage = deferred(() => import("./pages/G17TablesPage").then((module) => module.G17TablesPage));
const HistoricalCasePage = deferred(() => import("./pages/HistoricalCasePage")
  .then((module) => module.HistoricalCasePage));
const SnapshotPage = deferred(() => import("./pages/SnapshotPage").then((module) => module.SnapshotPage));
const PolicyResearchPage = deferred(() => import("./pages/PolicyResearchPage")
  .then((module) => module.PolicyResearchPage));
const ResearchAnalysisPage = deferred(() => import("./pages/ResearchAnalysisPage")
  .then((module) => module.ResearchAnalysisPage));
const ThesisPage = deferred(() => import("./pages/ThesisPage").then((module) => module.ThesisPage));
const CopperToolsPage = deferred(() => import("./pages/CopperToolsPage").then((module) => module.CopperToolsPage));
const EventChainsPage = deferred(() => import("./pages/EventChainsPage")
  .then((module) => module.EventChainsPage));
const DecisionSheetPage = deferred(() => import("./pages/DecisionSheetPage")
  .then((module) => module.DecisionSheetPage));
const PhysicalBalancePage = deferred(() => import("./pages/PhysicalBalancePage").then((module) => module.PhysicalBalancePage));
const IsraelAnaloguesPage = deferred(() => import("./pages/IsraelAnaloguesPage").then((module) => module.IsraelAnaloguesPage));
const IssuerEnginePage = deferred(() => import("./pages/IssuerEnginePage").then((module) => module.IssuerEnginePage));
const MechanismGraphPage = deferred(() => import("./pages/MechanismGraphPage").then((module) => module.MechanismGraphPage));
const ChainsPage = deferred(() => import("./pages/ChainsPage").then((module) => module.ChainsPage));
const ChainPage = deferred(() => import("./pages/ChainPage").then((module) => module.ChainPage));
const CopperDeskPage = deferred(() => import("./pages/CopperDeskPage").then((module) => module.CopperDeskPage));
const ComparisonPage = deferred(() => import("./pages/ComparisonPage").then((module) => module.ComparisonPage));
const MetalsPage = deferred(() => import("./pages/MetalsPage").then((module) => module.MetalsPage));
const ManualEventPage = deferred(() => import("./pages/ManualEventPage").then((module) => module.ManualEventPage));
const AluminumPage = deferred(() => import("./pages/AluminumPage").then((module) => module.AluminumPage));
const FuelsPage = deferred(() => import("./pages/FuelsPage").then((module) => module.FuelsPage));
const AnaloguesPage = deferred(() => import("./pages/AnaloguesPage").then((module) => module.AnaloguesPage));
const CompanyPage = deferred(() => import("./pages/CompanyPage").then((module) => module.CompanyPage));
const RoundPage = deferred(() => import("./pages/RoundPage").then((module) => module.RoundPage));
const RecordPage = deferred(() => import("./pages/RecordPage").then((module) => module.RecordPage));
const IsraelPage = deferred(() => import("./pages/IsraelPage").then((module) => module.default));
const DataHubPage = deferred(() => import("./pages/DataHubPage").then((module) => module.default));
const DataSeriesPage = deferred(() => import("./pages/DataSeriesPage").then((module) => module.default));
const LinkCardReviewPage = deferred(() => import("./pages/LinkCardReviewPage")
  .then((module) => module.LinkCardReviewPage));
const loadingPage = <p role="status">Loading the page…</p>;

export function App() {
  const { pathname, search } = useLocation();
  const [index, retryIndex] = useLoad(fetchIndex, "index");
  const route = matchRoute(pathname, search);
  // An old draft address, on the home or on the old Events page, goes to Analyze an event with the same query; the old
  // Events page goes to the home with its query and hash. Either replaces the address, adding no history entry.
  const forwarded = route.page === "home" || route.page === "events"
    ? forwardedDraft(search) ?? forwardedEvents(pathname, search, window.location.hash) : null;
  useEffect(() => {
    if (forwarded !== null) navigate(forwarded, { replace: true });
  }, [forwarded]);

  let content;
  if (route.page === "home") {
    content = forwarded === null ? <HomePage /> : null;
  } else if (route.page === "events") {
    content = null;
  } else if (route.page === "events-analyze") {
    content = <AnalyzePage search={search} />;
  } else if (route.page === "mechanism") {
    content = <Suspense fallback={loadingPage}><MechanismGraphPage key={route.anchor} anchor={route.anchor} /></Suspense>;
  } else if (route.page === "physical-balance") {
    content = <Suspense fallback={loadingPage}><PhysicalBalancePage /></Suspense>;
  } else if (route.page === "issuer-engine") {
    content = <Suspense fallback={loadingPage}><IssuerEnginePage key={search} /></Suspense>;
  } else if (route.page === "israel-analogues") {
    content = <Suspense fallback={loadingPage}><IsraelAnaloguesPage key={search} /></Suspense>;
  } else if (route.page === "chains") {
    content = <Suspense fallback={loadingPage}><ChainsPage /></Suspense>;
  } else if (route.page === "chain") {
    content = <Suspense fallback={loadingPage}><ChainPage key={route.id} id={route.id} /></Suspense>;
  } else if (route.page === "manual-event") {
    content = <Suspense fallback={loadingPage}><ManualEventPage key={`${route.id}${search}`} id={route.id}
                                                                search={search} /></Suspense>;
  } else if (route.page === "sectors") {
    content = <SectorsPage />;
  } else if (route.page === "tracker") {
    content = <TrackerPage index={index} onRetry={retryIndex} />;
  } else if (route.page === "method") {
    content = <MethodPage index={index} />;
  } else if (route.page === "dossier") {
    content = <DossierPage key={route.id} id={route.id} search={search} index={index} />;
  } else if (route.page === "library") {
    content = <LibraryPage search={search} />;
  } else if (route.page === "library-case") {
    content = <LibraryCasePage key={route.id} id={route.id} />;
  } else if (route.page === "historical-case") {
    content = <Suspense fallback={loadingPage}><HistoricalCasePage key={route.id} id={route.id} /></Suspense>;
  } else if (route.page === "research") {
    content = <Suspense fallback={loadingPage}><PolicyResearchPage key={route.id} id={route.id} /></Suspense>;
  } else if (route.page === "bis-snapshot") {
    content = <Suspense fallback={loadingPage}><SnapshotPage /></Suspense>;
  } else if (route.page === "analyses") {
    content = <AnalysesPage search={search} />;
  } else if (route.page === "market-context") {
    content = <MarketContextListPage />;
  } else if (route.page === "market-context-event") {
    content = <EventContextPage key={`${route.kind}:${route.id}`} kind={route.kind} id={route.id} />;
  } else if (route.page === "hypotheses") {
    content = <HypothesesPage />;
  } else if (route.page === "hypothesis") {
    content = <HypothesisPage key={route.id} id={route.id} />;
  } else if (route.page === "hypothesis-assessment") {
    content = <AssessmentPage key={`${route.id}:${route.evaluationId}`} id={route.id} evaluationId={route.evaluationId} />;
  } else if (route.page === "hypothesis-dossier") {
    content = <LifecycleDossierPage key={`${route.id}:${route.evaluationId}`} id={route.id}
                                    evaluationId={route.evaluationId} search={search} />;
  } else if (route.page === "findings") {
    content = <Suspense fallback={loadingPage}><FindingsPage /></Suspense>;
  } else if (route.page === "findings-g17") {
    content = <Suspense fallback={loadingPage}><G17TablesPage /></Suspense>;
  } else if (route.page === "findings-occasion") {
    content = <Suspense fallback={loadingPage}><FindingsOccasionPage key={route.day} day={route.day} /></Suspense>;
  } else if (route.page === "event-overview") {
    content = <EventOverviewPage key={`${route.kind}:${route.id}`} kind={route.kind} id={route.id} />;
  } else if (route.page === "research-analysis") {
    content = <Suspense fallback={loadingPage}><ResearchAnalysisPage key={route.captureId}
                                                                    captureId={route.captureId} /></Suspense>;
  } else if (route.page === "thesis") {
    content = <Suspense fallback={loadingPage}><ThesisPage key={`${route.id}:${route.version ?? "latest"}`}
                                                            id={route.id} version={route.version} /></Suspense>;
  } else if (route.page === "copper-tools") {
    content = <Suspense fallback={loadingPage}><CopperToolsPage /></Suspense>;
  } else if (route.page === "copper-events") {
    content = <Suspense fallback={loadingPage}><EventChainsPage /></Suspense>;
  } else if (route.page === "copper-decision") {
    content = <Suspense fallback={loadingPage}><DecisionSheetPage /></Suspense>;
  } else if (route.page === "copper-desk") {
    content = <Suspense fallback={loadingPage}><CopperDeskPage /></Suspense>;
  } else if (route.page === "copper-comparison") {
    content = <Suspense fallback={loadingPage}><ComparisonPage key={route.id} id={route.id} /></Suspense>;
  } else if (route.page === "metals") {
    content = <Suspense fallback={loadingPage}><MetalsPage /></Suspense>;
  } else if (route.page === "metals-aluminum") {
    content = <Suspense fallback={loadingPage}><AluminumPage /></Suspense>;
  } else if (route.page === "fuels") {
    content = <Suspense fallback={loadingPage}><FuelsPage /></Suspense>;
  } else if (route.page === "fuels-analogues") {
    content = <Suspense fallback={loadingPage}><AnaloguesPage key={route.week} week={route.week} /></Suspense>;
  } else if (route.page === "company") {
    content = <Suspense fallback={loadingPage}><CompanyPage key={route.id} id={route.id} /></Suspense>;
  } else if (route.page === "companies") {
    content = <CompaniesPage />;
  } else if (route.page === "round") {
    content = <Suspense fallback={loadingPage}><RoundPage key={route.id} id={route.id} /></Suspense>;
  } else if (route.page === "record") {
    content = <Suspense fallback={loadingPage}><RecordPage /></Suspense>;
  } else if (route.page === "israel") {
    content = <Suspense fallback={loadingPage}><IsraelPage /></Suspense>;
  } else if (route.page === "data") {
    content = <Suspense fallback={loadingPage}><DataHubPage /></Suspense>;
  } else if (route.page === "data-series") {
    content = <Suspense fallback={loadingPage}><DataSeriesPage key={`${route.hubId}${search}`} hubId={route.hubId}
                                                              search={search} /></Suspense>;
  } else if (route.page === "link-cards") {
    content = <Suspense fallback={loadingPage}><LinkCardReviewPage key={route.anchor} anchor={route.anchor}
                                                                    search={search} /></Suspense>;
  } else {
    const what = route.reason === "malformed"
      ? `The address ${pathname} contains an invalid percent-encoded sequence.`
      : `Nothing is served at ${pathname}.`;
    content = <NotFoundPage key={pathname} index={index} what={what} />;
  }

  return (
    <>
      <TopBar index={index} route={route} />
      <Page>{content}</Page>
      <footer className="site-footer">
        <p>
          Second Order · local research tool, not trading advice. Nothing is frozen, downloaded, evaluated or prepared automatically: each needs its own explicit approval.
        </p>
      </footer>
    </>
  );
}
