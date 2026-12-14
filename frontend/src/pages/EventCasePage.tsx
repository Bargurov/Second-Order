import { useEffect, useState } from "react";
import { useLoad, type Loaded } from "../api";
import { fetchManualEvent, eventHref, type ManualEventView, type MeasuredLine } from "../manualEvent";
import { memberTimes, observedWords, valueWords } from "../manualEventWords";
import { fetchEventFollowUp } from "../eventFollowUp";
import { caseQuery, compareEvidence, consistent, dossierPath, heldBy, memberReceipt, readable, receipts,
  sourceTest, trackingFor } from "../eventCase";
import { receiptTime } from "../dataHubReplay";
import { eventSourcePath } from "../hubLinks";
import { formatDay, formatUtc, shortHash } from "../format";
import { Link, navigate } from "../router";
import "../eventCase.css";

type Pair = { now: ManualEventView; old: ManualEventView | null; problem: string | null };

async function loadPair(id: string, search: string, signal: AbortSignal): Promise<Loaded<Pair>> {
  const query = caseQuery(search);
  if (!query) return { state: "missing", message: "Choose one event version and an earlier version to compare." };
  const selected = await fetchManualEvent(id, query.version, signal);
  if (selected.state !== "ready") return selected;
  const now = selected.data;
  const entry = now.versions[now.version - 1];
  if (now.published_on !== entry.published_on || now.reviewed_on !== entry.reviewed_on) {
    return { state: "missing", message: "The event dates disagree with its index." };
  }
  if (!query.from) return { state: "ready", data: { now, old: null, problem: null } };
  const earlier = await fetchManualEvent(id, query.from, signal);
  if (earlier.state !== "ready" || !consistent(now, earlier.data, query.from)) {
    return { state: "ready", data: { now, old: null,
      problem: "Version " + query.from + " could not be matched to this event history. Comparison withheld." } };
  }
  return { state: "ready", data: { now, old: earlier.data, problem: null } };
}

function Figure({ line, hidden, version }: { line: MeasuredLine | null; hidden: boolean; version: number }) {
  const href = line && readable(line) && eventSourcePath(line.series, line.snapshot, line.observed);
  return <div className="ec-figure">
    <span className="ec-tag">V{version}</span>
    {!line ? <p>{hidden ? "Excluded" : "No citation"}</p> : !readable(line)
      ? <p>Cannot verify this figure.</p>
      : <>
        <strong>{valueWords(line)}</strong>
        <span>{observedWords(line)}</span>
        {href && <Link to={href} data-case-snapshot={line.snapshot}>Data · {shortHash(line.snapshot, 8)}</Link>}
        <details><summary>Receipt</summary>
          <p>Retrieved <time>{line.retrieved_at}</time></p><code>{line.snapshot}</code>
        </details>
      </>}
  </div>;
}

function Reports({ result }: { result: ReturnType<typeof sourceTest> }) {
  return <section aria-labelledby="ec-reports">
    <h2 id="ec-reports">What the reports say</h2>
    <p className="ec-sub">A located passage shows who said it. It cannot establish the cause.</p>
    {result.reported.length === 0 && <p>No reported statements.</p>}
    {result.reported.map(({ status, period, found }, i) => <div className="ec-row" key={i} data-case-report={status}>
      <span className="ec-tag">{status}{found.length ? " · " + period : ""}</span>
      {found.map(({ quote, member }) => <div key={member.ref}>
        <blockquote>“{quote}”</blockquote>
        <details><summary>{member.title}</summary>
          <p>{memberTimes(member).published}</p>
          <p>Version received {memberReceipt(member) ?? "at an unknown time"}</p>
          <code>{member.content_sha256}</code>
        </details></div>)}
    </div>)}
    <h2>Possible explanations</h2>
    {result.explanations.length === 0 && <p>No explanation was recorded.</p>}
    {result.explanations.map(({ status, found, text }, i) => <div className="ec-row" key={i} data-case-explanation={status}>
      <span className="ec-tag">{status === "Hypothesis" ? "AI hypothesis · no attributed passage" : status}</span>
      {(status === "Attributed" || status === "Hypothesis") ? <p>{text}</p>
        : <p>Explanation withheld. {found.length} of its cited passages remain available.</p>}
      {found.length > 0 && <details><summary>See attribution ({found.length})</summary>
        {found.map(({ member, quote }, k) => <blockquote key={k}>“{quote}”<footer>{member.title}</footer></blockquote>)}
      </details>}
    </div>)}
  </section>;
}

