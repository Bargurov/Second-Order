"""The words of Valero's company page (company-page-0.4) for the Overview, the Business tab and the sections, read by
tools/build_page.py. The From prices to cash, Open questions and Method words are in tools/mechanism_texts.py. The
answers' words (What changed, spec
docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)
§4.3-4.4) are here;
their tables and bars rows are in tools/build_page.py.

Rewritten from the package's AI drafts (comparison.md, mechanisms.md, business.md and gaps.md) as placeholder text:
every number is a {{record-id}} that the page fills from its record ({{record-id|signed}} with its sign,
{{record-id|size}} without one). No digit is typed but years and form names. Short, plain sentences; no causal or
forecast phrasing of the page's own, and no valuation words. Interpretation is a block of kind "reading", under the
review stamp.

AI draft, awaiting the owner's review.
"""

REFERENCE_CAPTION = "Valero's published market reference. Not Valero's margin and not this project's crack."
CRACK_NOTE = ("This project's crack is a benchmark on the fuels page: New York Harbor gasoline and diesel, two to one, "
              "against EIA's Brent spot, before every cost. It is not shown here, and it is not Valero's margin.")
REGION_NOTE = "North Atlantic: Pembroke (United Kingdom) and Quebec City (Canada)."
HOUSTON_STATED = "2026-10-30"


def b(kind: str, text: str, *passages: str, **extra) -> dict:
    """One text block: observation, computed, estimate, company_reason, reading or note (copied from FCX's builder)."""
    return {"kind": kind, "text": text, **({"passages": list(passages)} if passages else {}), **extra}


QUESTION = ("What changed in Valero's refining margin, operating income and cash flow in 2026, and what did the company "
            "say were the drivers of those changes?")

SUMMARY = [  # shown: three sentences
    b("observation", "Valero refines crude oil into gasoline, diesel and other products at refineries in the United "
                     "States, Canada and the United Kingdom.", "k25-p-refineries-15"),
    b("observation", "In the third quarter of 2026 its refining margin per barrel was "
                     "{{r3-refining-margin-per-bbl-q3-2026}}, against {{r3-refining-margin-per-bbl-q3-2025}} a year "
                     "earlier, while throughput fell to {{r3-throughput-total-q3-2026}} from "
                     "{{r3-throughput-total-q3-2025}}."),
    b("observation", "Net cash provided by operating activities for the first nine months of 2026 was "
                     "{{q3-cf-operating-9m-2026}}, against {{q3-cf-operating-9m-2025}}."),
]

SUMMARY_MORE = [  # in a closed fold under the summary
    b("company_reason", "The company names higher distillate and gasoline margins for the rise in its refining "
                        "margin in the quarter: approximately {{q3-driver-ref-distillate-margin-chg-q3-2026}} and "
                        "{{q3-driver-ref-gasoline-margin-chg-q3-2026}}.",
      "q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline"),
    b("observation", "Refining was {{c-refining-share-segment-oi-q3-2026}} of the three segments' operating income in "
                     "the quarter."),
    b("observation", "Benicia's full idling was completed in April 2026. West Coast throughput was "
                     "{{r3-stat-throughput-wc-q3-2026}} in the quarter, against {{r3-stat-throughput-wc-q3-2025}}.",
      "q3-p-benicia-idling-completed"),
    b("observation", "Over the nine months, cash went to buybacks of {{q3-cf-buybacks-9m-2026|size}} and dividends of "
                     "{{q3-cf-dividends-9m-2026|size}}, and {{q3-mda-public-debt-repaid-9m-2026}} of public debt was "
                     "repaid.", "q3-p-overview-uses-of-cash"),
    b("observation", "Total debt was {{r3-debt-total-2026-09-30}} at the end of September 2026, and cash and cash "
                     "equivalents {{r3-bs-cash-2026-09-30}}."),
    b("reading", "The third quarter of 2026 is far from Valero's refining margin per barrel in the two years before: "
                 "{{r25-margin-per-bbl-fy2025}} for 2025 and {{r25-margin-per-bbl-fy2024}} for 2024. Nothing on this "
                 "page carries it forward."),
]

