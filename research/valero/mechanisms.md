# Valero stage 2: from fuel markets to cash (mechanism map)

**AI draft, awaiting the owner's review.** Every figure cites a record in `facts.json`, and every company explanation
cites a passage. The reading that joins them is the assistant's.

Each link carries one kind:

- **Stated:** a retained document states it, usually with a figure (record or passage cited).
- **Conditional:** general refining economics that should hold, but the documents do not measure it for Valero.
- **Not measured:** the documents give no figure, and this package does not estimate one.

```text
fuel and crude markets: the company's own references (Numbers only; never on the Overview)
   │ stated: margins are "primarily affected by" product prices and crude and feedstock costs
   ▼
REFINING MARGIN (company definition) ── the company's drivers: distillate, gasoline, other products,
   │                                     differentials, volume (MD&A, approximate)
   ▼  Bridge A: − adjusted operating expenses − D&A  →  adjusted refining operating income
   │            − LIFO liquidation, retention costs, impairment, other operating expenses  →  GAAP
   │            (fixed-cost dilution acts here, through costs per barrel; not in the margin)
   ▼
REFINING OPERATING INCOME
   ▼  Bridge B: + Renewable Diesel + Ethanol + Corporate and Other → operating income
   │            + other income + interest → income before tax − tax
   ▼
NET INCOME (consolidated) ── − noncontrolling interests (mainly DGD's other member)
   │                            → net income attributable to Valero stockholders (shown beside, not Bridge C's start)
   ▼  Bridge C: from consolidated net income: + D&A and other non-cash lines ± working capital (moves with prices)
   │            → operating cash flow
   ▼
USES OF CASH: capital investments, dividends, buybacks, debt repaid and issued, cash kept; Houston (a plan)
```

## 1. Three measures that are not the same

This package keeps three measures apart. No record combines two of them. The checker refuses any formula that takes a
company market reference together with a company result.

1. **This project's crack** (the fuels page) is not used here at all. No record names it.
2. **Valero's published market references** (378 records, `"reference": true`) are the company's own market
   indicators: crude prices and differentials, regional product margins against crude, the RVO cost and natural gas.
   - For example, in Q3 2026 against Q3 2025: Gulf Coast ULS diesel less Brent was 72.27 against 21.05
     (`r3-ref-gc-uls-less-brent-q3-2026`, `r3-ref-gc-uls-less-brent-q3-2025`), and Gulf Coast CBOB gasoline less
     Brent 24.08 against 7.78 (`r3-ref-gc-cbob-less-brent-q3-2026`, `r3-ref-gc-cbob-less-brent-q3-2025`).
   - They are "RVO adjusted unless otherwise noted" (`r3-p-rvo-adjusted-label`). No retained document says how the
     adjustment is applied.
3. **Valero's refining margin** is what its refineries earned, as the company defines it
   (`r3-p-refining-margin-definition`): 10,730 in Q3 2026 against 3,731 (`r3-refining-margin-q3-2026`,
   `r3-refining-margin-q3-2025`), or 39.24 against 13.14 per barrel (`r3-refining-margin-per-bbl-q3-2026`,
   `r3-refining-margin-per-bbl-q3-2025`).

**Why the margin is not a reference (conditional).** It covers the crudes Valero ran and everything it made. In Q3
2026, heavy sour crude was 19.6 percent of feedstocks (`c-heavy-sour-share-q3-2026`), and other products were 14.4
percent of yields (`c-yield-share-oth-q3-2026`). It is after the cost of crude, RINs and other materials,
and before operating costs and D&A. The references are per product, per hub, gross.

## 2. To the margin: what the company says moved it

- **Stated: what drives the margin.** "Refining segment margin is primarily affected by the prices for the
  petroleum-based transportation fuels that we sell and the cost of crude oil and other feedstocks that we process"
  (`q3-p-refining-margin-affected-by`).
- **Stated: the market in 2026.** The company describes resilient demand (`q3-p-overview-demand-supply`).
  - Geopolitical developments "further limited refining capacity, exacerbating the imbalance between supply and
    demand" (`q3-p-overview-geopolitics-capacity`).
  - Higher product and feedstock prices followed (`q3-p-overview-higher-prices`).
  - "Despite higher feedstock costs, the spread between product prices and input costs resulted in strong refining
    margins" (`q3-p-overview-spread`).
