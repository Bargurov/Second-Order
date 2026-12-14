"""The Economic Mechanism Graph's view model (``mechanism-graph-view-0.1``, a private format): one anchor's
projection, drawn from its pinned sources.

A projection only says which field of which pinned source becomes which node, line, observation, gap or reference.
Everything a reader is told about a relationship is read from that field here: its words, its evidence state, its
direction and figure scope (``mechanism_bindings``), its evidence and locators, its dates and versions and its review
status. The view refuses (``GraphRefused``, naming what failed) rather than draw what it cannot read:

1. every source, and every registry entity present when the projection is prepared, is pinned (``mechanism_graph``);
   a source's kind fixes the path it is read from, and a read outside a pinned item is refused;
2. a projection never sets a state or any read field, and a label is words of the field its line reads, never of
   ``also_reads``, which adds reasoning only;
3. every entity node finds one of its words in the text it is drawn from, and one entity is one node;
4. every figure a line or observation cites names the node it describes; an observation's figures describe its node
   or nothing drawn, and at least one describes its node. An observation reads a step or a figure, and one with no
   figure of its node must name the node in its own text;
5. a gap reads a field its source records as missing (code gives its kind), from its target's own source, and names
   its node (or one end of its line); a reference starts at a node or line that reads its source, and reads a pointer
   to the object it is drawn to;
6. the anchor is the report's link-card index, read by the one anchor line; the projection's title is words of the
   report's title; a projection is labelled AI-drawn, not reviewed (owner decision, 13 Dec 2026);
7. a line's strand is its own card's; each card the view reads has exactly one strand, labelled in words of the card's
   title, and a card it does not read has none; a node's strand is the strand of every line and observation touching
   it, or none;
8. the view holds no path-level field: no path state, score or chain.

Stage 1 reads link cards, their index, and one fuels transmission item drawn as an object. Reads committed files only:
no network, no data/ folder, no model.
"""
from __future__ import annotations

import re
from pathlib import Path

from second_order import mechanism_bindings as mb
from second_order.mechanism_graph import (MECHANISM_DIR, REGISTRY_FILE, REPO, GraphRefused, check_entity_pins,
                                          check_projection_keys, contains, load_projection, load_registry, notices,
                                          pin_sources, pointer_get)
from second_order.mechanism_rules import provenance, record, source_meta

VIEW_VERSION = "mechanism-graph-view-0.1"  # a private format name: not in the public repository
LANES = ("production", "trade", "market", "exposed", "elsewhere")  # left to right; the event lane is a band above
REASONING = ("conditional", "mechanism")
LINE_KINDS = ("step", "conditional", "exposure", "flip", "question", "anchor")
OBSERVATION_KINDS = ("step", "observation")
AUTHORS = ("Claude (AI-prepared)",)  # a projection is AI-drawn and has no review of its own (owner decision 11.2)
REVIEW = {"state": "not_reviewed"}
ANCHOR_POINTER = "/anchor"
GAP_KIND = "missing"  # a gap's kind is code's: every stage 1 gap reads a field its source records as missing
NOTE_KINDS = ("note", "suggestion")
FIGURE_KINDS = ("figure", "computed figure")
FIGURE_POINTER = re.compile(r"/figures/\d+")
HIDDEN = ("search", "structure", "bind_text")  # what the bindings read; the view shows search once, as search_text
TRANSMISSION_KEYS = ("id", "sector", "trigger", "effect_text", "flips_when", "lag", "lag_sourced", "sources", "chain")
REFERENCE_PREFIX = "transmission:"


def view(anchor: str, *, folder: Path = MECHANISM_DIR, repo: Path = REPO) -> dict:
    """The view of an anchor's latest projection version, checked against the registry and every pin."""
    return build_view(load_projection(folder, anchor), load_registry(folder / REGISTRY_FILE), repo)