TILES = [
    {"id": "throughput", "label": "Refining throughput", "value": "r3-throughput-total-q3-2026",
     "compare": "r3-throughput-total-q3-2025", "compare_label": "A year earlier"},
    {"id": "margin-per-barrel", "label": "Refining margin per barrel", "value": "r3-refining-margin-per-bbl-q3-2026",
     "compare": "r3-refining-margin-per-bbl-q3-2025", "compare_label": "A year earlier",
     "note_label": "How the company defines it",
     "note": b("note", "The company's refining margin, before operating costs and depreciation, divided by the "
                       "barrels of throughput in the period.", "r3-p-refining-margin-definition",
               "r3-p-per-barrel-note")},
    {"id": "capital-investments", "label": "Capital investments attributable to Valero",
     "value": "r3-capital-investments-attributable-9m-2026", "note_label": "Valero's share",
     "note": b("note", "They leave out the other member's share of DGD's capital investments and the capital "
                       "expenditures of other variable interest entities.",
               "r3-p-capital-investments-attributable-exclusions")},
    {"id": "debt", "label": "Total debt", "value": "r3-debt-total-2026-09-30", "compare": "r3-bs-cash-2026-09-30",
     "compare_label": "Cash and cash equivalents at the same date", "note_label": "Leases and the company's ratio",
     "note": b("note", "Finance lease obligations of {{r3-lease-total-2026-09-30}} are not in total debt. The "
                       "company's debt to capitalization ratio, net of cash, is under Numbers.")},
]

# The pointer to the market references, at the head of What changed: the first item of the old What changed list, as
# it stood. It names no record.
POINTER = {"id": "market", **b("note", "The company's market references for the quarter are in Numbers, under Market "
                                       "references.", caption=REFERENCE_CAPTION),
           "detail": [
               b("note", "They are the company's own market indicators: crude prices and differentials, regional "
                         "product margins against crude, the renewable fuel cost and natural gas. They are not Valero's "
                         "results, and the Overview shows none of their values."),
           ]}

# ---------------------------------------------------------------- What changed: three answers (spec 2026-12-03 §4.3-4.4)

ROW_WORDS = ("The third quarter", "The first nine months")
Q3_DRIVERS = ("q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput")
NINE_MONTH_DRIVERS = ("q3-p-refining-9m-distillate", "q3-p-refining-9m-gasoline", "q3-p-refining-9m-other-products")

