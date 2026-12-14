"""Write research/valero/page.json: Valero's company page texts and tables (company-page-0.4).

The words are in tools/page_texts.py and tools/mechanism_texts.py, written by hand with {{record-id}} placeholders.
The tables are built here from the record ids of facts.json: each table holds one period kind (quarter, nine months,
year, a date or an outlook), and a column's label is the period label of its own records. The three answer cards'
tables are the exception (spec
docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)
§5): each row is one
period against the same period a year earlier, the quarter's row above the nine months'. Edit those files, then run
this one; never edit page.json by hand. Copied from FCX's builder (research/fcx/tools/build_page.py), as each research
package's tools run standalone:
- b(), the text block, in page_texts.py;
- the table builders, here.

The page is FCX's company-page-0.2 core (company, question, figures_to, review, summary, summary_more, tiles,
reading_guide, business, numbers, mechanisms, questions, method) with Valero's own mechanisms ({steps, limits}), four
sections (regions, references, measures and deal) and, from company-page-0.4, "answers" in place of FCX's "changes":
three answers (refining operating income, net cash from operating activities, the refining margin), each with its
details in a fold, and the pointer to the market references.

AI draft, awaiting the owner's review: the review stamp stays "awaiting the owner's review", and no owner field is
written.

Run from the repository root: python -I research/valero/tools/build_page.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mechanism_texts as m  # noqa: E402
import page_texts as t  # noqa: E402

FOLDER = Path(__file__).resolve().parents[1]
RECORDS = {record["id"]: record
           for record in json.loads((FOLDER / "facts.json").read_bytes().decode("utf-8"))["records"]}

# Each Numbers view: its label, its two periods (record id suffixes) and the period words for titles.
VIEWS = {
    "q": ("Quarter", ("q3-2026", "q3-2025")),
    "9m": ("Nine months", ("9m-2026", "9m-2025")),
    "year": ("Year", ("fy2025", "fy2024")),
}
WORDS = {"q3-2026": "the third quarter of 2026", "q3-2025": "the third quarter of 2025",
         "9m-2026": "the first nine months of 2026", "9m-2025": "the first nine months of 2025",
         "fy2025": "2025", "fy2024": "2024"}

# ---------------------------------------------------------------- the rows: (label, ids) with {p} for the period

REFINING = {
    "r3": [("Sweet crude oil", "r3-throughput-sweet-{p}"),
           ("Medium/light sour crude oil", "r3-throughput-medium-light-sour-{p}"),
           ("Heavy sour crude oil", "r3-throughput-heavy-sour-{p}"),
           ("Residuals", "r3-throughput-residuals-{p}"),
           ("Other feedstocks", "r3-throughput-other-feedstocks-{p}"),
           ("Total feedstocks", "r3-throughput-feedstocks-total-{p}"),
           ("Blendstocks and other", "r3-throughput-blendstocks-{p}"),
           ("Total throughput", "r3-throughput-total-{p}"),
           ("Yield: gasolines and blendstocks", "r3-yield-gasolines-{p}"),
           ("Yield: distillates", "r3-yield-distillates-{p}"),
           ("Yield: other products", "r3-yield-other-products-{p}"),
           ("Total yields", "r3-yield-total-{p}"),
           ("Refining margin", "r3-refining-margin-{p}"),
           ("Refining margin per barrel", "r3-refining-margin-per-bbl-{p}"),
           ("Adjusted operating expenses per barrel, excluding depreciation and amortization",
            "r3-adj-opex-per-bbl-{p}"),
           ("Depreciation and amortization per barrel", "r3-da-per-bbl-{p}"),
           ("Adjusted refining operating income per barrel", "r3-adjusted-refining-oi-per-bbl-{p}"),
           ("Heavy sour crude, share of feedstocks (computed)", "c-heavy-sour-share-{p}"),
           ("Other products, share of yields (computed)", "c-yield-share-oth-{p}")],
    "r25": [("Sweet crude oil", "r25-thru-sweet-{p}"),
            ("Medium/light sour crude oil", "r25-thru-medlight-sour-{p}"),
            ("Heavy sour crude oil", "r25-thru-heavy-sour-{p}"),
            ("Residuals", "r25-thru-residuals-{p}"),
            ("Other feedstocks", "r25-thru-other-feedstocks-{p}"),
            ("Total feedstocks", "r25-thru-total-feedstocks-{p}"),
            ("Blendstocks and other", "r25-thru-blendstocks-{p}"),
            ("Total throughput", "r25-thru-total-{p}"),
            ("Yield: gasolines and blendstocks", "r25-yield-gasolines-{p}"),
            ("Yield: distillates", "r25-yield-distillates-{p}"),
            ("Yield: other products", "r25-yield-other-{p}"),
            ("Total yields", "r25-yield-total-{p}"),
            ("Refining margin", "r25-refining-margin-{p}"),
            ("Refining margin per barrel", "r25-margin-per-bbl-{p}"),
            ("Adjusted operating expenses per barrel, excluding depreciation and amortization", "r25-opex-per-bbl-{p}"),
            ("Depreciation and amortization per barrel", "r25-da-per-bbl-{p}"),
            ("Adjusted refining operating income per barrel", "r25-adj-refining-opinc-per-bbl-{p}"),
            ("Heavy sour crude, share of feedstocks (computed)", "c-heavy-sour-share-{p}"),
            ("Other products, share of yields (computed)", "c-yield-share-oth-{p}")],
}

GROUP = {
    "r3": [("Revenues", "r3-revenues-{p}"),
           ("Refining operating income", "r3-seg-op-income-ref-{p}"),
           ("Renewable Diesel operating income", "r3-seg-op-income-rd-{p}"),
           ("Ethanol operating income", "r3-seg-op-income-eth-{p}"),
           ("Corporate and Other", "r3-seg-op-income-corp-{p}"),
           ("Operating income", "r3-operating-income-{p}"),
           ("General and administrative expenses, excluding depreciation and amortization", "r3-ga-{p}"),
           ("Income tax expense", "r3-income-tax-{p}"),
           ("Net income attributable to Valero stockholders", "r3-net-income-att-{p}"),
           ("Earnings per common share, assuming dilution", "r3-eps-diluted-{p}"),
           ("Refining's share of the three segments' operating income (computed)",
            "c-refining-share-segment-oi-{p}")],
    "r25": [("Revenues", "r25-rev-{p}"),
            ("Refining operating income", "r25-seg-opinc-ref-{p}"),
            ("Renewable Diesel operating income", "r25-seg-opinc-rd-{p}"),
            ("Ethanol operating income", "r25-seg-opinc-eth-{p}"),
            ("Corporate and Other", "r25-seg-opinc-corp-{p}"),
            ("Operating income", "r25-opinc-{p}"),
            ("General and administrative expenses, excluding depreciation and amortization", "r25-ga-{p}"),
            ("Income tax expense", "r25-tax-{p}"),
            ("Net income attributable to Valero stockholders", "r25-ni-attrib-{p}"),
            ("Earnings per common share, assuming dilution", "r25-eps-diluted-{p}"),
            ("Refining's share of the three segments' operating income (computed)",
             "c-refining-share-segment-oi-{p}")],
}

# The release's reconciliation of capital investments to capital investments attributable to Valero, every line in its
# order: the lines add to capital investments, and the two adjustments (printed negative) lead to Valero's share.
CAPITAL_LABELS = ["Capital expenditures, excluding variable interest entities",
                  "Capital expenditures of variable interest entities: DGD",
                  "Capital expenditures of variable interest entities: other",
                  "Deferred turnaround and catalyst cost expenditures, excluding variable interest entities",
                  "Deferred turnaround and catalyst cost expenditures of DGD",
                  "Investments in nonconsolidated joint ventures",
                  "Capital investments",
                  "Adjustment: DGD's capital investments attributable to the other member",
                  "Adjustment: capital expenditures of other variable interest entities",
                  "Capital investments attributable to Valero"]
CAPITAL_STEMS = {
    "r3": ["r3-capex-ex-vie", "r3-capex-dgd", "r3-capex-other-vie", "r3-turnaround-ex-vie", "r3-turnaround-dgd",
           "r3-investments-jv", "r3-capital-investments", "r3-capinv-dgd-partner", "r3-capex-other-vie-adj",
           "r3-capital-investments-attributable"],
    "r25": ["r25-capex-ex-vie", "r25-capex-dgd", "r25-capex-other-vies", "r25-turnaround-ex-vie", "r25-turnaround-dgd",
            "r25-invest-jv", "r25-capinv", "r25-capinv-adj-dgd", "r25-capinv-adj-vies", "r25-capinv-attrib"],
}


def capital(family: str) -> list:
    return [(label, stem + "-{p}") for label, stem in zip(CAPITAL_LABELS, CAPITAL_STEMS[family])]


EXCLUDED_WC = "Excluded: changes in current assets and current liabilities"
EXCLUDED_DGD = "Excluded: DGD's adjusted operating cash flow attributable to the other member"
CASH = {
    "q": [("Net cash provided by operating activities", "r3-ocf-{p}"),
          (EXCLUDED_WC, "r3-ocf-working-capital-{p}"),
          (EXCLUDED_DGD, "r3-ocf-dgd-partner-{p}"),
          ("Adjusted net cash provided by operating activities", "r3-adjusted-ocf-{p}"),
          *capital("r3"),
          ("Capital investments for sustaining the business", ["r3-text-sustaining-capital-q3-2026", None]),
          ("Dividends per common share", "r3-dividends-per-share-{p}"),
          ("Payout ratio, of adjusted net cash provided by operating activities",
           ["r3-text-payout-ratio-q3-2026", None])],
    "9m": [("Net cash provided by operating activities", "q3-cf-operating-{p}"),
           (EXCLUDED_WC, "r3-ocf-working-capital-{p}"),
           (EXCLUDED_DGD, "r3-ocf-dgd-partner-{p}"),
           ("Adjusted net cash provided by operating activities", "r3-adjusted-ocf-{p}"),
           *capital("r3"),
           ("Purchases of common stock for treasury", "q3-cf-buybacks-{p}"),
           ("Common stock dividend payments", "q3-cf-dividends-{p}"),
           ("Distributions to noncontrolling interests", "q3-cf-nci-distributions-{p}"),
           ("Proceeds from debt issuances and borrowings, excluding variable interest entities",
            "q3-cf-debt-proceeds-{p}"),
           ("Repayments of debt and finance lease obligations, excluding variable interest entities",
            "q3-cf-debt-repay-{p}"),
           ("Cash, cash equivalents and restricted cash at the end of the period", "q3-cf-cash-end-{p}"),
           ("Dividends per common share", "r3-dividends-per-share-{p}")],
    "year": [("Net cash provided by operating activities", "r25-cfo-{p}"),
             (EXCLUDED_WC, "r25-cfo-excl-working-capital-{p}"),
             (EXCLUDED_DGD, "r25-cfo-excl-dgd-other-member-{p}"),
             ("Adjusted net cash provided by operating activities", "r25-adj-cfo-{p}"),
             *capital("r25"),
             ("Purchases of common stock for treasury", "k25-cfs-buybacks-{p}"),
             ("Common stock dividend payments", "k25-cfs-dividends-{p}"),
             ("Dividends per common share", "r25-dividends-per-share-{p}"),
             ("Payout ratio, of adjusted net cash provided by operating activities",
              ["r25-payout-ratio-fy2025", None])],
}

# Bridge A from the release's reconciliation: the margin to adjusted, then adjusted to GAAP refining operating income.
BRIDGE_A = {
    "r3": [("Refining margin", "r3-refining-margin-{p}"),
           ("Less: adjusted operating expenses, excluding depreciation and amortization", "r3-adj-opex-{p}"),
           ("Less: depreciation and amortization", "r3-rec-refining-da-{p}"),
           ("Adjusted refining operating income, computed from the lines above", "c-bridge-a-adj-oi-{p}"),
           ("Adjusted refining operating income, as printed", "r3-adjusted-refining-oi-{p}"),
           ("Less: LIFO liquidation adjustment", "r3-rec-adj-refining-lifo-{p}"),
           ("Less: employee retention and separation costs", "r3-rec-adj-refining-retention-{p}"),
           ("Less: asset impairment loss", "r3-rec-adj-refining-impairment-{p}"),
           ("Less: other operating expenses", "r3-rec-adj-refining-other-opex-{p}"),
           ("Refining operating income, computed from the lines above", "c-bridge-a-oi-{p}"),
           ("Refining operating income, as printed", "r3-rec-refining-oi-{p}")],
    # The full-year release prints adjusted operating expenses per barrel only, so its bridge starts from the
    # reconciliation of operating income to the margin.
    "r25": [("Refining margin, as printed", "r25-refining-margin-{p}"),
            ("Less: operating expenses, excluding depreciation and amortization", "r25-rc-refining-opex-{p}"),
            ("Less: depreciation and amortization", "r25-rc-refining-da-{p}"),
            ("Less: LIFO liquidation adjustment", "r25-rc-refining-lifo-{p}"),
            ("Less: asset impairment loss", "r25-rc-refining-impair-{p}"),
            ("Less: other operating expenses", "r25-rc-refining-other-opex-{p}"),
            ("Refining operating income, as printed", "r25-rc-refining-opinc-{p}"),
            ("Refining margin, computed: operating income plus the lines above", "c-bridge-a-margin-{p}"),
            ("Adjusted refining operating income, as printed", "r25-adj-refining-opinc-{p}"),
            ("Less: LIFO liquidation adjustment", "r25-rc-refining-lifo-2-{p}"),
            ("Less: employee retention and separation costs", "r25-rc-refining-retention-{p}"),
            ("Less: asset impairment loss", "r25-rc-refining-impair-2-{p}"),
            ("Less: other operating expenses", "r25-rc-refining-other-opex-2-{p}"),
            ("Refining operating income, computed from the lines above", "c-bridge-a-oi-{p}")],
}

BRIDGE_B = {
    family: [("Refining", f"{seg}-ref-{{p}}"), ("Renewable Diesel", f"{seg}-rd-{{p}}"),
             ("Ethanol", f"{seg}-eth-{{p}}"), ("Corporate and Other", f"{seg}-corp-{{p}}"),
             ("Operating income, computed from the lines above", "c-bridge-b-oi-{p}"),
             ("Operating income, as printed", f"{oi}-{{p}}"),
             ("Other income, net", f"{other}-{{p}}"),
             ("Interest and debt expense, net of capitalized interest", f"{interest}-{{p}}"),
             ("Income before income tax, computed from the lines above", "c-bridge-b-pretax-{p}"),
             ("Income before income tax, as printed", f"{pretax}-{{p}}"),
             ("Less: income tax expense", f"{tax}-{{p}}"),
             ("Net income, computed from the lines above", "c-bridge-b-net-{p}"),
             ("Net income, as printed", f"{net}-{{p}}"),
             ("Less: net income attributable to noncontrolling interests", f"{nci}-{{p}}"),
             ("Net income attributable to Valero stockholders, computed from the lines above", "c-bridge-b-att-{p}"),
             ("Net income attributable to Valero stockholders, as printed", f"{att}-{{p}}")]
    for family, seg, oi, other, interest, pretax, tax, net, nci, att in [
        ("r3", "r3-seg-op-income", "r3-operating-income", "r3-other-income", "r3-interest-expense",
         "r3-pretax-income", "r3-income-tax", "r3-net-income", "r3-net-income-nci", "r3-net-income-att"),
        ("r25", "r25-seg-opinc", "r25-opinc", "r25-other-income", "r25-interest", "r25-pretax", "r25-tax",
         "r25-ni", "r25-ni-nci", "r25-ni-attrib")]
}

# Bridge C from the 10-Q's cash flow statement, which prints nine months only; it starts from consolidated net income.
BRIDGE_C = [("Net income, consolidated, as the cash flow statement starts", "q3-cf-net-income-{p}"),
            ("Depreciation and amortization", "q3-cf-da-{p}"),
            ("Asset impairment loss", "q3-cf-impairment-{p}"),
            ("Deferred income tax", "q3-cf-deferred-tax-{p}"),
            ("Changes in deferred charges and other assets", "q3-cf-deferred-charges-{p}"),
            ("Changes in long-term liabilities", "q3-cf-long-term-liabilities-{p}"),
            ("Other operating activities, net", "q3-cf-other-operating-{p}"),
            ("Non-cash items and other operating lines, computed from the lines above", "c-bridge-c-noncash-{p}"),
            ("Changes in current assets and current liabilities", "q3-cf-working-capital-{p}"),
            ("Net cash provided by operating activities, computed from the lines above", "c-bridge-c-ocf-{p}"),
            ("Net cash provided by operating activities, as printed", "q3-cf-operating-{p}")]

DATED = [("Total debt", "r3-debt-total-{p}"),
         ("Total finance lease obligations", "r3-lease-total-{p}"),
         ("Total debt and finance lease obligations", "r3-debt-and-lease-total-{p}"),
         ("Cash and cash equivalents", "r3-bs-cash-{p}"),
         ("Valero stockholders' equity", "r3-bs-stockholders-equity-{p}"),
         ("Debt to capitalization ratio, net of cash and cash equivalents",
          ["r3-text-debt-to-cap-net-of-cash-2026-09-30", "r25-debt-to-cap-net-of-cash-2025-12-31"]),
         ("Replacement cost of LIFO inventories over their carrying amount", "q3-lifo-excess-{p}")]

OUTLOOK = [("Capital investments", ["k25-ci-total-fy2026-outlook", "q3-outlook-capital-investments-2026"]),
           ("Capital investments attributable to Valero",
            ["k25-ci-attributable-fy2026-outlook", "q3-outlook-capital-investments-attributable-2026"]),
           ("Of which for sustaining the business, attributable to Valero",
            ["k25-ci-attr-sustaining-fy2026-outlook", "q3-outlook-capital-sustaining-2026"]),
           ("For the March 2026 Port Arthur incident", [None, "q3-outlook-capital-investments-port-arthur-2026"])]

REGIONS = [("U.S. Gulf Coast", "gc"), ("U.S. Mid-Continent", "mc"),
           ("North Atlantic (United Kingdom and Canada)", "na"), ("U.S. West Coast", "wc")]
REGION_MEASURES = ["Throughput", "Refining margin", "Refining margin per barrel", "Refining operating income"]
REGION_IDS = {  # per measure: a region's record, the segment's printed total and the regions' sum
    "r3": [("r3-stat-throughput-{r}-{p}", "r3-throughput-total-{p}", "c-throughput-regions-{p}"),
           ("r3-refining-margin-{r}-{p}", "r3-refining-margin-{p}", "c-margin-regions-{p}"),
           ("r3-refining-margin-per-bbl-{r}-{p}", "r3-refining-margin-per-bbl-{p}", None),
           ("r3-rec-{r}-oi-{p}", "r3-rec-refining-oi-{p}", "c-oi-regions-{p}")],
    "r25": [("r25-thru-opstat-{r}-{p}", "r25-thru-total-{p}", "c-throughput-regions-{p}"),
            ("r25-refining-margin-{r}-{p}", "r25-refining-margin-{p}", "c-margin-regions-{p}"),
            ("r25-margin-per-bbl-{r}-{p}", "r25-margin-per-bbl-{p}", None),
            ("r25-rc-opinc-{r}-{p}", "r25-rc-refining-opinc-{p}", "c-oi-regions-{p}")],
}

# The company's market references, in its table's order and in its words (record stems; the year view's corn differs).
REFERENCES_REFINING = [
    ("Brent crude oil", "brent"), ("Brent less WTI", "brent-less-wti"),
    ("Brent less WTI Houston", "brent-less-wti-houston"), ("Brent less Dated Brent", "brent-less-dated-brent"),
    ("Brent less Argus Sour Crude Index", "brent-less-asci"), ("Brent less Maya", "brent-less-maya"),
    ("Brent less Western Canadian Select Houston", "brent-less-wcs-houston"), ("WTI crude oil", "wti"),
    ("Natural gas, per million British thermal units", "natural-gas"),
    ("Renewable volume obligation cost", "rvo"),
    ("U.S. Gulf Coast: CBOB gasoline less Brent", "gc-cbob-less-brent"),
    ("U.S. Gulf Coast: ULS diesel less Brent", "gc-uls-less-brent"),
    ("U.S. Gulf Coast: polymer grade propylene less Brent, not adjusted for the renewable fuel cost",
     "gc-propylene-less-brent"),
    ("U.S. Mid-Continent: CBOB gasoline less WTI", "mc-cbob-less-wti"),
    ("U.S. Mid-Continent: ULS diesel less WTI", "mc-uls-less-wti"),
    ("North Atlantic: CBOB gasoline less Brent", "na-cbob-less-brent"),
    ("North Atlantic: ULS diesel less Brent", "na-uls-less-brent"),
    ("U.S. West Coast: CARBOB gasoline less Brent", "wc-carbob-less-brent"),
    ("U.S. West Coast: CARB diesel less Brent", "wc-carb-diesel-less-brent"),
]
REFERENCES_OTHER = [
    ("NYMEX ULS diesel, per gallon", "nymex-uls"), ("Biodiesel RIN, per RIN", "biodiesel-rin"),
    ("California Low-Carbon Fuel Standard credit, per metric ton", "lcfs"),
    ("U.S. Gulf Coast used cooking oil, per pound", "uco"), ("U.S. Gulf Coast distillers corn oil, per pound", "dco"),
    ("U.S. Gulf Coast fancy bleachable tallow, per pound", "tallow"),
    ("Chicago Board of Trade corn, per bushel", "cbot-corn"), ("New York Harbor ethanol, per gallon", "nyh-ethanol"),
]
YEAR_STEMS = {"cbot-corn": "corn"}

# ---------------------------------------------------------------- the table builders


def ids_for(spec, periods) -> list:
    """A row's ids: a template with {p} gives one record per period; a list names them outright (None for none)."""
    return [spec.format(p=p) for p in periods] if isinstance(spec, str) else list(spec)


