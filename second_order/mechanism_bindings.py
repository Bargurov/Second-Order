"""Direction and scope bindings for the Economic Mechanism Graph.

Matching words proves that a line quotes its source. It does not prove which way the line points, or that a figure
describes the thing it is drawn beside. Two code-owned checks do that, and a projection can only feed them quotes.

Direction (``direction``). Each end of a line is bound in one of two ways, or it is not bound at all:

- by the object's structure, a fact the read rules record (``STRUCTURE_RULES``): an exposure names the exposed party,
  and the anchor's report title names the node drawn under it, each by the longest node word in the name or title.
  Stage 3 adds the chain and event rules to that table;
- by the object's words: the projection quotes a ``from`` span, a ``rel`` span and a ``to`` span. Each span must be
  in the field. ``from`` and ``to`` must each name their node at every place the field holds the quote: the entity
  whose word overlapping that occurrence is the longest of any registry entity's, drawn or not, must be the node's,
  and only it (``_competitors``), so dropping a competing node from the projection never frees a shorter word. The
  order is not the projection's to choose: ``RELATIONS`` (a fixed lexicon) gives each relation phrase its voice, and
  an If or When condition (``_condition_clauses``: one that opens the field, after any quotes or brackets, or follows
  ", so ", "; ", ". " or ", ") runs to its comma and gives a cause and an effect. The field is cut into segments
  (``_segments``) at the start and the comma of every such condition and at every clause break. A relation and its
  quoted ends lie in one segment (``_one_segment``), so a relation in a condition never binds an end in its
  consequence; a line bound by a condition quotes its start inside the condition and its end inside that condition's
  own consequence (``_its_consequence``). Quotes that bind in two segments, or in two conditions, are refused as
  ambiguous. A ``from`` quoted without a relation or an end binds the start only inside an If or When condition. When
  the structure binds an end too, ``how`` gives the structure's reason first, then the words'.
  *Fix round 1:* a sentence end is a clause break behind closing quotes or brackets and after "?" or "!"; "when" opens
  a condition only at the field start or after a sentence end, "; " or ", so " (a temporal ", when" opens none). A
  relation fails closed: every if, when or unless word cuts it, as does that word's next comma, and a relation in a
  condition with no comma of its own is refused (``_unclosed``). A condition's effect quote is refused after any if,
  when or unless word past the condition's comma, except one directly after ", for example " or ", for instance "
  (``_new_condition_between``, fix round 2: deny by default), or inside a condition nested in the consequence
  (``_in_nested_condition``). A comma between two digits ("1,000") cuts nothing (``CUT_COMMA``).

The result is one of three levels:

- ``source``: both ends are bound and the source fixes the direction;
- ``partial``: the effect end and the direction are bound, but the assistant placed the cause end. Never on a line
  the source states;
- ``assistant``: the projection says the source does not state a direction (``{"none": "<why>"}``), with both ends
  still quoted. Never on a line the source states, and never where the structure fixes the direction.

A bound predicate preceded by a negation within three words is refused: a drawing never states a negated sentence as
a positive link. This is a lexical guard, not a parser. A phrasing the lexicon does not know is refused, never
guessed.

Scope (``check_figures``). Every figure cited by a line names the node it describes. Code reads the figure's whole
(the denominator for a share, otherwise its label and scope) and its period, and checks them against that node's
``measure`` (population words, geography, period). On a line the source states, the figure must describe one of the
line's two ends. So a share of global trade cannot stand in for a regional flow, a 2024 tonnage cannot stand in for
2025, and a figure with no period cannot stand in for a dated one.

Quotes match case, spacing, curly quotes and non-breaking spaces aside (``norm``, from ``mechanism_graph``).
"""
from __future__ import annotations

import re

from second_order.mechanism_graph import GraphRefused, contains, norm

__all__ = ["RELATIONS", "NEGATORS", "GEOGRAPHY", "STRUCTURE_RULES", "norm", "contains", "direction",
           "geography_of", "figure_scope", "check_figures", "named_in", "describe"]