INCOME = {
    "title": "Refining operating income",
    "answer": b("observation", "Up {{q3-mda-ref-operating-income-chg-q3-2026}} in the third quarter and "
                               "{{q3-mda-ref-operating-income-chg-9m-2026}} over nine months."),
    "lines": [
        b("company_reason", "The company explains its adjusted measure, which rose about "
                            "{{q3-driver-ref-adj-op-income-increase-chg-q3-2026}} in the quarter and "
                            "{{q3-driver-ref-adj-op-income-increase-chg-9m-2026}} over nine months, and names the rise "
                            "in the refining margin for it.", "q3-p-overview-q3-refining", "q3-p-overview-9m-refining"),
    ],
    "more": "Bridge A, line by line",
    "fold": "Refining operating income: Bridge A, line by line",
    "teaser": "The quarter and nine months · GAAP and adjusted · each change and its effect",
    "two_measures": b("observation", "The company prints two measures. Refining operating income under GAAP rose "
                                     "{{q3-mda-ref-operating-income-chg-q3-2026}} in the quarter. The company's "
                                     "explanation refers to adjusted refining operating income, which leaves out the "
                                     "items in the lower block of each table, and which rose "
                                     "{{q3-mda-ref-adj-operating-income-chg-q3-2026}}, about "
                                     "{{q3-driver-ref-adj-op-income-increase-chg-q3-2026}}."),
    "effect_note": b("note", "Effect on operating income: a line the income is built from keeps the sign of its "
                             "change; a cost that rises takes away from income, and a cost that falls adds to it. The "
                             "effect column is this page's arithmetic on the change. A change marked computed is this "
                             "page's arithmetic on two printed figures; every other change is printed by the company."),
    "quarter": "The third quarter of 2026, July to September, against the third quarter of 2025",
    "quarter_reason": b("company_reason", "The company names the rise in the refining margin, about "
                                          "{{q3-driver-ref-margin-increase-chg-q3-2026}}, for the rise in adjusted "
                                          "refining operating income, and within the margin higher gasoline and "
                                          "distillate margins, less lower throughput.", "q3-p-overview-q3-refining"),
    "nine_months": "The first nine months of 2026, January to September, against the same months of 2025",
    "nine_month_reason": b("company_reason", "Over nine months the company again names the rise in the refining "
                                             "margin, about {{q3-driver-ref-margin-increase-chg-9m-2026}}: higher "
                                             "gasoline and distillate margins, less lower margins on other products.",
                           "q3-p-overview-9m-refining"),
    "per_barrel": "Per barrel, and Benicia",
    "per_barrel_costs": b("observation", "Adjusted operating expenses per barrel were {{r3-adj-opex-per-bbl-q3-2026}} "
                                         "in the third quarter of 2026 against {{r3-adj-opex-per-bbl-q3-2025}}, and "
                                         "{{r3-adj-opex-per-bbl-9m-2026}} over nine months against "
                                         "{{r3-adj-opex-per-bbl-9m-2025}}. Depreciation and amortization per barrel "
                                         "was {{r3-da-per-bbl-q3-2026}} against {{r3-da-per-bbl-q3-2025}}, and "
                                         "{{r3-da-per-bbl-9m-2026}} against {{r3-da-per-bbl-9m-2025}}."),
    "benicia": b("observation", "Incremental depreciation for Benicia was about "
                                "{{r3-note-benicia-incremental-depreciation-q3-2025}} in the third quarter of 2025, and "
                                "about {{r3-note-benicia-incremental-depreciation-9m-2026}} over the nine months of 2026 "
                                "against about {{r3-note-benicia-incremental-depreciation-9m-2025}} a year earlier.",
                 "r3-p-benicia-incremental-depreciation", "r3-p-benicia-incremental-depreciation-2025"),
    "fixed_costs": b("reading", "Fewer barrels carry the same fixed operating costs and depreciation, which raises "
                                "costs per barrel. The documents do not split costs into fixed and variable, so this "
                                "gives a direction, not a size."),
}

