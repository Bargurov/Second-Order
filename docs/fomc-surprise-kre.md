# Fed policy surprises and regional bank stocks

On 48 FOMC decision days from 2018 to 2023, absolute returns for KRE, a US regional bank ETF, ranked at a median of 75.19 in the largest-surprise third and 43.72 in the smallest-surprise third. The gap was 31.47 percentile points, and the Spearman rank correlation across the 48 decisions was 0.207. The gap reversed when 2022 and 2023 were dropped together in a later exploratory check.

## What the study measured

The San Francisco Fed measures policy surprises from futures prices over 30 minutes around the announcement. The primary KRE return spans the previous close to the decision-day close, including trading before the announcement. Each absolute KRE return was ranked against 1,816 ordinary trading windows from 2018 to 2025. KRE's return includes broad-market moves. A comparison with a benchmark such as SPY would be needed to assess whether the pattern also appears in market-relative returns.

This was a follow-up to the Fed portion of Mission I. Its KRE outcomes were already known. The surprise workbook ended in December 2023. The amended protocol covers 2018 to 2023 and requires 46 usable decisions out of 49. The original plan covered 2018 to 2025 and required 60 out of 65. The amendment was recorded before surprise values were read or joined to the outcomes.

## Results under the frozen protocol

The decision-day comparison met the protocol's descriptive support rule. The gap and rank correlation stayed positive in all 54 checks omitting one decision or one year at a time. In the secondary Mission I window, the gap was -6.83 points across 49 decisions, classified as inconclusive under the protocol. The orthogonalized surprise check fell below the coverage threshold. [Protocol](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_PROTOCOL.md) · [Full results](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_RESULTS.md)

## Exploratory checks added after publication

- **Omit 2022 and 2023 together.** These years account for 10 of the 16 decisions in the largest-surprise third. Re-forming the thirds for the remaining 32 decisions gives a gap of -11.51 percentile points and a rank correlation of -0.014. The ordinary-window reference stays fixed. This subset falls below the protocol's coverage requirement.
- **Shuffle surprises within each year.** In 128 of 2,000 shuffles (6.4%), the gap was at least as large as the observed gap. The protocol's shuffle across all years gave 106 of 2,000 (5.3%). The within-year check keeps each year's mix of surprises fixed and changes which dates receive them.

To reproduce these checks, select the primary rows with a published raw surprise rank and sort by date. Recover each percentile as `round(kre_pct * 36.32) / 36.32`. For the omission, remove both years and form the bottom and top groups again with `floor(n / 3)` observations per group, including any ties at the boundaries. For the shuffle, initialize one Python 3.12.8 `random.Random(20261205)` and shuffle each year's rank list in place, in ascending year order, on each iteration. Assign the shuffled ranks to that year's dates, form the thirds on the full sample, and count gaps at least as large as the observed gap minus `1e-9`. [Published CSV](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_RESULTS.csv) · [Chart](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_CHART.svg)
