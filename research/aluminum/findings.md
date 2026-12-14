# Aluminium: stages, electricity and supply (research note)

**AI draft, awaiting the owner's review.** Written by the assistant from `facts.json`. Every figure has an id in
backticks, and `tools/check_facts.py` verifies each one against its retained source. Kinds: **[R]** reported, **[G]**
company outlook, **[C]** calculation, **[M·R]** mechanism stated by a source, **[M·I]** mechanism proposed by the
assistant, **[I]** the assistant's reading. No valuation, rating, price forecast or recommendation.

**The question:** how do the stages of production, and the availability and cost of electricity, affect the supply of
aluminium and the companies and industries that use it?

**Short answer [I]:**

- **Three stages, different leaders.** Bauxite is led by Guinea within a reported total that excludes the US; alumina
  and smelting are led by China. `i.stages-led-by-different-countries`
- **Electricity is the smelter's input.** It takes about 13 to 17 MWh per tonne at Alcoa's smelters, and power is about
  a quarter of Alcoa's smelting cost. `i.electricity-is-a-smelting-input`
- **The contract sets what moves the cost.** How a smelter buys power decides whether wholesale prices, a utility's
  cost of service or the aluminium price moves its power cost. `i.contract-type-sets-what-moves-cost`
- **One documented case.** Century's filings tie one US curtailment to power prices and, in its 10-Ks, also to
  declining LME prices (Hawesville, 2022). They credit one restoration project to a tariff programme (Mt. Holly, 2025).
- **Recycling cushions; can makers pass through.** Recycled metal needs little energy but cannot be raised quickly.
  `i.recycling-cushions-not-replaces` Ball and Crown pass the metal price through in most or some contracts; fires at
  a supplier's plant reached Ford's results. `i.users-exposed-through-contracts-and-bottlenecks`

## Q1. Where each stage is concentrated

- **Bauxite (2025):**
  - Guinea mines **34.1%** of the reported world total `c.s0.share.bauxite.guinea`, Australia 22.0%
    `c.s0.share.bauxite.australia` and China 19.8% `c.s0.share.bauxite.china` [C].
  - The total "Excludes U.S. production" `r.s0.bauxite.world`, and the US figure is withheld ("W"), which is not zero
    `r.s0.bauxite.united-states` [R]. These are shares of the reported total only.
- **Alumina:** China refines **62.0%** of the world's alumina `c.s0.share.alumina.china`; Guinea refines **0.2%**
  `c.s0.share.alumina.guinea` [C].
- **Smelting:** China produces **60.8%** of world smelter output `c.s0.share.smelter.china` and holds **56.5%** of
  year-end capacity `c.s0.share.capacity.china` [C].
- **Reserves are not output.** Guinea holds 25.5% of world bauxite reserves `c.s0.share.reserves.guinea` [C].
  - Reserves are an economic subset of deposits; USGS puts resources far higher, "between 55 billion and 75 billion
    tons" `r.mcs-al.world.bauxite-resources` [R].
  - Australia's table figure, 3,700,000 kt `r.s0.reserves.australia`, is broader than its JORC-compliant reserves of
    1.7 billion tons `r.mcs-bx.australia.jorc-reserves` [R].
- **Reading [I]:** the leaders differ by stage. The country with the largest share of the reported bauxite total
  (which excludes the US) refines 0.2% of the world's alumina. The data show
  the pattern, not why, and hold no country-to-country trade flows. `i.stages-led-by-different-countries`

## Q2. How material moves through the stages

- **The rule [R]:** USGS's rule is 4 t of dried bauxite to 2 t of alumina to 1 t of aluminium `r.s0.stage-rule`.
- **World ratios, 2025 [C]:** alumina ÷ smelter output is **2.03** `c.s0.ratio.alumina-per-aluminium`, close to the
  rule. Reported bauxite ÷ alumina is **2.93** `c.s0.ratio.bauxite-per-alumina`, well above it. The bauxite total
  excludes the US, and the source does not explain the gap.
- **US shares, US only [R]:**
  - about 63% of the bauxite consumed went through the Bayer process `r.mcs-bx.us.bayer-share-2025`;
  - about 70% of the alumina produced went to smelters `r.mcs-bx.us.alumina-to-smelters-2025`.
  - They are one candidate reason for the world gap (non-metallurgical uses), but cannot be applied to the world [I].