CASH = {
    "title": "Net cash from operating activities",
    "answer": b("observation", "{{r3-ocf-q3-2026}} in the third quarter against {{r3-ocf-q3-2025}}; "
                               "{{q3-cf-operating-9m-2026}} over nine months against {{q3-cf-operating-9m-2025}}."),
    # The −280 is a lower contribution of the change in working capital to cash, not a fall in working capital (the
    # owner, 2026-12-03): the statement's line added to cash over the nine months of 2025 and took from it in 2026.
    "lines": [
        b("computed", "Over nine months net income rose {{c-bridge-c-change-net-income-9m-2026|size}}; the non-cash "
                      "and other lines ({{c-bridge-c-change-noncash-9m-2026|signed}}) and a lower contribution of the "
                      "change in working capital to cash ({{c-bridge-c-change-working-capital-9m-2026|signed}}) took "
                      "back part of it."),
    ],
    "more": "The quarter, and Bridge C for both years",
    "fold": "Net cash from operating activities: the quarter, and Bridge C",
    "teaser": "The release's quarter · nine months, both years · two groupings",
    "quarter": "The third quarter of 2026 against the third quarter of 2025, from the release",
    "quarter_note": b("note", "From the release's reconciliation to adjusted net cash. The release prints no path from "
                              "net income to cash for the quarter, and the 10-Q prints cash flows for nine months only; "
                              "a full quarterly statement of cash flows is not among the retained documents."),
    "nine_months": "The first nine months of 2026 against the same months of 2025: Bridge C, from the 10-Q's statement "
                   "of cash flows",
    "bars": "How the rise in net cash from operating activities is made up",
    "company_box": "The company's grouping, in the 10-Q's text, rounded as printed",
    "net_income_note": b("note", "The 10-Q's text rounds the 2025 figure; this cell is the statement of cash flows' own "
                                 "figure, and the company's words are in the quote below."),
    "company_lines": b("observation", "Within its noncash charges for 2026, the 10-Q's text names depreciation and "
                                      "amortization of {{q3-mda-ocf-da-9m-2026}} and a deferred income tax benefit of "
                                      "{{q3-mda-ocf-deferred-tax-9m-2026}}."),
    "bridge_box": "The grouping in Bridge C, this page's",
    "bridge_grouping": b("note", "Non-cash items and other operating lines: every line of the statement between net "
                                 "income and net cash from operating activities, except current assets and current "
                                 "liabilities."),
    "groupings_apart": b("note", "The company's {{q3-mda-ocf-noncash-9m-2026}} for 2026 is not the bridge's "
                                 "{{c-bridge-c-noncash-9m-2026}}, and the 10-Q does not list the lines its noncash "
                                 "charges cover. For 2025 its {{q3-mda-ocf-noncash-9m-2025}} and the bridge's "
                                 "{{c-bridge-c-noncash-9m-2025}} agree after rounding. The two groupings stay apart; "
                                 "neither replaces the other."),
    "working_capital_reason": b("company_reason", "The company names higher refined product prices for the rise in "
                                                  "receivables, and higher crude oil and other feedstock prices for the "
                                                  "rise in accounts payable, from December 2025 to September 2026.",
                                "q3-p-wc-receivables-2026", "q3-p-wc-payables-2026"),
    "uses": "Uses of cash",
    # The old What changed list's cash item, moved as it stood: its sentence on buybacks and dividends, then its four
    # detail lines word for word.
    "uses_lines": [
        b("observation", "Over the nine months, buybacks were {{q3-cf-buybacks-9m-2026|size}} and dividends "
                         "{{q3-cf-dividends-9m-2026|size}}."),
        b("observation", "The company's payout ratio for the quarter was {{r3-text-payout-ratio-q3-2026}} of its "
                         "adjusted net cash provided by operating activities, which was {{r3-adjusted-ocf-q3-2026}}.",
          "r3-p-payout-ratio"),
        b("note", "The release does not define the payout ratio further.", "r3-p-payout-ratio"),
        b("observation", "In the quarter the company repaid {{r3-text-repaid-debentures-q3-2026}} of debentures and "
                         "{{r3-text-repaid-senior-notes-q3-2026}} of senior notes.", "r3-p-highlight-debt-repaid"),
        b("observation", "A further {{q3-authorization-new-2026-10-27}} of share purchases was authorized after the "
                         "quarter, in October 2026.", "q3-p-buyback-new-authorization"),
    ],
}