def period_columns(rows: list[dict]) -> list[str]:
    """Each column's label is the period label of its own records."""
    return [next(RECORDS[row["ids"][at]]["period"]["label"] for row in rows if row["ids"][at])
            for at in range(len(rows[0]["ids"]))]


def table(title: str, specs: list, periods, notes: dict | None = None, **extra) -> dict:
    rows = [{"label": label, "ids": ids_for(spec, periods),
             **({"note": notes[label]} if notes and label in notes else {})} for label, spec in specs]
    return {"title": title, "columns": period_columns(rows), "rows": rows, **extra}


def numbers() -> dict:
    views = []
    for view, (label, periods) in VIEWS.items():
        family = "r25" if view == "year" else "r3"
        notes = {"Depreciation and amortization per barrel": m.DA_ROW_NOTE} if view == "9m" else None
        more = [table("Segments and the group", GROUP[family], periods),
                table("Cash and capital", CASH[view], periods),
                table("Bridge A: from the refining margin to refining operating income", BRIDGE_A[family], periods),
                table("Bridge B: from the segment to the group", BRIDGE_B[family], periods)]
        if view == "9m":
            more.append(table("Bridge C: from net income to operating cash", BRIDGE_C, periods))
        views.append({"id": view, "label": label,
                      "main": table("Refining operations", REFINING[family], periods, notes), "more": more})
    return {
        "views": views,
        "dated": [table("Debt, cash and equity", DATED, ("2026-09-30", "2025-12-31")),
                  {"title": "The 2026 capital investments outlook (company estimates)",
                   "columns": ["10-K (February)", "10-Q (October)"],
                   "rows": [{"label": label, "ids": ids} for label, ids in OUTLOOK]}],
        "difference": m.NUMBERS_DIFFERENCE,
    }


