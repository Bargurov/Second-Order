# Second Order

An economic research project by Bar Gurov. Follow a market event through supply chains and company reports, check the evidence for each link, and compare the result with earlier episodes.

[Run locally](docs/DEVELOPMENT.md) · [Research guide](docs/research-guide.md) · [Data sources](DATA_PROVENANCE.md) · [Specification](SPEC.md)

## Would a shipping delay leave a mill short of metal?

A shipping bulletin can tell you a cargo is late. To assess the effect on a mill, you also need to know how much metal it had on hand. Select the link to see the missing evidence.

![A fictional port delay connects to mill inventories, freight rates and metal prices. The selected inventory link explains why the bulletin is insufficient.](docs/images/demo-connections.png)

**All five screenshots use synthetic data.** The examples below illustrate how the tools work. The historical studies at the end report separate research results.

## Four questions to explore

| Question | What to check |
| --- | --- |
| [Which links still need evidence?](spec/sections/4675-mechanism-graph.md) | Follow an event into a company or market, then inspect the sources and open questions behind each connection. |
| [What moved US distillate stocks?](spec/sections/4325-u-s-distillate-physical-balance.md) | Separate production, imports, exports and product supplied. Compare each contribution with its seasonal average. |
| [How did operations and earnings change together?](spec/sections/4455-company-exposure-private.md) | Compare the same quarter a year apart for Valero or Freeport-McMoRan (FCX). Trace each figure to its filing. |
| [When has inflation in Israel looked similar?](spec/sections/4385-israel-inflation-analogues.md) | Match months by the annual CPI rate and its three-month change. Compare cumulative price changes over the following 3, 6 and 12 months. |

The links open the methods. Interactive views run locally with an administrator account. The repository includes code and synthetic tests. Downloaded records, the private Hormuz graph and personal reviews stay outside this checkout. Some views require local source files.

### From refinery flows to inventories

In this example, stocks rose by 2,894 thousand barrels. The seasonal average was 1,903.5 thousand barrels. The bars explain the extra 990.5 thousand barrels. EIA calculates product supplied as a residual, so the stock change alone cannot establish how much fuel consumers used.

![Weekly inventory waterfall comparing production, imports, exports and product supplied with four matched years.](docs/images/demo-balances.png)

<details>
<summary><strong>Company reports · Can profit rise while throughput falls?</strong></summary>

Example Refining Co. processed 55,000 fewer barrels per day, yet its operating income rose by $50 million. Open a row to check the source columns and consider other explanations.

![Fictional quarterly results showing a higher refining margin, lower throughput and higher segment income. The throughput row is open.](docs/images/demo-filings.png)

</details>

<details>
<summary><strong>Inflation · What happened after similar months?</strong></summary>

Eight episodes met both conditions in the simulated CPI series. Select a month to inspect its path. The 12-month changes range from 2.1% to 4.5%, even though the starting conditions were similar.

![Eight synthetic inflation episodes with cumulative price changes after three, six and twelve months.](docs/images/demo-inflation.png)

</details>

<details>
<summary><strong>Copper · Where does the metal go after the mine?</strong></summary>

Follow copper from the mine through refining to wire. The overview links to supply scenarios, costs, company reports and event chains. Comparisons, questions and notes sit below the overview.

![Copper overview with a mine, a refinery and a wire spool above five research summaries.](docs/images/demo-copper.png)

</details>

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

Built with AI coding assistants. The application labels AI-drafted analysis and distinguishes it from source evidence.
