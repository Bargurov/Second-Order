# daily-h15-research-0.1: rejection-check evidence, 2026-12-12

The checks are specified in `docs/superpowers/specs/2026-12-12-daily-h15-rejection-checks.md` (private; not in the public repository).
The specification was committed in 6e46305c and the owner's rulings in ef541de1, both before checks 1, 2 and 4 were
applied. Nothing here changes the application. The scripts read kept packages and write only their result files. They
import packages into an in-memory store, never the real one.

| Check | 2-year | 10-year | Evidence |
| --- | --- | --- | --- |
| 1 Treasury: date = quote day | passed | passed | 213 of 213 sessions from 2026-01-02 to 2026-11-05 match at lag 0. Lags −1 and +1 match 22 and 14 (2-year, 10-year). No Treasury value needed rounding. No date is held on one side only. |
| 2 Revisions rare | insufficient evidence | insufficient evidence | 9 comparable dates, 2026-09-28 to 2026-10-08, against the 60 required; 0 revised. |
| 3 ND on sessions | passed | passed | 0 of 462 sessions from 2025-01-02 to 2026-11-05. All 19 NDs fall on SIFMA holidays. |
| 4 Placebo near 20/60/20 | passed | passed | 2-year: 15 / 26 / 9 of 50, gap 10 points exactly, chi-square 47/15, p = 0.209. 10-year: 12 / 30 / 8, gap 4 points, p = 0.670. |
| 5 Pilot nights | insufficient evidence | | 1 of 3 nights so far (2026-12-09), missed. Why is for the pilot chat. |
| 6 Scope | judged on the candidate | | |

Notes on the evidence:
- **Check 2, reported beside the result with no decision:** the two packages differ on no date of their whole common
  history (13,138 and 16,898 rows). `snapshot_revisions` (`market diff`) on both packages imported from 2025-01-02
  finds 0 changes.
- **Check 4:** the 2-year meets the 10-point condition exactly, from 15 supported placebos out of 50. The chi-square
  condition is not met, so under the owner's two-part rule it passes. Down is the mirror image of up, at 9 / 26 / 15.
- **Owner's ruling on checks 2 and 5:** they are not rejections, so the candidate is built. Both must pass before any
  decision to open research intake for this rule.

The packages, all accepted by `h15-release-xml-parser-0.1`:
- `p20261010T215627734177Z-bb2e439536b7`, received 2026-10-10 21:56:29Z, data through 2026-10-08;
- `p20261107T190407043889Z-1af9c7fe56cf`, received 2026-11-07 19:04:08Z, data through 2026-11-05. It is kept in the
  `second-order-v2-h15-pilot` worktree's `data/`.

The one Treasury GET (approval `treasury-par-yield-2026-check-1`) was made on 2026-12-12 at 16:39:12Z and returned
HTTP 200: 366,825 bytes, SHA-256 `ea264ad3cfe070727becdefdc6ccb379012de7db38b55bdd6ccb16f22a5b8599`. It is kept, with its
record `acquisition.json` (SHA-256 `23fa8593e3d993708b83ef156d1121bac9232614414189ba24e5467a78e6a60e`), in the main
folder's ignored `data/source-inspections/treasury-par-yield/20261212T163912Z/`.

To run the checks again:

```text
python -I research/daily-h15/checks/check_3.py <worktree> <package folder>
python -I research/daily-h15/checks/checks_1_2_4.py <worktree> <old market-context> <new market-context> <old id> <new id> <treasury response.xml> <out.json>
```
