## Historical analogues

This administrator view describes past episodes for WDISTUS1. It makes no market prediction, creates no
hypothesis and changes neither a score nor a round. A reconstruction from long history and a figure actually
held at the time remain distinct.

### Local inputs and method

- `fuels long-history --series WDISTUS1` reads the retained weekly history file named by the weekly snapshot.
  `fuels_weekly_file` writes the long series once beside the weekly folder in `weekly-long`.
  `fuels_weekly_long` reads fuels-weekly-long-0.1 locally. Missing Fridays and reported nulls are never filled.
- `analogues_method` checks `content/analogues/method-wdistus1-0.1.json` (historical-analogues-0.1).
  The frozen file is authoritative. `analogues_cli` and `analogues_calibrate` calculate tolerances on features
  alone. Only a draft method may be written by explicit calibration. The frozen tolerances are 6.25, 2.25 and
  4.00 percentage points for the level gap A and its changes C4 and C13. They use half the unrounded population
  standard deviation, rounded half-even at the end to a quarter point with a quarter-point floor.
- `analogues_state` uses the week's stock versus the five reference weeks and the changes in the gap over
  four and thirteen weeks. The momentum split distinguishes the stock movement from the moving norm.
  The state may only use dates up to the week in question. A later retrieval of old observations cannot
  establish that they were held on those earlier dates.

### Selection and interpretation

- `analogues_match` compares weeks in the 42-day seasonal window. The primary rule includes each band boundary,
  groups qualifying runs using the four-week gap, retains the closest representative and separates episodes by
  26 weeks. The rule uses exact fractions. Distance and path comparisons are cross-checks only.
- Below a pool of ten the verdict is history too short. With sufficient history, zero episodes gives no match,
  one to four gives isolated parallels and five or more gives an analogue set. Sensitivities scale the bands
  by 0.75 and 1.25. Core episodes persist in the narrower comparison. A wide-band match cannot enter the
  original set retroactively.
- `analogues_report` presents what followed at 4, 8, 13 and 26 weeks, subject to availability. The report
  states input overlap, including shared inputs with the target. `analogues_view` (analogues-view-0.1)
  supplies the dates of state inputs in analogue-inputs-0.1. A missing cross-check cannot count as agreement.

### Page, checks and storage

- The weekly distillate tile links to `/fuels/analogues?week=YYYY-MM-DD` using its own verified week.
  The page loads on demand. Without a requested date it uses the latest long-history week.
  GET `/api/analogues/{series_id}` reads local files only. Missing history gives guidance.
  A changed file or an unfrozen method withholds the report. In accounts mode the data requires an administrator.
- POST `/api/analogues/{series_id}/reports` requires an explicit local write, the expected origin, headers
  and body, and the bound administrator in accounts mode. The server stores its own report. Identical inputs
  reuse the existing record (200), creation returns 201. After an uncertain response the page re-reads instead
  of resending. It distinguishes a failed re-read and a changed report.
- `analogues_records` writes analogues-record-0.1 under `data/analogues/reports`. The record ID hashes the
  method file hash, long-history ID, series, week and report as canonical JSON. Computation time is outside
  the ID. An unreadable stored record blocks further storage and withholds the saved list. It does not replace
  the live report or get overwritten.
- Synthetic checks cover registration, read/write boundaries, account binding, repeated storage, a changed
  answer, missing history, absent Fridays and mobile display. These checks do not establish historical accuracy.
  The frozen weekly method remains separate from any experimental cross-domain comparison.