- **Ore grade is a cost in itself [R]:** Alcoa's refineries use 2.2 to 4.0 t of bauxite per tonne of alumina
  `r.aa.input.refining.bauxite`. Lower-grade bauxite from April 2023 raised its use of caustic, energy and bauxite
  `r.aa.bauxite-grade.lower-grade-2023`.
- **US refining [R]:** one refinery, Gramercy (1.2 Mt/yr), produced alumina `r.mcs-bx.us.gramercy-capacity`; Burnside
  (500,000 t/yr) has been idle since August 2020 `r.mcs-bx.us.burnside-idle`. Both capacities match the 2022 yearbook
  table (pairs in `facts.json`).
- **A stage-specific policy event [R]:** in August 2025 Guinea revoked a UAE-based producer's subsidiary's bauxite
  licences after a dispute over building an alumina refinery `r.mcs-bx.guinea.licences-revoked`.

## Q3. Electricity and production costs, by source

**How much electricity, and where:**

| What | Figure | Records |
| --- | --- | --- |
| Smelting, per tonne of aluminium | 13.26 to 16.82 MWh, "approximate range across relevant facilities" (Alcoa) [R] | `r.aa.input.smelting.electricity-low`, `r.aa.input.smelting.electricity-high` |
| | ≈ 15.1 MWh: Century's full-load usage ÷ capacity, a ratio derived from full-load operation, not a 2025 measurement [C] | `c.cenx.power-usage-per-tonne-capacity` |
| Electrolysis, all on-site energy (not electricity only) | ≈ 15.1 kWh/kg: DOE's "current typical" electrolysis, 2010 basis [C] | `c.doe.electrolysis-kwh-per-kg` |
| Refining, for the alumina behind one tonne of aluminium | 0.32 to 0.58 MWh, from Alcoa's two ranges, bracketing only [C] | `c.aa.refining-electricity-per-t-aluminum.low`, `c.aa.refining-electricity-per-t-aluminum.high` |

**Cost composition, as the companies state it:**

- **Alcoa [R]:** electric power was about **24%** of its primary aluminium production costs in 2025
  `r.aa.power-share.smelting-2025`, and energy about **24%** of its alumina refining costs `r.aa.energy-share.refining-2025`.
  - Refining also burns fuel: 6 to 10.5 GJ per tonne of alumina `r.aa.input.refining.fuel` [R], beside 0.17 to 0.30
    MWh of electricity `r.aa.input.refining.electricity-low` `r.aa.input.refining.electricity-high` [R]. The filing
    does not compare the two.
- **Century [R]:** alumina and electrical power are the "two largest components" of its cost of goods sold
  `r.cenx.cost.alumina-power-two-largest`. The principal components together are over 84%
  `r.cenx.cost.principal-components-share`. It prints no power-only share.

**How power is bought:**

- **Alcoa's terms [R]:** pricing may be fixed, fuel- or LME-indexed, cost-based or regional-market based
  `r.aa.power.pricing-forms`. Alcoa generated about 11% of its smelter power in 2025 `r.aa.power.self-generated-2025`.
- **Century's three smelters [R]:**
  - Sebree on market prices `r.cenx.sebree.power-contract`, via MISO pricing `r.cenx.sebree.miso-pricing`;
  - Mt. Holly at cost of service, which is not a fixed price `r.cenx.mtholly.cost-of-service`;
  - Grundartangi about 70% indexed to the aluminium price `r.cenx.grundartangi.power-lme-indexed-share` and about 30%
    at a fixed price plus an LME-linked component `r.cenx.grundartangi.power-fixed-share`.
- **Alcoa's LME-linked power [R]:** some contracts index power to the LME price `m.aa.power.lme-indexed-contracts`; at
  30 September 2026 these hedged 826 kmt of aluminium `r.aa.q3-2026.lme-power-hedged-volume`.

**Mechanisms:**

- **[M·R]** Sebree's market-based contract exposes Century to power-price swings "without any direct relationship to
  the price of primary aluminum" `m.cenx.sebree.market-power-volatility`.
- **[M·R]** Selling on the LME price, Century says it is "unable to pass increased production costs on to our
  customers" `m.cenx.lme-pricing-no-pass-through`.