MARGIN = {
    "title": "Refining margin",
    "answer": b("observation", "{{r3-refining-margin-per-bbl-q3-2026}} in the third quarter against "
                               "{{r3-refining-margin-per-bbl-q3-2025}}; {{r3-refining-margin-per-bbl-9m-2026}} over nine "
                               "months against {{r3-refining-margin-per-bbl-9m-2025}}."),
    "lines": [
        b("company_reason", "Higher distillate and gasoline margins: about "
                            "{{q3-driver-ref-distillate-margin-chg-q3-2026}} and "
                            "{{q3-driver-ref-gasoline-margin-chg-q3-2026}} in the quarter, "
                            "{{q3-driver-ref-distillate-margin-chg-9m-2026}} and "
                            "{{q3-driver-ref-gasoline-margin-chg-9m-2026}} over nine months. Lower throughput took away "
                            "about {{q3-driver-ref-throughput-impact-chg-q3-2026}} in the quarter; lower margins on "
                            "other products about {{q3-driver-ref-other-products-margin-chg-9m-2026}} over nine months.",
          "q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput",
          *NINE_MONTH_DRIVERS),
        b("note", "In the quarter, {{c-margin-drivers-unexplained-q3-2026|signed}} of the change is left after the "
                  "three drivers, and the company names nothing else.", go="questions"),
    ],
    "more": "The drivers, both periods",
    "fold": "Refining margin: the drivers the company quantified",
    "teaser": "The quarter and nine months · what is left in the quarter",
    "drivers_note": b("note", "The company prints each driver as an approximate amount. The bars add them on one "
                              "scale for both periods; what is left between their sum and the change is arithmetic "
                              "against approximate figures."),
    "quarter": "The third quarter of 2026 against the third quarter of 2025",
    "quarter_lead": b("observation", "Refining margin {{q3-mda-ref-margin-q3-2026}} against "
                                     "{{q3-mda-ref-margin-q3-2025}}; per barrel {{r3-refining-margin-per-bbl-q3-2026}} "
                                     "against {{r3-refining-margin-per-bbl-q3-2025}}."),
    "nine_months": "The first nine months of 2026 against the same months of 2025",
    "nine_month_lead": b("observation", "Refining margin {{q3-mda-ref-margin-9m-2026}} against "
                                        "{{q3-mda-ref-margin-9m-2025}}; per barrel "
                                        "{{r3-refining-margin-per-bbl-9m-2026}} against "
                                        "{{r3-refining-margin-per-bbl-9m-2025}}."),
    "nine_month_note": b("note", "What is left over nine months, {{c-margin-drivers-unexplained-9m-2026|signed}}, lies "
                                 "within the rounding of the company's approximate figures: under the record's stated "
                                 "rounding assumption, its range includes zero."),
    "throughput": "Throughput",
    # The old What changed list's volume item, moved: its sentence with the nine months added, its Benicia and Port
    # Arthur lines word for word, and its reading, whose last sentence points to Bridge A's new place.
    "throughput_lines": [
        b("company_reason", "Throughput was {{r3-throughput-total-q3-2026}} in the third quarter of 2026 against "
                            "{{r3-throughput-total-q3-2025}}, and {{r3-throughput-total-9m-2026}} over nine months "
                            "against {{r3-throughput-total-9m-2025}}. The West Coast ran "
                            "{{r3-stat-throughput-wc-q3-2026}} in the quarter, against "
                            "{{r3-stat-throughput-wc-q3-2025}}, after Benicia was idled.",
          "q3-p-refining-q3-throughput-benicia", "q3-p-benicia-idling-completed"),
        b("observation", "Full idling of Benicia's processing units was completed in April 2026. From the second "
                         "quarter of 2026 its decommissioning is reported in Corporate and Other.",
          "q3-p-benicia-idling-completed", "r3-p-region-benicia-corporate"),
        b("observation", "A fire shut Port Arthur in March 2026. It resumed at reduced rates in April and returned "
                         "to normal throughput rates during the second quarter.",
          "q3-p-port-arthur-fire", "q3-p-port-arthur-restart"),
        b("reading", "Lost barrels lose their margin dollars, and the company's throughput driver counts them in the "
                     "margin. Costs per barrel are a separate step, in Bridge A, under refining operating income."),
    ],
    "open": b("note", "What makes up the {{c-margin-drivers-unexplained-q3-2026|signed}} left in the third quarter, "
                      "between the margin's change of {{q3-mda-ref-margin-chg-q3-2026|signed}} and the three drivers "
                      "the 10-Q quantifies. The company names nothing else. The computation and its limitation are "
                      "under Differences recorded.", *Q3_DRIVERS, go="questions"),
}

READING_GUIDE = [
    b("note", "In Numbers, quarter, nine-month and annual figures sit in separate views. What changed sets the quarter "
              "and the nine months side by side, each row against the same months of 2025; a change is only shown "
              "between periods of the same length."),
    b("note", "Consolidated figures include all of Diamond Green Diesel (DGD), a joint venture of which Valero holds "
              "{{q3-dgd-ownership-share}}. Figures attributable to Valero's stockholders, and the company's adjusted "
              "measures, leave out the other member's share, and they are labelled."),
    b("note", "Refining is one segment. Its regions are the company's own allocation."),
    b("note", "Valero's market references are the company's market indicators, not its results. They sit in their "
              "own table, with their caption."),
]

