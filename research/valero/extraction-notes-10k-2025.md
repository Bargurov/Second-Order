# Extraction notes: Form 10-K for fiscal 2025 (source `10k-2025`)

Fragment: `research/valero/fragments/10k-2025.json`. Record prefix `k25-`. Page numbers below are file pages (printed page = file page minus 2). Checker: `OK`.

## Counts

- 738 published records (54 are company market references, basis `market_reference`, `"reference": true`).
- 141 passages. No computed records and no assumptions (the lead writes those).
- Coverage: business and properties, MD&A (outlook, references, segment results and drivers), liquidity, Item 7A, income statement, balance sheet, cash flow statement, notes 2, 4, 7, 8, 9, 11, 12, 15, 17, 18, 19 and 20.

## What the 10-K does not print (important)

- No refining operating highlights table: no throughput by feedstock, no yields, no margin per barrel, no operating expense per barrel, no D&A per barrel. Only total throughput (2,988 and 2,912 thousand BPD, file page 52) is printed. Per-barrel figures for 2025 must come from the optional S5 or be computed by the lead.
- No regional results (Gulf Coast, Mid-Continent, North Atlantic, West Coast) and no region membership. The refinery table lists state or country only (file page 9). Region names appear only inside the market reference table headings (file page 50).
- No utilization percentage.
- No capital allocation framework, no payout ratio target, no "debt to capitalization" ratio, no net debt ratio anywhere in the document (grep for "payout", "capitalization", "allocation framework" finds only an unrelated pension asset-allocation sentence and a risk factor). The only capital statements are the 2026 capital investment table and the buyback authorizations. No `outlook` record for a payout ratio could be written.
- No quantified outlook other than: expected 2026 capital investments (records `k25-ci-*-fy2026-outlook`), 2026 pension contributions, and the qualitative first-quarter-2026 outlook bullets (passages `k25-p-outlook-*`).
- Item 7A prints no dollar sensitivity: every 10 percent price test is stated as "not material" (no value-at-risk number).
- The MD&A compares 2025 with 2024 only (2023 comparison omitted, file page 40). The statements and the segment note still print 2023.

## Definitions found

- RVO cost: note (g), file page 58, passages `k25-p-ref-rvo-def` and `k25-p-ref-rvo-calc` ("the average market cost on a per barrel basis to comply with the RFS program", calculated as the average market RIN prices times the EPA quotas, by renewable fuel class).
- "RVO adjusted": the only text is the table sub-heading "Product margins (RVO adjusted unless otherwise noted) (dollars per barrel)", file page 50, passage `k25-p-ref-rvo-adjusted`. The method of the adjustment is not described. Only propylene is labelled "not RVO adjusted".
- Brent and "Dated Brent": not defined. The table prints "Brent crude oil" 68.18 and "Brent less Dated Brent crude oil" (0.82), file page 50. The reference hubs ("WTI Houston", "Argus Sour Crude Index", "Maya", "Western Canadian Select Houston") are not defined either.
- Refining margin, adjusted Refining operating income, adjusted Refining operating expenses, capital investments attributable to Valero: defined, file pages 56, 57, 58, 63 (passages `k25-p-refining-margin-def`, `k25-p-adj-refining-oi-def`, `k25-p-ci-attr-def`).
- Throughput, sales and production volumes basis: note (h), file page 58, `k25-p-ref-volume-basis`.
- Capacity: "Throughput capacity represents estimated capacity for processing crude oil, intermediates, and other feedstocks" (`k25-p-refineries-capacity-def`); crude capacity is stated only as one total.

## Spec section 9 "to verify" items settled