- **[M·R]** Alcoa lists curtailment when high energy costs make operation uneconomic
  `m.aa.risk.high-energy-cost-curtailment`, or when energy contracts cannot be extended `m.aa.risk.energy-contract-expiry`.
- **[M·I] Scale, not a measurement** `m.power-price-scale`: if a market-indexed smelter's power price rose by an
  assumed $10 per MWh and its realised metal price did not, its cash cost would rise by about **$132.6 to $168.2 per
  tonne** on Alcoa's range `c.aa.power-price-10-per-mwh.low` `c.aa.power-price-10-per-mwh.high` [C]. Whether it
  curtails depends on its realised price, contracts, hedges and restart costs, none measured here.
- **Power availability for new capacity [G]:** Century says construction of the planned Inola, Oklahoma smelter is
  subject, among other things, to a competitive long-term power supply agreement `g.cenx.inola.power-agreement-condition`.

**Sensitivity [R, C]:**

- Century prints the annual cost of a $1/MWh change: Sebree $3.4M `r.cenx.sebree.power-sensitivity-1usd`, Mt. Holly
  $3.5M `r.cenx.mtholly.power-sensitivity-1usd`, Grundartangi $4.8M `r.cenx.grundartangi.power-sensitivity-1usd`, and a
  total of $15.9M `r.cenx.all.power-sensitivity-1usd-total`.
- The three lines add to **$11.7M** `c.cenx.power-sensitivity-1usd-plant-sum` [C]. The difference is **unexplained** in
  the filing (`gaps.md`).
- **A check only, not an explanation [C]:** in the 10-K for 2024, the same table had a fourth column, Hawesville $4.2M
  `r.cenx.2024.power-sensitivity-1usd.hawesville`, and its four columns add to the printed $15.9M
  `c.check.cenx-2024-sensitivity-four-sum`. This does not explain the 2025 total.

**Both legs in one result [R]:** Century's 2025 gross profit gained from "favorable realized LME and regional price
premiums of $415.9 million" `r.cenx.gross-profit.lme-premiums-2025`. It was partly offset by "unfavorable raw material
price realization of $115.7 million" `r.cenx.gross-profit.raw-material-2025` and "higher power price realization of
$93.0 million" `r.cenx.gross-profit.power-price-2025`.

**Gas and refining [R]:** in 2022 Alcoa cut its San Ciprián refinery to about 50% of capacity "to mitigate the
financial impact of high natural gas costs" `r.aa.san-ciprian-refinery.reduced-2022`.

**Electricity prices as context only [R]:**

- EIA's average industrial prices for August 2026, preliminary `r.epm.preliminary-note`: US 9.64 ¢/kWh
  `r.epm.industrial.us.2026-08`, Kentucky 7.37 `r.epm.industrial.ky.2026-08`, South Carolina 7.88
  `r.epm.industrial.sc.2026-08`.
- These are averages over all industrial customers, not a smelter's contract price, and are never multiplied into a
  cost per tonne.
- EIA (2017) wrote that US industrial prices are higher than in producers with cheap hydropower such as Russia and
  Canada `r.tie17.industrial-prices-vs-producers`.
- MECS 2018 puts NAICS 3313's net electricity demand at 29,971 million kWh `r.mecs.3313.net-demand`. About 21,897 is
  left after the printed sub-rows, an estimate mixing refining and smelting `c.mecs.3313.remainder` [C].

**Reading [I]:** `i.electricity-is-a-smelting-input`, `i.contract-type-sets-what-moves-cost`.

## Q4. Annual output against year-end capacity, and plant status

**The ratio [C]:** annual smelter output ÷ year-end capacity, 2025. A computed ratio, never a utilisation rate.

| Where | Ratio | Record |
| --- | --- | --- |
| World | **92.8%** | `c.s0.output-to-capacity.world` |
| China | **100.0%** | `c.s0.output-to-capacity.china` |
| United States | **50.4%** (51.6% in 2024) | `c.s0.output-to-capacity.united-states`, `c.s0.output-to-capacity.united-states.2024` |
| Malaysia | **101.9%** | `c.s0.output-to-capacity.malaysia` |