# Relation phrases and the order their sentence puts the cause (F), the phrase (R) and the effect (T) in.
RELATIONS = [
    (r"serves as the feedstock for", "FRT", "is an input to"),
    (r"is used to make", "FRT", "is an input to"),
    (r"is the largest part of", "FRT", "is the largest part of"),
    (r"(can )?pass(es)? through", "FRT", "travels through"),
    (r"(also )?holds? back", "FRT", "holds back"),
    (r"can lift", "FRT", "raises"),
    (r"tend to support", "FRT", "supports"),
    (r"as a by-product of", "TRF", "is a by-product of"),
    (r"tend to find support in", "TRF", "finds support in"),
]
NEGATORS = re.compile(r"\b(not|no|never|neither|nor|without|cannot|can't|isn't|doesn't|don't|didn't|won't|unlikely)\b",
                      re.IGNORECASE)
# Read on normed (lower-case) text. A field that opens with If or When may first hold quotes, brackets or spaces.
CONDITIONAL = re.compile(r"[\s\"'(\[{]*(?=(?:if|when)\b)", re.IGNORECASE)
SENTENCE_END = r"[.?!][\"')\]]*\s"  # behind any closing quotes or brackets (fix round 1, I1a)
OPENING = r"[\"'(\[{]*"  # opening quotes or brackets before a condition's first word
CLAUSE_BREAK = re.compile(rf";|{SENTENCE_END}|, but\b|, while\b|, whereas\b")
# A condition opens with "if" at the field start or after ", so ", "; ", a sentence end or ", "; with "when" only at the
# first four: a temporal ", when" opens none (fix round 1, I3).
CONDITION_OPENER = re.compile(rf"(?:^[\s\"'(\[{{]*|(?:, so |; |{SENTENCE_END}){OPENING})(?=(?:if|when)\b)|, (?=if\b)")
CONDITION_WORD = re.compile(r"\b(?:if|when|unless)\b")  # every one cuts a relation (fix round 1, I2)
ASIDES = (", for example ", ", for instance ")  # the only words before a condition word that leave an effect (R2-1)
CUT_COMMA = re.compile(r",(?:(?<!\d,)|(?!\d))")  # a comma, but never one between two digits ("1,000"; R2-2)
TWO_SIDES = ("the quoted spans fall on two sides of an If/When condition; a relation and its quoted ends stay in one "
             "segment (one condition, its consequence or one clause)")
AMBIGUOUS = "the quotes occur more than once and bind in more than one way; quote a longer phrase"
UNCLOSED = "the condition has no comma to end it, so the relation's side is unclear"
GEOGRAPHY = [(re.compile(r"\b(global|world|worldwide)\b", re.I), "World"),
             (re.compile(r"\bpersian gulf\b", re.I), "Persian Gulf"),
             (re.compile(r"\bqatar\b", re.I), "Qatar"),
             (re.compile(r"\bunited states\b|\bu\.s\.(?=\s)", re.I), "United States"),
             (re.compile(r"\bindonesia\b", re.I), "Indonesia")]
BIND_KEYS = ("from", "rel", "to", "none")


# ---------- quotes ----------

def _find(text: str, span: str, where: str) -> list[int]:
    """Every start of span in text (case and spacing aside); refused when there is none."""
    hay, needle = norm(text), norm(span)
    starts = [m.start() for m in re.finditer(re.escape(needle), hay)]
    if not starts:
        raise GraphRefused(f"{where}: {span!r} is not in the field it reads")
    return starts


def _relation(rel: str, where: str) -> tuple[str, str]:
    for pattern, order, meaning in RELATIONS:
        if re.fullmatch(pattern, norm(rel)):
            return order, meaning
    raise GraphRefused(f"{where}: {rel!r} is not a relation the lexicon knows; quote one it knows or bind none")


def _negated_before(text: str, start: int) -> bool:
    words = norm(text)[:start].split()[-3:]
    return any(NEGATORS.fullmatch(w.strip(",;:.")) for w in words)


def _words_of(node: dict) -> list[str]:
    return node.get("words") or []


def _starts(hay: str, needle: str) -> list[int]:
    """Every start of needle in hay (both already normed), overlapping occurrences included."""
    out, i = [], hay.find(needle) if needle else -1
    while i >= 0:
        out.append(i)
        i = hay.find(needle, i + 1)
    return out


