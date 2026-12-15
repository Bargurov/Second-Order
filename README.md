# Second Order

Economic research by **Bar Gurov** · [Research note and data](docs/fomc-surprise-kre.md) · [Run locally](docs/DEVELOPMENT.md)

## Did bigger Fed surprises mean bigger moves in regional bank stocks?

What caught my eye was that I could drop any one year and still get the same result. Regional bank stocks tended to move more on days with bigger Fed surprises. But 10 of the 16 biggest surprises came from 2022 and 2023. Drop either year and the other is still in the sample. Drop both and the result flips. I’d want to see it hold up in another rate cycle before I’d rely on it.

![The gap in median KRE move ranks was positive in the full sample and after dropping any one year. Dropping 2022 and 2023 together reversed it.](docs/images/kre-year-check.svg)

**Across 48 Fed decisions, the gap was +31.47 percentile points. Without 2022 and 2023, it was −11.51.** The second comparison was exploratory. Its 32 decisions fall short of the 46 required by the amended protocol.

The study ranks the size of each day's move in KRE, a US regional bank ETF, against 1,816 ordinary trading windows. It compares the median ranks for the largest and smallest policy surprises. A larger move can be up or down. The daily return includes trading before the announcement.

[Results and limitations](#historical-event-studies-v1) · [Published observations](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_RESULTS.csv)

## How Second Order works

When a mine shuts down, the immediate effect is lost production. A rival with spare capacity might win new orders. That change in another company's sales is a **second-order effect**, and it depends on whether the rival can supply the right material in time.

The application brings together economic releases, supply data and company filings. You can trace a figure to its source, compare it with similar periods and see which parts of an explanation still need evidence.

[Research guide](docs/research-guide.md) · [Data sources](DATA_PROVENANCE.md) · [Specification](SPEC.md)

**Explore the examples** &nbsp; [Fuel inventories](#from-fuel-inventories-to-refinery-profits) · [Company reports](#company-reports) · [Israel](#inflation-in-israel) · [Copper](#copper-supply-chains)

## From fuel inventories to refinery profits

Suppose a weekly report shows US inventories of distillate fuels, including diesel and heating oil, rising faster than usual. One possible explanation is that customers bought less fuel. Another is that refineries produced more, or that exporters shipped less abroad.

The five application screenshots below use synthetic data. The chart above uses the published historical study.

### What accounts for the extra fuel?

Inventories rose by 2,894,000 barrels in the example week. The average increase for the same week in four earlier years was 1,903,500. The chart breaks down the **990,500 barrels above average**. Higher production and lower exports made the largest contributions. Lower imports partly offset them.

![Weekly inventory balance showing how production, imports, exports and product supplied contributed to the difference from the seasonal average.](docs/images/demo-balances.png)

The striped bar deserves a closer look. The US Energy Information Administration calculates *product supplied* from the other flows and the change in stocks. Fuel leaving primary storage can go into a distributor’s tank or straight to a customer. The balance alone cannot tell us how much people actually used.

### Would a refiner earn less per barrel?

If inventories keep building, refiners may have to cut selling prices. Their cost of crude oil could fall too. To test the effect on a company like Valero, compare the prices it received for fuel with what it paid for crude over the same period.

The map shows the **weekly totals** for the same example in thousands of barrels (kb). The solid lines on the left show the inventory calculation. The dashed line to Valero marks a hypothesis to check against company reports.

![The weekly fuel balance connects a 2.89 million barrel inventory increase to a question about refining profitability at Valero.](docs/images/demo-connections.png)

## Company reports

Can a refinery earn more while processing less crude? The company view puts operating figures next to financial results for the same quarter a year apart. Each row points back to the relevant cells in the original filing.

The fictional Example Refining Co. processed 55,000 fewer barrels per day. Its refining margin rose by $2.20 per barrel and segment operating income increased by $50 million.

![Fictional quarterly results showing a higher refining margin, lower throughput and higher segment income. The throughput row is open.](docs/images/demo-filings.png)

## Inflation in Israel

A rise in fuel prices can push up the cost of living even when other prices barely move. The Israel monitor compares the overall Consumer Price Index (CPI), vehicle fuel prices and the CPI excluding energy, all from Israel's Central Bureau of Statistics. With local exchange-rate data, it also shows how changes in the shekel affect the cost of Brent crude in local currency.

The historical comparison looks for months since 1999 with a similar annual inflation rate and a similar change in that rate over the previous three months. Each row shows how much prices then changed over **3, 6 and 12 months**.

![Israel inflation comparison with eight simulated episodes and cumulative changes in consumer prices over three, six and twelve months.](docs/images/demo-inflation.png)

In this simulation, 49 matching months yielded eight separate episodes. The following year's price increases ranged from 2.1% to 4.5%, with a median of 3.2%. The spread shows how differently similar starting points can play out.

## Copper supply chains

The copper overview follows the metal from mine to refinery to wire. Start with a disruption at a mine, then check which producers have spare capacity, what it costs them to produce copper and how changes in sales volumes show up in their reports.

![Copper overview with a mine, a refinery and a wire spool above five research summaries.](docs/images/demo-copper.png)

## Research tools and methods

| Question | What to check |
| --- | --- |
| [Which links still need evidence?](spec/sections/4675-mechanism-graph.md) | Follow an event into a company or market, then inspect the sources and open questions behind each connection. |
| [What moved US distillate stocks?](spec/sections/4325-u-s-distillate-physical-balance.md) | Separate production, imports, exports and product supplied. Compare each contribution with its seasonal average. |
| [How did operations and earnings change together?](spec/sections/4455-company-exposure-private.md) | Compare the same quarter a year apart for Valero or Freeport-McMoRan (FCX). Trace each figure to its filing. |
| [When has inflation in Israel looked similar?](spec/sections/4385-israel-inflation-analogues.md) | Match months by the annual CPI rate and its three-month change. Compare cumulative price changes over the following 3, 6 and 12 months. |

The links open the methods. Interactive views run locally with an administrator account. The repository includes code and synthetic tests. Downloaded records, the private Hormuz graph and personal reviews stay outside this checkout. Some views require local source files.

## Historical event studies (v1)

- **Vale dam collapse (2019).** That day, rivals Rio Tinto and BHP beat the US market by 3.95 and 2.56 percentage points.
- **65 Fed decisions, 2018 to 2025.** One-day moves in US regional bank stocks tended to be larger around decisions than on ordinary trading days.

[Vale peer returns](docs/images/v1-vale-peers.png) · [Fed decision windows](docs/images/v1-fed-bank-moves.png)

[Read the full historical research record (v1 archive)](https://github.com/Bargurov/Second-Order/tree/v1-archive)

### Do bigger Fed surprises come with bigger moves in bank stocks?

The Fed portion of Mission I compared KRE moves around 65 decisions with ordinary trading days. This follow-up compares the absolute size of the San Francisco Fed's raw monetary policy surprise with the absolute move in KRE, a US regional bank ETF, for FOMC decisions from 2018 to 2023. The KRE outcomes were already known when the follow-up was designed.

| KRE return window | Decisions | Smallest-surprise third | Largest-surprise third | Gap |
|---|---:|---:|---:|---:|
| Previous close to decision-day close | 48 | 43.72 | 75.19 | +31.47 |
| Mission I anchor close to next trading close | 49 | 81.61 | 74.78 | -6.83 |

The group figures are median percentiles of absolute KRE moves against Mission I's 1,816 ordinary trading windows from 2018 to 2025. Gaps are in percentile points. The decision-day comparison met the protocol's descriptive support rule. The Mission I window was inconclusive.

The decision-day rank correlation was 0.21. In an exploratory check that dropped 2022 and 2023 together, the gap was -11.51 points across the remaining 32 decisions. The study measures KRE's own return, which includes broad-market moves. The surprise is measured over 30 minutes around the announcement. The stock return runs close to close and includes trading before the announcement.

[Study summary and checks](docs/fomc-surprise-kre.md) · [Full results](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_RESULTS.md) · [Chart](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_CHART.svg) · [Protocol](https://github.com/Bargurov/Second-Order/blob/c0b7c2123651e60cc3c0a5df7d6a713949d1d28c/stats/IF1_FOMC_SURPRISE_KRE_PROTOCOL.md)

AI assistants helped write the software, draft the commentary and reproduce the published calculations. The application records source checks separately from the author's judgments.