def build_ctx(projection: dict, registry: dict[str, dict], records: dict[str, dict]) -> dict:
    """What the bindings read: every drawn node ({type, label, words, measure, over, entity}), the label and words of
    every current registry entity, drawn or not, pinned or added later (a quote competes over all of them, so an entity
    added later can refuse an older binding), the lines with their records, and the references."""
    nodes = {}
    for spec in projection.get("nodes", []):
        if "entity" in spec:
            entity = registry.get(spec["entity"])
            if entity is None:
                raise GraphRefused(f"node {spec['id']}: entity {spec['entity']} is not in the registry")
            nodes[spec["id"]] = {"type": entity["type"], "label": entity["name"], "words": entity["words"],
                                 "measure": entity.get("measure"), "over": spec.get("over"), "entity": entity["id"]}
        else:
            nodes[spec["id"]] = {"type": "object", "label": spec["id"], "words": [], "measure": None,
                                 "over": spec.get("over")}
    return {"nodes": nodes,
            "entities": {eid: {"label": e["name"], "words": e["words"]} for eid, e in registry.items()},
            "edges": [{"spec": e, "rec": records[e["id"]]} for e in projection.get("edges", [])],
            "references": projection.get("references", [])}


# ---------- reads ----------

def _read(sources: dict, reads, where: str) -> tuple[str, str]:
    """(source ref, pointer) of a {source, pointer} read; refused unless the source is pinned and, for a source pinned
    per item, the pointer lies inside a pinned item."""
    if not isinstance(reads, dict) or set(reads) != {"source", "pointer"} \
            or not all(isinstance(v, str) for v in reads.values()):
        raise GraphRefused(f"{where}: reads must be {{source, pointer}}, each a string")
    ref, pointer = reads["source"], reads["pointer"]
    if ref not in sources:
        raise GraphRefused(f"{where}: reads source {ref!r}, which the projection does not pin")
    pins = sources[ref].item_pins
    if pins is not None and not any(pointer == p or pointer.startswith(p + "/") for p in pins):
        raise GraphRefused(f"{where}: reads {pointer} of {ref}, which pins only {', '.join(sorted(pins))}; a read "
                           "outside a pinned item could change unseen")
    return ref, pointer


def _record(sources: dict, reads, where: str) -> dict:
    return record(sources, *_read(sources, reads, where))


def _shown(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if k not in HIDDEN}


def _known(value, known) -> bool:
    return isinstance(value, str) and value in known


def _naming(text: str, ctx: dict) -> tuple[list, str]:
    """(the node ids the text names by the longest-word rule, None for an undrawn entity; how to say it)."""
    winners = mb.named_in(text, ctx)
    if len(winners) == 1:
        return [winners[0][0]], mb.describe(winners[0])
    said = " and ".join(mb.describe(w) for w in winners) + " equally" if winners else "no entity"
    return [w[0] for w in winners], said


def _mark_figures(evidence: list, mapping: dict) -> None:
    """Each cited figure carries the node it describes (``of``), or None: context, describing nothing drawn."""
    for item in evidence:
        if item["kind"] in FIGURE_KINDS:
            item["of"] = mapping.get(item["id"])


# ---------- the parts of a view ----------

def _node_specs(projection: dict) -> dict:
    """{node id: spec}; refused when an id repeats, an entity is drawn twice, a node draws both an entity and an object
    or neither, or names a lane or strand that does not exist."""
    strands = {s.get("id") for s in projection.get("strands", []) if isinstance(s.get("id"), str)}
    specs, drawn = {}, {}
    for spec in projection.get("nodes", []):
        nid = spec.get("id")
        if not isinstance(nid, str) or not nid:
            raise GraphRefused("a node needs an id (a string)")
        if nid in specs:
            raise GraphRefused(f"node {nid} is drawn twice")
        if ("entity" in spec) == ("object" in spec):
            raise GraphRefused(f"node {nid}: it draws exactly one of an entity or an object")
        if spec.get("lane") not in ("event",) + LANES:
            raise GraphRefused(f"node {nid}: lane {spec.get('lane')!r} is not one of event, {', '.join(LANES)}")
        if spec.get("strand") is not None and not _known(spec["strand"], strands):
            raise GraphRefused(f"node {nid}: no strand {spec['strand']!r}")
        if "entity" in spec:
            if spec["entity"] in drawn:
                raise GraphRefused(f"one entity drawn as two nodes: {spec['entity']} ({drawn[spec['entity']]} and "
                                   f"{nid})")
            drawn[spec["entity"]] = nid
        specs[nid] = spec
    return specs


