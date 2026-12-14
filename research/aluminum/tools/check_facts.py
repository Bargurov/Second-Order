"""Checker for the aluminium research package (research/aluminum/). Reads local files only; changes nothing.

It confirms:
- every retained file's size and SHA-256 against sources.json, and that each 8-K cover names exhibit 99.1;
- that every fact has one kind, one quantity type, a period, a geography, a stage and a definition;
- that every reported, outlook or source-stated mechanism record quotes its source verbatim on the stated page (PDF,
  HTML), or matches its cell (XLSX) or row (CSV), and that its printed value occurs in its quote;
- that every number agrees with its printed value;
- that every calculation recomputes from its inputs, rounded half-even to its stated places;
- the package's rules: an output-and-capacity calculation is a ratio flagged "not a utilisation rate" and never a
  difference; no stock is combined with another quantity; mixed periods or geographies are declared; no fact uses a
  source outside sources.json or one the owner did not approve; no JRC quote is followed, within 1,000 characters, by an IAI citation; an
  interpretation is an AI draft naming the records it reads; a mechanism names its conditions;
- that every pair of records stating the same figure agrees (after a stated unit scale, within a stated rounding
  tolerance);
- that each part of the chain's rule of thumb (quantity "rule part") has its number as a whole word of the note it
  is read from;
- that a reused source matches the entry of its thesis (content/theses/<thesis>/v1.json) in url, sha256, bytes and
  approval_id, and carries no attempt of its own;
- that the package's review field is present and null (the owner has not reviewed it);
- that every id a record names in based_on exists (a calculation names there the records its statement restates);
- that every fact id cited in the package's Markdown files exists.

Without the private retained files (data/), or without pypdf for PDFs, the file and quote checks are skipped; the
run then ends INCOMPLETE (exit code 2), never OK.

What it does not verify: that a record's statement, period, geography, stage or unit says no more than its quote,
or which of several figures in a quoted table row is meant. Those were read by hand in the independent review. Run from the repository root: python -I research/aluminum/tools/check_facts.py [facts.json [sources.json]]
"""
import ast
import hashlib
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_text  # noqa: E402

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[1]
KINDS = {"reported", "outlook", "calculation", "mechanism", "interpretation"}
QUANTITIES = {"output", "capacity", "stocks", "reserves", "price", "intensity", "share", "count", "money", "ratio",
              "energy", "consumption", "trade", "date", "text", "rule part"}
STAGES = {"bauxite", "alumina", "smelting", "secondary", "fabrication", "use", "power", "chain", "company"}
PREFIX = {"reported": "r.", "outlook": "g.", "calculation": "c.", "mechanism": "m.", "interpretation": "i."}
NOT_APPROVED = {"usgs-mis-2026-07", "crs-r49496", "fr-proclamations-2025", "rio-20f-2025", "hydro-iar-2025", "iai"}
NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")
ID = re.compile(r"^[rgcmi]\.[a-z0-9]+(?:[.-][a-z0-9]+)*$")