def _competitors(ctx: dict) -> list[tuple]:
    """Everything a quote can name, as (node id or None, name, label, words). When ctx carries the registry
    (``entities``), every registry entity competes, drawn or not: a drawn one answers with its node, an undrawn one with
    None, so dropping a competing node from the projection never lets a shorter word win. A unit ctx without the
    registry lets its nodes compete. Nodes with no entity (objects) compete with their own words."""
    nodes = ctx["nodes"]
    if "entities" not in ctx:
        return [(nid, nid, node.get("label"), _words_of(node)) for nid, node in nodes.items()]
    drawn = {node["entity"]: nid for nid, node in nodes.items() if node.get("entity")}
    out = [(drawn.get(eid), eid, ent.get("label"), ent.get("words") or []) for eid, ent in ctx["entities"].items()]
    return out + [(nid, nid, node.get("label"), _words_of(node))
                  for nid, node in nodes.items() if not node.get("entity")]


def _best_nodes(hay: str, start: int, end: int, ctx: dict, skip: tuple = ()) -> list[tuple]:
    """The competitors whose longest word overlapping hay[start:end] is the longest of any: that stretch names those.
    Each is (node id or None when not drawn, name, label).

    A word occurrence [ws, we) overlaps when ws < end and start < we, so a quote that sits inside a longer word names
    that longer word's entity, never the shorter word's. ``skip`` leaves drawn nodes out (the anchor's report)."""
    best, found = 0, []
    for nid, name, label, words in _competitors(ctx):
        if nid is not None and nid in skip:
            continue
        lengths = [len(w) for w in (norm(x) for x in words)
                   if w and any(ws < end and start < ws + len(w) for ws in _starts(hay, w))]
        if not lengths:
            continue
        if max(lengths) > best:
            best, found = max(lengths), [(nid, name, label)]
        elif max(lengths) == best:
            found.append((nid, name, label))
    return found


def _named(winner: tuple) -> str:
    nid, name, label = winner
    return repr(label) if nid is not None else f"{label!r} ({name}, not drawn in this view)"


def _bind_end(span: str, node_id: str, text: str, ctx: dict, where: str) -> None:
    """Refused unless, at every place the field holds the quote, the longest word overlapping it is this node's
    entity's, and only its (a tie names none; an undrawn entity's word wins over a drawn node's shorter one)."""
    hay, needle = norm(text), norm(span)
    starts = _starts(hay, needle)
    if not starts:
        raise GraphRefused(f"{where}: {span!r} is not in the field it reads")
    label = ctx["nodes"][node_id].get("label")
    for start in starts:
        winners = _best_nodes(hay, start, start + len(needle), ctx)
        if not winners:
            raise GraphRefused(f"{where}: {span!r} names none of {label!r}'s words")
        if node_id not in [w[0] for w in winners]:
            raise GraphRefused(f"{where}: {span!r} names {_named(winners[0])}, not {label!r}")
        if len(winners) > 1:
            raise GraphRefused(f"{where}: {span!r} names {' and '.join(_named(w) for w in winners)} equally; "
                               "quote a longer phrase")


def _condition_clauses(text: str) -> list[tuple[int, int]]:
    """The If or When conditions in the field, as [start, end) in normed text, up to the next ", ": an if or when that
    opens the field (after any quotes, brackets or spaces) or follows ", so ", "; " or a sentence end (behind any
    quotes), or an if that follows ", " (``CONDITION_OPENER``). A condition with no comma of its own (none follows, a
    clause break comes first, or the comma opens ", but", ", while" or ", whereas") cannot be split from its
    consequence and is not one."""
    hay, out = norm(text), []
    for m in CONDITION_OPENER.finditer(hay):
        end = hay.find(", ", m.end())
        if end >= 0 and not CLAUSE_BREAK.search(hay[m.end():end]) and not CLAUSE_BREAK.match(hay, end):
            out.append((m.end(), end))
    return out


