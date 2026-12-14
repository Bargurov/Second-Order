import { test } from "node:test";
import assert from "node:assert/strict";
import { readProjection, neighbours, matching, HORMUZ } from "../src/mechanismLayout.ts";

function sample() {
  const provenance = { version: 1, sha256: "a".repeat(64), object: "Card" };
  const review = { state:"decided", revision:1, decision:"evidence_checked" };
  const e = { id:"first", from:"a", to:"b", strand:"one", state:"hypothesis", label:"May change",
    text:"Might happen", conditions:[], questions:[], gaps:[], qualifiers:[], evidence:[], provenance,
    binding:{level:"partial",how:"One input"} };
  return {
    view_version:"mechanism-graph-view-0.1", // private projection format
    id:HORMUZ, title:"Trial", anchor:{ id:HORMUZ, date:"2026-01-01",publisher:"Source",url:"https://example.org" },
    projection:{id:HORMUZ,version:1,review:"not_reviewed"}, notices:[], not_connected:[],
    nodes:["a","b","c","strait"].map(id=>({id,label:id, observations:[], gaps:[]})),
    strands:[{id:"one",label:"Subject",claim:"Claim",falsifier:"Test",provenance,review}],
    references:[], edges:[e,{...e, id:"second", from:"b", to:"c", state:"missing"}],
  };
}
test("only immediate links, preserving direction, missing evidence and hypotheses after a card check",()=>{
  const graph=readProjection(sample())!;
  const {incoming,outgoing}=neighbours(graph,"b");
  assert.deepEqual(incoming.map(e=>e.state),["hypothesis"]);
  assert.deepEqual(outgoing.map(e=>e.state),["missing"]);
  assert.deepEqual(matching(graph,"happen","missing").map(e=>e.id),["second"]);
  assert.equal(neighbours(graph,"a").outgoing.length,1);
});
test("no partial graph for a broken endpoint, copied id, upgraded state, unbound card or bad URL",()=>{
  for(const mutate of [
    (g:ReturnType<typeof sample>)=>{g.edges[1].to="unknown"},
    (g:ReturnType<typeof sample>)=>{g.edges[1].id="first"},
    (g:ReturnType<typeof sample>)=>{g.edges[0].state="verified"},
    (g:ReturnType<typeof sample>)=>{g.strands[0].review.revision=2},
    (g:ReturnType<typeof sample>)=>{g.anchor.url="javascript:void(0)"},
    (g:ReturnType<typeof sample>)=>{g.edges[0].state="supported"},
  ]) {const g=sample();mutate(g);assert.equal(readProjection(g),null);}
});