class Run:
    def __init__(self):
        self.errors, self.skipped, self.counts = [], {}, {}

    def err(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def skip(self, what):
        self.skipped[what] = self.skipped.get(what, 0) + 1

    def count(self, what):
        self.counts[what] = self.counts.get(what, 0) + 1


def plain(printed: str):
    """The decimal a printed figure states, or None: commas, $, %, ¢ and spaces removed; (x) is negative."""
    text = printed.strip().replace(",", "").replace("$", "").replace("%", "").replace("¢", "").strip()
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").strip()
    if not NUMBER.match(text):
        return None
    return -Decimal(text) if negative else Decimal(text)


def check_sources(run, sources):
    have = {}
    for s in sources:
        files = [(s["retained"], s["bytes"], s["sha256"], "file")]
        if s.get("cover"):
            c = s["cover"]
            files.append((c["retained"], c["bytes"], c["sha256"], "cover"))
        present = True
        for path, size, digest, what in files:
            f = REPO / path
            if not f.exists():
                run.skip("retained file missing (private data/ not present)")
                present = False
                continue
            data = f.read_bytes()
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                run.err(s["id"], f"{what} {path} does not match its recorded size and SHA-256")
            else:
                run.count("files verified")
        if present and s.get("cover"):
            cover = " ".join(source_text.cover_pages(s["id"]))
            if "99.1" not in cover:
                run.err(s["id"], "the 8-K cover does not name exhibit 99.1")
            else:
                run.count("8-K covers naming exhibit 99.1")
        have[s["id"]] = present
    return have


def check_reused(run, sources):
    """A source with `reused` matches the entry it names in its thesis, and was not acquired for this package."""
    for s in sources:
        reused = s.get("reused")
        if not reused:
            continue
        sid = s["id"]
        if s.get("attempt") is not None:
            run.err(sid, "a reused source has attempt null: it was not acquired again")
        path = REPO / "content" / "theses" / reused["thesis"] / "v1.json"
        entry = next((e for e in json.loads(path.read_text(encoding="utf-8"))["sources"]
                      if e.get("id") == reused["source"]), None)
        if entry is None:
            run.err(sid, f"{reused['thesis']} thesis has no source {reused['source']}")
            continue
        for key in ("url", "sha256", "bytes", "approval_id"):
            if s.get(key) != entry.get(key):
                run.err(sid, f"{key} differs from the {reused['thesis']} thesis entry {reused['source']}")
        run.count("reused sources matching their thesis")


def safe_eval(expression: str, values: dict) -> Decimal:
    tree = ast.parse(expression, mode="eval")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = ev(node.left), ev(node.right)
            return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b}.get(type(node.op)) if not isinstance(
                node.op, ast.Div) else a / b
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        if isinstance(node, ast.Name):
            return values[node.id]
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return Decimal(str(node.value))
        raise ValueError(f"not allowed in a formula: {ast.dump(node)[:40]}")
    return ev(tree)


def subtractions(expression: str):
    """For each subtraction in the formula, the input names on its left and on its right."""
    out = []
    for node in ast.walk(ast.parse(expression, mode="eval")):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
            names = lambda n: {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}  # noqa: E731
            out.append((names(node.left), names(node.right)))
    return out


def is_ratio(expression: str) -> bool:
    body = ast.parse(expression, mode="eval").body
    if isinstance(body, ast.BinOp) and isinstance(body.op, ast.Mult):
        body = body.left if isinstance(body.left, ast.BinOp) else body.right
    return isinstance(body, ast.BinOp) and isinstance(body.op, ast.Div)