def _segments(text: str, relation: bool = False) -> list[tuple[int, int, str | None, int | None]]:
    """The field cut into segments, each (start, end, role, k) in normed text (Task 4a). Cuts fall at the start of
    every If or When opener, at each condition's closing comma and at every clause break (``CLAUSE_BREAK``); the comma,
    ";" or "." a cut stands on belongs to no segment. Condition k (``_condition_clauses``) is one segment, role
    "condition"; the text after its comma up to the next cut is its consequence, role "consequence"; any other
    segment has role None.

    For a relation (``relation``, fix round 1, I2) the cuts fail closed: every if, when or unless word cuts too, and
    so does the next comma after it (``CUT_COMMA``: never one between two digits). A word with no comma of its own
    before a clause break or the field's end opens a segment of role "unclosed". A condition's closing ", " is never
    between two digits either: a comma followed by a space cannot be."""
    hay = norm(text)
    clauses = _condition_clauses(text)
    marks = {m.start() for m in CLAUSE_BREAK.finditer(hay)} | {end for _, end in clauses}  # one character each
    openers = {m.end() for m in CONDITION_OPENER.finditer(hay)}
    roles = {start: ("condition", k) for k, (start, _) in enumerate(clauses)}
    roles.update({end + 1: ("consequence", k) for k, (_, end) in enumerate(clauses)})
    for m in CONDITION_WORD.finditer(hay) if relation else ():
        openers.add(m.start())
        found = CUT_COMMA.search(hay, m.end())
        comma = found.start() if found else -1
        if comma < 0 or CLAUSE_BREAK.search(hay, m.end(), comma):
            roles.setdefault(m.start(), ("unclosed", None))
        else:
            marks.add(comma)
    cuts = sorted({0, len(hay)} | openers | marks | {p + 1 for p in marks})
    return [(a, b, *roles.get(a, (None, None))) for a, b in zip(cuts, cuts[1:]) if a not in marks]


def _segment_of(segments: list[tuple], start: int, end: int) -> tuple | None:
    """The segment that holds [start, end), or None when the span crosses a cut."""
    return next((s for s in segments if s[0] <= start and end <= s[1]), None)


def _one_segment(segments: list[tuple], spans: list[tuple[int, int]]):
    """The one segment that holds every span ([start, end) in normed text), or None when a span crosses a cut or the
    spans fall in two segments."""
    found = {_segment_of(segments, start, end) for start, end in spans}
    return found.pop() if len(found) == 1 and None not in found else None


def _its_consequence(condition: tuple, consequence: tuple) -> bool:
    """True when the consequence segment is that condition's own: the text after its comma, up to the next cut."""
    return condition[3] == consequence[3]


def _unclosed(segment: tuple) -> bool:
    """True when a relation's segment is opened by an if, when or unless word with no comma of its own (I2)."""
    return segment[2] == "unclosed"


def _new_condition_between(hay: str, comma: int, start: int) -> bool:
    """True when any if, when or unless word, whatever precedes it, lies between a condition's comma and the effect
    quote at ``start`` (R2-1, fix round 2: deny by default; it replaces round 1's list of coordinating words). Only a
    word directly after ", for example " or ", for instance " (an aside, as in committed h-lng) does not count."""
    return any(not hay.endswith(ASIDES, 0, m.start()) for m in CONDITION_WORD.finditer(hay, comma, start))


def _in_nested_condition(hay: str, segment: tuple, start: int) -> bool:
    """True when the effect quote at ``start`` lies inside a conditional clause nested in its consequence segment: an
    if, when or unless word up to its next ", " or the segment's end (I1c). Such a quote is a condition, not the
    effect."""
    for m in CONDITION_WORD.finditer(hay, segment[0], segment[1]):
        if m.start() > start:
            break
        comma = hay.find(", ", m.end(), segment[1])
        if start < (comma if comma >= 0 else segment[1]):
            return True
    return False


def _in_condition(text: str, span: str) -> bool:
    """True when every place the field holds the quote lies inside an If or When condition."""
    hay, needle = norm(text), norm(span)
    clauses = _condition_clauses(text)
    starts = _starts(hay, needle)
    return bool(starts) and all(any(cs <= p and p + len(needle) <= ce for cs, ce in clauses) for p in starts)


def _joined(first: str | None, then: str) -> str:
    """Two reasons for one binding, the structure's first, so the inspector keeps why the arrow's end is bound."""
    return f"{first}; {then[0].lower()}{then[1:]}" if first else then