function Follow({ view, at }: { view: ManualEventView; at: (stamp: string) => void }) {
  const [follow] = useLoad(s => fetchEventFollowUp(view.id, s), view.id);
  const records = follow.state === "ready" ? trackingFor(view, follow.data) : null;
  return <section data-case-tracking="">
    <h2>Your tracking now</h2>
    <p className="ec-sub">Only entries bound to the exact version shown here. Select a save to inspect the citations received by then.</p>
    {follow.state === "loading" ? <p role="status">Reading your entries…</p> : !records
      ? <p>Tracking could not be verified.</p> : !records.length ? <p>No entry on this version.</p>
      : records.map(last => <div className="ec-row" key={last.note_id}><p className="ec-tag">{last.record_kind === "closing" ? "Closing" : "Note"} · {formatUtc(last.saved_at)}</p>
        <p>{last.text}</p>
        {last.record_kind === "event_follow_note" && <>
          {last.question && <p><b>Question</b><br />{last.question}</p>}
          {last.expectation && <p><b>Expectation</b><br />{last.expectation}</p>}
          {last.check_by && <p>Check by {formatDay(last.check_by)}</p>}
        </>}
        {receiptTime(last.saved_at) && <button type="button" data-evidence-at-save="" onClick={() => at(last.saved_at)}>
          Check receipts at this save
        </button>}
      </div>)}
    <Link to={eventHref(view.id, view.version) + "#follow"}>Open follow-up →</Link>
    {view.version !== view.latest && <p className="ec-sub">New notes use the latest version.</p>}
  </section>;
}