Malaysia above 100% shows the measure's limit: capacity is a year-end level, output a flow over the year.

**Plant status [R]:** three companies operated six US smelters in 2025 `r.mcs-al.us.smelters-2025`. Hawesville and New
Madrid have been shut since 2022 and 2024 `r.mcs-al.us.smelters-shut`. Two ran at full capacity and two at reduced
capacity `r.mcs-al.us.smelter-status-2025`.

**An illustration only [C]:**

- Calculation: *if* both shut plants (250 and 263 kt in the 2022 table, `r.myb-al.cap.hawesville-2022`,
  `r.myb-al.cap.new-madrid-2022`) were inside the 2025 total, output would be about **82.8%** of the rest
  `c.case.illustration-output-to-capacity-less-shut-plants`.
- Why it is not a measurement: it mixes periods, and no approved source shows that the shut plants are inside the
  total.
- **A consistency check only [C]:** the six plants' capacities in approved filings sum to **1,308 kt**
  `c.check.us-smelter-capacity-plant-sum`: Massena West 130 `r.aa.capacity.massena-west-2025`, Warrick 215
  `r.aa.capacity.warrick-2025`, Mt. Holly 230, Sebree 220, Hawesville 250 and New Madrid 263. USGS gives 1,310
  `r.s0.capacity.united-states`. The match is consistent with the shut plants being in the total but does not state it.
- A company's own term: Alcoa reports "approximately 196,000 mtpy of idle smelting capacity"
  `r.aa.smelting.idle-capacity-2025` [R]. The package does not compute idle capacity itself.

**Reading [I]:** `i.us-ratio-is-not-idle-capacity`.

## The case: Hawesville and Mt. Holly (Century), 2022–2026

Dated and kept apart by kind:

| When | What | Kind | Record |
| --- | --- | --- | --- |
| 2022-06-22 | Century announced it would temporarily idle Hawesville (Kentucky) | R | `r.cenx.hawesville.idle-announced-2022` |
| | Power cost had "more than tripled the historical average" | R | `r.cenx.hawesville.power-cost-tripled-2022` |
| | First statement of the cause: energy prices arising from the Russian war in Ukraine | R | `r.cenx.hawesville.ukraine-framing-2022` |
| | Expected idle for "approximately nine to twelve months" | G | `g.cenx.hawesville.idle-period-2022` |
| August 2022 | Fully curtailed | R | `r.cenx.hawesville.fully-curtailed-2022` |
| 10-K for 2024 | About 250,000 t/yr of capacity | R | `r.cenx.hawesville.capacity` |
| | Power from Kenergy at "Variable rate based on market prices", at MISO pricing; Hawesville and Sebree are all on market-based contracts | R | `r.cenx.hawesville.power-contract-2024`, `r.cenx.hawesville.miso-pricing-2024`, `r.cenx.kentucky.market-based-contracts-2024` |
| | Second statement: extreme weather in 2022 raised Kentucky power prices | R | `r.cenx.hawesville.weather-framing-2024` |
| | Third statement: curtailed "due to historically high energy costs and declining LME prices" | R | `r.cenx.hawesville.cause-energy-lme-2024` |
| March–June 2025 | US imposed a 25% tariff on aluminium and ended country exemptions, then doubled it to 50% for most countries | R | `r.mcs-al.us.tariff-march-2025`, `r.mcs-al.us.tariff-june-2025` |
| 2025-08-07 release | Refers to Century's announcement of a project to restore the last 50,000 t of Mt. Holly's curtailed capacity (USGS dates the plans to August) | R | `r.cenx.mtholly.restore-announced-2025` |
| | Century says the project "would not have been possible without the Section 232 program" | R | `r.cenx.mtholly.section-232-statement-2025` |
| | Expected to raise US primary output "by nearly 10%" | G | `g.cenx.mtholly.us-output-increase` |
| | The 50,000 t/yr the project is to restore equals 7.6% of 2025 US output (capacity against output; scale only); Century's base is not stated | C | `c.case.restore-vs-us-output` |
| FY2025 | Project begun August 2025 | R | `r.cenx.mtholly.restore-project-began-2025` |
| | Mt. Holly: 230,000 t/yr capacity, 161,000 t produced | R | `r.cenx.mtholly.capacity-2025`, `r.cenx.mtholly.output-2025` |
| | Sebree: 220,000 t/yr capacity, 217,000 t produced | R | `r.cenx.sebree.capacity-2025`, `r.cenx.sebree.output-2025` |
| | Santee Cooper's contract "provides sufficient energy to allow Mt. Holly to operate at full production capacity" | R | `r.cenx.mtholly.sufficient-energy` |
| | Full production at Mt. Holly expected by end of June 2026 | G | `g.cenx.mtholly.full-production-2026` |
| 2025 (USGS) | Hawesville still listed as temporarily shut down since 2022 | R | `r.mcs-al.us.smelters-shut` |
| 2026-02-02 | Century announced the sale of the Hawesville site, to be redeveloped by TeraWulf | R | `r.cenx.hawesville.sale-announced-2026` |
| | Sold for $200.0 million plus a 6.8% interest in the TeraWulf affiliate that intends to develop a data centre on the site | R | `r.cenx.hawesville.sale-price-2026`, `r.cenx.hawesville.sale-equity-2026` |
| 2026-11-05 | The Q3 release still lists the Mt. Holly restart among forward-looking statements | R | `r.cenx.mtholly.restart-forward-looking-2026` |
| | It adds back $1.1 million of "Mt. Holly expansion" costs (Q2 2026: $10.7 million) | R | `r.cenx.mtholly.expansion-costs-q3-2026` |
| | It adds back $1.1 million of "Mt. Holly emergency energy charges" (Q2 2026: $0.2 million), unexplained in the text read | R | `r.cenx.mtholly.emergency-energy-q3-2026` |
| | It cites "unfavorable power price realization due to extreme hot weather" | R | `r.cenx.power-hot-weather-q3-2026` |