def _in_order(starts: list[list[int]], lengths: list[int]) -> list[list[int]]:
    """Every choice of occurrences that follow one another without overlapping, earliest first ([] when none does)."""
    found = [([], -1)]
    for options, length in zip(starts, lengths):
        found = [(chosen + [p], p + length - 1) for chosen, cursor in found for p in options if p > cursor]
    return [chosen for chosen, _ in found]


def _placed(text: str, orders: list[list[int]], lengths: list[int], where: str) -> list[int]:
    """The occurrences a relation binds: of the in-order choices, the ones whose spans lie in one segment (the
    relation's cuts, which fail closed at every if, when or unless word). Refused when none does (naming the clause
    break or the condition crossed); as ambiguous, when they lie in two segments or their segment is a condition with
    no comma of its own; else the first choice in that one segment."""
    segments = _segments(text, relation=True)
    inside = [(chosen, seg) for chosen in orders
              for seg in [_one_segment(segments, [(p, p + n) for p, n in zip(chosen, lengths)])] if seg is not None]
    if not inside:
        first = orders[0]
        if CLAUSE_BREAK.search(norm(text)[min(first):max(p + n for p, n in zip(first, lengths))]):
            raise GraphRefused(f"{where}: the quoted spans are not in one clause; a line never joins two clauses")
        raise GraphRefused(f"{where}: {TWO_SIDES}")
    if len({seg for _, seg in inside}) > 1:
        raise GraphRefused(f"{where}: {AMBIGUOUS}")
    if _unclosed(inside[0][1]):
        raise GraphRefused(f"{where}: {UNCLOSED}")
    return inside[0][0]


def _cause_and_effect(text: str, spans: dict, pos: dict, where: str) -> tuple[int, int | None]:
    """(k, where the ``to`` quote starts or None) for a line an If or When condition directs: the ``from`` quote lies
    inside condition k and the ``to`` quote inside k's own consequence, with no if, when or unless word between k's
    comma and it but an aside's (R2-1) and not inside a condition nested in the consequence (I1c). Refused when a
    quoted end is outside every condition or consequence, when the two fall in different conditions, and, as
    ambiguous, when they bind in two."""
    hay, clauses, segments = norm(text), _condition_clauses(text), _segments(text)
    if not any(seg[2] == "condition" for seg in segments):
        raise GraphRefused(f"{where}: an If or When sentence with no comma of its own cannot be split into cause and "
                           "effect")

    def inside(key: str, role: str) -> list[tuple]:
        n = len(norm(spans[key]))
        return [(seg, p) for p in pos[key] for seg in [_segment_of(segments, p, p + n)] if seg and seg[2] == role]

    causes = inside("from", "condition") if "from" in spans else [(None, None)]
    effects = inside("to", "consequence") if "to" in spans else [(None, None)]
    if not causes:
        raise GraphRefused(f"{where}: {spans['from']!r} is not in the condition (an If or When clause, before its "
                           "comma)")
    if not effects:
        raise GraphRefused(f"{where}: {spans['to']!r} is not in the consequence (after an If or When condition's "
                           "comma)")
    if "to" in spans:
        effects = [(seg, p) for seg, p in effects if not _new_condition_between(hay, clauses[seg[3]][1], p)]
        if not effects:
            raise GraphRefused(f"{where}: a new If, When or Unless condition begins between the condition's comma and "
                               f"{spans['to']!r}, so it is not that condition's effect")
        effects = [(seg, p) for seg, p in effects if not _in_nested_condition(hay, seg, p)]
        if not effects:
            raise GraphRefused(f"{where}: {spans['to']!r} lies inside an If, When or Unless clause nested in the "
                               "consequence, so it is a condition, not the effect")
    pairs = [((cause or effect)[3], at) for cause, _ in causes for effect, at in effects
             if cause is None or effect is None or _its_consequence(cause, effect)]
    if not pairs:
        raise GraphRefused(f"{where}: the quoted spans fall in two different If/When conditions: {spans['to']!r} is "
                           f"not in the consequence of the condition that holds {spans['from']!r}")
    if len({k for k, _ in pairs}) > 1:
        raise GraphRefused(f"{where}: {AMBIGUOUS}")
    return pairs[0]