def _edge_records(projection: dict, sources: dict) -> dict:
    """{line id: record}: the main field's record, with reasoning appended from also_reads; the label is checked
    against the main field's words only."""
    records = {}
    for spec in projection.get("edges", []):
        eid = spec.get("id")
        if not isinstance(eid, str) or not eid:
            raise GraphRefused("a line needs an id (a string)")
        if eid in records:
            raise GraphRefused(f"edge {eid} is drawn twice")
        where = f"edge {eid}"
        rec = _record(sources, spec.get("reads"), where)
        if rec["kind"] not in LINE_KINDS:
            raise GraphRefused(f"{where}: {rec['pointer']} is a field of kind {rec['kind']}; a line reads a step, "
                               "conditional reasoning, an exposure, a flip, an open question or the anchor")
        also = spec.get("also_reads", [])
        if not isinstance(also, list) or not all(isinstance(p, str) for p in also):
            raise GraphRefused(f"{where}: also_reads must be a list of pointers")
        for extra in also:
            more = _record(sources, {"source": rec["source"], "pointer": extra}, where)
            if more["kind"] not in REASONING:
                raise GraphRefused(f"{where}: also_reads {extra} is not reasoning (conditional or mechanism)")
            rec["reasoning"].append(more["text"])
        label = spec.get("label")
        if not isinstance(label, str) or not label.strip():
            raise GraphRefused(f"{where}: the label must be words of the field (a non-empty string)")
        if not contains(rec["search"], label):
            raise GraphRefused(f"{where}: label {label!r} is not words of {rec['pointer']}")
        records[eid] = rec
    return records


def _edges(projection: dict, sources: dict, records: dict, ctx: dict, strand_of: dict) -> list[dict]:
    """Each line with its direction binding and its figures' scope, both checked by code against the source. A line's
    strand is its own source's (none for the anchor and other sources that are not cards)."""
    edges = []
    for spec in projection.get("edges", []):
        rec, where = records[spec["id"]], f"edge {spec['id']}"
        binding = mb.direction(spec, rec, ctx)
        mapping = spec.get("figures", {})
        mb.check_figures(rec["evidence"], mapping, ctx, (spec["from"], spec["to"]), rec["state"] == "supported", where)
        _mark_figures(rec["evidence"], mapping)
        edges.append({"id": spec["id"], "from": spec["from"], "to": spec["to"], "label": spec["label"],
                      "strand": strand_of.get(rec["source"]), **_shown(rec), "search_text": rec["search"],
                      "provenance": provenance(sources[rec["source"]]), "reads": spec["reads"],
                      "also_reads": list(spec.get("also_reads", [])), "bind": spec["bind"], "binding": binding})
    return edges