- **Corpus Christi and the count of 15.** One row, 370,000 BPD, with note (c): "Represents the combined capacities of two refineries – the Corpus Christi East and Corpus Christi West Refineries" (`k25-p-corpus-christi-note`, file page 9). The table has 14 rows; with Corpus Christi counted as two refineries that is the 15 the text states (`k25-refineries-count-2025-12-31`, file page 3; `k25-refineries-count-table-2025-12-31`, file page 9). The 14 rows add to the printed total 3,190,000 BPD (`k25-capacity-total-2025-12-31`). Text says "approximately 3.2 million" (`k25-capacity-combined-text-2025-12-31`) and "total estimated crude oil capacity is approximately 2.7 million BPD" (`k25-capacity-crude-text-2025-12-31`). No per-refinery crude capacity is printed.
- **DGD ownership.** "We are a 50 percent joint venture member in DGD" (`k25-dgd-ownership-2025-12-31`, file page 63) and "we hold a 50 percent ownership interest ... primary beneficiary" (`k25-dgd-ownership-note12-2025-12-31`, file page 109). Darling holds the other half (passage `k25-p-dgd-darling`). DGD capacity: renewable diesel about 1.2 billion gallons per year (St. Charles 700 million, Port Arthur 470 million) and naphtha about 50 million gallons.
- **Ethanol plants.** 12 plants, Mid-Continent, about 1.7 billion gallons per year (table total 1,700 million, DDGs 4,468,000 tons, corn 592 million bushels).
- **LIFO.** Dollar-value LIFO method for refinery feedstocks, refined products and blendstocks, renewable diesel and ethanol inventories (`k25-p-lifo-policy`, file page 82). 2025 LIFO layer liquidation increased cost of materials and other by $37 million, caused by lower West Coast inventory ahead of the Benicia idling (`k25-lifo-liquidation-effect-fy2025`, `k25-recon-lifo-fy2025`, passages `k25-p-note-a-lifo*`). Replacement cost exceeded LIFO carrying amount by $2.6 billion at 31 Dec 2025 and $4.0 billion at 31 Dec 2024 (`k25-lifo-excess-*`, file page 91).
- **Item 7A hedging and sensitivity.** Commodity derivatives (futures and options) manage inventory price exposure against prior year-end LIFO levels and lock in forecast purchases and sales (passages `k25-p-7a-*`). Positions at 31 Dec 2025 (Note 20, file page 142): cash flow hedge refined products futures short 2,720 thousand barrels; economic hedges crude and products futures long 93,157 and short 98,482 thousand barrels; corn futures long 54,410 and short 87,530 thousand bushels; corn physical long 31,193. A 10 percent price move gives a gain or loss "not material" for commodity derivatives and for compliance credit contracts; a 10 percent move in floating rates "would not have a material effect". Foreign currency contracts to buy $395 million of dollars, matured by 26 Jan 2026. Cash flow hedges "primarily related to forecasted sales of renewable diesel".
- **Compliance cost (RINs).** Cost of meeting credit obligations under the Renewable and Low-Carbon Fuel Programs: $1.6 billion (2025), $730 million (2024), $1.3 billion (2023), in cost of materials and other (`k25-rin-compliance-cost-*`, file page 142). RVO reference 5.85 (2025) against 3.75 (2024) dollars per barrel. Blending obligation liability 187 against 78 (`k25-blending-obligation-*`).
- **Region membership.** Not stated (see above).
- **Quarter of the $133 million incremental depreciation.** Not in this document. The 10-K gives about $300 million for all of 2025 (`k25-drv-da-benicia-fy2025`, `k25-n2-benicia-incremental-depreciation-fy2025`).
- **Exact segment operating income.** Printed in millions: Refining 4,040 and 3,971; Renewable Diesel (156) and 507; Ethanol 374 and 288 (MD&A and Note 17).
- **MD&A drivers.** All quantified drivers recorded as published records `k25-drv-*` (refining margin, refining opex, refining D&A, renewable diesel margin and opex, ethanol margin and opex). Values are the magnitudes printed; the direction (favorable or unfavorable, increase or decrease) is in the metric text. Units are "USD millions" except where the company prints billions ("USD billions", display `1.8` and `1.1`).

## Key figures and where to find them

