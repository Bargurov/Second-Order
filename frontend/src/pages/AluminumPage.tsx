import { useEffect, useMemo, useRef, useState } from "react";
import { useLoad } from "../api";
import { fetchAluminum, type AluminumView, type DetailId } from "../aluminum";
import { PARTS, stageGeometry } from "../aluminumFigure";
import { partNumbers, statusLine } from "../aluminumPage";
import { AluminumCase } from "../components/AluminumCase";
import { AluminumDemand } from "../components/AluminumDemand";
import { AluminumDetail } from "../components/AluminumDetail";
import { MetalDialog } from "../components/MetalDialog";
import { AluminumFigure, AluminumStage } from "../components/AluminumFigure";
import { LowerFolds } from "../components/AluminumUses";
import { Skeleton } from "../components/Chrome";
import { Link } from "../router";
import { safeDecode } from "../routes";
import "../library.css";
import "../metals.css";
import "../demand.css";
import "../aluminum.css";

/** Sectors, then Metals, then this page: the page is reached from Metals and has no item of its own in the bar. */
function Crumbs() {
  return (
    <nav className="library-crumbs crumb-trail al-crumbs" aria-label="Breadcrumb" data-crumbs="aluminum">
      <ol>
        <li><Link to="/sectors"><span aria-hidden="true">← </span>Sectors</Link></li>
        <li><Link to="/metals">Metals</Link></li>
        <li><span aria-current="page">Aluminum</span></li>
      </ol>
    </nav>
  );
}

/**
 * The aluminium page (/metals/aluminum, admin build only): from bauxite to metal in one engraved figure drawn to USGS's
 * rule of thumb, with electricity marked at the smelter; one dialog for the part chosen; the Century case; "What
 * drives demand" (#demand); and the folds below. The local API verifies every retained file on each read and withholds
 * what rests on one that fails; the reader (aluminum.ts) recomputes every calculation before anything is shown. Every
 * word comes from the package's page file and every figure from a record, so the page computes and writes nothing
 * itself.
 */
export function AluminumPage() {
  const [loaded, retry] = useLoad(fetchAluminum, "aluminum");
  useEffect(() => { document.title = "Aluminum · Metals · Second Order"; }, []);
  if (loaded.state === "loading") return <Skeleton />;
  if (loaded.state !== "ready") {
    return (
      <article className="library-case al-page" data-aluminum="">
        <Crumbs />
        <section className="state-panel" role="alert" data-state={loaded.state}>
          <p>{loaded.state === "not-prepared" ? "The aluminum page is not prepared on this machine" : "The aluminum page could not be read"}: {loaded.message}</p>
          <button type="button" className="button" onClick={retry}>Try again</button>
        </section>
      </article>
    );
  }
  return <Aluminum view={loaded.data} />;
}

/** Reached at an address with a hash (/metals/aluminum#demand), whether by a link in the app, which changes the address
 * without a page load and then scrolls to the top, or by loading it: land on the part the hash names once the loaded
 * page is shown, as Fuels does. Once; a malformed hash names nothing. */
function useHashArrival(): void {
  useEffect(() => {
    const id = safeDecode(window.location.hash.slice(1));
    if (id) document.getElementById(id)?.scrollIntoView();
  }, []);
}

function Aluminum({ view }: { view: AluminumView }) {
  const page = view.page;
  const geometry = useMemo(() => stageGeometry(partNumbers(view)), [view]);
  const [open, setOpen] = useState<DetailId | null>(null);
  const caseHeading = useRef<HTMLHeadingElement>(null);
  const detail = page.details.find(item => item.id === open);
  const part = PARTS.find(id => id === open);
  useHashArrival();
  const partial = view.verified.sources !== view.verified.of;

  return (
    <article className="library-case al-page" data-aluminum="">
      <Crumbs />
      <header className="library-case-header al-header" aria-labelledby="al-title">
        <p className="kicker">{page.header.kicker}</p>
        <h1 id="al-title">{page.header.title}</h1>
        <p className="al-lead">{page.header.lead}</p>
        <p className="al-status" data-verified={partial ? "partial" : "all"}>{statusLine(view)}</p>
      </header>
      <AluminumFigure page={page.figure} geometry={geometry} onChoose={setOpen}
                      onCase={() => caseHeading.current?.focus()} />
      {detail && (
        <MetalDialog title={detail.title} onClose={() => setOpen(null)}>
          {part && <AluminumStage page={page.figure} geometry={geometry} part={part} />}
          <AluminumDetail view={view} detail={detail} />
        </MetalDialog>
      )}
      <AluminumCase view={view} geometry={geometry} headingRef={caseHeading} />
      <AluminumDemand view={view} />
      <LowerFolds view={view} />
    </article>
  );
}
