import { useEffect, useState, useRef } from "react";
import { useLoad } from "../api";
import { Link } from "../router";
import { loadGraph } from "../mechanismGraph";
import { HORMUZ, labels, matching, neighbours, type Diagram, type Line, type Citation } from "../mechanismLayout";
import "../mechanismGraph.css";

function Evidence({items}:{items:Citation[]}) {
  return items.map((c,i)=><div key={i} className="mg-cite">
    <b>{c.publisher}{c.date && " · "+c.date}</b>
    <p>{c.says}</p>
    {c.scope && <p>{c.scope}</p>}
    {c.url ? <a href={c.url} target="_blank" rel="noreferrer">{c.title} ↗</a>:c.title}
    {c.locator && <p>{c.locator}</p>}
  </div>);
}

function Explore({graph:g}:{graph:Diagram}) {
  const [center,focus]=useState(g.root);
  const [chosen,select]=useState("");
  const [query,search]=useState("");
  const [filter,limit]=useState("");
  const root=useRef<HTMLDivElement>(null);
  const panel=useRef<HTMLElement>(null);
  const {incoming,outgoing}=neighbours(g,center);
  const node=g.nodes.find(n=>n.id===center)!;
  const line=g.edges.find(e=>e.id===chosen);
  const label=(id:string)=>g.nodes.find(n=>n.id===id)!.label;
  const results=matching(g,query,filter);
  function go(id:string) {
    focus(id); select("");
    root.current?.focus({preventScroll:true});
    root.current?.scrollIntoView({block:"nearest"});
  }
  function inspect(e:Line) {
    if (e.from!==center && e.to!==center) focus(e.from);
    select(e.id);
    requestAnimationFrame(()=>{panel.current?.focus({preventScroll:true});panel.current?.scrollIntoView({block:"nearest"});});
  }
  function side(lines:Line[],left:boolean) {
    return <div className="mg-side">
      <div className="mg-label">{left ? "Incoming" : "Outgoing"} · {lines.length}</div>
      {!lines.length && <p>No {left?"incoming":"outgoing"} lines recorded.</p>}
      {lines.map(e=>{
        const id=left?e.from:e.to;
        return <div key={e.id} className="mg-branch" data-kind={e.state}>
          <button aria-pressed={e.id===chosen} data-edge={e.id} onClick={()=>inspect(e)}>
            <small>{labels[e.state]} {left?"→ focus":"→"}</small>
            <strong>{label(id)}</strong>
            {e.state==="context" && e.id.startsWith("reported-") && <span>{e.label}</span>}
          </button>
          <button title={"Focus on "+label(id)} aria-label={"Focus on "+label(id)} onClick={()=>go(id)}>◎</button>
        </div>;
      })}
    </div>;
  }
  function curves(edges:Line[],left:boolean) {
    return <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      {edges.map((e,i)=>{
        const y=100*(i+.5)/edges.length;
        const a=left ? y:50,b=left ? 50:y;
        return <path key={e.id} d={"M0 "+a+" C55 "+a+" 45 "+b+" 100 "+b} data-kind={e.state}
          vectorEffect="non-scaling-stroke" strokeWidth={chosen===e.id?3:1.5}/>;
      })}
    </svg>;
  }
  return <>
    <div className="mg-tools">
      <label>Focus on <select value={center} onChange={e=>go(e.target.value)}>
        {g.nodes.map(n=><option key={n.id} value={n.id}>{n.label}</option>)}
      </select></label>
      <button onClick={()=>go(g.root)}>Reset focus</button>
    </div>
    <p className="mg-guide">Select a line to inspect its evidence. Use ◎ to follow a connection.</p>
    <div ref={root} tabIndex={-1} className="mg-map" aria-label="Direct connections">
      {side(incoming,true)}
      {curves(incoming,true)}
      <button className="mg-center" onClick={()=>select("")}><small>In focus</small>{node.label}
        <span>{incoming.length} in · {outgoing.length} out</span></button>
      {curves(outgoing,false)}
      {side(outgoing,false)}
    </div>
    <section ref={panel} tabIndex={-1} className="mg-reader" aria-live="polite" data-kind={line?.state}>
      {line ? <>
        <div><small>{labels[line.state]}</small><h2>{label(line.from)} → {label(line.to)}</h2>
          <button onClick={()=>go(line.from===center?line.to:line.from)}>Follow this line ◎</button></div>
        <div><p className="mg-lead">{line.text}</p>
          {line.detail.map((t,i)=><p key={i}>{t}</p>)}
          {line.state==="hypothesis" && <b>Any evidence below is background. The link remains a hypothesis.</b>}
          <Evidence items={line.evidence}/>
          {line.pin && <p className="mg-pin">{line.pin}</p>}
          {line.path && <Link to={line.path}>Open the underlying record →</Link>}
        </div>
      </> : <>
        <div><small>In focus</small><h2>{node.label}</h2></div>
        <div>{node.notes.length ? node.notes.map((n,i)=><div key={i}><p>{n.text}</p><Evidence items={n.evidence}/></div>)
          : <p>Each line has its own status. Following several lines does not establish an overall effect.</p>}</div>
      </>}
    </section>
    <details className="mg-index"><summary>All connections · {g.edges.length}</summary>
      <div className="mg-tools">
        <label>Find a connection <input type="search" value={query} onChange={e=>search(e.target.value)}/></label>
        <label>Status <select value={filter} onChange={e=>limit(e.target.value)}><option value="">All</option>
          {Object.entries(labels).filter(([k])=>g.edges.some(e=>e.state===k)).map(([k,v])=>
            <option key={k} value={k}>{v}</option>)}</select></label>
      </div>
      {!results.length && <p>No connections match these filters.</p>}
      {results.map(e=><button key={e.id} onClick={()=>inspect(e)} data-kind={e.state}>
        <small>{labels[e.state]}</small>{label(e.from)} → {label(e.to)}</button>)}
    </details>
    {g.cards.length>0 && <h2>Card decisions</h2>}
    {g.cards.map(c=><details key={c.title}><summary>{c.title} · {c.decision}</summary>
      <p>{c.claim}</p><p><b>What would challenge this</b> · {c.test}</p>
      <p>Checking a card does not approve the map or confirm a hypothesis.</p>
      <Link to={"/link-cards/"+HORMUZ}>Read the source cards →</Link></details>)}
    <h2>Limits</h2>
    {g.caveats.map((c,i)=><p key={i}>{c}</p>)}
  </>;
}

export function MechanismGraphPage({anchor}:{anchor:string}) {
  const [view,retry]=useLoad(signal=>loadGraph(anchor,signal),anchor);
  useEffect(()=>{document.title="Mechanisms · Second Order";},[]);
  return <article className="mg-page">
    <nav aria-label="Mechanism maps"><Link to="/events/chains">← Chains</Link>
      <Link to={"/events/mechanisms/"+HORMUZ}>Hormuz</Link>
      <Link to="/events/mechanisms/distillate">Distillate and Valero</Link></nav>
    <div className="mg-label">Economic mechanisms · AI-drawn · Mapping not reviewed · Excluded from scoring</div>
    {view.state==="loading" ? <p role="status">Reading local evidence…</p>:view.state!=="ready" ?
      <div role="alert"><p>{view.message}</p><button onClick={retry}>Read again</button></div>:<>
        <h1>{view.data.title}</h1>
        <p>{view.data.summary}</p>
        {view.data.notices.map((n,i)=><p key={i} role="status">{n}</p>)}
        <Explore graph={view.data}/>
      </>}
  </article>;
}
