"""thesis-0.2: the parts a version adds to thesis-0.1's 24 fields, checked strictly against the version's own figures,
passages, sources and ids (thesis_sections passes them in before its all-used check).

chain {plain, cells}: the supply chain read stage by stage. Exactly 25 cells, one per stage (STAGES, in order) and
question (QUESTIONS, in order), stage by stage. Each cell's question is asked of the whole stage, worldwide. A covered
cell answers it from what it cites: a statement (stated or interpretation, citing at least one figure or passage), the
period it describes and its scope, both author text held to the cited items and their sources' edition text (so "as of
the commentary of 2 March 2026" may name the source's date). A partial cell answers it only for one company, one
country or part of the question: the same statement, period and scope (the scope says what was measured), and what is
missing (author text stating no figures). A cell that is not covered says why (author text stating no figures) and
carries nothing else. Units are the cited figures' own.

readings {plain, together, items}: exactly two readings shown side by side, each the author's (interpretation, citing
at least one item) with its economic logic (TOPICS: reasoning marked as such, citing nothing and stating no figures;
every topic appears in at least one reading, once per reading) and what would weaken it (author text stating no
figures, optionally naming the reasons, risks or conditions that would show it). together is one interpretation, citing
at least one item, of how the two readings relate.

observations {plain, items, through, separate}: dated short-term observations, each a source statement (stated,
citing at least one item) with as_of, author text held like a cell's period. through is the author's line (an
interpretation citing only items the observations cite) saying how far the saved observations reach and what period
each price describes: held to its items, their sources' edition text and those sources' edition dates, and naming the
latest edition date of every source the observations cite, written "2 March 2026". separate lists the links (use
"link") shown apart from the observations, such as a later forecast that is not retained.

references: sources outside the retained set, never read by the app. use "link" (shown as a link beside its cells) or
"not_used" (a source decision: shown with its reason, carrying no note, check or contrast). A note states only the
direction a link's publisher gives, attributed (the claim word "forecast" is allowed there, naming another's
forecast), and only when the original was checked (checked: the day, what was read and its SHA-256); a note and a
scope state no figure but the listed years, so a quantity cannot enter. contrast is an optional statement citing
retained items, setting the link beside what the thesis cites.

Covered and partial cells, readings, together, observations, through and contrasts are elements (thesis_chain_view);
their ids share the version's namespace: cell-<stage>-<question>, the readings' and observations' ids,
readings-together, observations-through and reference-<id>. Raises thesis_rules.ThesisRefused (500).
"""
import re
from urllib.parse import urlsplit

from .thesis_rules import author_text, check, free_text, held_to, no_figures
from .thesis_sections import (MAX_LABEL, MAX_PLAIN, MAX_TITLE, YEAR, _attribution, allowed, day, fields, ident,
                              items)

THESIS_VERSION = "thesis-0.2"
FIELDS = {"chain", "readings", "observations", "references"}
STAGES = (("mining", "Mining"), ("concentrate", "Concentrate market"), ("smelting-refining", "Smelting and refining"),
          ("semis", "Semi-finished products"), ("end-use", "End use"))
QUESTIONS = (("quantity", "Quantity"), ("price", "Price at this stage"), ("control", "Who controls it"),
             ("rigidity", "Short-run rigidity"), ("inventories", "Inventories"))
TOPICS = (("supply-rigidity", "Supply rigidity"), ("scarcity-rent", "Scarcity rent"),
          ("shutdown-conditions", "Shutdown conditions"))
COVERAGE = ("covered", "partial", "not_covered")
ANSWERED = ("covered", "partial")  # The cells that cite: elements.
USES = ("link", "not_used")
CELL_STATUSES = ("stated", "interpretation")
TOGETHER_ID = "readings-together"
THROUGH_ID = "observations-through"
SHA256 = re.compile(r"[0-9a-f]{64}")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
MAX_REASON, MAX_SCOPE = 600, 300