def check_fact(run, f, facts, sources, have, page_cache):
    fid = f.get("id", "?")
    for key in ("id", "kind", "quantity", "statement", "period", "geography", "stage", "definition"):
        if not f.get(key):
            run.err(fid, f"missing {key}")
    kind = f.get("kind")
    if kind not in KINDS:
        return run.err(fid, f"kind {kind!r} is not one of {sorted(KINDS)}")
    if not ID.match(fid) or not fid.startswith(PREFIX[kind]):
        run.err(fid, f"id must start with {PREFIX[kind]} and use lower-case words")
    if f.get("quantity") not in QUANTITIES:
        run.err(fid, f"quantity {f.get('quantity')!r} unknown")
    if f.get("stage") not in STAGES:
        run.err(fid, f"stage {f.get('stage')!r} unknown")
    run.count(f"facts: {kind}")
    if f.get("value") is not None and f.get("number") is not None:
        p = plain(f["value"])
        if p is None or p != Decimal(f["number"]):
            run.err(fid, f"number {f['number']} does not equal the printed value {f['value']!r}")
    loc_note = (f.get("locator") or {}).get("note")
    if f.get("quantity") == "rule part" and (f.get("locator") or {}).get("csv") and loc_note and f.get("number"):
        if not re.search(rf"(?<![\w.]){re.escape(f['number'])}(?![\w.])", loc_note):
            run.err(fid, f"number {f['number']} is not a whole word of the quoted note")
        else:
            run.count("rule numbers found in their note")
    if kind == "interpretation" and f.get("ai_draft") is not True:
        run.err(fid, "an interpretation must carry ai_draft: true")
    if kind == "interpretation" or (f.get("mechanism") or {}).get("stated_by") == "assistant":
        if not f.get("based_on"):
            run.err(fid, "an assistant's reading needs based_on: the ids it reads")
    for ref in f.get("based_on") or []:  # on any record: a calculation names there what its statement restates
        if ref not in facts:
            run.err(fid, f"based_on {ref} does not exist")
    if kind == "mechanism":
        m = f.get("mechanism") or {}
        if not (m.get("if") and m.get("then") and m.get("conditions") and m.get("stated_by")):
            run.err(fid, "a mechanism needs if, then, conditions and stated_by")
        if m.get("stated_by") not in ("assistant", "source"):
            run.err(fid, "stated_by is 'assistant' or 'source'")
        if m.get("stated_by") == "assistant" and f.get("ai_draft") is not True:
            run.err(fid, "an assistant's mechanism must carry ai_draft: true")
    if kind == "calculation":
        return check_calc(run, f, facts)
    needs_source = kind in ("reported", "outlook") or (kind == "mechanism" and (f.get("mechanism") or {}).get(
        "stated_by") == "source")
    if not needs_source:
        return
    sid = f.get("source")
    if sid in NOT_APPROVED or sid not in sources:
        return run.err(fid, f"source {sid!r} is not an approved package source")
    loc = f.get("locator") or {}
    if not have.get(sid):
        return run.skip("quote checks without the retained file")
    if sid not in page_cache:
        page_cache[sid] = source_text.pages(sid)
    pages = page_cache[sid]
    if pages is None:
        return run.skip("PDF quote checks without pypdf")
    kind_file = source_text.FILES[sid][0]
    if kind_file == "xlsx":
        cell = pages.get(loc.get("sheet"), {}).get(loc.get("cell"))
        got, want = (cell or "").strip(), (loc.get("printed") or "").strip()
        same = got == want or (plain(got) is not None and plain(want) is not None and plain(got) == plain(want))
        if not same:
            run.err(fid, f"cell {loc.get('sheet')}!{loc.get('cell')} holds {cell!r}, not {want!r}")
        elif f.get("value") is not None and plain(f["value"]) != plain(got) and f["value"].strip() != got:
            run.err(fid, f"value {f['value']!r} differs from the cell {got!r}")
        else:
            run.count("cells matched")
        return
    if kind_file == "csv":
        key = loc.get("csv") or {}
        rows = [r for r in pages[1:] if r[0] == key.get("chapter") and r[3] == key.get("country")
                and r[5] == key.get("detail") and r[7] == key.get("year")]
        if len(rows) != 1:
            return run.err(fid, f"{len(rows)} CSV rows match {key}")
        if rows[0][8] != loc.get("printed"):
            return run.err(fid, f"the CSV row prints {rows[0][8]!r}, not {loc.get('printed')!r}")
        if f.get("value") is not None and f["value"] != rows[0][8]:
            run.err(fid, "value differs from the CSV cell")
        if loc.get("note") and source_text.normal(loc["note"]) not in source_text.normal(" ".join(rows[0][9:])):
            run.err(fid, "the quoted note is not in the row's notes")
        return run.count("CSV rows matched")
    page, quote = loc.get("page"), loc.get("quote")
    if not isinstance(page, int) or not quote or not (1 <= page <= len(pages)):
        return run.err(fid, "a page locator needs a page number in range and a quote")
    text, q = pages[page - 1], source_text.normal(quote)
    pos = text.find(q)
    if pos < 0:
        where = [i + 1 for i, t in enumerate(pages) if q in t]
        return run.err(fid, f"quote not on page {page}" + (f" (found on {where})" if where else " (not found)"))
    run.count("quotes found on their page")
    if f.get("value") is not None and source_text.normal(f["value"]) not in q:
        run.err(fid, f"printed value {f['value']!r} is not in the quote")
    if sid == "jrc-2024":
        after = text[pos: pos + len(q) + 1000]
        if "International Aluminium" in after or "IAI" in after:
            run.err(fid, "this JRC passage cites IAI; IAI-derived figures are outside the package")