def regions() -> dict:
    """Region by measure, one table per period, with the segment's printed total and the regions' sum as a check."""
    tables = []
    for view, (_, periods) in VIEWS.items():
        family = "r25" if view == "year" else "r3"
        for p in periods:
            rows = [{"label": name, "ids": [region.format(r=code, p=p) for region, _, _ in REGION_IDS[family]]}
                    for name, code in REGIONS]
            rows.append({"label": "Refining segment, as printed",
                         "ids": [total.format(p=p) for _, total, _ in REGION_IDS[family]]})
            rows.append({"label": "The four regions added (computed)",
                         "ids": [check.format(p=p) if check else None for _, _, check in REGION_IDS[family]],
                         "note": m.REGIONS_CHECK_NOTE})
            tables.append({"view": view, "title": f"Regions in {WORDS[p]}", "columns": REGION_MEASURES,
                           "rows": rows})
    return {"note": t.b("note", t.REGION_NOTE), "tables": tables}


def references() -> dict:
    """The company's market references: their own tables, never beside Valero's results, under the fixed caption."""
    tables = []
    for view, (_, periods) in VIEWS.items():
        prefix = "r25-ref-" if view == "year" else "r3-ref-"
        for title, rows in (("Refining feedstocks and product margins", REFERENCES_REFINING),
                            ("Renewable Diesel and Ethanol", REFERENCES_OTHER)):
            specs = [(name, prefix + (YEAR_STEMS.get(stem, stem) if view == "year" else stem) + "-{p}")
                     for name, stem in rows]
            tables.append(table(f"Market references: {title.lower()}", specs, periods, view=view))
    return {"caption": t.REFERENCE_CAPTION, "tables": tables}


