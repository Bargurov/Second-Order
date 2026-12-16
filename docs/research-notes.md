# Four studies behind Second Order

[Back to the research overview](../README.md) · 16 December 2026

All four studies use historical observations. The tables below give the quantities behind the figures and link to the original publications. Dollar figures are US dollars. Calculations use unrounded inputs wherever available.

## Crown

**Question.** How much of the increase in beverage can sales came from passing on aluminum costs?

Crown reports sales, segment income and selected drivers of the change in sales in its quarterly filings. For each division, subtract the identified aluminum and currency effects from the year-over-year dollar increase, then divide by sales in the earlier period. The base period stays fixed.

| Nine months through September, $m | Americas Beverage | European Beverage |
|---|---:|---:|
| 2025 sales | 4,142 | 1,805 |
| 2026 sales | 4,929 | 2,095 |
| Increase | 787 | 290 |
| Aluminum pass-through | 722 | 137 |
| Currency effect deducted | None quantified | 50 |
| Remaining increase | 65 | 103 |
| Reported growth | 19.00% | 16.07% |
| Growth after deductions | 1.57% | 5.71% |
| Segment income, 2025 → 2026 | 759 → 734 | 273 → 302 |

The 91.7% in the chart is 722 divided by 787. The remaining $65m can include changes in sales volume, product mix, pricing and other factors. The calculation says nothing about the profit margin on the pass-through itself.

| 2026 vs. year earlier | Americas reported | Europe reported | Americas after deductions | Europe after deductions |
|---|---:|---:|---:|---:|
| Q1 | 15.91% | 14.84% | 1.97% | 5.66% |
| Q2 | 20.93% | 15.75% | −0.28% | 7.56% |
| Q3 | 19.97% | 17.33% | 3.03% | 3.95% |

The European division includes parts of the Middle East and North Africa. The first-quarter European aluminum effect of $11m comes from $47m for the first half less $36m for Q2. The Q3 currency effect is −$2m, the difference between $50m and $52m. No undisclosed currency effect was imputed for the Americas. Holding the European currency deduction fixed, removing just half the aluminum effect in both divisions would leave the Americas ahead for the nine months.

