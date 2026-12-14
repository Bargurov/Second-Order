# Valero stage 2: source package

Five documents, all SEC EDGAR copies, acquired on 2026-11-16 under the owner's approval of the same day. They are
retained privately under `data/company-sources/valero/` (ignored by Git). The machine-readable manifest is
`sources.json`, and the request records are in `acquisition/`. `tools/check_facts.py` checks each file's SHA-256, and
each 8-K cover's, before it reads a quote.

## How they were obtained

Three steps, each with a plan, an attempt record written before the request and an outcome record after it
(`acquisition/<approval>/plan.json`, `attempt-<n>.json`, `outcome-<n>.json`). The script `acquire.py` is FCX's
(`research/fcx/acquisition/fcx-sec-docs-02/acquire.py`), copied unchanged apart from its provenance line.

1. **`valero-sec-locate-01`:** one GET of the EDGAR submissions record for CIK 0001035002. It confirmed the five
   accession numbers, forms, filing dates and report dates.
2. **`valero-sec-index-01`:** one GET of each filing's folder index (five), to name the documents and exhibits.
3. **`valero-sec-docs-01`:** one GET of each document used (eight): the 10-K's and the 10-Q's primary documents, and
   each 8-K's cover and exhibit 99.01.

- Every request returned HTTP 200 with the complete body. No redirect, retry or second address.
- The SEC asks automated clients to declare a contact in the User-Agent. The owner's user-level setting already
  existed. The script read it at request time and put it only in the header; it is written nowhere, and the records
  name only its source.
- Fourteen requests in all (1 + 5 + 8), two seconds apart. No paid call, no other host.

## The documents

Each date is given with the kind of date it is. Sizes and hashes are of the complete responses as retained.

| Id | Document | Period | Date, and what kind of date | SEC accession and address | Retrieved | Size, SHA-256 |
| --- | --- | --- | --- | --- | --- | --- |
| S1 `10k-2025` | Form 10-K, fiscal year 2025 | year ended 2025-12-31 | 2026-02-25: signature date (signature blocks, file pages 152-153, printed page 150). | 0001628280-26-011499: https://www.sec.gov/Archives/edgar/data/1035002/000162828026011499/vlo-20251231.htm | 2026-11-16 21:38 +02:00 (valero-sec-docs-01 n=1) | 3,896,528 bytes, `df4e034c940d…`. |
| S2 `10q-2026q3` | Form 10-Q, third quarter 2026 | quarter and nine months ended 2026-09-30 | 2026-10-28: EDGAR filing date from the submissions record (valero-sec-locate-01); the signature block (file page 71) is dated October 27, 2026, and the folder index lists the documents at 2026-10-27 18:39:02; the EDGAR file's Last-Modified header is Wed, 28 Oct 2026 10:02:29 GMT.. | 0001628280-26-067679: https://www.sec.gov/Archives/edgar/data/1035002/000162828026067679/vlo-20260930.htm | 2026-11-16 21:38 +02:00 (valero-sec-docs-01 n=2) | 2,436,679 bytes, `de4b9f679f70…`. |
| S3 `release-2026q3` | News release "Valero Energy Reports Third Quarter 2026 Results", with earnings release tables: exhibit 99.01 to the Form 8-K of 2026-10-22 | quarter and nine months ended 2026-09-30 | 2026-10-22: Date of Report on the Form 8-K cover ("October 22, 2026", cover document vlo-20261022.htm, valero-sec-docs-01 n=3) and the release's dateline ("SAN ANTONIO, October 22, 2026", page 1). | 0001628280-26-066795: https://www.sec.gov/Archives/edgar/data/1035002/000162828026066795/a9302026exh9901earningsrel.htm | 2026-11-16 21:38 +02:00 (valero-sec-docs-01 n=4) | 1,009,771 bytes, `c76f303c7ea7…`. Cover `vlo-20261022.htm`: 29,194 bytes, `c650f05d4328…` (n=3). |
| S4 `news-2026-10-30` | News release "Valero to Acquire Former Houston Refinery from LyondellBasell": exhibit 99.01 to the Form 8-K filed 2026-10-30 (Date of Report 2026-10-29) | an agreement and plans | 2026-10-30: the release's dateline ("SAN ANTONIO, October 30, 2026", page 1) and the cover's exhibit list ("99.01 Press release dated October 30, 2026"). | 0001628280-26-068387: https://www.sec.gov/Archives/edgar/data/1035002/000162828026068387/a10302026exh9901pressrelea.htm | 2026-11-16 21:38 +02:00 (valero-sec-docs-01 n=6) | 11,391 bytes, `6189b4588b19…`. Cover `vlo-20261029.htm`: 33,992 bytes, `dcafe88076f8…` (n=5). |
| S5 `release-2025q4` | News release "Valero Energy Reports 2025 Fourth Quarter and Full Year Results", with earnings release tables: exhibit 99.01 to the Form 8-K of 2026-01-29 | quarter and year ended 2025-12-31 | 2026-01-29: Date of Report on the Form 8-K cover ("January 29, 2026", cover document vlo-20260129.htm, valero-sec-docs-01 n=7) and the release's dateline ("SAN ANTONIO, January 29, 2026", page 1). | 0001628280-26-003974: https://www.sec.gov/Archives/edgar/data/1035002/000162828026003974/a12312025exh9901earningsre.htm | 2026-11-16 21:38 +02:00 (valero-sec-docs-01 n=8) | 1,002,123 bytes, `3c1d33df9338…`. Cover `vlo-20260129.htm`: 28,851 bytes, `981a5a760be8…` (n=7). |

## Exhibits used and not used

- **Used:** exhibit 99.01 of each of the three Forms 8-K. Each has its own outcome record and SHA-256, and its 8-K
  cover is retained beside it with its own record, so the exhibit's designation can be verified.
- **Not used, so not acquired:** exhibit 99.02 of the Form 8-K filed 2026-10-30, listed on its cover as "Transaction
  presentation". The folder index shows it as a small HTML wrapper around four slide images
  (`presentation-page1a.jpg` to `page4a.jpg`). Text inside images cannot be checked against a quote, and the release
  (exhibit 99.01) carries the transaction's figures in text. Under the owner's rule (2026-11-16), an exhibit is
  acquired, with its own record, only if the research uses it.
- **Not used:** the 10-K's and the 10-Q's other exhibits (subsidiaries, consents, certifications) and the XBRL
  viewer pages (`R*.htm`).

## Date notes

- **The 10-Q** is dated 2026-10-27 in its signature block. EDGAR gives 2026-10-28 as its filing date. The package uses
  the filing date and records both.
- **The Houston release** is dated 2026-10-30 (its dateline). The Form 8-K's Date of Report is 2026-10-29, the date
  of the agreement's earliest event; it was filed on 2026-10-30.
- **The three releases** were furnished under Item 2.02 (results) or Items 7.01 and 8.01 (Houston). A furnished
  exhibit is not "filed" for liability purposes. The figures are the company's own all the same.

## Terms

SEC EDGAR filings are public. Automated access must declare a contact and stay below ten requests per second
(https://www.sec.gov/os/accessing-edgar-data). No third-party data, market data or paid service was used.