# ---------------------------------------------------------------- What changed: the answers (spec 2026-12-03 §4.3-4.4)

ANSWER_ROWS = {  # each card's rows: the quarter's, then the nine months': (2026, 2025, change)
    "income": [("q3-mda-ref-operating-income-{p}-2026", "q3-mda-ref-operating-income-{p}-2025",
                "q3-mda-ref-operating-income-chg-{p}-2026")],
    "cash": [("r3-ocf-q3-2026", "r3-ocf-q3-2025", "c-ocf-change-q3-2026"),
             ("q3-cf-operating-9m-2026", "q3-cf-operating-9m-2025", "c-ocf-change-9m-2026")],
    "margin": [("q3-mda-ref-margin-{p}-2026", "q3-mda-ref-margin-{p}-2025", "q3-mda-ref-margin-chg-{p}-2026")],
}


def answer_rows(card: str) -> list:
    """A card's two rows: a template with {p} gives the quarter's and the nine months'; the cash card names both."""
    specs = ANSWER_ROWS[card]
    ids = [list(spec) for spec in specs] if len(specs) == 2 else \
        [[rid.format(p=p) for rid in specs[0]] for p in ("q3", "9m")]
    return list(zip(t.ROW_WORDS, ids))


def answer_table(rows: list[tuple[str, list[str]]]) -> dict:
    """An answer card's table: one row per period, each against the same period a year earlier."""
    return {"columns": ["2026", "2025", "Change"], "rows": [{"label": label, "ids": ids} for label, ids in rows]}