- **Stated: the drivers, Q3 2026 against Q3 2025.** The margin rose by 6,999 (`c-margin-change-q3-2026`). The 10-Q
  quantifies three drivers, each "approximately":
  - distillate margins +5.5 billion (`q3-driver-ref-distillate-margin-chg-q3-2026`, `q3-p-refining-q3-distillate`);
  - gasoline margins +2.3 billion (`q3-driver-ref-gasoline-margin-chg-q3-2026`, `q3-p-refining-q3-gasoline`);
  - 115,000 barrels per day less throughput, −420 million (`q3-driver-ref-throughput-impact-chg-q3-2026`,
    `q3-p-refining-q3-throughput`), tied to Benicia's idling (`q3-p-refining-q3-throughput-benicia`).
- **Computed: the remainder against the drivers.** The three add to about 7,380, against an actual change of 6,999:
  a remainder of −381 (`c-margin-drivers-unexplained-q3-2026`), an offset of about 381 that the three drivers do not
  account for. It is an arithmetic remainder against three approximate figures the company itemizes, not a full
  accounting bridge, and the 10-Q names nothing else.
  - The rounding assumption, stated: if "approximately" meant only rounding to the printed digit (0.05 billion either
    way for each billions figure), the remainder would lie between −481.5 and −280.5. The documents do not say what
    "approximately" covers.
  - For nine months the remainder is −15 (`c-margin-drivers-unexplained-9m-2026`), within −115.5 to 85.5 under the
    same assumption: distillate +9.2
    billion, gasoline +2.8 billion, and other products an unfavorable impact of approximately 510 million
    (`q3-driver-ref-other-products-margin-chg-9m-2026`).
- **Stated: 2025 against 2024, a different mix.** The 10-K quantifies six drivers. Their remainder is 48, within −54 to
  150 under the same assumption (`c-margin-drivers-unexplained-fy2025`):
  - distillate +1.8 billion, other products +940 million, gasoline +650 million and throughput +340 million
    (`k25-drv-ref-distillate-fy2025`, `k25-drv-ref-other-products-fy2025`, `k25-drv-ref-gasoline-fy2025`,
    `k25-drv-ref-throughput-fy2025`);
  - against crude oil differentials −1.1 billion and other feedstock differentials −600 million
    (`k25-drv-ref-crude-diff-fy2025`, `k25-drv-ref-feedstock-diff-fy2025`).
- **Reading (AI draft).**
  - In 2026 the company attributes the jump to product margins, led by diesel.
  - It quantifies no crude differential effect for 2026, although its own references show wider heavy sour discounts:
    Brent less Maya 13.37 against 7.14 (`r3-ref-brent-less-maya-q3-2026`, `r3-ref-brent-less-maya-q3-2025`).
  - The package does not estimate that effect.
- **Conditional: the compliance cost.** The RVO cost more than doubled, to 14.34 per barrel from 6.38
  (`r3-ref-rvo-q3-2026`, `r3-ref-rvo-q3-2025`). It is defined from RIN prices and EPA quotas (`r3-p-rvo-cost-definition`).
  - How much of it Valero bears depends on its own blending and RIN purchases. The documents do not state that, and
    the MD&A does not list it as a 2026 driver.

## 3. Bridge A: from the margin to refining operating income

| Step | Q3 2026 | Q3 2025 | Records |
| --- | --- | --- | --- |
| Refining margin | 10,730 | 3,731 | `r3-refining-margin-q3-2026` |
| − adjusted operating expenses (excluding D&A) | 1,376 | 1,338 | `r3-adj-opex-q3-2026` |
| − D&A | 580 | 728 | `r3-rec-refining-da-q3-2026` |
| = adjusted refining operating income | 8,774 | 1,665 | `c-bridge-a-adj-oi-q3-2026` = `r3-adjusted-refining-oi-q3-2026` |
| − items the adjusted measure leaves out | (8) | 55 = 50 + 5 | `r3-rec-adj-refining-other-opex-q3-2026`; `r3-rec-adj-refining-retention-q3-2025`, `r3-rec-adj-refining-other-opex-q3-2025` |
| = GAAP refining operating income | 8,782 | 1,610 | `c-bridge-a-oi-q3-2026` = `r3-rec-refining-oi-q3-2026` |

- Each step is a computed record paired with the company's printed figure, for all eight periods (Q3, nine months,
  Q4 and the year).