**Outcome against outlook:**

- No approved source reports Mt. Holly's restoration as complete or gives its rate. The June 2026 expectation stays an
  outlook, not a result (`gaps.md`).
- The idle period expected in 2022 did not happen: the plant stayed shut `r.mcs-al.us.smelters-shut` and was sold
  `r.cenx.hawesville.sale-price-2026`.
- Century's three statements of the 2022 cause (war-driven energy prices; extreme weather; high energy costs and
  declining LME prices) are kept verbatim and not reconciled.
- Hawesville's and Sebree's contracts were market-based; Mt. Holly's is cost of service. They are shown side by side.
  No plant's outcome is attributed to its contract type, and the plants are not compared causally.

## Q5. Recycled aluminium against primary

- **US secondary share [C]:** secondary output was **84.5%** of primary plus secondary output in 2025
  `c.s0.us.secondary-share`.
  - New (manufacturing) scrap is included, 55.6% of the secondary `c.s0.us.new-scrap-share`.
  - This is not a recycling rate and not a share of consumption.
- **Old scrap against consumption [C]:** old-scrap output was 28.1% of apparent consumption
  `c.s0.us.old-scrap-to-consumption`. This matches USGS's "about 28%" `r.mcs-al.us.old-scrap-vs-consumption`.
  - Apparent consumption counts old-scrap output and excludes traded scrap `r.s0.us.apparent-consumption` [R].
- **Energy, on stated bases:**
  - EIA, citing DOE: "90% less energy", no basis stated `r.tie14.secondary-energy-saving` [R].
  - DOE's on-site stage table: secondary is **8.4%** of the primary chain `c.doe.secondary-vs-primary-pct` [C].
  - The JRC's "a mere 5%" is left out: an IAI citation follows in the same paragraph, so its provenance is uncertain
    (`gaps.md`).
- **Why scrap is slow [R]:** lags run about 65 days for cans `r.tie14.lag.cans`, 12–15 years for cars
  `r.tie14.lag.automobiles` and 40–50 years for construction `r.tie14.lag.construction`. Old scrap is prone to
  contamination `r.jrc.old-scrap-contamination`.
- **[M·R]** Secondary quantities are driven by scrap availability and prices, which follow the primary price and the
  cost of recycling `m.jrc.scrap-drives-secondary`.
- **Reading [I]:** `i.recycling-cushions-not-replaces`.

## Q6. Uses, substitution and exposure