CELL_FIELDS = {"stage", "question", "coverage", "statement", "period", "scope", "reason", "missing"}
READING_FIELDS = {"id", "title", "statement", "logic", "weakened_by"}
LOGIC_FIELDS = {"topic", "text"}
WEAKENER_FIELDS = {"text", "refs"}
OBSERVATIONS_FIELDS = {"plain", "items", "through", "separate"}
OBSERVATION_FIELDS = {"id", "as_of", "statement"}
REFERENCE_FIELDS = {"id", "use", "publisher", "title", "url", "published_on", "cells", "scope", "reason", "years",
                    "note", "checked", "contrast"}
CHECKED_FIELDS = {"on", "what", "sha256"}


def cell_id(stage: str, question: str) -> str:
    return f"cell-{stage}-{question}"


def cell_keys() -> list[tuple[str, str]]:
    """Every (stage, question), stage by stage: the cells' required order."""
    return [(stage, question) for stage, _ in STAGES for question, _ in QUESTIONS]


def _items(elements, cites: list[str]) -> list[dict]:
    return [elements.figures.get(name) or elements.passages[name] for name in cites]


def _cited(elements, value: object, where: str, statuses: tuple[str, ...]) -> tuple[dict, str]:
    """A statement of one of ``statuses`` citing at least one item, and the text other fields citing the same items may
    state: the items' own figures and quotes and their sources' edition text."""
    statement = elements.statement(value, where)
    check(statement["status"] in statuses, f"{where}.status", f"expected one of {list(statuses)}")
    cited = _items(elements, statement["cites"])
    editions = " ".join(dict.fromkeys(elements.sources[item["source"]]["edition"] for item in cited))
    return statement, f"{allowed(cited)} {editions}"


def day_words(iso: str) -> str:
    """An ISO day as the page writes it: "2026-03-02" -> "2 March 2026" (English month names, whatever the locale)."""
    year, month, number = iso.split("-")
    return f"{int(number)} {MONTHS[int(month) - 1]} {year}"


def _https(value: object, where: str) -> None:
    text = free_text(value, where, 500)
    try:
        parts = urlsplit(text)
        valid = parts.scheme == "https" and bool(parts.hostname) and parts.port is None and " " not in text and \
            "@" not in text
    except ValueError:
        valid = False
    check(valid, where, "expected an https address without credentials or a port")


def _chain(value: object, elements, taken: set) -> None:
    chain = fields(value, {"plain", "cells"}, "chain")
    no_figures(author_text(chain["plain"], "chain.plain", MAX_PLAIN), "chain.plain")
    for number, ((stage, question), cell) in enumerate(zip(cell_keys(), items(chain["cells"], "chain.cells", 25, 25))):
        where = f"chain.cells[{number}]"
        fields(cell, CELL_FIELDS, where)
        check(cell["stage"] == stage and cell["question"] == question, where,
              f"expected the cell of stage {stage} and question {question}: 25 cells, stage by stage")
        where = f"chain.cells[{cell_id(stage, question)}]"
        taken.add(ident(cell_id(stage, question), f"{where}.id", taken))
        check(cell["coverage"] in COVERAGE, f"{where}.coverage", f"expected one of {list(COVERAGE)}")
        if cell["coverage"] in ANSWERED:
            _, text = _cited(elements, cell["statement"], f"{where}.statement", CELL_STATUSES)
            held_to(author_text(cell["period"], f"{where}.period", MAX_LABEL), text, f"{where}.period")
            held_to(author_text(cell["scope"], f"{where}.scope", MAX_SCOPE), text, f"{where}.scope")
            check(cell["reason"] is None, f"{where}.reason", "a cell that cites gives no reason for not covering")
            if cell["coverage"] == "partial":
                no_figures(author_text(cell["missing"], f"{where}.missing", MAX_REASON), f"{where}.missing")
            else:
                check(cell["missing"] is None, f"{where}.missing", "a covered cell answers in full: nothing is missing")
        else:
            for key in ("statement", "period", "scope", "missing"):
                check(cell[key] is None, f"{where}.{key}", "a cell that is not covered shows nothing but its reason")
            no_figures(author_text(cell["reason"], f"{where}.reason", MAX_REASON), f"{where}.reason")