def _observations(projection: dict, sources: dict, ctx: dict, specs: dict) -> dict:
    """{node id: [observation]}: what a source states about a node; its figures describe that node or nothing drawn."""
    found = {}
    for spec in projection.get("observations", []):
        nid = spec.get("node")
        where = f"observation on {nid}"
        if not _known(nid, specs):
            raise GraphRefused(f"{where}: no node {nid!r}")
        rec = _record(sources, spec.get("reads"), where)
        if rec["kind"] not in OBSERVATION_KINDS:
            raise GraphRefused(f"{where}: {rec['pointer']} is a field of kind {rec['kind']}; an observation reads a "
                               "step or a figure")
        mapping = spec.get("figures", {})
        if not isinstance(mapping, dict):
            raise GraphRefused(f"{where}: figures must map each figure id to the node it describes")
        other = [(fid, target) for fid, target in mapping.items() if target not in (None, nid)]
        if other:
            raise GraphRefused(f"{where}: figure {other[0][0]} describes another node ({other[0][1]!r}); an "
                               "observation's figures describe its node or nothing drawn")
        if mapping and nid not in mapping.values():
            raise GraphRefused(f"{where}: no figure describes this node; comparators alone say nothing about it")
        if FIGURE_POINTER.fullmatch(rec["pointer"]) and (not mapping or any(v != nid for v in mapping.values())):
            raise GraphRefused(f"{where}: a figure read on its own must describe this node")
        mb.check_figures(rec["evidence"], mapping, ctx, (), False, where)
        if nid not in mapping.values():  # no figure of its node: the observation's own words must name the node
            ids, said = _naming(rec["text"], ctx)
            if ids != [nid]:
                raise GraphRefused(f"{where}: its text names {said}, not {ctx['nodes'][nid]['label']!r}; an "
                                   "observation with no figure of its node must name the node")
        _mark_figures(rec["evidence"], mapping)
        found.setdefault(nid, []).append({**_shown(rec), "reads": spec["reads"],
                                          "provenance": provenance(sources[rec["source"]])})
    return found


def _read_at(nid: str, edges: list, observations: dict) -> set[str]:
    """The sources the lines touching a node and its observations read."""
    return {e["source"] for e in edges if nid in (e["from"], e["to"])} | \
        {o["source"] for o in observations.get(nid, [])}


def _gaps(projection: dict, sources: dict, specs: dict, edges: list, observations: dict, ctx: dict
          ) -> tuple[dict, dict]:
    """({node id: [gap]}, {line id: [gap]}): each read from a field its source records as missing, in the source its
    target reads, and naming its node (or one end of its line) by the longest-word rule."""
    lines = {e["id"]: e for e in edges}
    edge_ids = set(lines)
    on_nodes, on_edges = {}, {}
    for i, spec in enumerate(projection.get("gaps", [])):
        where = f"gap {i}"
        attach = spec.get("attach")
        if not isinstance(attach, dict) or len(attach) != 1 or not set(attach) <= {"node", "edge"}:
            raise GraphRefused(f"{where}: attach must name one node or one edge")
        (what, target), = attach.items()
        if not _known(target, specs if what == "node" else edge_ids):
            raise GraphRefused(f"{where}: no {what} {target!r}")
        rec = _record(sources, spec.get("reads"), where)
        if rec["state"] != "missing":
            raise GraphRefused(f"{where}: {rec['pointer']} is not a missing field (its state is {rec['state']}); a gap "
                               "reads what its source records as not held or not stated")
        kind = GAP_KIND  # from the record: stage 1 reads only missing fields (stage 3 adds the thesis's not_claimed)
        ids, said = _naming(rec["text"], ctx)
        if what == "edge":
            line = lines[target]
            if rec["source"] != line["source"]:
                raise GraphRefused(f"{where}: it reads {rec['source']}, not {line['source']}, the source line {target} "
                                   "reads")
            if ids not in ([line["from"]], [line["to"]]):
                raise GraphRefused(f"{where}: its text names {said}, not an end of line {target}")
        else:
            if rec["source"] not in _read_at(target, edges, observations):
                raise GraphRefused(f"{where}: it reads {rec['source']}, which no line or observation of node {target} "
                                   "reads")
            if ids != [target]:
                raise GraphRefused(f"{where}: its text names {said}, not {ctx['nodes'][target]['label']!r}")
        item = {"kind": kind, "text": rec["text"], "provenance": provenance(sources[rec["source"]]),
                "reads": spec["reads"]}
        (on_nodes if what == "node" else on_edges).setdefault(target, []).append(item)
    return on_nodes, on_edges