def change_table(rows: list[tuple], words: list[str]) -> dict:
    """A detail table: rows (label, ids, role, note?) with role None for none; its columns are the period labels of
    the first two ids, then ``words``."""
    built = [{"label": label, "ids": ids, **({"role": role} if role else {}), **({"note": note[0]} if note else {})}
             for label, ids, role, *note in rows]
    return {"columns": period_columns(built)[:2] + words, "rows": built}


def bridge_a(p: str) -> dict:
    """Bridge A for a period: each line's levels, its change and its effect on refining operating income. The upper
    block reaches the adjusted measure the company explains; the lower block goes from it to GAAP (spec §4.4)."""
    nine = p == "9m"

    def lower(stem, change, effect):
        return [f"{stem}-{p}-2026", f"{stem}-{p}-2025", change, effect]
    return change_table([
        ("Refining margin", [f"r3-refining-margin-{p}-2026", f"r3-refining-margin-{p}-2025",
                             f"q3-mda-ref-margin-chg-{p}-2026", f"q3-mda-ref-margin-chg-{p}-2026"], "line"),
        ("Adjusted operating expenses, excluding depreciation and amortization",
         [f"r3-adj-opex-{p}-2026", f"r3-adj-opex-{p}-2025", f"q3-mda-ref-adj-operating-expenses-chg-{p}-2026",
          f"c-bridge-a-effect-adj-opex-{p}-2026"], "line"),
        ("Depreciation and amortization", [f"r3-rec-refining-da-{p}-2026", f"r3-rec-refining-da-{p}-2025",
                                           f"q3-mda-ref-da-chg-{p}-2026", f"c-bridge-a-effect-da-{p}-2026"], "line"),
        ("Adjusted refining operating income, the measure the company explains",
         [f"r3-adjusted-refining-oi-{p}-2026", f"r3-adjusted-refining-oi-{p}-2025",
          f"q3-mda-ref-adj-operating-income-chg-{p}-2026", f"q3-mda-ref-adj-operating-income-chg-{p}-2026"],
         "subtotal"),
        ("Items the adjusted measure leaves out", [None, None, None, None], "group"),
        ("LIFO liquidation adjustment",
         lower("r3-rec-adj-refining-lifo", *(("c-bridge-a-change-lifo-9m-2026", "c-bridge-a-effect-lifo-9m-2026")
                                             if nine else (None, None))), "line"),
        ("Employee retention and separation costs",
         lower("r3-rec-adj-refining-retention", f"c-bridge-a-change-retention-{p}-2026",
               f"c-bridge-a-effect-retention-{p}-2026"), "line"),
        ("Asset impairment loss",
         lower("r3-rec-adj-refining-impairment", *(("q3-mda-ref-impairment-chg-9m-2026",
                                                    "c-bridge-a-effect-impairment-9m-2026") if nine else (None, None))),
         "line"),
        ("Other operating expenses",
         lower("r3-rec-adj-refining-other-opex", f"c-bridge-a-change-other-opex-{p}-2026",
               f"c-bridge-a-effect-other-opex-{p}-2026"), "line"),
        ("Refining operating income, GAAP",
         [f"r3-rec-refining-oi-{p}-2026", f"r3-rec-refining-oi-{p}-2025", f"q3-mda-ref-operating-income-chg-{p}-2026",
          f"q3-mda-ref-operating-income-chg-{p}-2026"], "subtotal"),
    ], ["Change in the line", "Effect on operating income"])