def named_in(value: str, ctx: dict) -> list[tuple]:
    """What a whole text names by the longest-word rule: [(node id or None when not drawn, name, label)]. The view
    uses it for an observation with no figure of its node and for a gap: the text must name the node."""
    return _named_in(value, ctx)


def describe(winner: tuple) -> str:
    return _named(winner)


# ---------- structure: ends the object's own fields fix ----------

def _named_in(value: str, ctx: dict, skip: tuple = ()) -> list[tuple]:
    """The competitors a whole name or title names: the longest word found in it wins (``_best_nodes``)."""
    hay = norm(value)
    return _best_nodes(hay, 0, len(hay), ctx, skip)


def _anchor_rule(edge: dict, value, rec: dict, ctx: dict, where: str) -> tuple[bool, bool, str]:
    frm, to = ctx["nodes"][edge["from"]], ctx["nodes"][edge["to"]]
    if frm.get("type") != "event" or frm.get("over") != edge["to"]:
        raise GraphRefused(f"{where}: the anchor runs from the report to the node it is drawn over")
    title = rec.get("text")
    winners = _named_in(title, ctx, skip=(edge["from"],)) if isinstance(title, str) else []
    if [w[0] for w in winners] != [edge["to"]]:
        named = _named(winners[0]) if len(winners) == 1 else \
            (f"{len(winners)} nodes equally" if winners else "no node")
        raise GraphRefused(f"{where}: the report's title {title!r} names {named}, not {to.get('label')!r}; "
                           "the anchor runs to the node the title names")
    return True, True, "The report's subject, drawn from the report"


def _to_name_rule(edge: dict, value, rec: dict, ctx: dict, where: str) -> tuple[bool, bool, str]:
    to = ctx["nodes"][edge["to"]]
    winners = _named_in(value, ctx) if isinstance(value, str) else []
    ids = [w[0] for w in winners]
    if len(ids) > 1 and edge["to"] in ids:
        raise GraphRefused(f"{where}: the object's party {value!r} names {len(ids)} nodes equally")
    if ids != [edge["to"]]:
        undrawn = [_named(w) for w in winners if w[0] is None]
        extra = f"; its words name {undrawn[0]}" if undrawn else ""
        raise GraphRefused(f"{where}: the object names {value!r} at this end, not {to.get('label')!r}{extra}")
    return False, True, f"The object names {value!r} as the party at the arrow's end"


# Each rule reads one structure fact a read rule records and returns (from bound, to bound, how); it refuses when the
# fact names other nodes. Rules run in this order and the last one that explains the binding gives ``how``. Stage 3
# adds ``from_event``, ``bears_on`` and ``chain_mechanism`` here, after ``to_name``; ``direction`` does not change.
STRUCTURE_RULES = {"anchor": _anchor_rule, "to_name": _to_name_rule}


def _structure_ends(edge: dict, rec: dict, ctx: dict) -> tuple[bool, bool, str | None]:
    """(from bound, to bound, how) from the object's structure; a fact no rule reads is refused, never ignored."""
    structure = rec.get("structure") or {}
    where = f"edge {edge.get('id')}"
    unknown = sorted(set(structure) - set(STRUCTURE_RULES))
    if unknown:
        raise GraphRefused(f"{where}: no rule reads the structure fact {unknown[0]!r}; it arrives with code")
    from_ok = to_ok = False
    how = None
    for key, rule in STRUCTURE_RULES.items():
        if key in structure:
            f, t, h = rule(edge, structure[key], rec, ctx, where)
            from_ok, to_ok, how = from_ok or f, to_ok or t, h or how
    return from_ok, to_ok, how


# ---------- direction ----------

def _spans(edge: dict, where: str) -> dict:
    if "bind" not in edge:
        raise GraphRefused(f"{where}: every line declares bind (spans, {{}} or {{\"none\": why}})")
    bind = edge["bind"]
    if not isinstance(bind, dict):
        raise GraphRefused(f"{where}: bind must be an object")
    unknown = sorted(set(bind) - set(BIND_KEYS))
    if unknown:
        raise GraphRefused(f"{where}: bind has unknown key {unknown[0]!r}; it holds only {', '.join(BIND_KEYS)}")
    for key in BIND_KEYS:
        if key in bind and not isinstance(bind[key], str):
            raise GraphRefused(f"{where}: bind {key!r} must be a quote (a string)")
    if "none" in bind and not bind["none"].strip():
        raise GraphRefused(f"{where}: bind none must give the reason the source states no direction")
    return {k: bind[k] for k in ("from", "rel", "to") if bind.get(k)}


