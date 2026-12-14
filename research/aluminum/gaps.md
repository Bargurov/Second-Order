# Gaps: what the approved sources do not settle

**AI draft, awaiting the owner's review.** Each gap is left open on purpose. None is filled by estimate. The extractors'
own notes are kept verbatim in `facts.json` under `extraction_gaps`.

## Open in the case

1. **Mt. Holly: outcome against outlook.**
   - Century expected full production by end of June 2026 `g.cenx.mtholly.full-production-2026`.
   - The Q3 2026 release (2026-11-05) does not say whether the restoration is complete or at what rate Mt. Holly runs.
     It lists the restart among forward-looking statements `r.cenx.mtholly.restart-forward-looking-2026` and adds back
     $1.1 million of "Mt. Holly expansion" costs `r.cenx.mtholly.expansion-costs-q3-2026`.
   - The outlook therefore stays an outlook. Century's Q3 2026 10-Q, which might say more, is not an approved source.
2. **Hawesville: three statements of the cause, not reconciled.**
   - The June 2022 release cites energy prices arising from the war in Ukraine `r.cenx.hawesville.ukraine-framing-2022`.
   - The 10-K for 2024 cites extreme weather in 2022 raising Kentucky power prices `r.cenx.hawesville.weather-framing-2024`,
     and, in the same risk factor, war-related increases in market-based power prices `r.cenx.ukraine-market-power-prices-2024`.
   - The 10-Ks also say "historically high energy costs and declining LME prices" `r.cenx.hawesville.cause-energy-lme-2024`.
   - No source reconciles them, or gives a $/MWh power cost or the "historical average" said to have tripled.
3. **Hawesville's pre-idle output.** It is in the FY2021 and FY2022 10-Ks, which are not approved sources. Its power
   contract is not a gap: the 10-K for 2024 lists it as market-based `r.cenx.hawesville.power-contract-2024`.
4. **Mt. Holly's "emergency energy charges".** The Q3 2026 release adds back $1.1 million under that name
   `r.cenx.mtholly.emergency-energy-q3-2026` and explains it nowhere in the text read. It is not interpreted.
5. **"Nearly 10%".**
   - Century's expected effect on US output `g.cenx.mtholly.us-output-increase` has no stated base.
   - 50,000 t against 2025 US output is 7.6% `c.case.restore-vs-us-output`.

## Open in electricity and cost

6. **Century's $1/MWh total.**
   - The printed total of $15.9 million `r.cenx.all.power-sensitivity-1usd-total` exceeds the sum of the three plant
     lines, $11.7 million `c.cenx.power-sensitivity-1usd-plant-sum`.
   - The filing does not explain the difference, and the package does not attribute it to anything.
   - Recorded as a check only (owner's decision of 2026-11-17): in the 10-K for 2024 the four columns, Hawesville
     included, add to the same printed $15.9 million `c.check.cenx-2024-sensitivity-four-sum`. Under the owner's rule
     this does not explain the 2025 total, which stays unexplained.
7. **No power-only cost share from Century.** It prints only the combined "over 84%"
   `r.cenx.cost.principal-components-share`.
8. **Alcoa's ranges have no year.**
   - The per-tonne input ranges are "approximate range across relevant facilities", not 2025 measured averages.
   - There is no average power price, no total smelter MWh and no plant split of the 24% shares.
9. **No smelter's contract price.**
   - EIA's state figures are averages over all industrial customers `r.epm.preliminary-note`.
   - Companies state contract types and sensitivities, never a price per MWh for a plant.
10. **MECS has no separate row for alumina refining and primary aluminium (NAICS 331313).** The remainder
   `c.mecs.3313.remainder` mixes refining and smelting and dates from 2018.
11. **DOE's study is a 2010 basis** of North American averages. It is good for orders of magnitude and stage shares,
    not for current plants. Its page 24 sentence (137 TBtu primary) and its Table 3-2 (107.78 TBtu) disagree; neither
    total is used.
12. **No current world power mix or world smelting intensity.** IAI holds them, but its terms forbid retention, and
    the JRC report's versions are cited to IAI (D5). The package states none.

## Open in the stages and countries

13. **What USGS capacity counts.** No approved source defines smelter capacity or says whether plants shut since 2022
    and 2024 are inside the US 2025 total. The 83% figure `c.case.illustration-output-to-capacity-less-shut-plants`
    therefore stays an illustration.
    - Recorded as a check only (owner's decision of 2026-11-17): the six plants' capacities in approved filings sum to
      1,308 kt `c.check.us-smelter-capacity-plant-sum`, against USGS's 1,310 `r.s0.capacity.united-states`. That is
      consistent with the shut plants being in the total but does not state it, so the 83% stays an illustration.
14. **The world bauxite-to-alumina ratio of 2.93** `c.s0.ratio.bauxite-per-alumina` against the rule's 2 is
    unexplained. The US shares (63% to Bayer, 70% of alumina to smelters) are US-only.
15. **No alumina refinery capacity by country, and no trade flows by country,** in any open official source found.
16. **Fused PDF figures.** In the bauxite chapter's text layer, footnote numbers fuse with figures (Australia's
    reserves; the world totals). They were not recorded from the PDF; the CSV gives the clean values.
17. **The US bauxite output is withheld ("W").** Shares are of the reported total, which excludes the US.

## Open in recycling and users

18. **Recycling energy has two figures on different bases:** 90% less (EIA citing DOE, no basis stated) and 8.4%
    (DOE on-site, computed). The JRC's "a mere 5%" sentence carries no citation of its own, and the paragraph's only
    citation, "(International Aluminium, 2023a)", follows about 850 characters later. Its provenance is uncertain, so
    under the IAI rule it is left out.
19. **No world secondary-production series** is retained. The 84.5% secondary share is US-only.
20. **Users' filings do not link smelter power costs to their own costs.**
    - Crown's $507 million mixes aluminium, steel and other commodities.
    - Ball prints no aluminium share of cost.
    - Ford's 10% commodity sensitivity covers all commodities.
    - Ford names "a Novelis Inc. plant in New York", not its type.

## Deliberately outside the package

- Optional sources S4, S11, S12, S16 and S17.
- Prices beyond the annual US figure in the retained USGS file (none is used here).
- IAI data, and other companies' reports beyond Alcoa, Century and the three users.