def _references(projection: dict, sources: dict, specs: dict, edges: list, observations: dict, objects: dict
                ) -> list[dict]:
    """Recorded pointers from one object to another: navigation only, never evidence. A reference starts at a node
    or line whose own reads include the reference's source, and its pointer must name the object drawn at its end."""
    lines = {e["id"]: e for e in edges}
    found = []
    for i, spec in enumerate(projection.get("references", [])):
        where = f"reference {i}"
        if ("from" in spec) == ("edge" in spec):
            raise GraphRefused(f"{where}: it starts at exactly one of a node (from) or a line (edge)")
        if "from" in spec and not _known(spec["from"], specs):
            raise GraphRefused(f"{where}: no node {spec['from']!r}")
        if "edge" in spec and not _known(spec["edge"], lines):
            raise GraphRefused(f"{where}: no edge {spec['edge']!r}")
        if not _known(spec.get("to"), specs):
            raise GraphRefused(f"{where}: no node {spec.get('to')!r}")
        if not isinstance(spec.get("placement", ""), str):
            raise GraphRefused(f"{where}: placement must be a sentence")
        rec = _record(sources, spec.get("reads"), where)
        if rec["state"] != "reference":
            raise GraphRefused(f"{where}: {rec['pointer']} is not a pointer to another object")
        if "edge" in spec and lines[spec["edge"]]["source"] != rec["source"]:
            raise GraphRefused(f"{where}: it reads {rec['source']}, not {lines[spec['edge']]['source']}, the source "
                               f"line {spec['edge']} reads")
        if "from" in spec and rec["source"] not in _read_at(spec["from"], edges, observations):
            raise GraphRefused(f"{where}: it reads {rec['source']}, which no line or observation of node "
                               f"{spec['from']} reads")
        _reference_target(rec, spec["to"], objects, where)
        found.append({"id": f"ref-{i}", "from": spec.get("from"), "edge": spec.get("edge"), "to": spec["to"],
                      "text": rec["text"], "placement": spec.get("placement"),
                      "provenance": provenance(sources[rec["source"]])})
    return found


def _reference_target(rec: dict, to: str, objects: dict, where: str) -> None:
    """A transmission reference ends at the object node that draws that transmission channel, and nowhere else."""
    for ref in rec["refs"]:
        if not ref.startswith(REFERENCE_PREFIX):
            raise GraphRefused(f"{where}: no rule binds a reference to {ref!r} in stage 1")
        obj = objects.get(to)
        if obj is None or obj["kind"] != "fuels_transmission" or obj["id"] != ref[len(REFERENCE_PREFIX):]:
            raise GraphRefused(f"{where}: {ref!r} names a transmission channel that node {to} does not draw")


def _anchor(projection: dict, sources: dict, records: dict):
    """The report the view hangs on: /anchor of a link-card index, the same index its one anchor line reads."""
    ref, pointer = _read(sources, projection.get("anchor"), "the anchor")
    if pointer != ANCHOR_POINTER or sources[ref].kind != "link_card_index":
        raise GraphRefused(f"the anchor: it must be {ANCHOR_POINTER} of a link-card index, not {pointer} of {ref}")
    lines = [rec for rec in records.values() if rec["kind"] == "anchor"]
    if len(lines) != 1:
        raise GraphRefused(f"the anchor: a view has exactly one anchor line, not {len(lines)}")
    if lines[0]["source"] != ref:
        raise GraphRefused(f"the anchor: the anchor line reads {lines[0]['source']}, not {ref}")
    anchor = pointer_get(sources[ref].doc, pointer)
    title = anchor.get("title") if isinstance(anchor, dict) else None
    if not isinstance(title, str):
        raise GraphRefused(f"the anchor: {pointer} of {ref} has no title (a string)")
    shown = projection.get("title")
    if not isinstance(shown, str) or not shown.strip() or not contains(title, shown):
        raise GraphRefused(f"projection: its title {shown!r} must be words of the anchor's title {title!r}; the "
                           "kicker is the only free heading")
    return anchor