# The 10-K's refinery table, in its order; regions as the release's note (i) lists them.
REFINERIES = [
    ("Benicia", "U.S. West Coast", "United States", "benicia", "Idled; full idling completed in April 2026",
     ["q3-p-benicia-idling-completed"]),
    ("Wilmington", "U.S. West Coast", "United States", "wilmington", "Operating", []),
    ("Meraux", "U.S. Gulf Coast", "United States", "meraux", "Operating", []),
    ("St. Charles", "U.S. Gulf Coast", "United States", "st_charles", "Operating", []),
    ("Ardmore", "U.S. Mid-Continent", "United States", "ardmore", "Operating", []),
    ("Memphis", "U.S. Mid-Continent", "United States", "memphis", "Operating", []),
    ("Corpus Christi (East and West)", "U.S. Gulf Coast", "United States", "corpus_christi", "Operating",
     ["k25-p-corpus-christi-note"]),
    ("Houston", "U.S. Gulf Coast", "United States", "houston", "Operating", []),
    ("McKee", "U.S. Mid-Continent", "United States", "mckee", "Operating", []),
    ("Port Arthur", "U.S. Gulf Coast", "United States", "port_arthur", "Operating", []),
    ("Texas City", "U.S. Gulf Coast", "United States", "texas_city", "Operating", []),
    ("Three Rivers", "U.S. Gulf Coast", "United States", "three_rivers", "Operating", []),
    ("Quebec City", "North Atlantic", "Canada", "quebec_city", "Operating", []),
    ("Pembroke", "North Atlantic", "United Kingdom", "pembroke", "Operating", []),
]


def refineries() -> list[dict]:
    rows = [{"name": name, "region": region, "country": country, "record": f"k25-capacity-{slug}-2025-12-31",
             "state": state, **({"passages": cited} if cited else {})}
            for name, region, country, slug, state, cited in REFINERIES]
    rows.append({"name": "LYB Houston site", "region": "U.S. Gulf Coast", "country": "United States", "record": None,
                 "state": "To be acquired (agreement of October 2026)", "passages": ["nr-p-agreement-parties"]})
    return rows


