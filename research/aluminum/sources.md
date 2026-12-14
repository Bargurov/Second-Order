# Sources of the aluminium research package

All acquired on **2026-11-16** under the owner's approval of the same day (decisions D2 and D7 of
`docs/superpowers/specs/2026-11-16-aluminum-research-design.md` (private; not in the public repository),
as corrected in d07d317). Hashes, sizes and request
times are in `sources.json` and in each run's `acquisition/<run>/outcome-<n>.json`. Retained files live under `data/`
(ignored by Git, private). `tools/check_facts.py` verifies every SHA-256 on each run.

## How they were acquired

| Run | What | Requests | Result |
| --- | --- | --- | --- |
| `aluminum-sec-index-01` | EDGAR folder `index.json` of each of the 11 SEC accessions, to confirm file names before any document was requested | 11 | 7 complete; 4 answered HTTP 503 (a generic SEC error page), recorded as such, nothing retained |
| `aluminum-sec-index-02` | The same four indexes again, same URLs and targets, a longer pause | 4 | 4 complete |
| `aluminum-sec-docs-01` | Each 10-K's and the 10-Q's primary document, and each 8-K's cover and exhibit 99.1 | 15 | 15 complete |
| `aluminum-open-01` | USGS, DOE, EIA and JRC documents | 10 | 10 complete |

- One GET per resource, no redirects, no retries inside a run, a pause between requests, a 403 or 429 stops the run.
  `attempt-<n>.json` is written before each request and `outcome-<n>.json` after it.
- SEC requests declared the project's existing contact setting (the user-level `SECOND_ORDER_FEED_CONTACT`), read at
  request time and written nowhere, exactly as the Valero acquisition did; the records name only its source. It is a
  contact for the SEC's access policy, not a key. Open-host requests declared the tool name only.
- No key, credential, paid call or browser session was used. No optional source was requested.

## The documents

| Id | Approved as | Document | Used for |
| --- | --- | --- | --- |
| `usgs-csv-2026` | S0, reused | USGS MCS 2026 data release, commodities CSV (retained 2026-11-03, approval `copper-usgs-csv-01`) | Every country and world figure by stage; US primary, secondary, consumption, stocks, price; the 4 : 2 : 1 rule |
| `usgs-mcs2026-aluminum` | S1 | USGS MCS 2026, Aluminum chapter | US smelter count and status, capacity, end uses, recycling paragraph, substitutes, 2025 tariff timeline |
| `usgs-mcs2026-bauxite` | S2 | USGS MCS 2026, Bauxite and Alumina chapter | US refinery status, shares of bauxite to Bayer and of alumina to smelters, Guinea licences, Australia's JORC note |
| `usgs-myb2022-aluminum-tables` | S3 (1 of 2) | 2022 Minerals Yearbook, Aluminum, early-release workbook | US smelters by company and year-end capacity |
| `usgs-myb2022-bauxite-tables` | S3 (2 of 2) | 2022 Minerals Yearbook, Bauxite and Alumina workbook | US alumina plant capacities |
| `cenx-8k-2022-06-22` | S5 | Century 8-K exhibit 99.1 (cover retained) | The 2022 Hawesville idling and its stated cause |
| `cenx-10k-2024` | S5 | Century 10-K 2024 | The August 2022 curtailment, Hawesville's capacity, the weather framing |
| `cenx-8k-2025-08-07` | S5 | Century 8-K exhibit 99.1, Q2 2025 results (cover retained) | The Mt. Holly restoration project and the tariff it credits |
| `cenx-8k-2026-02-02` | S5 | Century 8-K exhibit 99.1 (cover retained) | The Hawesville site sale |
| `cenx-10k-2025` | S5 | Century 10-K 2025 | Plant capacities and production, power contracts, $1/MWh sensitivity, cost composition |
| `cenx-8k-2026-11-05` | S5 | Century 8-K exhibit 99.1, Q3 2026 results (cover retained) | The latest status the approved sources give |
| `aa-10k-2025` | S6 | Alcoa 10-K 2025 | Energy shares of cost, inputs per tonne at each stage, power sourcing, stage volumes, refinery cases |
| `aa-10q-2026q3` | S6 | Alcoa 10-Q Q3 2026 | LME-linked power contracts; the pending South32 transaction |
| `doe-bandwidth-2017` | S7 | DOE bandwidth study (2010 basis) | Energy by process step, primary against secondary |
| `eia-epm-5-6-a` | S8 | EIA Electric Power Monthly, Table 5.6.A | State industrial electricity prices, as context only |
| `eia-mecs2018-11-1` | S8 | EIA MECS 2018, Table 11.1 | Electricity demand of NAICS 3313 |
| `eia-tie-2014-05-09` | S8 | EIA Today in Energy, 2014-05-09 | Recycling energy (DOE, as cited), scrap lifetimes |
| `eia-tie-2017-09-12` | S8 | EIA Today in Energy, 2017-09-12 | US primary aluminium and electricity prices |
| `jrc-2024` | S9 | EU JRC, *Decarbonisation Options for the Aluminium Industry* (CC BY 4.0) | Its own statements on recycling energy and scrap quality only |
| `cck-10k-2025`, `ball-10k-2025`, `f-10k-2025` | S15 | Crown, Ball and Ford 10-Ks 2025 | Users' stated exposure: cost shares, pass-through, a supply interruption |
| `usgs-mcs2026-copper` | reused | USGS MCS 2026, Copper chapter (retained for the copper thesis, approval `copper-usgs-01`) | One sentence: aluminium substitutes for copper |

## Not in the package

- **Optional sources, not approved:** S4 (USGS monthly survey), S11 (CRS report), S12 (proclamations), S16 (Rio Tinto
  20-F), S17 (Norsk Hydro report).
- **IAI data**, including figures the JRC report reproduces from IAI (D5).
- **Prices** beyond the annual US ingot figure already in the retained USGS file (D6).
- **Other yearbook documents:** S3 is the two workbooks only, not the chapter texts.

## Terms

- USGS, DOE and EIA: US government works, public domain. The S&P Global Platts price inside USGS products is
  third-party data and is used only as the annual figure the retained USGS file already prints.
- JRC: "Unless otherwise noted, the reuse of this document is authorised under the Creative Commons Attribution 4.0
  International (CC BY 4.0) licence" (Commission Decision 2011/833/EU); material not owned by the EU excluded. Credit:
  European Commission, Joint Research Centre, Zore, L., *Decarbonisation Options for the Aluminium Industry*,
  Publications Office of the European Union, 2024, JRC136525.
- SEC EDGAR: public filings.