def check_calc(run, f, facts):
    fid = f["id"]
    formula = f.get("formula") or {}
    expr, inputs, places = formula.get("expression"), formula.get("inputs") or {}, formula.get("places")
    if not expr or not inputs or places is None:
        return run.err(fid, "a calculation needs formula.expression, inputs and places")
    values, used = {}, []
    for name, ref in inputs.items():
        src = facts.get(ref)
        if src is None:
            return run.err(fid, f"input {ref} does not exist")
        if src.get("number") is None:
            return run.err(fid, f"input {ref} has no number")
        values[name] = Decimal(src["number"])
        used.append(src)
    try:
        result = safe_eval(expr, values)
    except (ValueError, KeyError, ZeroDivisionError) as exc:
        return run.err(fid, f"formula does not evaluate ({exc})")
    shown = str(result.quantize(Decimal(1).scaleb(-places), ROUND_HALF_EVEN))
    if shown != f.get("number"):
        return run.err(fid, f"recomputes to {shown}, not {f.get('number')}")
    run.count("calculations recomputed")
    qs = {u["quantity"] for u in used}
    quantity_of = {name: facts[ref]["quantity"] for name, ref in inputs.items()}
    if {"capacity", "output"} <= qs:
        if not is_ratio(expr) or f.get("ratio_not_utilisation") is not True:
            run.err(fid, "output with capacity must be a ratio flagged ratio_not_utilisation (never a difference)")
        for left, right in subtractions(expr):
            sides = ({quantity_of[n] for n in left}, {quantity_of[n] for n in right})
            if ("output" in sides[0] and "capacity" in sides[1]) or ("capacity" in sides[0] and "output" in sides[1]):
                run.err(fid, "a subtraction sets output against capacity; their difference is not idle capacity")
    if "stocks" in qs and len(qs) > 1:
        run.err(fid, "a stock is combined with another quantity")
    if len({u["period"] for u in used}) > 1 and not f.get("mixed_periods"):
        run.err(fid, "inputs from different periods need mixed_periods to say why")
    if len({u["geography"] for u in used}) > 1 and f.get("quantity") != "share" and not f.get("mixed_geography"):
        run.err(fid, "inputs from different geographies need mixed_geography to say why")


def main() -> int:
    run = Run()
    facts_path = Path(sys.argv[1]) if len(sys.argv) > 1 else PKG / "facts.json"
    doc = json.loads(facts_path.read_text(encoding="utf-8"))
    sources_path = Path(sys.argv[2]) if len(sys.argv) > 2 else PKG / "sources.json"
    sources = {s["id"]: s for s in json.loads(sources_path.read_text(encoding="utf-8"))["sources"]}
    if "review" not in doc or doc["review"] is not None:
        run.err("review", "the package's review field must be present and null until the owner has reviewed it")
    check_reused(run, sources.values())
    have = check_sources(run, sources.values())
    facts = {}
    for f in doc["facts"]:
        if f.get("id") in facts:
            run.err(f.get("id"), "duplicate id")
        facts[f.get("id")] = f
    cache = {}
    for f in doc["facts"]:
        check_fact(run, f, facts, sources, have, cache)
    for pair in doc.get("pairs", []):
        a, b = facts.get(pair["a"]), facts.get(pair["b"])
        if a is None or b is None:
            run.err(f"pair {pair['a']}/{pair['b']}", "a member does not exist")
            continue
        tol = Decimal(pair.get("tolerance", "0"))
        sa, sb = Decimal(pair.get("a_scale", "1")), Decimal(pair.get("b_scale", "1"))
        if a.get("number") is None or b.get("number") is None or \
                abs(Decimal(a["number"]) * sa - Decimal(b["number"]) * sb) > tol:
            run.err(f"pair {pair['a']}/{pair['b']}", "the two records do not agree")
        else:
            run.count("pairs agreeing")
    for md in sorted(PKG.glob("*.md")):
        for ref in re.findall(r"`([rgcmi]\.[a-z0-9.-]+)`", md.read_text(encoding="utf-8")):
            if ref not in facts:
                run.err(md.name, f"cites {ref}, which does not exist")
            else:
                run.count("ids cited in the notes")
    for what, n in sorted(run.counts.items()):
        print(f"  {what}: {n}")
    for what, n in sorted(run.skipped.items()):
        print(f"  skipped, {what}: {n}")
    for e in run.errors:
        print("ERROR", e)
    if run.errors:
        print(f"{len(run.errors)} errors")
        return 1
    if run.skipped:
        print("INCOMPLETE: no errors in what was checked, but some checks were skipped (see above)")
        return 2
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