def _check_ends(edge: dict, ctx: dict, where: str) -> None:
    """Both ends are node ids of this view, and they differ: a line joins two nodes."""
    for end in ("from", "to"):
        node = edge.get(end)
        if not isinstance(node, str):
            raise GraphRefused(f"{where}: its {end} end must be a node id (a string), not {node!r}")
        if node not in ctx["nodes"]:
            raise GraphRefused(f"{where}: no node {node!r} at its {end} end")
    if edge["from"] == edge["to"]:
        raise GraphRefused(f"{where}: the line runs from {edge['from']!r} to itself; a line joins two nodes")


def direction(edge: dict, rec: dict, ctx: dict) -> dict:
    """The line's direction binding: {"level", "how"}; refused when a quote or the structure contradicts the drawing."""
    where = f"edge {edge.get('id')}"
    _check_ends(edge, ctx, where)
    spans = _spans(edge, where)
    bind = edge["bind"]
    structure = rec.get("structure") or {}
    text = rec.get("bind_text") or rec.get("search") or rec["text"]
    pos = {k: _find(text, v, where) for k, v in spans.items()}
    for end_key in ("from", "to"):
        if end_key in spans:
            _bind_end(spans[end_key], edge[end_key], text, ctx, where)
    if "none" in bind:
        if rec["state"] == "supported":
            raise GraphRefused(f"{where}: a line the source states must bind its direction; none is for reasoning only")
        if structure:
            raise GraphRefused(f"{where}: the object's structure fixes this direction; it cannot be dropped")
        if "from" not in spans or "to" not in spans:
            raise GraphRefused(f"{where}: with no direction, both ends must still be quoted from the field")
        return {"level": "assistant", "how": f"The source does not state a direction: {bind['none']}"}
    from_ok, to_ok, how = _structure_ends(edge, rec, ctx)
    directed = bool(structure) and (from_ok or to_ok)
    opening = CONDITIONAL.match(norm(text))  # the field opens with If or When (after any quotes or brackets)
    by_condition = False  # the start is bound inside an If or When condition
    if "rel" in spans:
        order, meaning = _relation(spans["rel"], where)
        role = {"F": "from", "R": "rel", "T": "to"}
        seq = [role[c] for c in order if role[c] in pos]
        lengths = [len(norm(spans[k])) for k in seq]
        orders = _in_order([pos[k] for k in seq], lengths)
        if not orders:
            raise GraphRefused(f"{where}: in {rec['pointer']} the quoted ends run the other way "
                               f"({' then '.join(seq)} expected)")
        chosen = _placed(text, orders, lengths, where)
        for k, p in list(zip(seq, chosen))[1:]:
            if _negated_before(text, p):
                raise GraphRefused(f"{where}: the predicate is negated before {spans[k]!r}; "
                                   "a drawing never states it as a link")
        how = _joined(how, f"The source's phrase {spans['rel']!r} ({meaning}) fixes the direction")
        directed = True
    elif ("from" in pos or "to" in pos) and (opening or ("from" in pos and "to" in pos and _condition_clauses(text))):
        k, effect = _cause_and_effect(text, spans, pos, where)
        if effect is not None and _negated_before(text, effect):
            raise GraphRefused(f"{where}: the consequence is negated before {spans['to']!r}")
        said = ("The source's If or When sentence puts the cause before its first comma"
                if opening and _condition_clauses(text)[k][0] == opening.end()
                else "The source's If or When clause puts the cause before its comma")
        how, directed, by_condition = _joined(how, said), True, "from" in spans
    elif "to" in pos and structure.get("from_event"):  # reached once stage 3 adds the from_event rule
        if _negated_before(text, pos["to"][0]):
            raise GraphRefused(f"{where}: the event's text is negated before {spans['to']!r}")
    elif spans and not directed:
        raise GraphRefused(f"{where}: quotes alone bind no direction; quote a relation or an If or When sentence")
    # A start quoted with no relation and not bound by a condition above binds only inside an If or When condition.
    lone_start = "from" in spans and "rel" not in spans and not by_condition
    unbound = ""
    if lone_start and _in_condition(text, spans["from"]):
        how = f"{how}; the line starts where the object's own words put it: {spans['from']!r}"
    elif lone_start:
        unbound = f"; {spans['from']!r} is not inside an If or When condition, so it does not bind the start"
    from_bound = from_ok or ("from" in spans and not unbound)
    to_bound = to_ok or "to" in spans
    if not directed or not to_bound:
        raise GraphRefused(f"{where}: nothing in the source fixes this line's direction; bind none with the reason")
    if from_bound:
        return {"level": "source", "how": how}
    if rec["state"] == "supported":
        raise GraphRefused(f"{where}: a line the source states needs both ends bound{unbound}")
    start = ctx["nodes"][edge["from"]].get("label")
    return {"level": "partial", "how": f"{how}{unbound}. The assistant placed the line's start at {start!r}; "
                                       "the source names only the other end"}