def _labelled(projection: dict) -> None:
    """A projection is AI-drawn and not reviewed; it never claims a review or a human author."""
    if projection.get("review") != REVIEW:
        raise GraphRefused('projection: review must be {"state": "not_reviewed"}; a projection is AI-drawn and has no '
                           "review of its own")
    if projection.get("prepared_by") not in AUTHORS:
        raise GraphRefused(f"projection: prepared_by must be one of {', '.join(AUTHORS)}, not "
                           f"{projection.get('prepared_by')!r}")


def object_node(sources: dict, spec, where: str) -> dict:
    """A referenced research object drawn in its own frame. Stage 1 draws one fuels transmission channel: its title,
    inner chain, reasoning, conditions, literature and provenance, each read from the pinned item."""
    if not isinstance(spec, dict) or set(spec) != {"source", "pointer"}:
        raise GraphRefused(f"{where}: the object reads one item (its source and pointer); stage 1 draws no list of "
                           "cited items")
    ref, pointer = _read(sources, spec, where)
    source = sources[ref]
    if source.kind != "fuels_transmission":
        raise GraphRefused(f"{where}: no rule draws a {source.kind} as an object in stage 1")
    value = pointer_get(source.doc, pointer)
    if not isinstance(value, dict) or any(key not in value for key in TRANSMISSION_KEYS) \
            or not isinstance(value["lag_sourced"], bool):
        raise GraphRefused(f"{where}: {pointer} of {ref} is not one transmission channel")
    info = provenance(source)
    if source.item_pins is not None:
        pin = next(p for p in source.item_pins if pointer == p or pointer.startswith(p + "/"))
        info["pinned_item"] = {"pointer": pin, "sha256": source.item_pins[pin]}
    return {"kind": source.kind, "id": value["id"], "title": f"Fuels transmission: {value['sector']}",
            "subtitle": value["trigger"],
            "inner": [{"label": label} for label in value["chain"]], "reasoning": value["effect_text"],
            "conditions": list(value["flips_when"]), "lag": value["lag"], "lag_sourced": value["lag_sourced"],
            "lag_text": f"Lag{'' if value['lag_sourced'] else ' (not sourced)'}: {value['lag']}",
            "evidence": [{"kind": "literature", "id": f"{value['id']}-{i}", "says": s["title"], **source_meta(s)}
                         for i, s in enumerate(value["sources"])],
            "provenance": info}


def _nodes(projection: dict, registry: dict, objects: dict, edges: list, observations: dict, node_gaps: dict,
           references: list) -> list[dict]:
    nodes = []
    for spec in projection.get("nodes", []):
        nid = spec["id"]
        touching = [e for e in edges if nid in (e["from"], e["to"])]
        node = {"id": nid, "lane": spec["lane"], "group": spec.get("group"), "strand": spec.get("strand"),
                "over": spec.get("over"), "collapsed": bool(spec.get("collapsed", False)),
                "observations": observations.get(nid, []), "gaps": node_gaps.get(nid, [])}
        if "object" in spec:
            obj = objects[nid]
            node.update(type="object", object=obj, label=obj["title"], kicker="Continues in",
                        appears_in=[obj["provenance"]["object"]])
            nodes.append(node)
            continue
        entity = registry[spec["entity"]]
        texts = [f"{e['search_text']} {e['text']} {' '.join(e['reasoning'])}" for e in touching]
        texts += [o["text"] + " " + " ".join(ev["says"] for ev in o["evidence"]) for o in node["observations"]]
        texts += [ev["says"] for e in touching for ev in e["evidence"]]
        if not any(contains(text, word) for text in texts for word in entity["words"]):
            raise GraphRefused(f"node {nid}: none of {entity['words']} is in the text it is drawn from")
        appears = {e["provenance"]["object"] for e in touching if e["kind"] != "anchor"}
        appears |= {o["provenance"]["object"] for o in node["observations"]}
        appears |= {r["provenance"]["object"] for r in references if r["from"] == nid}
        node.update(type=entity["type"], entity=entity["id"], label=entity["name"],
                    kicker=entity.get("kicker") or entity["type"].replace("_", " ").capitalize(),
                    scope=entity["scope"], geography=entity["geography"], sectors=entity.get("sectors", []),
                    not_merged=entity.get("not_merged", []), appears_in=sorted(appears))
        nodes.append(node)
    return nodes