function Worksheet({ now, old, problem }: Pair) {
  const [cut, setCut] = useState("");
  const [omit, setOmit] = useState("");
  const result = sourceTest(now, omit.startsWith("text:") ? omit.slice(5) : "", cut);
  const omitted = omit.startsWith("file:") ? omit.slice(5) : "";
  const rows = compareEvidence(now.measured, old?.measured ?? null, cut, omitted);
  const held = rows.filter(x => x.now && readable(x.now));
  const snapshots = new Set(now.measured.filter(x => readable(x) && heldBy(x.retrieved_at, cut)).map(x => x.snapshot));
  const changed = rows.filter(x => ["Corrected value", "Earlier observation", "New observation",
    "Added citation", "No longer cited"].includes(x.status));
  const ordered = [...changed, ...rows.filter(x => !changed.includes(x))];
  const simulation = !!cut || !!omit;
  const version = now.version;
  const path = eventHref(now.id, version);
  const stamps = receipts(now);
  const incomplete = rows.some(r => r.status === "Cannot compare");
  const distillate = held.find(r => r.id === "weekly:WDISTUS1")?.now;
  const comparison = old && ("V" + old.version + " → V" + version);
  return <article className="ec-page" data-case-version={version}>
    <header>
      <div className="ec-line"><Link to={path}>← Event · V{version}</Link><span>Event case · {formatDay(now.published_on)}</span></div>
      <h1>{now.title}</h1>
      <p className="ec-sub">{now.reviewed_on ? "Owner review dated " + formatDay(now.reviewed_on)
        : "AI draft · not reviewed by the owner"} · Excluded from research scores</p>
      <div className="ec-lead" aria-live="polite">
        <b>{comparison ?? "V" + version}</b>
        <span>{simulation ? "Evidence test" : !old ? "Selected evidence" : changed.length === 1 && !incomplete
          ? (changed[0].now?.label ?? changed[0].old?.label ?? changed[0].id) + " · " + changed[0].status
          : incomplete ? changed.length + " changes · partial comparison" : changed.length + " changes in cited figures or periods"}</span>
      </div>
      {problem && <p role="alert">{problem}</p>}
      <div className="ec-tools">
        <label>Event version<select data-case-select="" value={version} onChange={e => navigate(dossierPath(now.id, Number(e.target.value)))}>
          {now.versions.map(v => <option key={v.version} value={v.version}>V{v.version} · {formatDay(v.published_on)}</option>)}
        </select></label>
        {version > 1 && <label>Compare with<select data-case-from="" value={old?.version ?? ""}
          onChange={e => navigate(dossierPath(now.id, version, Number(e.target.value)))}>
          {!old && <option value="" disabled>Unavailable</option>}
          {now.versions.filter(v => v.version < version).map(v =>
            <option key={v.version} value={v.version}>V{v.version} · {formatDay(v.published_on)}</option>)}
        </select></label>}
        <a href="#ec-test">Test the evidence ↓</a>
        {now.id === "refinery-runs-and-distillate" && <Link to="/events/mechanisms/distillate">Explore the mechanism →</Link>}
      </div>
    </header>
    <div className="ec-body">
      <div>
        <section aria-labelledby="ec-numbers">
          <h2 id="ec-numbers">Cited measurements</h2>
          <p className="ec-sub">Observation dates appear under each figure. Open a receipt for the retrieval time.</p>
          {ordered.length === 0 && <p>No measurements cited.</p>}
          {ordered.map(r => <div className="ec-row" key={r.id} data-case-series={r.id}>
            <div className="ec-line"><h3>{r.now?.label ?? r.old?.label ?? r.id}</h3><span className="ec-tag">{r.status}</span></div>
            {r.ambiguous ? <p>Repeated citation. No unique pair.</p> : <div className="ec-pair">
              {old && <Figure line={r.old} version={old.version} hidden={r.hideOld} />}
              <Figure line={r.now} version={version} hidden={r.hideNow} />
            </div>}
            {r.status === "Corrected value" && r.now?.shown === r.old?.shown &&
              <p>Exact figures differ below the precision shown.</p>}
          </div>)}
        </section>
        {simulation ? <section>
          <h2>Passages remaining</h2>
          <p>Editorial explanations, gaps and personal notes are hidden during the test.</p>
          {result.reported.map((row, i) => <div key={i} className="ec-row" data-case-report={row.status}>
            <span className="ec-tag">Report {i + 1} · {row.status}</span>
            {row.found.map(x => <blockquote key={x.member.ref}>“{x.quote}”<footer>{x.member.title}</footer></blockquote>)}
          </div>)}
          {result.explanations.map((x, i) => <p key={i}>Explanation {i + 1} · {x.status} · {x.found.length} passages</p>)}
        </section> : <Reports result={result} />}
      </div>
      <aside>
        <section className="ec-test" id="ec-test" tabIndex={-1}>
          <h2>Test the evidence</h2>
          <p>Filter the citations of V{version} by local receipt, then try removing a document or snapshot. Nothing is saved.</p>
          <label>Received by<select data-case-cut="" value={cut} onChange={e => { setCut(e.target.value); setOmit(""); }}>
            <option value="">All receipts</option>
            {cut && !stamps.includes(cut) && <option value={cut}>Note · {cut}</option>}
            {stamps.map(t => <option value={t} key={t}>{t}</option>)}
          </select></label>
          <label>Set aside<select data-case-omit="" value={omit} onChange={e => setOmit(e.target.value)}>
            <option value="">Keep all sources</option>
            {result.sources.map(m => <option key={m.content_sha256} value={"text:" + m.content_sha256}>
              Report · {shortHash(m.content_sha256, 6)} · {m.title}</option>)}
            {[...snapshots].map(s => <option key={s} value={"file:" + s}>Snapshot · {shortHash(s, 8)} · {
              now.measured.filter(m => m.snapshot === s).map(m => m.series).join(", ")}</option>)}
          </select></label>
          <p role="status" data-case-result="">{held.length} of {rows.filter(r => r.now || r.hideNow || r.ambiguous).length} series · {
            result.reported.filter(r => r.status === "Located").length} of {result.reported.length} statements located</p>
          {simulation && <>
            {cut && <p className="ec-sub">Through {cut}, inclusive. Reconstructed from the receipts held today. A missing receipt is excluded.</p>}
            {omit && <p>{omitted ? rows.filter(r => r.hideNow && now.measured.some(m =>
              m.kind + ":" + m.series === r.id && m.snapshot === omitted)).length + " series set aside."
              : result.affected + " statements or explanations lose a citation."}</p>}
            <a href="#ec-numbers">See filtered figures ↑</a>{" "}
            <button type="button" onClick={() => { setCut(""); setOmit(""); }}>Reset evidence test</button>
          </>}
          <p className="ec-sub">Identical text counts once as a source. Distinct files can still share an origin. This tests cited records only.</p>
        </section>
        {!simulation && <>
          <section><h2>What remains open</h2>
            {!now.not_measured.length && <p>No measurement gap listed.</p>}
            {now.not_measured.map((gap, i) => <div key={i}><h3>{gap.what}</h3><p>{gap.why}</p></div>)}
          </section>
          <Follow view={now} at={stamp => {
            setCut(stamp);
            document.getElementById("ec-test")?.focus();
          }} />
          <section><h2>Related records</h2>
            {distillate && <>
              <Link to={"/fuels/analogues?week=" + distillate.observed}>Historical parallels · {formatDay(distillate.observed)} →</Link>
              <p className="ec-sub">Reconstructed from the history held today. This opens a separate report for the cited week.</p>
            </>}
            <Link to={now.chain.path}>Open mechanism chain →</Link>
            <p className="ec-sub">This event cites chain version {now.chain.version}. The linked page may have moved on.</p>
            {now.id === "refinery-runs-and-distillate" && now.chain.id === "eia-refinery-runs" && <>
              <Link to="/companies/valero">Valero filings →</Link>
              <p className="ec-sub">Refiner context only. These industry figures cannot establish an effect on Valero.</p>
            </>}
          </section>
        </>}
        <details><summary>Event signatures</summary>{[old, now].map(v => v && <p key={v.version}>V{v.version} · SHA-256<br />
          <code>{v.sha256}</code></p>)}</details>
      </aside>
    </div>
  </article>;
}

export function EventCasePage({ id, search }: { id: string; search: string }) {
  const [pair] = useLoad(signal => loadPair(id, search, signal), id + search);
  useEffect(() => { document.title = "Event case · Second Order"; }, []);
  if (pair.state === "ready") return <Worksheet {...pair.data} />;
  return <><Link className="ec-open" to="/">← Events</Link>
    {pair.state === "loading" ? <p role="status">Reading event evidence…</p> : <p role="alert" data-case-error="">{pair.message}</p>}</>;
}