BRIDGE_C_LINES = [("Depreciation and amortization", "da"), ("Asset impairment loss", "impairment"),
                  ("Deferred income tax", "deferred-tax"),
                  ("Changes in deferred charges and other assets", "deferred-charges"),
                  ("Changes in long-term liabilities", "long-term-liabilities"),
                  ("Other operating activities, net", "other-operating")]


def bridge_c_answer() -> dict:
    """Bridge C for the nine months, both years, each line's change being its effect on cash."""
    def row(label, stem, change, role):
        return (label, [f"{stem}-9m-2026", f"{stem}-9m-2025", change], role)
    return change_table([
        row("Net income, consolidated, as the statement of cash flows starts", "q3-cf-net-income",
            "c-bridge-c-change-net-income-9m-2026", "subtotal"),
        *[row(label, f"q3-cf-{key}", f"c-bridge-c-change-{key}-9m-2026", "line") for label, key in BRIDGE_C_LINES],
        row("Non-cash items and other operating lines, the bridge's grouping", "c-bridge-c-noncash",
            "c-bridge-c-change-noncash-9m-2026", "subtotal"),
        row("Changes in current assets and current liabilities (working capital)", "q3-cf-working-capital",
            "c-bridge-c-change-working-capital-9m-2026", "line"),
        row("Net cash provided by operating activities, as printed", "q3-cf-operating", "c-ocf-change-9m-2026",
            "subtotal"),
    ], ["Change, its effect on cash"])