**Sources.** Crown Holdings Forms 10-Q, Item 2, Americas Beverage and European Beverage, sales and segment income tables and accompanying management discussion. [March](https://www.sec.gov/Archives/edgar/data/1219601/000162828026029288/cck-20260331.htm) · [June](https://www.sec.gov/Archives/edgar/data/1219601/000162828026050949/cck-20260630.htm) · [September 2026](https://www.sec.gov/Archives/edgar/data/1219601/000162828026067841/cck-20260930.htm).

## Industrial production

**Question.** Does a high correlation between US motor vehicle and tire output reflect ordinary quarters as well as the 2020 shutdown and rebound?

1. Use the Federal Reserve’s [G.17 release](https://www.federalreserve.gov/releases/g17/) and [seasonally adjusted industrial production indexes](https://www.federalreserve.gov/releases/g17/Revisions/Current/ipdisk/ip_sa.txt). The analysis used the November 24, 2026 revision, series G3361 and G32621. The link rolls forward with revisions.
2. Average the three monthly index levels for each series in each quarter from 2010 Q1 through 2025 Q4. Compute 100 times the natural log of the ratio to the preceding quarter. This gives 63 paired changes.
3. Compute Pearson’s correlation, then repeat after omitting every pair of changes, leaving 61 observations each time. Compute the changes before the omissions to avoid joining unrelated quarters.

| Check | Correlation |
|---|---:|
| All quarters | 0.9440 |
| Omitting 2020 Q2 and Q3 | −0.0358 |
| Lowest of the other 1,952 pairs | 0.8839 |
| Spearman rank correlation, all quarters | 0.0413 |

The scatterplots use different axis ranges to make the remaining 61 observations visible. With ordinary percentage changes instead of log changes, the same two quarters produce the lowest correlation, down from 0.965 to −0.031. These are overlapping sensitivity checks selected after inspecting the series. The exercise measures contemporaneous association. It does not test a real-time forecast or measure demand for replacement tires.

## Hawesville

**Question.** How did electricity spending per tonne change in the year production stopped?

The [2021](https://www.sec.gov/Archives/edgar/data/949157/000094915722000024/cenx-20211231.htm) and [2022](https://www.sec.gov/Archives/edgar/data/949157/000094915723000023/cenx-20221231.htm) Century Aluminum annual reports provide site output. The 2022 filing describes the August curtailment and the continuing MISO capacity obligation through May 2023.

Sum the four quarterly invoice totals for each year, then divide by that year's primary aluminum output. The annual calculation keeps low-production months in the bill without assigning annual tonnes to individual quarters.

| Hawesville | 2021 | 2022 |
|---|---:|---:|
| Electricity invoiced | $137,784,348 | $131,920,802 |
| Output in tonnes | 172,000 | 101,000 |
| Electricity per tonne | $801.07 | $1,306.15 |

The difference is $505.07 per tonne using unrounded amounts. A second calculation with the supplier’s [account 442 records](https://psc.ky.gov/pscecf/2023-00276/sthompson%40kenergycorp.com/11142023102202/AG1_Item_1_%28Trial_Balance_Jan_21-Sept_23%29.xls) gives $509.06. The small discrepancy remains unresolved. At Sebree, output rose 3.35% and the invoice per tonne rose $521.14. These ratios include charges that can persist when production stops. They measure neither a tariff nor the savings from shutting down.

**Kenergy quarterly reports.** Kentucky Public Service Commission case 2013-00413. Use the site name in the invoice heading and the Total Revenue line. Site order changes in 2022 Q2.

- 2021 · [Q1](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20210507_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf) · [Q2](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20210803_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf) · [Q3](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20211105_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf) · [Q4](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20220127_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf)
- 2022 · [Q1](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20220506_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf) · [Q2](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20220804_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf) · [Q3](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20221102_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf) · [Q4](https://psc.ky.gov/PSCSCF/Post%20Case%20Referenced%20Correspondence/2013%20cases/2013-00413/20230206_Kenergy%20Corp.%20Transaction%20and%20Expense%20Report.pdf)

## Working capital

**Question.** How much of the increase in cash after fixed investment came from the change in working capital?

Subtract purchases of property, plant and equipment from operating cash flow. For each company, compare the twelve months ended September 2026 with the twelve months ended September 2025. Divide the difference in the signed working capital contribution by the increase in cash after that investment.

| Company, $m | Cash after investment, 2025 → 2026 | Working capital contribution, 2025 → 2026 | Change in contribution | Share of cash increase |
|---|---:|---:|---:|---:|
| Powell | 154.788 → 415.229 | −19.605 → 184.898 | 204.503 | 78.5% |
| Vertiv | 1,346.7 → 3,147.2 | −121.8 → 1,046.5 | 1,168.3 | 64.9% |
| Eaton | 3,322 → 3,795 | −875 → −455 | 420 | 88.8% |

Eaton used cash for working capital in both years. The reduction in that use explains $420m of the $473m increase. Working capital includes more than customer deposits. Supplier terms, inventory, receivables, taxes and other operating balances also matter.

Powell closes its fiscal year in September. For each of the other companies, start with the previous calendar year, subtract its first nine months and add the current year's first nine months. The annual and interim filings provide comparative columns.

- **Powell.** Sum the eight changes in operating assets and liabilities, including taxes and other net movements. [FY 2026 and FY 2025](https://www.sec.gov/Archives/edgar/data/80420/000008042026000143/powl-20260930.htm) · [December 2025 quarter and comparative quarter](https://www.sec.gov/Archives/edgar/data/80420/000008042026000015/powl-20251231.htm).
- **Vertiv.** Use changes in operating working capital. Including capitalized software in investment leaves the share at 64.9% after rounding. [September 2024](https://www.sec.gov/Archives/edgar/data/1674101/000162828024043698/vrt-20240930.htm) · [FY 2025](https://www.sec.gov/Archives/edgar/data/1674101/000167410126000008/vrt-20251231.htm) · [September 2026](https://www.sec.gov/Archives/edgar/data/1674101/000162828026067893/vrt-20260930.htm).
- **Eaton.** Use the interim working capital subtotal and sum the annual working capital rows, excluding the separate other net line. [September 2024](https://www.sec.gov/Archives/edgar/data/1551182/000155118224000041/etn-20240930.htm) · [FY 2025](https://www.sec.gov/Archives/edgar/data/1551182/000155118226000007/etn-20251231.htm) · [September 2026](https://www.sec.gov/Archives/edgar/data/1551182/000155118226000040/etn-20260930.htm).

The figures exclude business acquisitions from capital spending. Acquisitions can still affect operating results. On a January–September basis the shares after investment were 82.2% for Powell, 56.4% for Vertiv and 108.7% for Eaton. A share above 100% means the other components together offset part of the improvement. The percentages describe the change in cash flow over a particular period. They do not estimate a sustainable growth rate.