BUSINESS = [
    {"id": "segments", "title": "Three segments", "open": "yes", "blocks": [
        b("observation", "Valero reports three segments: Refining, Renewable Diesel and Ethanol. Corporate and Other "
                         "sits beside them.", "q3-p-segments"),
        b("observation", "Operating income in the third quarter of 2026: Refining {{r3-seg-op-income-ref-q3-2026}}, "
                         "Renewable Diesel {{r3-seg-op-income-rd-q3-2026}}, Ethanol {{r3-seg-op-income-eth-q3-2026}}, "
                         "and Corporate and Other {{r3-seg-op-income-corp-q3-2026|signed}}."),
        b("observation", "Renewable Diesel is Diamond Green Diesel (DGD), a joint venture with a subsidiary of Darling "
                         "Ingredients that Valero consolidates.", "q3-p-dgd-description", "r3-p-dgd-membership"),
        b("observation", "Ethanol has {{k25-ethanol-count-2025-12-31}} plants in the Mid-Continent region of the "
                         "United States.", "k25-p-ethanol-plants"),
    ]},
    {"id": "refineries", "title": "Refineries and their capacity",
     "teaser": "The 10-K's table, with each refinery's region, country and state", "refineries": refineries(),
     "blocks": [
         b("note", REGION_NOTE),
         b("observation", "The 10-K's capacities add to {{k25-capacity-total-2025-12-31}}. Corpus Christi is one row "
                          "for two refineries, East and West, which gives the {{k25-refineries-count-2025-12-31}} "
                          "refineries of its text.", "k25-p-corpus-christi-note", "k25-p-refineries-15"),
         b("observation", "Region membership is the release's own.", "r3-p-region-membership-gulf-coast",
           "r3-p-region-membership-other"),
         b("note", "Capacity sits here and throughput in Numbers. This page computes no ratio between them."),
         b("observation", "The third-quarter release of October 2026 says {{r3-text-refinery-count-2026-10-22}} "
                          "refineries and {{r3-text-refining-capacity-2026-10-22}}; the 10-K says "
                          "{{k25-refineries-count-2025-12-31}} and {{k25-capacity-combined-text-2025-12-31}}. The "
                          "release does not explain the change."),
         b("observation", "The release's region note still names Benicia under the West Coast.",
           "r3-p-region-membership-other"),
     ]},
    {"id": "dgd", "title": "Valero's share of DGD",
     "teaser": "Why adjusted operating cash flow and capital investments leave out the partner's share",
     "blocks": [
         b("observation", "Valero holds {{q3-dgd-ownership-share}} of DGD as a joint venture member and consolidates "
                          "DGD's financial statements.", "r3-p-dgd-membership"),
         b("company_reason", "The company's adjusted operating cash flow leaves out the change in current assets and "
                             "current liabilities, and the part of DGD's operating cash flow attributable to the other "
                             "member.", "r3-p-adjusted-ocf-working-capital", "r3-p-adjusted-ocf-dgd-share"),
         b("observation", "In the third quarter of 2026: net cash provided by operating activities "
                          "{{r3-ocf-q3-2026}}; without the change in current assets and current liabilities, "
                          "{{r3-ocf-working-capital-q3-2026|signed}}, and without the other member's share of DGD, "
                          "{{r3-ocf-dgd-partner-q3-2026}}, the adjusted measure is {{r3-adjusted-ocf-q3-2026}}."),
         b("company_reason", "Capital investments attributable to Valero likewise leave out the other member's share "
                             "of DGD's capital investments.", "q3-p-capital-investments-dgd-half",
           "r3-p-capital-investments-attributable-exclusions"),
         b("observation", "In the first nine months of 2026: capital investments {{r3-capital-investments-9m-2026}}, "
                          "the other member's share {{r3-capinv-dgd-partner-9m-2026|signed}} and other variable "
                          "interest entities {{r3-capex-other-vie-adj-9m-2026|signed}}, leaving "
                          "{{r3-capital-investments-attributable-9m-2026}} attributable to Valero."),
     ]},
    {"id": "benicia", "title": "Benicia", "teaser": "The idling and what it cost", "blocks": [
        b("observation", "In March 2025 Valero approved a plan to idle the processing units and cease refining at "
                         "Benicia by the end of April 2026. Full idling was completed in April 2026.",
          "q3-p-benicia-plan", "q3-p-benicia-idling-completed"),
        b("observation", "Benicia and Wilmington were written down by {{r3-rec-refining-impairment-9m-2025}} in the "
                         "first nine months of 2025.", "r3-p-benicia-impairment"),
        b("observation", "Benicia's retention and separation costs were {{r3-rec-adj-refining-retention-q3-2025}} in "
                         "the third quarter of 2025.", "r3-p-benicia-retention"),
        b("observation", "Its incremental depreciation was about {{q3-benicia-incr-depr-9m-2026}} in the first nine "
                         "months of 2026, with no split by quarter.", "q3-p-benicia-depreciation-9m"),
        b("observation", "From the second quarter of 2026 its decommissioning is reported in Corporate and Other.",
          "r3-p-region-benicia-corporate"),
    ]},
    {"id": "events", "title": "Other events of 2026", "teaser": "St. Charles and Port Arthur", "blocks": [
        b("observation", "The St. Charles FCC unit optimization project was completed in the third quarter, on "
                         "schedule and within budget.", "r3-p-highlight-st-charles"),
        b("observation", "Repair costs from the March 2026 Port Arthur incident were "
                         "{{r3-note-portarthur-repair-q3-2026}} in the quarter and "
                         "{{r3-note-portarthur-repair-9m-2026}} over nine months, in other operating expenses.",
          "r3-p-port-arthur-repair-costs"),
        b("estimate", "The company's 2026 capital outlook includes {{q3-outlook-capital-investments-port-arthur-2026}} "
                      "for the incident.", "q3-p-capital-investments-outlook-2026"),
    ]},
]