def _readings(value: object, elements, taken: set, claims: list[str]) -> None:
    readings = fields(value, {"plain", "together", "items"}, "readings")
    no_figures(author_text(readings["plain"], "readings.plain", MAX_PLAIN), "readings.plain")
    topics = set()
    for number, reading in enumerate(items(readings["items"], "readings.items", 2, 2)):
        where = f"readings.items[{number}]"
        fields(reading, READING_FIELDS, where)
        taken.add(ident(reading["id"], f"{where}.id", taken))
        where = f"readings.items[{reading['id']}]"
        _, text = _cited(elements, reading["statement"], f"{where}.statement", ("interpretation",))
        held_to(author_text(reading["title"], f"{where}.title", MAX_TITLE), text, f"{where}.title")
        own = []
        for index, logic in enumerate(items(reading["logic"], f"{where}.logic", 1)):
            place = f"{where}.logic[{index}]"
            fields(logic, LOGIC_FIELDS, place)
            check(logic["topic"] in dict(TOPICS), f"{place}.topic", f"expected one of {[key for key, _ in TOPICS]}")
            no_figures(author_text(logic["text"], f"{place}.text"), f"{place}.text")
            own.append(logic["topic"])
        check(len(set(own)) == len(own), f"{where}.logic", "names one topic twice")
        topics.update(own)
        for index, weakener in enumerate(items(reading["weakened_by"], f"{where}.weakened_by", 1)):
            place = f"{where}.weakened_by[{index}]"
            fields(weakener, WEAKENER_FIELDS, place)
            no_figures(author_text(weakener["text"], f"{place}.text", MAX_SCOPE), f"{place}.text")
            refs = items(weakener["refs"], f"{place}.refs")
            check(all(isinstance(ref, str) and ref in claims for ref in refs) and len(set(refs)) == len(refs),
                  f"{place}.refs", "expected distinct ids of this version's reasons, risks or conditions")
    missing = [key for key, _ in TOPICS if key not in topics]
    check(not missing, "readings.items", f"the economic logic leaves out {missing}")
    taken.add(ident(TOGETHER_ID, "readings.together.id", taken))
    _cited(elements, readings["together"], "readings.together", ("interpretation",))


def _through(value: object, elements, cited: list[str], taken: set) -> None:
    """The line saying how far the observations reach: its day is the latest edition date of the sources they cite."""
    where = "observations.through"
    taken.add(ident(THROUGH_ID, f"{where}.id", taken))

    def record(names: list[str]) -> str:  # The sources' edition text and edition dates, written as the page writes them.
        sources = dict.fromkeys(item["source"] for item in _items(elements, names))
        return " ".join(f"{elements.sources[source]['edition']} {day_words(elements.sources[source]['edition_date'])}"
                        for source in sources)
    statement = elements.statement(value, where, record(cited))
    check(statement["status"] == "interpretation", f"{where}.status", "expected the author's line: interpretation")
    check(all(name in cited for name in statement["cites"]), f"{where}.cites",
          "cites an item no observation cites: the line speaks for the observations only")
    held_to(statement["text"], f"{allowed(_items(elements, statement['cites']))} {record(statement['cites'])}",
            f"{where}.text")
    latest = day_words(max(elements.sources[item["source"]]["edition_date"] for item in _items(elements, cited)))
    check(latest in statement["text"], f"{where}.text",
          f"does not name the day the saved observations reach, the latest edition date they cite ({latest})")


def _observations(value: object, elements, taken: set) -> None:
    observations = fields(value, OBSERVATIONS_FIELDS, "observations")
    no_figures(author_text(observations["plain"], "observations.plain", MAX_PLAIN), "observations.plain")
    cited = []
    for number, item in enumerate(items(observations["items"], "observations.items", 1)):
        where = f"observations.items[{number}]"
        fields(item, OBSERVATION_FIELDS, where)
        taken.add(ident(item["id"], f"{where}.id", taken))
        where = f"observations.items[{item['id']}]"
        statement, text = _cited(elements, item["statement"], f"{where}.statement", ("stated",))
        held_to(author_text(item["as_of"], f"{where}.as_of", MAX_LABEL), text, f"{where}.as_of")
        cited += [name for name in statement["cites"] if name not in cited]
    _through(observations["through"], elements, cited, taken)