def _strand_of(projection: dict, sources: dict) -> dict[str, str]:
    """{card source ref: strand id}. Each strand reads one link card, a card has one strand, and a strand's label is
    words of its card's own title (final review I2)."""
    strand_of, seen = {}, set()
    for spec in projection.get("strands", []):
        sid = spec.get("id")
        if not isinstance(sid, str) or not sid or sid in seen:
            raise GraphRefused(f"strand {sid!r}: a strand needs an id of its own (a string)")
        seen.add(sid)
        if not _known(spec.get("source"), sources):
            raise GraphRefused(f"strand {sid}: reads source {spec.get('source')!r}, which the projection does not pin")
        source = sources[spec["source"]]
        if source.kind != "link_card":
            raise GraphRefused(f"strand {sid}: no rule reads a {source.kind} strand in stage 1")
        title, label = source.doc.get("title"), spec.get("label")
        if not isinstance(title, str) or not isinstance(label, str) or not label.strip() or not contains(title, label):
            raise GraphRefused(f"strand {sid}: label {label!r} is not words of its card's title {title!r}")
        if spec["source"] in strand_of:
            raise GraphRefused(f"strand {sid}: card {spec['source']} already has strand {strand_of[spec['source']]}; "
                               "a card has one strand")
        strand_of[spec["source"]] = sid
    return strand_of


def _check_strands(specs: dict, sources: dict, strand_of: dict, edges: list, observations: dict) -> None:
    """A card read by a line or an observation has its strand, and a strand's card is read. A node's strand is the
    strand of every line (the anchor aside) and observation touching it: none when they belong to two strands, or when
    nothing touches it."""
    read = {}
    for e in edges:
        read.setdefault(e["source"], f"line {e['id']}")
    for nid, items in observations.items():
        for o in items:
            read.setdefault(o["source"], f"the observation on {nid}")
    for ref, what in read.items():
        if sources[ref].kind == "link_card" and ref not in strand_of:
            raise GraphRefused(f"{what} reads card {ref}, which has no strand; a card the view reads shows its claim "
                               "and falsifier in a strand of its own")
    for ref, sid in strand_of.items():
        if ref not in read:
            raise GraphRefused(f"strand {sid}: no line or observation reads card {ref}; a strand is drawn only for a "
                               "card the view reads")
    for nid, spec in specs.items():
        found = {e["strand"] for e in edges if e["kind"] != "anchor" and nid in (e["from"], e["to"])}
        found |= {strand_of.get(o["source"]) for o in observations.get(nid, [])}
        if len(found) > 1 and spec.get("strand") is not None:
            raise GraphRefused(f"node {nid}: lines and observations of more than one strand "
                               f"({', '.join(sorted(s or 'none' for s in found))}) touch it, so it has no strand")
        want = next(iter(found)) if len(found) == 1 else None
        if spec.get("strand") != want:
            raise GraphRefused(f"node {nid}: its strand must be {want!r}, the strand of every line and observation "
                               f"touching it, not {spec.get('strand')!r}")


def _strands(projection: dict, sources: dict) -> list[dict]:
    """Each claim-bearing object's own claim and falsifier, with its provenance. Stage 1 reads link cards only."""
    return [{"id": spec["id"], "label": spec["label"], "collapsed": bool(spec.get("collapsed", False)),
             "title": sources[spec["source"]].doc["title"], "claim": sources[spec["source"]].doc["claim"],
             "falsifier": sources[spec["source"]].doc["falsifier"], "gaps": [],
             "provenance": provenance(sources[spec["source"]])} for spec in projection.get("strands", [])]