- **Volume: margin dollars in the margin, fixed-cost dilution here.**
  - *Stated:* lost barrels lose their margin dollars. The company puts the Q3 throughput fall at an unfavorable impact
    of approximately 420 million on the margin (`q3-driver-ref-throughput-impact-chg-q3-2026`). The margin per barrel
    is not diluted by it.
  - *Conditional:* fewer barrels carry the same fixed operating expenses, so operating expenses per barrel rise.
    Adjusted operating expenses per barrel were 5.03 against 4.71 (`r3-adj-opex-per-bbl-q3-2026`,
    `r3-adj-opex-per-bbl-q3-2025`), on 2,972 against 3,087 thousand barrels per day (`r3-throughput-total-q3-2026`,
    `r3-throughput-total-q3-2025`).
  - D&A per barrel moved the other way, 2.12 against 2.57 (`r3-da-per-bbl-q3-2026`, `r3-da-per-bbl-q3-2025`). The 2025
    quarter carried about 100 of incremental Benicia depreciation (`r3-note-benicia-incremental-depreciation-q3-2025`).
  - The split between fixed and variable costs is not disclosed.
- **Stated: what moved operating expenses (2025 against 2024).** Adjusted operating expenses rose by 430
  (`k25-drv-opex-total-fy2025`): energy costs 197, employee compensation 84 and maintenance 69
  (`k25-drv-opex-energy-fy2025`, `k25-drv-opex-comp-fy2025`, `k25-drv-opex-maint-fy2025`).
- **The per-barrel arithmetic.** This package computes per-barrel figures as 1000 × dollars (USD millions) /
  (throughput (thousand barrels per day) × days).
  - The release gives the company's formula: the dollar amount divided by the throughput volumes for the period, the
    volumes being throughput per day multiplied by the days in the period (`r3-p-per-barrel-note`,
    `r3-p-per-barrel-note-volumes`, `r25-p-def-per-unit`). The company's internal precision and rounding rules remain
    unknown. The checks show that 59 published per-barrel figures are consistent with the rounding of the printed
    inputs (`cross_checks.within_rounding`): a possible agreement within printed rounding.
  - One is not: D&A per barrel for 9M 2025, kept as a documented difference (`c-difference-da-per-bbl-9m-2025`). The
    documents do not explain it.

## 4. Bridge B: from the segment to the group

| Step | Q3 2026 | Records |
| --- | --- | --- |
| Refining + Renewable Diesel + Ethanol + Corporate and Other | 8,782 + 353 + 272 + (334) | `r3-seg-op-income-ref-q3-2026`, `r3-seg-op-income-rd-q3-2026`, `r3-seg-op-income-eth-q3-2026`, `r3-seg-op-income-corp-q3-2026` |
| = operating income | 9,073 | `c-bridge-b-oi-q3-2026` = `r3-operating-income-q3-2026` |
| + other income, + interest (printed negative) | 127, (144) | `r3-other-income-q3-2026`, `r3-interest-expense-q3-2026` |
| = income before tax | 9,056 | `c-bridge-b-pretax-q3-2026` |
| − income tax | 2,067 | `r3-income-tax-q3-2026` |
| = net income | 6,989 | `c-bridge-b-net-q3-2026` |
| − noncontrolling interests (mainly DGD's other member) | 161 | `r3-net-income-nci-q3-2026` |
| = net income attributable to Valero stockholders | 6,828 | `c-bridge-b-att-q3-2026` = `r3-net-income-att-q3-2026` |

- **Refining's weight:** 93.4 percent of the three segments' operating income in Q3 2026
  (`c-refining-share-segment-oi-q3-2026`).
- **Stated: why net income rose.** The company says "an increase in operating income of $7.6 billion, partially
  offset by an increase in income tax expense" (`q3-p-overview-q3-net-income`).
- **DGD.** Valero is "a 50 percent joint venture member in DGD" (`r3-p-dgd-membership`). DGD's other member's share
  leaves through noncontrolling interests here, and through the company's adjusted measures below.

## 5. Bridge C: from net income to operating cash (nine months)

| Step | 9M 2026 | 9M 2025 | Records |
| --- | --- | --- | --- |
| Net income | 12,384 | 1,077 | `q3-cf-net-income-9m-2026` |
| + non-cash items and other operating lines | 1,641 | 2,535 | `c-bridge-c-noncash-9m-2026` |
| ± change in current assets and current liabilities | (123) | 157 | `q3-cf-working-capital-9m-2026` |
| = net cash provided by operating activities | 13,902 | 3,769 | `c-bridge-c-ocf-9m-2026` = `q3-cf-operating-9m-2026` |

- **Stated: working capital moves with prices.**
  - Receivables rose by 5,021 "primarily due to an increase in refined petroleum product prices"
    (`q3-wc-receivables-9m-2026`, `q3-p-wc-receivables-2026`).
  - Payables rose by 3,635 on higher crude and feedstock prices (`q3-wc-accounts-payable-9m-2026`,
    `q3-p-wc-payables-2026`).
  - Income taxes payable rose by 1,513 (`q3-wc-income-taxes-payable-9m-2026`).
  - The lines add to the total (`c-working-capital-9m-2026`).
- **The company's grouping differs.** Its MD&A groups "noncash charges to income of $1.9 billion"
  (`q3-p-operating-cash-flow-2026`). This package's middle line also holds deferred charges, long-term liabilities and
  other operating lines. Both rest on the same statement.
- **The company's adjusted measure.** It removes working capital and DGD's other member's share
  (`r3-p-adjusted-ocf-definition`, `r3-p-adjusted-ocf-working-capital`, `r3-p-adjusted-ocf-dgd-share`): 7,253 in Q3 2026 from a reported 6,932 (`c-adj-ocf-q3-2026` =
  `r3-adjusted-ocf-q3-2026`), and 13,329 for nine months (`r3-adjusted-ocf-9m-2026`).
- Quarterly cash flow is printed only in the release's adjusted reconciliation. The 10-Q prints nine months.

## 6. Uses of cash

- **Stated, 9M 2026.** "We used the $13.9 billion of cash generated by our operations and the $3.3 billion from our
  debt issuance and borrowings" for investments, returns and debt (`q3-p-cash-flows-2026-uses`,
  `q3-p-cash-flows-2026-returns`).
  - Buybacks were 6,198 and dividends 1,059 (`q3-cf-buybacks-9m-2026`, `q3-cf-dividends-9m-2026`).
  - Cash, cash equivalents and restricted cash ended at 10,021 (`q3-cf-cash-end-9m-2026`).
