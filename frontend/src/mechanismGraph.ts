import type { Loaded } from "./api";
import { HORMUZ, readProjection, type Diagram, type Line, type Vertex } from "./mechanismLayout";
import { fetchManualEvent } from "./manualEvent";
import { fetchBalance, names } from "./physicalBalance";
import { fetchExposure } from "./issuerEngine";

async function distillate(signal:AbortSignal): Promise<Diagram> {
  const id="refinery-runs-and-distillate";
  const [event, weekly, issuer]=await Promise.all([
    fetchManualEvent(id,3,signal),fetchBalance(null,signal),fetchExposure("valero",signal),
  ]);
  const v=weekly.state==="ready" && weekly.data.state==="selected" ? weekly.data:null;
  const balance=v?.later.balance;
  const closes=balance?.state==="computed" && balance.closes;
  const company=issuer.state==="ready" && issuer.data.release.state==="verified" ? issuer.data:null;
  const record=event.state==="ready" && event.data.id===id && event.data.version===3 ? event.data:null;
  const notices:string[]=[];
  const nodes:Vertex[]=[], edges:Line[]=[];
  function add(key:string,label:string) {nodes.push({id:key,label,notes:[]});}
  const fmt=(x:number)=>x.toLocaleString("en-US",{signDisplay:"exceptZero"})+" kb";
  const path="/fuels/balance"+(v?"?week="+v.week+"&vintage=later":"");
  add("balance",closes ? "U.S. stocks · "+fmt(balance.stock.change):"U.S. distillate stocks");
  add("event",record?.title ?? "Refinery event unavailable");
  if (v?.synthetic) notices.push("Synthetic weekly demonstration");
  edges.push({id:"case",from:"event",to:"balance",label:"Event case · v3",
    state:record?.anchor.state==="verified"?"context":"missing",
    text:record ? "Event version published "+record.published_on+". Selected week and event dates are independent."
      :"The event record could not be verified.",
    detail:record?["Event anchor · "+record.anchor.state.replaceAll("_"," ")]:[],evidence:[],
    pin:record ? "SHA-256 "+record.sha256 : undefined,path:"/events/event/"+id+"?case=1&version=3"});
  if (closes && v) {
    for (const term of balance.terms) {
      add(term.role,names[term.role]+" · "+fmt(term.contribution));
      edges.push({id:"term-"+term.role,from:term.role,to:"balance",state:"accounting",
        label:term.class,text:"Week ending "+v.week+" · "+term.rate.toLocaleString("en-US")+
          " kb/day × 7 days × "+term.sign+" = "+fmt(term.contribution)+".",
        detail:["Stock change minus implied change · "+fmt(balance.closure_residual),
          ...(term.role==="supplied" ? ["EIA derives product supplied as a residual. It includes measurement error."]:[])],
        pin:v.later.attribution[term.role]+" · "+v.series[term.role]+" · "+v.later.retrieved_at+
          " · "+v.later.sources[term.role],path,evidence:[]});
    }
  } else notices.push("Weekly decomposition withheld. Check the weekly balance for coverage and closure.");
  add("valero","Valero · refining");
  edges.push({id:"transmission",from:"balance",to:"valero",state:"hypothesis",label:"Inventory pressure",
    text:"Could a sustained stock build put pressure on refining profitability?",
    detail:["Test regional availability, the product mix, realized selling prices and crude costs over the same period.",
      "A U.S. stock change alone cannot establish a margin change at Valero. "+(v?"Week ending "+v.week+".":"")],
    evidence:[],path});
  if (!company) notices.push("The retained results release could not be verified. Company figures withheld.");
  for (const row of company?.rows ?? []) {
    if (!company || row.id==="refining-margin-per-bbl") continue;
    const c=row.current;
    add(row.id,row.metric);
    edges.push({id:"reported-"+row.id,from:"valero",to:row.id,state:c?"context":"missing",
      label:c ? c.display+" "+row.unit:"Unavailable",
      text:c ? row.metric+" · "+c.period.label+" · "+c.display+" "+row.unit+".":"No retained figure.",
      detail:[row.basis,...(row.non_gaap?["Non-GAAP measure"]:[])],
      evidence:c ? [{url:company.release.url,title:company.release.title,date:company.release.date,
        publisher:company.name,says:c.row+" · "+c.column,locator:"PDF p. "+c.page+" · "+c.location}]:[],
      pin:"SHA-256 "+company.release.sha256,path:"/companies/exposure?company=valero"});
  }
  return {root:"balance",title:"Distillate and Valero",summary:(v ? "U.S. week ending "+v.week+" · Latest held" :
    "Week unavailable")+" · "+(company?"Company period ending "+company.release.period_end:"Company figures unavailable"),
    nodes,edges,cards:[],notices,caveats:["Weekly totals and company reporting periods are separate. The lines show accounting contributions in thousands of barrels (kb) and references for investigation.",
    "Primary stocks omit downstream tanks. This view cannot separate final demand, timing and changes in secondary stocks."]};
}

export async function loadGraph(anchor:string,signal:AbortSignal):Promise<Loaded<Diagram>> {
  try {
    if (anchor==="distillate") return {state:"ready",data:await distillate(signal)};
    if (anchor!==HORMUZ) throw Error();
    const res=await fetch("/api/mechanism-graph/"+HORMUZ,{signal,cache:"no-store"}); // private map
    if (!res.ok) throw Error();
    const raw=await res.json();
    if (raw?.state==="redraw_needed") return {state:"error",message:"A pinned source changed. Redraw needed."};
    const data=readProjection(raw);
    if (data) return {state:"ready",data};
  } catch (error) { if(signal.aborted) throw error; }
  return {state:"error",message:"This map could not be verified from local records."};
}