def _not_connected(projection: dict, sources: dict) -> list[dict]:
    notes = []
    for i, note in enumerate(projection.get("not_connected", [])):
        where = f"not_connected {i}"
        if not isinstance(note.get("text"), str) or not note["text"].strip():
            raise GraphRefused(f"{where}: text must be a sentence")
        kind = note.get("kind", "note")
        if kind not in NOTE_KINDS:
            raise GraphRefused(f"{where}: kind must be {' or '.join(NOTE_KINDS)}")
        if "reads" in note:  # the field the note is about must exist in a pinned source
            ref, pointer = _read(sources, note["reads"], where)
            pointer_get(sources[ref].doc, pointer)
        notes.append({"text": note["text"], "kind": kind})
    return notes


def source_index(edges: list[dict], nodes: list[dict]) -> list[dict]:
    """Evidence sources, each with the lines and nodes it is cited for (never more than that). A figure this project
    computed is not a source."""
    by_key = {}

    def add(ev: dict, where: tuple) -> None:
        if ev["kind"] == "computed figure":
            return
        key = (ev.get("publisher") or "", ev.get("title") or "")
        entry = by_key.setdefault(key, {"publisher": key[0], "title": key[1], "url": ev.get("url"),
                                        "date": ev.get("date"), "edges": [], "nodes": []})
        if where[1] not in entry[where[0]]:
            entry[where[0]].append(where[1])
    for e in edges:
        for ev in e["evidence"]:
            add(ev, ("edges", e["id"]))
    for n in nodes:
        for o in n["observations"]:
            for ev in o["evidence"]:
                add(ev, ("nodes", n["id"]))
    ordered = sorted(by_key.values(), key=lambda x: (x["publisher"], x["title"]))
    return [{"id": f"src-{i}", **entry} for i, entry in enumerate(ordered)]


# ---------- the view ----------

def build_view(projection: dict, registry: dict[str, dict], repo: Path = REPO) -> dict:
    """The view of one projection: its object frames (each read inside its pin), then the lines, their bindings and
    figure checks, then observations, gaps, references, nodes, strands and sources."""
    check_projection_keys(projection)
    _labelled(projection)
    check_entity_pins(projection, registry)
    sources = pin_sources(projection, repo)
    specs = _node_specs(projection)
    objects = {nid: object_node(sources, spec["object"], f"node {nid}") for nid, spec in specs.items()
               if "object" in spec}
    records = _edge_records(projection, sources)
    anchor = _anchor(projection, sources, records)
    strand_of = _strand_of(projection, sources)
    ctx = build_ctx(projection, registry, records)
    edges = _edges(projection, sources, records, ctx, strand_of)
    observations = _observations(projection, sources, ctx, specs)
    _check_strands(specs, sources, strand_of, edges, observations)
    node_gaps, edge_gaps = _gaps(projection, sources, specs, edges, observations, ctx)
    for e in edges:
        e["gaps"] = e["gaps"] + edge_gaps.get(e["id"], [])
    references = _references(projection, sources, specs, edges, observations, objects)
    nodes = _nodes(projection, registry, objects, edges, observations, node_gaps, references)
    strands = _strands(projection, sources)
    return {"view_version": VIEW_VERSION, "id": projection["id"], "title": projection.get("title"),
            "kicker": projection.get("kicker"), "route": projection.get("route"),
            "anchor": anchor,
            "projection": {"id": projection["id"], "version": projection["version"],
                           "prepared_by": projection.get("prepared_by"), "prepared_on": projection.get("prepared_on"),
                           "review": projection["review"]["state"]},
            "notices": notices(sources, repo),
            "lanes": [lane for lane in LANES if any(n["lane"] == lane for n in nodes)], "nodes": nodes,
            "edges": edges, "references": references, "strands": strands,
            "not_connected": _not_connected(projection, sources), "sources": source_index(edges, nodes)}