- Refining margin change 2025 against 2024: +2,078 (13,403 against 11,325). Drivers: distillate margins +$1.8 billion, other products +$940 million, gasoline +$650 million, throughput +$340 million (76,000 BPD), crude differentials -$1.1 billion, other feedstock differentials -$600 million. The company's own description: "primarily due to the following" (file pages 52-53). The listed drivers sum to about $2.03 billion against the stated $2.1 billion change (the company says "approximately"; not computed in the fragment).
- Refining adjusted operating expenses +430 (energy 197, compensation 84, maintenance 69). Refining D&A +363 (about 300 Benicia incremental depreciation).
- Renewable Diesel margin -703: feedstock cost -$940 million, tax incentives -$675 million (45Z replaced the blender's credit), product prices +$880 million. Ethanol margin +136: prices +$150 million, volume +$30 million (73,000 gallons per day), corn -$50 million.
- Cash flow 2025: operating 5,826 against 6,683; working capital -192 against +795 (Note 18 explanations: receivables down on lower prices and volumes and a $246 million blender's credit collection; payables down on lower crude prices and volumes). Capital investments 1,888 (attributable to Valero 1,797); 2026 expected 1,725 (attributable 1,700). Buybacks 2,598, dividends 1,405 ($4.52 per share). Liquidity 9,758 (revolver 3,998, receivables facility 1,300, cash 4,460 excluding $228 million of VIE cash).
- Debt at 31 Dec 2025: total debt 8,261; finance leases 2,358; total 10,619 (current 949). Contractual debt obligations 8,331 (this is principal before the net unamortized costs of 70; it equals the Item 7A fixed 8,308 plus floating 23). Maturities by year in the Item 7A table (`k25-7a-fixed-principal-*`).
- Effective tax rate 25.3 percent (2025), 18.7 (2024), 22.3 (2023).
- Benicia: impairment loss 901 (fair value 722, carrying 304 at year end); Wilmington impairment 230 (fair value 847); total 1,131 in March 2025. Expected asset retirement obligations 337, salvage value 107, retention liability 50 (`k25-benicia-*`, `k25-n2-*`).

## Preliminary comparison (spec section 3)

Agrees (record ids in brackets):

- All 14 refinery table rows and capacities, the 3,190,000 total, "15", about 3.2 million BPD and about 2.7 million BPD crude capacity (`k25-capacity-*`).
- Full-year 2025 and 2024 refining margin 13,403 and 11,325; throughput 2,988 and 2,912; refining operating income 4,040 and 3,971; adjusted refining operating income 5,273 and 3,988 (`k25-ref-margin-*`, `k25-ref-throughput-*`, `k25-ref-operating-income-*`, `k25-ref-adj-operating-income-*`).
- The seven 2025 and 2024 market references in spec 3.5: Brent 68.18 and 79.79; WTI 64.90 and 75.84; Gulf Coast CBOB 6.11 and 6.06; Gulf Coast ULS 19.10 and 15.76; North Atlantic CBOB 10.93 and 11.08; North Atlantic ULS 23.32 and 18.32; West Coast CARBOB 26.38 and 21.58 (`k25-ref-*`).
- 2025 capital investments of $1.9 billion (1,888) and $4.0 billion returned to stockholders (4,003, `k25-cf-return-to-stockholders-fy2025`).
- Outlook bullets: demand rising, capacity reductions, crude differentials expected to widen (passages `k25-p-outlook-*`). Benicia idling by end of April 2026 and the 2025 approval in March agree.

Held by this document but not in spec 3: the full market reference table (36 further rows with the 2024 column), RD and ethanol references, segment and group lines.

Should be held but is not printed in the 10-K: refining throughput by feedstock and yields, regional throughput and margin, margin per barrel and opex per barrel, utilization, region membership, payout ratio, debt to capitalization.

## Inconsistencies and surprises

- Reclassification (file page 81): prior-year amounts were reclassified to show "Taxes other than income taxes" as its own line (previously inside cost of materials and other) and to split two cash flow lines. A 2024 or 2023 cost of materials figure from the earlier 10-K or earnings releases will therefore differ from this document's comparative.
- Capital by segment: the Refining segment capital investment 1,609 (file page 62) differs from the Note 17 expenditures for long-lived assets 1,606 (file page 129). The 3 difference is the investment in nonconsolidated joint ventures (`k25-cr-ncjv-fy2025`); not asserted by the company in words, so treated as an observation only. Total 1,888 against 1,885 in Note 17 likewise.
- Cash: balance sheet cash 4,688 against cash flow statement year-end cash, cash equivalents and restricted cash 4,865 (restricted cash sits in prepaid expenses and other).
- MD&A cash flow narrative says "$1.8 billion of investments" (net investing activities, 1,845) and "$1.9 billion in capital investments" (1,888) in the same paragraph; both are correct for different measures.
- Total consolidated D&A: income statement 3,095 plus 63 equals the 3,158 cash flow statement line.
- Page 79 (equity statement) text has a replacement glyph for the em dash. Only the dividend-per-share labels were quoted from it (4.52, 4.28, 4.08).
- The Q4 2025 repurchase table total of 6,350,131 shares includes 102,682 shares from stock-compensation vesting (table note (a), file page 38); programme purchases were 6,247,449.
- Segment note 2023 Refining operating income is 11,511 (consolidated 2023 operating income 11,858 includes corporate costs).
- Refining reports "Other operating expenses" of 15 in the Refining segment in 2025; ethanol reported 27 in 2024 (adjusted ethanol operating income 315 against 288).

## Units added to the brief's list

`million barrels per day` (3.2, 2.7); `billion gallons per year`; `million gallons per year`; `tons per year`; `million bushels per year`; `USD billions` (figures the company prints in billions: display kept as printed, for example `1.8`); `USD per RIN`; `USD per metric ton`; `USD per pound`; `USD per bushel`; `thousand barrels` and `thousand bushels` (derivative notional volumes).

## Other conventions

- Market references that are not in the "reference" tables of Valero's markets (RVO 5.85) are also tagged as references (basis `market_reference`).
- Per-note-coupon debt records carry the coupon in words ("coupon 3.400 percent") because names may not carry a percent sign; the quote keeps the printed form.
- 7A maturity rows use `as_of` 31 Dec 2025 with the maturity year in the metric and column.
- Ids for `outlook` periods end in `-fy2026-outlook`.
