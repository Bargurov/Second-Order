# Second Order

**Economic research by Bar Gurov** · [Sources and calculations](docs/research-notes.md) · [Research guide](docs/research-guide.md) · [Run locally](docs/DEVELOPMENT.md#run)

Sales at Crown’s Americas beverage can division rose **$787 million**, yet the division earned **$25 million less**. How did sales rise 19% while profit fell?

I built Second Order to follow questions like this across company filings, economic releases and operating data. When electricity prices rise, a smelter might cut production. A smaller power bill can then hide a much higher cost per tonne. The challenge is to work out which part of the story the numbers support.

These four research summaries use reported figures and calculations from public sources. Each links to the evidence, the calculation and a check on the interpretation.

[Company filings](#1-what-drove-sales-at-crown) · [Macroeconomics](#2-do-cars-and-tires-move-together) · [Event chain](#3-what-happened-when-a-smelter-shut-down) · [Cash flow](#4-how-much-cash-came-from-working-capital)

## 1. What drove sales at Crown?

Crown can pass higher aluminum costs on to its beverage can customers. That can raise the amount it bills even when orders barely change.

In the first nine months of 2026, Crown attributed **$722 million of the $787 million** increase in Americas Beverage sales to higher aluminum costs passed through to customers. Subtracting that amount leaves sales growth of **1.6%**. Segment income fell from $759 million to $734 million.

![Crown Americas Beverage sales rose 19%. Aluminum pass-through accounted for 91.7% of the increase, leaving $65 million in other growth. Segment income fell $25 million.](docs/images/study-crown.png)

The comparison changes which division looks stronger. The Americas led Europe in reported sales growth in all three quarters. After removing the disclosed aluminum effects and the quantified currency effect in Europe, **Europe led in all three**.

[Compare the divisions and check the sales calculation](docs/research-notes.md#crown)

## 2. Do cars and tires move together?

Every new car needs tires, but drivers also replace tires on cars they already own. Can an analyst use US motor vehicle production to track tire factory output?

Across 63 quarterly changes in Federal Reserve data, the correlation was **0.944**. I checked all **1,953** ways to leave out two quarters. The correlation fell to **−0.036** when I removed the collapse and rebound in the second and third quarters of 2020. No other pair came close.

![Two scatterplots of US motor vehicle and tire production growth. The correlation falls from 0.944 to −0.036 when Q2 and Q3 2020 are excluded. Every other pair of omitted quarters leaves it above 0.88.](docs/images/study-production.png)

The two crisis quarters belong in the historical record. The sensitivity test shows why I would want a separate measure of the replacement market before relying on vehicle production alone.

[Check the Fed series, transformations and robustness tests](docs/research-notes.md#industrial-production)

## 3. What happened when a smelter shut down?

High power costs and falling aluminum prices put pressure on Century Aluminum’s Hawesville smelter in Kentucky. Production stopped in August 2022, but the plant still owed payments for reserved electricity capacity.

Matching eight quarterly utility reports to annual aluminum output showed two very different trends. The plant’s **annual electricity bill fell 4.3%**. Its **electricity bill per tonne rose 63%** as output fell much faster than the bill.

![Hawesville’s electricity bill fell from $137.8 million to $131.9 million while output fell from 172,000 to 101,000 tonnes. The bill per tonne increased by $505.](docs/images/study-hawesville.png)

At a second Kentucky smelter, Sebree, the bill per tonne rose by $521 even as output grew. That comparison puts a limit on the explanation. Lower output alone cannot account for what happened at both plants.

[Trace the event through the utility bills and production reports](docs/research-notes.md#hawesville)

## 4. How much cash came from working capital?

Powell, Vertiv and Eaton sell electrical equipment used in data centers and other facilities. As orders grow, suppliers may collect deposits, buy inventory and wait for customers to pay. The timing of those payments can change cash flow well before it changes profit.

Across the three companies, changes in working capital accounted for **65% to 89% of the year-over-year increase** in operating cash flow after spending on fixed assets, measured over the twelve months to September 2026.

![Working capital accounted for 78.5% of the increase at Powell, 64.9% at Vertiv and 88.8% at Eaton. Eaton tied up $420 million less in working capital than a year earlier.](docs/images/study-cash.png)

For a cash flow forecast, I would model customer payments and inventory separately from earnings. The companies report these figures for their whole businesses, so the calculation cannot isolate cash generated by AI projects.

[Reconcile the cash flows and compare nine-month and twelve-month results](docs/research-notes.md#working-capital)

## How the project works

The local application connects economic events to possible consequences for companies and markets. It keeps source evidence, assumptions and analyst reviews separate. A dated hypothesis can be recorded before the outcome is known and evaluated later. The four studies above are retrospective analyses.

The screenshots above show the research summaries. The application runs locally, and some views require separate source data.

[Data provenance](DATA_PROVENANCE.md) · [Specification](SPEC.md) · [Development and setup](docs/DEVELOPMENT.md)

| Question | What to check |
| --- | --- |
| [Which links still need evidence?](spec/sections/4675-mechanism-graph.md) | Follow an event into a company or market, then inspect the sources and open questions behind each connection. |
| [What moved US distillate stocks?](spec/sections/4325-u-s-distillate-physical-balance.md) | Separate production, imports, exports and product supplied. Compare each contribution with its seasonal average. |
| [How did operations and earnings change together?](spec/sections/4455-company-exposure-private.md) | Compare the same quarter a year apart for Valero or Freeport-McMoRan (FCX). Trace each figure to its filing. |
| [When has inflation in Israel looked similar?](spec/sections/4385-israel-inflation-analogues.md) | Match months by the annual CPI rate and its three-month change. Compare cumulative price changes over the following 3, 6 and 12 months. |

## Historical event studies (v1)

- **Vale dam collapse (2019).** That day, rivals Rio Tinto and BHP beat the US market by 3.95 and 2.56 percentage points.
- **65 Fed decisions, 2018 to 2025.** One-day moves in US regional bank stocks tended to be larger around decisions than on ordinary trading days.

[Vale peer returns](docs/images/v1-vale-peers.png) · [Fed decision windows](docs/images/v1-fed-bank-moves.png)

[Read the full historical research record (v1 archive)](https://github.com/Bargurov/Second-Order/tree/v1-archive)

### Did bigger Fed surprises mean bigger moves in regional bank stocks?

What caught my eye was that I could drop any one year and still get the same result. Regional bank stocks tended to move more on days with bigger Fed surprises. But 10 of the 16 biggest surprises came from 2022 and 2023. Drop either year and the other is still in the sample. Drop both and the result flips. I’d want to see it hold up in another rate cycle before I’d rely on it.

The Fed portion of Mission I compared KRE moves around 65 decisions with ordinary trading days. This follow-up compares the absolute size of the San Francisco Fed's raw monetary policy surprise with the absolute move in KRE, a US regional bank ETF, for FOMC decisions from 2018 to 2023. The KRE outcomes were already known when the follow-up was designed.

| KRE return window | Decisions | Smallest-surprise third | Largest-surprise third | Gap |
|---|---:|---:|---:|---:|
| Previous close to decision-day close | 48 | 43.72 | 75.19 | +31.47 |
| Mission I anchor close to next trading close | 49 | 81.61 | 74.78 | -6.83 |

The group figures are median percentiles of absolute KRE moves against Mission I's 1,816 ordinary trading windows from 2018 to 2025. Gaps are in percentile points. The decision-day comparison met the protocol's descriptive support rule. The Mission I window was inconclusive.

The decision-day rank correlation was 0.21. In an exploratory check that dropped 2022 and 2023 together, the gap was -11.51 points across the remaining 32 decisions. The remaining 32 observations fall short of the 46 required by the amended protocol. The study measures KRE's own return, which includes broad-market moves. The surprise is measured over 30 minutes around the announcement. The stock return runs close to close and includes trading before the announcement.

[Year sensitivity chart](docs/images/kre-year-check.svg) · [Study summary and checks](docs/fomc-surprise-kre.md) · [Full results](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_RESULTS.md) · [Chart](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_CHART.svg) · [Protocol](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_PROTOCOL.md)

AI assistants helped write the software, draft the commentary and reproduce the published calculations. The application records source checks separately from the author's judgments.