def _separate(value: object, references: list) -> None:
    """The links shown apart from the observations: distinct ids of this version's references used as links."""
    links = {item["id"] for item in references if item["use"] == "link"}
    names = items(value, "observations.separate")
    check(all(isinstance(name, str) and name in links for name in names) and len(set(names)) == len(names),
          "observations.separate", "expected distinct ids of this version's references used as links")


def _references(value: object, elements, taken: set, prepared_on: str) -> None:
    keys = {f"{stage}.{question}" for stage, question in cell_keys()}
    for number, item in enumerate(items(value, "references")):
        where = f"references[{number}]"
        fields(item, REFERENCE_FIELDS, where)
        taken.add(ident(item["id"], f"{where}.id", taken))
        where = f"references[{item['id']}]"
        taken.add(ident(f"reference-{item['id']}", f"{where}.id", taken))
        check(item["use"] in USES, f"{where}.use", f"expected one of {list(USES)}")
        free_text(item["publisher"], f"{where}.publisher", 200)
        free_text(item["title"], f"{where}.title", 400)  # The publisher's title, as printed: not scanned.
        _https(item["url"], f"{where}.url")
        if item["published_on"] is not None:
            day(item["published_on"], f"{where}.published_on")
        cells = items(item["cells"], f"{where}.cells", 1)
        check(all(isinstance(cell, str) and cell in keys for cell in cells) and len(set(cells)) == len(cells),
              f"{where}.cells", "expected distinct cells, each written stage.question")
        years = items(item["years"], f"{where}.years")
        check(all(isinstance(year, str) and bool(YEAR.fullmatch(year)) for year in years) and
              len(set(years)) == len(years), f"{where}.years", "expected distinct four-digit years")
        held_to(author_text(item["scope"], f"{where}.scope", MAX_SCOPE), " ".join(years), f"{where}.scope")
        no_figures(author_text(item["reason"], f"{where}.reason", MAX_REASON), f"{where}.reason")
        if item["use"] == "not_used":
            for key in ("note", "checked", "contrast"):
                check(item[key] is None, f"{where}.{key}", "a source not used carries its reason only")
            continue
        if item["checked"] is not None:
            checked = fields(item["checked"], CHECKED_FIELDS, f"{where}.checked")
            check(day(checked["on"], f"{where}.checked.on") <= prepared_on, f"{where}.checked.on",
                  "is after the day this version was prepared")
            no_figures(author_text(checked["what"], f"{where}.checked.what", MAX_LABEL), f"{where}.checked.what")
            check(isinstance(checked["sha256"], str) and bool(SHA256.fullmatch(checked["sha256"])),
                  f"{where}.checked.sha256", "expected the SHA-256 of what was read")
        if item["note"] is not None:
            check(item["checked"] is not None, f"{where}.note",
                  "a note states what the original says, so it needs the record of that original being checked")
            held_to(_attribution(item["note"], f"{where}.note"), " ".join(years), f"{where}.note")
        if item["contrast"] is not None:
            _cited(elements, item["contrast"], f"{where}.contrast", ("stated", "interpretation"))


def check_parts(raw: dict, elements, taken: set, claims: list[str]) -> None:
    """Check a thesis-0.2 version's own parts. ``elements`` is thesis_sections' record of the version's figures,
    passages and sources (each part marks what it uses); ``taken`` the element ids so far; ``claims`` the ids of the
    reasons, risks and conditions a weakener may name."""
    _chain(raw["chain"], elements, taken)
    _readings(raw["readings"], elements, taken, claims)
    _observations(raw["observations"], elements, taken)
    _references(raw["references"], elements, taken, raw["prepared_on"])
    _separate(raw["observations"]["separate"], raw["references"])
