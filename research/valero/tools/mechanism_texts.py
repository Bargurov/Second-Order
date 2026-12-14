"""The words of Valero's company page for the From prices to cash, Open questions and Method tabs, and the notes of
the Numbers tables (company-page-0.3), read by tools/build_page.py. The Overview, Business and section words are in
tools/page_texts.py, whose rules hold here too: every number is a {{record-id}} placeholder, no digit is typed but years
and form names, no causal or forecast phrasing of the page's own and no valuation words; interpretation is a block of
kind "reading", under the review stamp.

AI draft, awaiting the owner's review.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_texts import REFERENCE_CAPTION, b  # noqa: E402

MECHANISM_STEPS = [
    {"id": "references", "title": "Market references, as the company measures them", "link": "stated", "blocks": [
        b("company_reason", "The company says its refining margin is mainly affected by the prices of the fuels it "
                            "sells and the cost of the crude oil and other feedstocks it processes.",
          "q3-p-refining-margin-affected-by"),
        b("company_reason", "It presents its table of market reference prices and differentials as the ones it "
                            "believes affected its refining margin in the quarter.",
          "q3-p-refining-q3-reference-table"),
        b("observation", "In the third quarter of 2026, Gulf Coast ULS diesel less Brent was "
                         "{{r3-ref-gc-uls-less-brent-q3-2026}}, against {{r3-ref-gc-uls-less-brent-q3-2025}}; Gulf "
                         "Coast CBOB gasoline less Brent was {{r3-ref-gc-cbob-less-brent-q3-2026}}, against "
                         "{{r3-ref-gc-cbob-less-brent-q3-2025}}.", "r3-p-rvo-adjusted-label",
          caption=REFERENCE_CAPTION),
        b("note", "The product margins are adjusted for the renewable fuel cost unless the company notes otherwise. "
                  "No retained document says how the adjustment is applied.", "r3-p-rvo-adjusted-label"),
    ]},
    {"id": "margin", "title": "Realized margin", "link": "stated", "blocks": [
        b("observation", "The refining margin is the company's own measure: segment operating income before the LIFO "
                         "liquidation adjustment, operating expenses, depreciation and amortization, impairment and "
                         "other operating expenses.", "r3-p-refining-margin-definition"),
        b("observation", "It was {{r3-refining-margin-q3-2026}} in the third quarter of 2026, against "
                         "{{r3-refining-margin-q3-2025}}; per barrel, {{r3-refining-margin-per-bbl-q3-2026}} against "
                         "{{r3-refining-margin-per-bbl-q3-2025}}."),
        b("company_reason", "The company quantifies three drivers for the quarter, each approximately: distillate "
                            "margins {{q3-driver-ref-distillate-margin-chg-q3-2026}}, gasoline margins "
                            "{{q3-driver-ref-gasoline-margin-chg-q3-2026}}, and lower throughput, an unfavorable "
                            "{{q3-driver-ref-throughput-impact-chg-q3-2026}}.",
          "q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput"),
        b("reading", "Lost barrels show here as margin dollars: the company's throughput driver. The margin per "
                     "barrel is defined before operating costs, so costs per barrel do not move it."),
        b("observation", "The crudes Valero ran and everything it made sit inside the margin: heavy sour crude was "
                         "{{c-heavy-sour-share-q3-2026}} of feedstocks in the quarter, and other products "
                         "{{c-yield-share-oth-q3-2026}} of yields."),
    ]},
    {"id": "bridge-a", "title": "Bridge A: from the margin to operating income", "link": "stated", "blocks": [
        b("observation", "The margin, less adjusted operating expenses and depreciation and amortization, gives "
                         "adjusted refining operating income: {{c-bridge-a-adj-oi-q3-2026}} in the quarter, the "
                         "figure the company prints.", "r3-p-adjusted-refining-opex-definition"),
        b("observation", "Less the items the adjusted measure leaves out, it gives refining operating income: "
                         "{{c-bridge-a-oi-q3-2026}}.", "r3-p-adjusted-refining-oi-definition"),
        b("reading", "Fixed-cost dilution acts here. Fewer barrels carry the same fixed operating costs and "
                     "depreciation, which raises costs per barrel and lowers operating income per barrel. The split "
                     "between fixed and variable costs is not disclosed."),
    ]},
    {"id": "segment", "title": "Segment income", "link": "stated", "blocks": [
        b("observation", "Refining operating income was {{r3-rec-refining-oi-q3-2026}} in the quarter. The four "
                         "regions add to {{c-oi-regions-q3-2026}}."),
        b("note", "Region and segment splits are the company's allocation."),
    ]},
    {"id": "bridge-b", "title": "Bridge B: from the segment to the group", "link": "stated", "blocks": [
        b("observation", "Refining, Renewable Diesel, Ethanol and Corporate and Other add to operating income of "
                         "{{c-bridge-b-oi-q3-2026}}. Other income and interest give income before tax of "
                         "{{c-bridge-b-pretax-q3-2026}}, and income tax leaves net income of "
                         "{{c-bridge-b-net-q3-2026}}."),
    ]},
    {"id": "net-income", "title": "Net income and the partner's share", "link": "stated", "blocks": [
        b("company_reason", "Of consolidated net income, {{r3-net-income-nci-q3-2026}} was attributable to "
                            "noncontrolling interests, leaving {{c-bridge-b-att-q3-2026}} attributable to Valero's "
                            "stockholders. The company ties the rise in the noncontrolling share to DGD's earnings.",
          "q3-p-nci-q3"),
        b("company_reason", "Net income attributable to Valero's stockholders rose by "
                            "{{q3-driver-ni-increase-chg-q3-2026}}. The company names higher operating income, partly "
                            "offset by higher income tax expense.",
          "q3-p-overview-q3-net-income"),
        b("note", "Bridge C starts from consolidated net income, before the partner's share, as the cash flow "
                  "statement does."),
    ]},
    {"id": "bridge-c", "title": "Bridge C: from net income to operating cash", "link": "stated", "blocks": [
        b("observation", "For the first nine months of 2026, net income of {{q3-cf-net-income-9m-2026}}, the non-cash "
                         "items and other operating lines, {{c-bridge-c-noncash-9m-2026|signed}}, and the change in "
                         "working capital, {{q3-cf-working-capital-9m-2026|signed}}, give net cash provided by "
                         "operating activities of {{c-bridge-c-ocf-9m-2026}}."),
        b("company_reason", "Receivables rose with refined product prices, and accounts payable with crude oil and "
                            "feedstock prices.", "q3-p-wc-receivables-2026", "q3-p-wc-payables-2026"),
        b("observation", "The company's adjusted measure removes working capital and the other member's share of "
                         "DGD: {{r3-adjusted-ocf-9m-2026}} for the nine months.", "r3-p-adjusted-ocf-definition"),
        b("reading", "The 10-Q prints cash flows for nine months only, and nine months are steadier than a "
                     "quarter."),
    ]},
    {"id": "uses", "title": "Uses of cash", "link": "stated", "blocks": [
        b("company_reason", "The company used the cash from its operations and from debt issued and borrowed for "
                            "investments, debt repaid and stockholder returns.",
          "q3-p-cash-flows-2026-uses", "q3-p-cash-flows-2026-returns"),
        b("observation", "Over the nine months: capital investments attributable to Valero "
                         "{{r3-capital-investments-attributable-9m-2026}}, buybacks {{q3-cf-buybacks-9m-2026|size}} "
                         "and dividends {{q3-cf-dividends-9m-2026|size}}. Cash, cash equivalents and restricted cash "
                         "ended at {{q3-cf-cash-end-9m-2026}}."),
        b("estimate", "The company's 2026 outlook for capital investments attributable to Valero went from "
                      "{{k25-ci-attributable-fy2026-outlook}} in February to about "
                      "{{q3-outlook-capital-investments-attributable-2026}} in October.",
          "q3-p-capital-investments-outlook-2026"),
        b("estimate", "The Houston acquisition is a plan, not a result. It is under Business.", "nr-p-restart-plan"),
    ]},
    {"id": "sensitivity", "title": "Sensitivity to market prices", "link": "not_measured", "blocks": [
        b("observation", "The 10-K's market risk test of its commodity derivatives finds the effect of the price "
                         "change it tests not material.", "k25-p-7a-commodity-sensitivity"),
        b("note", "No document gives the margin's sensitivity to a crack or a crude price, and this page offers none "
                  "of its own."),
    ]},
]

# Where the realized margin can part from a benchmark: the spec's section 6, items 2 to 6.
LIMITS = [
    {"id": "crude-slate", "title": "Crude slate and differentials", "link": "conditional", "blocks": [
        b("reading", "Discounts on heavy and sour crude can lift the margin of a refinery that runs them while a "
                     "benchmark crack narrows, and the reverse. Valero does not disclose its crude costs by grade."),
        b("observation", "In the company's references, Brent less Maya was {{r3-ref-brent-less-maya-q3-2026}} in the "
                         "quarter, against {{r3-ref-brent-less-maya-q3-2025}}.", caption=REFERENCE_CAPTION),
        b("company_reason", "For 2025 the 10-K puts a decline in crude oil differentials at "
                            "{{k25-drv-ref-crude-diff-fy2025}} against the margin. The 10-Q quantifies no such effect "
                            "for 2026.", "k25-p-results-refining-offsets", "q3-p-refining-q3-distillate",
          "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput", "q3-p-refining-9m-distillate",
          "q3-p-refining-9m-gasoline", "q3-p-refining-9m-other-products"),
    ]},
    {"id": "yields", "title": "Yields and secondary products", "link": "conditional", "blocks": [
        b("observation", "Other products, such as petrochemicals, gas oils, fuel oil, petroleum coke, sulfur and "
                         "asphalt, were {{c-yield-share-oth-q3-2026}} of yields in the quarter.",
          "r3-p-other-products-definition"),
        b("reading", "These products often sell below crude, so their effect on the margin grows when crude rises "
                     "fast."),
        b("company_reason", "For the first nine months the company puts lower margins on products other than gasoline "
                            "and distillate at an unfavorable impact of approximately "
                            "{{q3-driver-ref-other-products-margin-chg-9m-2026}}.", "q3-p-refining-9m-other-products"),
    ]},
    {"id": "compliance", "title": "Compliance costs", "link": "conditional", "blocks": [
        b("observation", "The renewable volume obligation cost per barrel, one of the company's references, was "
                         "{{r3-ref-rvo-q3-2026}} in the quarter, against {{r3-ref-rvo-q3-2025}}.",
          "r3-p-rvo-cost-definition", caption=REFERENCE_CAPTION),
        b("reading", "How much of it Valero bears depends on its own blending and its purchases of credits.",
          "q3-p-rins-purchase"),
        b("observation", "The 10-Q gives the cost of meeting Valero's credit obligations under the renewable and "
                         "low-carbon fuel programs together, {{q3-credit-obligation-cost-q3-2026}} in the quarter, but "
                         "neither the split by program nor Valero's share of the per-barrel reference cost. It does "
                         "not list the cost as a driver for 2026.", "q3-p-rins-purchase", "q3-p-refining-q3-distillate",
          "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput", "q3-p-refining-9m-distillate",
          "q3-p-refining-9m-gasoline", "q3-p-refining-9m-other-products"),
    ]},
    {"id": "timing", "title": "Timing, inventories and hedging", "link": "conditional", "blocks": [
        b("observation", "The cost of Valero's inventories is set under LIFO. Their replacement cost exceeded their "
                         "carrying amount by {{q3-lifo-excess-2026-09-30}} at the end of September 2026, against "
                         "{{q3-lifo-excess-2025-12-31}} at the end of 2025.",
          "k25-p-lifo-policy", "q3-p-lifo-replacement-cost"),
        b("reading", "Under LIFO, cost of materials carries recent purchase costs, so the margin tracks current "
                     "spreads more closely than under FIFO. The holding gain on older layers stays out of profit "
                     "unless layers are liquidated."),
        b("observation", "One liquidation is reported in 2026: a benefit of {{q3-lifo-liquidation-benefit-9m-2026}} in "
                         "the first nine months, which the refining margin's definition leaves out.",
          "q3-p-lifo-liquidation-benefit", "r3-p-refining-margin-definition"),
        b("observation", "Valero uses commodity derivatives to manage price volatility on inventories and on "
                         "forecasted purchases and sales.", "q3-p-hedging-commodity-instruments",
          "q3-p-hedging-economic-hedges"),
    ]},
    {"id": "volume", "title": "Volume", "link": "stated", "blocks": [
        b("company_reason", "Outages, turnarounds and closures change throughput. The company puts the third-quarter "
                            "decrease at an unfavorable impact of approximately "
                            "{{q3-driver-ref-throughput-impact-chg-q3-2026}} on the margin.",
          "q3-p-refining-q3-throughput"),
        b("reading", "Lost barrels lose their margin dollars. The margin per barrel can still change through mix: "
                     "which regions, crudes and units ran."),
        b("reading", "Fixed operating costs and depreciation spread over fewer barrels raise costs per barrel. That "
                     "belongs to Bridge A, after the margin."),
    ]},
]

# Each line is about the record it names last (the page's "Differences recorded" shows that record and its note). A
# remainder's line shows its computation, each term a record, and its limitation in words; the candidates for what the
# remainder is stay in gaps.md (A.1), off the page on the owner's instruction of 2026-11-18.
DIFFERENCES = [
    b("note", "Depreciation and amortization per barrel for the first nine months of 2025: the release prints "
              "{{r3-da-per-bbl-9m-2025}}, and this project's formula on the printed inputs gives "
              "{{c-da-per-bbl-9m-2025}}. The difference is {{c-difference-da-per-bbl-9m-2025|signed}}; no rounding "
              "of the printed inputs reaches the printed figure."),
    b("note", "The change in the refining margin in the third quarter of 2026, {{c-margin-change-q3-2026|signed}}, "
              "less the two favorable drivers the 10-Q quantifies, distillate margins "
              "{{q3-driver-ref-distillate-margin-chg-q3-2026}} and gasoline margins "
              "{{q3-driver-ref-gasoline-margin-chg-q3-2026}}, plus the unfavorable one, throughput "
              "{{q3-driver-ref-throughput-impact-chg-q3-2026}}, leaves "
              "{{c-margin-drivers-unexplained-q3-2026|signed}}. "
              "The 10-Q prints each driver as an approximate amount, so the remainder is arithmetic against "
              "approximate figures. The documents do not say what \"approximately\" covers; the record's note states a "
              "rounding assumption and the range it gives.",
      "q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput"),
    b("note", "For the first nine months of 2026: the change, {{c-margin-change-9m-2026|signed}}, less the two "
              "favorable drivers, distillate margins {{q3-driver-ref-distillate-margin-chg-9m-2026}} and gasoline "
              "margins {{q3-driver-ref-gasoline-margin-chg-9m-2026}}, plus the unfavorable one, margins on other "
              "products {{q3-driver-ref-other-products-margin-chg-9m-2026}}, leaves "
              "{{c-margin-drivers-unexplained-9m-2026|signed}}. The 10-Q prints each of these drivers as an "
              "approximate amount, so the remainder is arithmetic against approximate figures. The documents do not "
              "say what \"approximately\" covers; under the record's stated rounding assumption its range includes "
              "zero.",
      "q3-p-refining-9m-distillate", "q3-p-refining-9m-gasoline", "q3-p-refining-9m-other-products"),
    b("note", "For 2025 against 2024: the change, {{c-margin-change-fy2025|signed}}, less the four favorable drivers "
              "the 10-K quantifies, distillate margins {{k25-drv-ref-distillate-fy2025}}, margins on other products "
              "{{k25-drv-ref-other-products-fy2025}}, gasoline margins {{k25-drv-ref-gasoline-fy2025}} and throughput "
              "{{k25-drv-ref-throughput-fy2025}}, plus the two unfavorable ones, crude oil differentials "
              "{{k25-drv-ref-crude-diff-fy2025}} and differentials for other feedstocks "
              "{{k25-drv-ref-feedstock-diff-fy2025}}, leaves {{c-margin-drivers-unexplained-fy2025|signed}}. The 10-K "
              "prints each of these drivers as an approximate amount, so the remainder is arithmetic against "
              "approximate figures. The documents do not say what \"approximately\" covers; under the record's stated "
              "rounding assumption its range includes zero.", "k25-p-ref-margin-drivers-intro"),
]

# Each question names the records or cites the passages its claims rest on, so it is withheld with its documents; a
# question with no source says only what is still to be found (tests/test_valero_page.py lists those).
OPEN_QUESTIONS = [
    b("note", "What makes up the remainder of {{c-margin-drivers-unexplained-q3-2026|signed}} between the "
              "third-quarter margin change and the three drivers the 10-Q quantifies. Its computation and limitation "
              "are under Differences recorded.",
      "q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput"),
    b("note", "A crude oil differential effect for 2026. For 2025 the 10-K puts a decline in crude oil differentials "
              "at {{k25-drv-ref-crude-diff-fy2025}} against the margin; the drivers the 10-Q quantifies for the "
              "quarter and the nine months of 2026 include none. The company's crude references are under From prices "
              "to cash and Numbers, with their caption.",
      "k25-p-results-refining-offsets", "q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline",
      "q3-p-refining-q3-throughput", "q3-p-refining-9m-distillate", "q3-p-refining-9m-gasoline",
      "q3-p-refining-9m-other-products"),
    b("note", "How much of the renewable volume obligation cost Valero bears, and how the company's adjusted "
              "references apply it. The release defines the cost as an average market cost per barrel; the 10-Q gives "
              "the cost of meeting Valero's credit obligations under the renewable and low-carbon fuel programs "
              "together, {{q3-credit-obligation-cost-q3-2026}} in the quarter, with no split by program and no amount "
              "per barrel.", "r3-p-rvo-cost-definition", "r3-p-rvo-adjusted-label"),
    b("note", "What \"Brent\" and \"Dated Brent\" each stand for in the company's market references, which are under "
              "Numbers with their caption. A definition is still to be found."),
    b("note", "The payout ratio's definition. The third-quarter and full-year releases each state its basis in one "
              "sentence, stockholder cash returns against adjusted net cash provided by operating activities, and "
              "define it no further.", "r3-p-payout-ratio", "r25-p-payout-q4", "r25-p-payout-fy"),
    b("note", "The split of operating costs into fixed and variable is still to be found. Without it, the volume "
              "effect on costs per barrel is a direction, not a size."),
    b("note", "A sensitivity of results to a crack, a crude price or a differential is still to be found. The 10-K's "
              "market risk tests of its commodity derivatives and of its compliance credit contracts find the effect "
              "of the price change tested not material.",
      "k25-p-7a-commodity-sensitivity", "k25-p-7a-compliance-sensitivity"),
    b("note", "The refinery count. The third-quarter release says {{r3-text-refinery-count-2026-10-22}} refineries "
              "and {{r3-text-refining-capacity-2026-10-22}}, the Houston release {{nr-refinery-count}} and "
              "{{nr-refining-capacity-mbpd}}, and the 10-K {{k25-refineries-count-2025-12-31}} and "
              "{{k25-capacity-combined-text-2025-12-31}}. Neither October release reconciles them with the 10-K."),
    b("note", "Quarterly cash flow. The 10-Q's cash flow statement covers the nine months only: "
              "{{q3-cf-operating-9m-2026}} of net cash provided by operating activities. For the quarter, the "
              "release's reconciliations give net cash provided by operating activities, {{r3-ocf-q3-2026}}, the "
              "change in current assets and current liabilities, {{r3-ocf-working-capital-q3-2026|signed}}, and "
              "capital investments, {{r3-capital-investments-q3-2026}}; a full cash flow statement for the quarter is "
              "still to be found."),
    b("note", "Why the release's depreciation and amortization per barrel for the first nine months of 2025, "
              "{{r3-da-per-bbl-9m-2025}}, lies outside the range its printed inputs allow: this project's formula on "
              "them gives {{c-da-per-bbl-9m-2025}}. The release does not say."),
    b("note", "Houston: the restart cost, the capacity beyond the initial restart and the return. The Houston release "
              "gives no figure for any of them. It mentions a transaction presentation, not retained here; whether "
              "that gives them is still to be found.",
      "nr-p-restart-plan", "nr-p-quote-riggs-return", "nr-p-presentation"),
]

DA_ROW_NOTE = b("note", "For the first nine months of 2025 the release prints {{r3-da-per-bbl-9m-2025}}; this "
                        "project's formula on the printed inputs gives {{c-da-per-bbl-9m-2025}}. The documents do not "
                        "explain the difference.")

NUMBERS_DIFFERENCE = [
    b("observation", "Depreciation and amortization per barrel for the first nine months of 2025: the release prints "
                     "{{r3-da-per-bbl-9m-2025}}, and this project's formula on the printed inputs gives "
                     "{{c-da-per-bbl-9m-2025}}, a difference of {{c-difference-da-per-bbl-9m-2025|signed}}."),
    b("note", "No rounding of the printed inputs reaches the printed figure, and the documents do not explain the "
              "difference of {{c-difference-da-per-bbl-9m-2025|signed}}. Both figures are kept; the tables show the "
              "company's."),
]

REGIONS_CHECK_NOTE = b("note", "Per-barrel figures do not add across regions; each is checked against its own inputs.")

QUESTIONS = [
    {"id": "differences", "title": "Differences recorded", "items": DIFFERENCES},
    {"id": "open", "title": "Open questions", "items": OPEN_QUESTIONS},
]

METHOD = {
    "checks": [
        b("note", "Every figure is a record with its source, page, period, unit and basis. Published figures are "
                  "quoted from the retained documents; computed figures are recomputed with exact decimals and "
                  "rounded half to even at their stated places."),
        b("note", "Each retained document is checked against its acquisition record on every read. A figure, quote or "
                  "line that rests on a document that is missing or changed is not shown."),
        b("note", "The page's own sentences hold no typed numbers: each number is filled from its record."),
        b("note", "The release gives the per-barrel formula: each per-barrel amount is the dollar amount divided by "
                  "the throughput volumes for the period, the volumes being throughput per day times the days in the "
                  "period.", "r3-p-per-barrel-note", "r3-p-per-barrel-note-volumes"),
        b("note", "This project computes them the same way, with the dollar amount in millions and throughput in "
                  "thousand barrels a day, over the days of the record's own period."),
        b("note", "The company's internal precision and rounding rules are unknown. A published per-barrel figure is "
                  "checked only as consistent with the rounding of its printed inputs: a possible agreement, not a "
                  "reproduction."),
        b("note", "A figure carries the non-GAAP mark when the documents list its measure as non-GAAP, also per "
                  "barrel. A per-barrel amount of a GAAP figure carries none."),
        b("note", "Each bridge uses the company's own lines from one document and one period. A computed line beside "
                  "the printed one shows that they agree; a difference would be shown, never absorbed."),
    ],
    "not_doing": [
        b("note", "No price for the shares, no target or advice, no projection of this project's own and no live "
                  "prices."),
        b("note", "No utilization ratio, no ratio of Valero's margin to any crack and no scenarios."),
        b("note", "This project's crack appears only as a definition and a link to the fuels page."),
    ],
}