MEASURES = {
    "title": "Three measures that are not the same",
    "link": "/fuels",
    "items": [
        {"id": "crack", "title": "This project's crack", "blocks": [b("note", CRACK_NOTE)]},
        {"id": "references", "title": "Valero's market references", "blocks": [
            b("note", "Regional product prices less crude, per product, published by Valero each quarter and adjusted "
                      "for the renewable fuel cost unless noted. They are in Numbers, with their caption.")]},
        {"id": "margin", "title": "Valero's refining margin", "blocks": [
            b("note", "What its refineries earned, as the company defines it: across the crudes it ran and everything "
                      "it produced, after the cost of crude and other materials and before operating costs and "
                      "depreciation.")]},
    ],
    "aspects": [
        {"label": "What", "crack": "A benchmark of gasoline and diesel, two to one, against crude",
         "references": "Regional product prices less crude, per product",
         "margin": "What Valero's refineries earned, before operating costs and depreciation"},
        {"label": "Kind", "crack": "Computed by this project on the fuels page",
         "references": "Reported: a company disclosure",
         "margin": "Reported: the company's own definition, non-GAAP"},
        {"label": "Location", "crack": "New York Harbor products",
         "references": "Gulf Coast, Mid-Continent, North Atlantic and West Coast, each with its own products",
         "margin": "Valero's operating refineries, by region"},
        {"label": "Crude", "crack": "EIA's Brent spot price",
         "references": "Valero's \"Brent\" or WTI; the table also shows Brent less Dated Brent, so the two differ",
         "margin": "The crudes and feedstocks Valero ran"},
        {"label": "Products", "crack": "New York Harbor gasoline and ultra-low-sulfur diesel, two to one",
         "references": "CBOB, ULS diesel, CARBOB, CARB diesel and propylene, each on its own",
         "margin": "Everything produced, other products included"},
        {"label": "Compliance cost", "crack": "Not deducted",
         "references": "Adjusted for the renewable fuel cost unless noted",
         "margin": "Inside the cost of materials"},
        {"label": "Costs", "crack": "Gross, before every cost", "references": "Gross",
         "margin": "After crude, credits and other materials; before operating costs and depreciation"},
        {"label": "Time", "crack": "Daily", "references": "Quarterly averages", "margin": "Quarterly totals"},
        {"label": "Where on the site", "crack": "The fuels page",
         "references": "This page, in Numbers and in From prices to cash", "margin": "This page"},
    ],
    "rule": b("note", "No figure on this page subtracts one of these from another or divides one by another."),
}

DEAL = {
    "title": "The Houston acquisition",
    "decided": [
        b("observation", "In October 2026 Valero agreed to buy LYB Houston Hub Holdings LLC from a subsidiary of "
                         "LyondellBasell for {{nr-purchase-price}}, subject to closing adjustments.",
          "nr-p-agreement-parties", "nr-p-agreement-price"),
        b("observation", "The site is a facility of approximately {{nr-site-acreage}} beside Valero's Houston refinery "
                         "on the Houston Ship Channel that operated as a petroleum refinery.", "nr-p-site"),
    ],
    "estimates": [
        {"label": "Light sweet crude processing capacity to restart first", "record": "nr-restart-capacity",
         "stated": HOUSTON_STATED},
        {"label": "Initial restart by the end of", "record": "nr-restart-year", "stated": HOUSTON_STATED},
        {"label": "Closing by the end of", "record": "nr-closing-year", "stated": HOUSTON_STATED},
    ],
    "estimate_notes": [
        b("estimate", "Closing is subject to customary conditions, including the Hart-Scott-Rodino waiting period.",
          "nr-p-closing-conditions"),
        b("estimate", "The company names a later opportunity to invest in heavy sour crude processing, with no figure.",
          "nr-p-heavy-sour-opportunity"),
        b("note", "The Houston release gives no restart cost, no capacity beyond the initial restart and no return "
                  "figure. It mentions a transaction presentation, which is not retained here; the question is under "
                  "Open questions.", "nr-p-restart-plan", "nr-p-quote-riggs-return", "nr-p-presentation"),
    ],
    "computed": [],
}