# ---------- scope ----------

def geography_of(text: str) -> set[str]:
    return {name for pattern, name in GEOGRAPHY if pattern.search(text)}


def figure_scope(figure: dict, node: dict | None, endpoint: bool, where: str) -> None:
    """Refused unless the figure's whole and period describe the node it is said to describe."""
    if node is None:
        if endpoint:
            raise GraphRefused(f"{where}: a figure on a stated line must describe one of the line's ends")
        return
    measure = node.get("measure")
    if not measure:
        raise GraphRefused(f"{where}: {node.get('label')!r} has no measure, so no figure can describe it")
    whole = figure.get("whole") or ""
    missing = [w for w in measure.get("population", []) if not contains(whole, w)]
    if missing:
        raise GraphRefused(f"{where}: figure {figure['id']} is about {whole!r}, not {missing[0]!r} "
                           f"({node.get('label')})")
    if measure.get("geography"):
        found = geography_of(whole)
        if found != {measure["geography"]}:
            raise GraphRefused(f"{where}: figure {figure['id']} covers {sorted(found) or 'no stated place'}, "
                               f"not {measure['geography']} ({node.get('label')})")
    if measure.get("period"):
        period = figure.get("period") or ""
        if not str(period).startswith(measure["period"]):
            raise GraphRefused(f"{where}: figure {figure['id']} is for {period or 'no stated period'}, "
                               f"not {measure['period']} ({node.get('label')})")


def check_figures(evidence: list, mapping: dict, ctx: dict, ends: tuple, stated: bool, where: str) -> None:
    """Every figure in the evidence names the node it describes (``mapping``: figure id -> node id or None), and fits
    it. On a stated line (``stated``) that node must be one of the line's ``ends``."""
    if not isinstance(mapping, dict):
        raise GraphRefused(f"{where}: figures must map each figure id to the node it describes")
    figures = [ev for ev in evidence if ev["kind"] in ("figure", "computed figure")]
    unnamed = [f["id"] for f in figures if f["id"] not in mapping]
    if unnamed:
        raise GraphRefused(f"{where}: figure {unnamed[0]} must name the node it describes (figures)")
    cited = {f["id"] for f in figures}
    stray = [key for key in mapping if key not in cited]
    if stray:
        raise GraphRefused(f"{where}: figures names {stray[0]!r}, which this field does not cite as a figure")
    for fig in figures:
        target = mapping[fig["id"]]
        if target is not None and not isinstance(target, str):
            raise GraphRefused(f"{where}: figure {fig['id']} must name a node id or null, not {target!r}")
        if target is not None and target not in ctx["nodes"]:
            raise GraphRefused(f"{where}: figure {fig['id']} names no node {target!r}")
        if stated and target is None:
            raise GraphRefused(f"{where}: figure {fig['id']} must describe one of the line's ends; "
                               "it is on a stated line")
        if stated and target not in ends:
            raise GraphRefused(f"{where}: figure {fig['id']} describes {target!r}, "
                               "which is not an end of this stated line")
        figure_scope(fig, ctx["nodes"].get(target), stated and bool(ends), where)
