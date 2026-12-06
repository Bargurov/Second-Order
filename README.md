# Second Order

An economics project by Bar Gurov on how policy and commodity markets shape companies and stock prices.

## Historical event studies (v1)

- **Vale dam collapse (2019).** That day, rivals Rio Tinto and BHP beat the US market by 3.95 and 2.56 percentage points.
- **65 Fed decisions, 2018 to 2025.** One-day moves in US regional bank stocks tended to be larger around decisions than on ordinary trading days.

<p>
  <img src="docs/images/v1-vale-peers.png" width="380" alt="One-day stock returns minus SPY on January 25, 2019. Rio Tinto gained 3.95 percentage points relative to SPY and BHP gained 2.56.">
  <img src="docs/images/v1-fed-bank-moves.png" width="380" alt="One dot per Fed decision. The median absolute one-day move in the regional bank ETF KRE ranked at the 67th percentile of 1,816 ordinary windows.">
</p>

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

## Current research platform

### What happened to Treasury yields around a Fed statement?

Daily two-year and ten-year yields put the June 2025 statement in the context of the surrounding weeks.

![Two-year and ten-year US Treasury yields around the June 2025 FOMC statement](docs/images/event-market-context.png)

### How does copper reach a company's cash flow?

Freeport-McMoRan estimated that a 10-cent change in the price of a pound of copper would change its 2026 operating cash flow by about $330 million under its annual-report assumptions.

![Copper exposure map showing how the price reaches Freeport-McMoRan's accounts, with the estimate from its 10-K](docs/images/copper-exposure-map.png)

<details>
<summary>More screenshots from the platform</summary>

**Copper supply.** Compare projected demand with the mine supply counted in the IEA scenario.

![Copper supply and demand under the IEA baseline and a change to demand assumptions](docs/images/copper-coverage-inputs.png)

**Producer costs.** Check the period, unit and scope before comparing costs across miners.

![Freeport-McMoRan and Southern Copper unit-cost definitions side by side](docs/images/producer-cost-comparability.png)

**Copper desk (demo).** Open the thesis, company reports and outstanding research questions in one place.

![Copper research desk with fictional company data](docs/images/copper-desk.png)

**Report comparison (demo).** Read two company disclosures side by side and check what each figure measures.

![Two fictional company reports with their definitions compared](docs/images/publication-comparison.png)

**Event chain (demo).** Trace a supply disruption back to a company filing.

![Fictional event chain with quoted evidence and economic mechanisms](docs/images/event-chain.png)

**Analyst's reading (demo).** Record separate views on the near-term and longer-term effects.

![Short-term and long-term interpretations of the fictional event chain](docs/images/event-chain-reading.png)

**Hypothesis review (demo).** Compare a recorded expectation with the subsequent move in Treasury yields.

![A fictional Treasury yield hypothesis and its evaluation](docs/images/hypothesis-dossier-demo.png)

</details>

Built with AI coding assistants. AI-drafted text in the app is labelled as such.

[Research methods and sources](docs/research-guide.md) · [Run locally](docs/DEVELOPMENT.md) · [Specification](SPEC.md)