- **Capital investments attributable to Valero:** 1,205 for nine months (`r3-capital-investments-attributable-9m-2026`).
  The company's 2026 expectation rose from 1,700 in February (`k25-ci-attributable-fy2026-outlook`) to "approximately
  $2.0 billion" in October, including 250 for the Port Arthur incident (`q3-p-capital-investments-outlook-2026`).
- **Payout:** 52 percent of adjusted operating cash flow in Q3 2026 (`r3-text-payout-ratio-q3-2026`), against 67
  percent for 2025 (`r25-payout-ratio-fy2025`). The release does not define the ratio further.
- **Buybacks after the quarter:** a further 10.0 billion was authorized on 2026-10-27
  (`q3-authorization-new-2026-10-27`).
- **Houston (a plan, not a result).** Valero agreed to pay 320.5 million (`nr-purchase-price`), and "currently expects
  to initially restart 165,000 BPD … by year-end 2027" (`nr-p-restart-plan`). No restart cost is published.

## 7. Timing, inventories and hedging

- **Stated: LIFO.** Under LIFO, replacement cost exceeded the carrying amount of inventories by 11.9 billion at
  30 Sep 2026, against 2.6 billion at 31 Dec 2025 (`q3-lifo-excess-2026-09-30`, `q3-lifo-excess-2025-12-31`).
  - **Reading (AI draft).** Under LIFO, cost of materials carries recent purchase costs. The margin therefore tracks
    current spreads more closely than FIFO would. The holding gain on the inventory layers stays outside reported
    profit unless layers are liquidated.
  - One liquidation is reported: a 44 benefit in 9M 2026 (`q3-lifo-liquidation-benefit-9m-2026`). The refining margin's
    definition leaves out the LIFO liquidation adjustment (`r3-p-refining-margin-definition`).
- **Stated: hedging.** Valero uses commodity derivatives to manage price volatility on inventories and on forecasted
  purchases and sales (`q3-p-hedging-commodity-instruments`, `q3-p-hedging-economic-hedges`).
  - Its only published sensitivity says a 10 percent price change on non-trading commodity derivatives "was not
    material" (`k25-p-7a-commodity-sensitivity`).
  - **No figure gives the margin's sensitivity to a crack or a crude price.** This package offers none.

## 8. What the evidence cannot say (open)

1. What makes up the remainder of −381 between the Q3 margin change and the three drivers the company quantifies, and
   what "approximately" covers (`c-margin-drivers-unexplained-q3-2026`).
2. The effect of wider crude differentials in 2026: the 10-K quantifies it for 2025, but the 10-Q does not for 2026.
3. How much of the RVO cost Valero bears, and how the "RVO adjusted" references apply it.
4. The fixed and variable split of operating costs, and so the size of the volume effect on costs per barrel.
5. What "Brent" means against "Dated Brent" in the company's references (`r3-ref-brent-less-dated-brent-q3-2026`).
6. Any sensitivity of results to market prices. None is published beyond the "not material" derivative test.