def two_years(rows: list[tuple]) -> dict:
    """A box's table: the nine months of 2026 and of 2025."""
    return change_table(rows, [])


def bars(*panels) -> dict:
    return {"bars": {"panels": list(panels)}}


def panel(title: str, rows: list[tuple[str, str, str]], lead=None, note=None) -> dict:
    return {"title": title, **({"lead": lead} if lead else {}),
            "rows": [{"label": label, "record": record, "role": role} for label, record, role in rows],
            **({"note": note} if note else {})}


def card(item_id: str, words: dict, parts: list) -> dict:
    return {"id": item_id, "title": words["title"], "answer": words["answer"],
            "table": answer_table(answer_rows(item_id)), "lines": words["lines"], "more": words["more"],
            "detail": {"title": words["fold"], "teaser": words["teaser"], "parts": parts}}


def answers() -> dict:
    """The three answers in order (income, cash, margin), each with its fold's parts in spec §4.4's order, and the
    pointer to the market references."""
    i, c, m3 = t.INCOME, t.CASH, t.MARGIN
    income = [i["two_measures"], i["effect_note"], {"heading": i["quarter"]}, {"table": bridge_a("q3")},
              i["quarter_reason"], {"heading": i["nine_months"]}, {"table": bridge_a("9m")}, i["nine_month_reason"],
              {"heading": i["per_barrel"]}, i["per_barrel_costs"], i["benicia"], i["fixed_costs"]]
    cash = [
        {"heading": c["quarter"]},
        {"table": change_table([
            ("Net cash provided by operating activities", ["r3-ocf-q3-2026", "r3-ocf-q3-2025", "c-ocf-change-q3-2026"],
             "subtotal"),
            ("Of which: changes in current assets and current liabilities",
             ["r3-ocf-working-capital-q3-2026", "r3-ocf-working-capital-q3-2025",
              "c-ocf-change-working-capital-q3-2026"], "line")], ["Change"])},
        c["quarter_note"],
        {"heading": c["nine_months"]},
        bars(panel(c["bars"], [
            ("Net income, higher", "c-bridge-c-change-net-income-9m-2026", "part"),
            ("Non-cash items and other operating lines, lower", "c-bridge-c-change-noncash-9m-2026", "part"),
            ("Contribution of the change in working capital to cash, lower",
             "c-bridge-c-change-working-capital-9m-2026", "part"),
            ("Net cash provided by operating activities, higher", "c-ocf-change-9m-2026", "total")])),
        {"table": bridge_c_answer()},
        {"boxes": [
            {"title": c["company_box"], "parts": [
                {"table": two_years([
                    ("Net income", ["q3-mda-ocf-net-income-9m-2026", "q3-cf-net-income-9m-2025"], None,
                     c["net_income_note"]),
                    ("Noncash charges to income", ["q3-mda-ocf-noncash-9m-2026", "q3-mda-ocf-noncash-9m-2025"], None),
                    ("Change in working capital",
                     ["q3-mda-ocf-working-capital-9m-2026", "q3-mda-ocf-working-capital-9m-2025"], None)])},
                c["company_lines"],
                {"passages": ["q3-p-operating-cash-flow-2026", "q3-p-operating-cash-flow-2025"]}]},
            {"title": c["bridge_box"], "parts": [
                c["bridge_grouping"],
                {"table": two_years([("Non-cash items and other operating lines",
                                      ["c-bridge-c-noncash-9m-2026", "c-bridge-c-noncash-9m-2025"], None)])},
                c["groupings_apart"]]}]},
        c["working_capital_reason"],
        {"heading": c["uses"]},
        *c["uses_lines"],
    ]
    margin = [
        m3["drivers_note"],
        bars(panel(m3["quarter"], [
            ("Distillate margins, higher", "q3-driver-ref-distillate-margin-chg-q3-2026", "driver"),
            ("Gasoline margins, higher", "q3-driver-ref-gasoline-margin-chg-q3-2026", "driver"),
            ("Throughput, lower", "q3-driver-ref-throughput-impact-chg-q3-2026", "driver"),
            ("Left over, an open question", "c-margin-drivers-unexplained-q3-2026", "open"),
            ("Change in the margin", "q3-mda-ref-margin-chg-q3-2026", "total")], lead=m3["quarter_lead"]),
             panel(m3["nine_months"], [
                 ("Distillate margins, higher", "q3-driver-ref-distillate-margin-chg-9m-2026", "driver"),
                 ("Gasoline margins, higher", "q3-driver-ref-gasoline-margin-chg-9m-2026", "driver"),
                 ("Margins on other products, lower", "q3-driver-ref-other-products-margin-chg-9m-2026", "driver"),
                 ("Left over, within rounding", "c-margin-drivers-unexplained-9m-2026", "rounding"),
                 ("Change in the margin", "q3-mda-ref-margin-chg-9m-2026", "total")],
                 lead=m3["nine_month_lead"], note=m3["nine_month_note"])),
        {"passages": [*t.Q3_DRIVERS, *t.NINE_MONTH_DRIVERS]},
        {"heading": m3["throughput"]},
        *m3["throughput_lines"],
        {"open": m3["open"]},
    ]
    return {"items": [card("income", i, income), card("cash", c, cash), card("margin", m3, margin)],
            "pointer": t.POINTER}


def page() -> dict:
    return {
        "page_version": "company-page-0.4",
        "company": {"name": "Valero Energy", "short": "VLO", "kicker": "Company research · petroleum refiner"},
        "question": t.QUESTION,
        "figures_to": "2026-09-30",
        "review": {"author": "Claude (AI-drafted)", "state": "awaiting the owner's review"},
        "summary": t.SUMMARY,
        "summary_more": t.SUMMARY_MORE,
        "tiles": t.TILES,
        "answers": answers(),
        "reading_guide": t.READING_GUIDE,
        "business": t.BUSINESS,
        "numbers": numbers(),
        "mechanisms": {"steps": m.MECHANISM_STEPS, "limits": m.LIMITS},
        "questions": m.QUESTIONS,
        "method": m.METHOD,
        "sections": {"regions": regions(), "references": references(), "measures": t.MEASURES, "deal": t.DEAL},
    }


def main() -> None:
    (FOLDER / "page.json").write_bytes((json.dumps(page(), indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    print("page.json written")


if __name__ == "__main__":
    main()
