/** Keep adjacent lines separate, including reciprocal lines with different evidence. */
export const HORMUZ = "unctad-hormuz-2026-03-10";
export const labels = {
  supported:"Source backed", hypothesis:"Hypothesis", missing:"Evidence missing", anchor:"Event",
  context:"Context only", accounting:"Accounting",
};
export type Citation = { title:string; says:string; publisher:string; url?:string; locator?:string; date?:string;
  scope?:string; period?:string };
type Note = {text:string; evidence:Citation[]};
export type Vertex = {id:string; label:string; notes:Note[]};
export type Line = {id:string; from:string; to:string; label:string; state:keyof typeof labels;
  text:string; detail:string[]; evidence:Citation[]; pin?:string; path?:string};
export type Diagram = {title:string; summary:string; root:string; nodes:Vertex[]; edges:Line[];
  notices:string[]; caveats:string[]; cards:{title:string; decision:string; test:string; claim:string}[]};
export function neighbours(graph:Diagram, id:string) {
  return {incoming:graph.edges.filter(e=>e.to===id),outgoing:graph.edges.filter(e=>e.from===id)};
}
export function matching(graph:Diagram, query:string, state:string) {
  const words = query.trim().toLowerCase();
  const names = new Map(graph.nodes.map(n=>[n.id,n.label]));
  return graph.edges.filter(e=>(!state || e.state===state) &&
    [names.get(e.from),names.get(e.to),e.label,e.text,...e.detail].join(" ").toLowerCase().includes(words));
}

function word(v:unknown): string {
  if (typeof v !== "string" || !v.trim()) throw Error();
  return v;
}
function url(v:unknown) {
  const u=new URL(word(v));
  if (u.protocol!=="https:") throw Error();
  return u.href;
}
function list(v:unknown): unknown[] {
  if (!Array.isArray(v)) throw Error();
  return v;
}
function row(v:unknown) {
  if (!v || typeof v!=="object" || Array.isArray(v)) throw Error();
  return v as Record<string,unknown>;
}
function notes(v:unknown) {return list(v).map(i=>word(row(i).text));}
function citations(v:unknown): Citation[] {
  return list(v).map(i=>{
    const r=row(i);
    if (!r.url && !(r.inputs_located===true && list(r.inputs).length)) throw Error();
    return {title:word(r.title),publisher:word(r.publisher),says:word(r.says),
      url:r.url ? url(r.url) : undefined,locator:r.locator ? word(r.locator) : undefined,
      date:r.date ? word(r.date) : undefined,scope:r.scope ? word(r.scope) : undefined,
      period:r.period ? word(r.period) : undefined};
  });
}
function pin(v:unknown) {
  const p=row(v);
  if (!/^[0-9a-f]{64}$/.test(word(p.sha256))) throw Error();
  return word(p.object)+(p.version ? " · v"+Number(p.version):"")+" · SHA-256 "+p.sha256;
}
function decision(v:unknown, version:unknown) {
  const review=row(v);
  if (review.revision!==version || !Number.isInteger(version)) throw Error();
  switch(review.state) {
    case "unavailable": return "Review unavailable";
    case "no_decision": return "No decision";
    case "not_on_revision": return "Decision on another version";
    case "decided":
      if (["verified","evidence_checked","rejected"].includes(word(review.decision)))
        return word(review.decision).replaceAll("_"," ");
  }
  throw Error();
}

export function readProjection(raw:unknown): Diagram | null {
  try {
    const v=row(raw), a=row(v.anchor), p=row(v.projection);
    if (v.view_version!=="mechanism-graph-view-0.1" || v.id!==HORMUZ || a.id!==HORMUZ || // private projection
        p.id!==HORMUZ || p.review!=="not_reviewed" || !Number.isInteger(p.version)) return null;
    url(a.url);
    const nodes=list(v.nodes).map(item=>{
      const n=row(item);
      return {id:word(n.id),label:word(n.label),notes:[
        ...list(n.observations).map(o=>({text:word(row(o).text),evidence:citations(row(o).evidence)})),
        ...notes(n.gaps).map(text=>({text,evidence:[]})),
      ]};
    });
    const pins=new Map<string,string>();
    const cards=list(v.strands).map(item=>{
      const s=row(item);
      if (pins.has(word(s.id))) throw Error();
      pins.set(word(s.id),pin(s.provenance));
      return {title:word(s.label),claim:word(s.claim),test:word(s.falsifier),
        decision:decision(s.review,row(s.provenance).version)};
    });
    const edges:Line[]=list(v.edges).map(item=>{
      const e=row(item), state=word(e.state), binding=row(e.binding);
      if (state!=="hypothesis" && state!=="supported" && state!=="missing" && state!=="anchor") throw Error();
      const evidence=citations(e.evidence), source=pin(e.provenance);
      if (state==="supported" && !evidence.length) throw Error();
      if (state!=="anchor" && pins.get(word(e.strand))!==source) throw Error();
      return {id:word(e.id),from:word(e.from),to:word(e.to),state,label:word(e.label),text:word(e.text),
        detail:[...list(e.qualifiers).map(word), ...list(e.conditions).map(word),...notes(e.questions),...notes(e.gaps),
          "Direction · "+word(binding.level)+" · "+word(binding.how)],evidence,pin:source,path:"/link-cards/"+HORMUZ};
    });
    for (const item of list(v.references)) {
      const r=row(item);
      edges.push({id:word(r.id),from:word(r.from),to:word(r.to),state:"context",label:word(r.text),
        text:word(r.placement),detail:[],evidence:[]});
    }
    const ids=new Set(nodes.map(n=>n.id));
    if (ids.size!==nodes.length || !ids.has("strait") || !edges.length || new Set(edges.map(e=>e.id)).size!==edges.length ||
        edges.some(e=>!ids.has(e.from)||!ids.has(e.to)||e.from===e.to)) return null;
    return {title:word(v.title),root:"strait",nodes,edges,cards,
      summary:word(a.publisher)+" · "+word(a.date)+" · Map v"+p.version,
      caveats:notes(v.not_connected),notices:list(v.notices).map(item=>{
        const n=row(item);
        return "Redraw needed · "+word(n.source)+" remains at v"+Number(n.pinned)+" (latest v"+Number(n.latest)+")";
      })};
  } catch {return null;}
}