- **US end uses, 2025 [R]:**
  - transportation 36% `r.mcs-al.us.end-use.transportation`, packaging 24% `r.mcs-al.us.end-use.packaging`, building
    13% `r.mcs-al.us.end-use.building`;
  - electrical 9% `r.mcs-al.us.end-use.electrical`, consumer durables 8% `r.mcs-al.us.end-use.consumer-durables`,
    machinery 8% `r.mcs-al.us.end-use.machinery`, other 2% `r.mcs-al.us.end-use.other`;
  - they add to 100 `c.mcs-al.us.end-use-sum` [C]. US shares, not world shares.
- **Substitution runs both ways [R]:** "Copper can replace aluminum in electrical and heat-exchange applications"
  `r.mcs-al.substitute.copper`; aluminium substitutes for copper in radiators, cooling tube and power cable
  `r.mcs-cu.aluminum-for-copper`. No retained series measures how much switching happens.
- **Users' filings [R]:**
  - **Crown:** aluminium was **47%** of cost of products sold, excluding depreciation and amortization
    `r.cck.aluminum-cost-share-2025`; "certain, but not all"
    contracts pass raw-material costs through `r.cck.pass-through-partial`; $507 million of the 2025 sales increase
    came from passing through aluminium, steel and other commodity costs `r.cck.pass-through-sales-increase`.
  - **Ball:** pass-through provisions in most can contracts `r.ball.pass-through-provisions`, with possible timing
    differences `r.ball.pass-through-timing`; a 10% adverse aluminium move ≈ $3 million after tax
    `r.ball.aluminum-price-sensitivity`.
  - **Ford:** fires at a Novelis plant in New York disrupted a major aluminium supplier `r.f.novelis.fires`, a $2
    billion headwind in 2025 `r.f.novelis.headwind-2025`. For 2026 it expects a year-over-year improvement of about $1.0
    billion that includes $1.5 to $2.0 billion of temporary costs, including tariffs, for continuity of aluminium supply
    [G] `g.f.novelis.2026-supply-costs`.
- **[M·I]** `m.users.pass-through-vs-supply-disruption`. **Reading [I]:** `i.users-exposed-through-contracts-and-bottlenecks`.

## Q7. Companies and their stages (no valuation)

- **Alcoa, 2025 [R]:**
  - bauxite 37.5 million dry metric tons `r.aa.bauxite-production-2025`, alumina 9,640 kt `r.aa.alumina-production-2025`,
    aluminium 2,319 kt `r.aa.aluminum-production-2025`;
  - consolidated smelting capacity 2,645,000 mtpy `r.aa.smelting.consolidated-capacity-2025`.
- **Century [R]:** about 770,000 t/yr of smelting capacity `r.cenx.all.capacity-2025` and about 638,000 t produced in
  2025 `r.cenx.all.output-2025`. It holds 55% of Jamalco `r.cenx.jamalco.interest`, which produced about 1.0 Mt of
  alumina `r.cenx.jamalco.output-2025`; 31% of that went to Century's smelters
  `r.cenx.jamalco.share-to-century-smelters-2025`.
- **The map is moving [R]:** South32's shareholders approved on 15 October 2026 Alcoa's acquisition of "AliGroup":
  South32's interests in Boddington and Worsley, Hillside and the idled Bayside property, MRN and Alumar
  `r.aa.south32.approval-consideration` `r.aa.south32.assets`. Closing is expected in the
  first half of 2027 [G] `g.aa.south32.closing`.
- The company × stage map for other producers is in the scope document. Their reports are cited there for
  orientation only; they are not retained and are not evidence (D7).

## Stocks, kept apart

- "Aluminum industry" stocks of 1,800 kt at year end 2025 `r.s0.us.industry-stocks` cover producers "in the United
  States and Canada", ingot, semis and scrap `r.myb-al.industry-stocks-coverage` [R]. The footnote is from the 2022
  yearbook; it carries over because the 2026 data release prints the yearbook's 2021 and 2022 values unchanged
  (`r.s0.us.industry-stocks.2021` = `r.myb-al.industry-stocks.2021`, `r.s0.us.industry-stocks.2022` =
  `r.myb-al.industry-stocks.2022`).
- They are not divided by US consumption.
- LME US-warehouse stocks (8 kt, off-warrant included) are a separate concept `r.s0.us.lme-stocks` [R].
