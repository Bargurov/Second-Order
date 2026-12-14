# release-note-0.1 ledger, frozen

A SYNTHETIC two-record round ledger in the release-note-0.1 format, kept so that the 0.2 code is tested against records
it did not write. Every figure is made up and every owner text is a marked TEST VALUE.

How it was made: at commit dc89296d (the code of 0ab4a1af for the ledger: `git diff 0ab4a1af HEAD --stat -- second_order/`
showed only `fuels_round_view.py` and `fuels_round_held.py`, which neither `save_note` nor `save_closing` imports), a
scratch script outside the repository wrote these files through `tests/round_world.py` and the unchanged
`fuels_round_notes.save_note` and `save_closing`, with fixed clocks:

1. the approved trial (`write_trial`): `expectation-trial.json`;
2. a weekly snapshot retrieved 2026-10-28T06:00Z holding the series to 23 Oct;
3. a note with an expectation for round 1, saved 2026-11-03T21:00Z (`release-rounds/000001.json`);
4. a snapshot retrieved 2026-11-05T06:00Z adding the week ending 30 Oct (value 99259);
5. a closing at 2026-11-05T12:00Z (`release-rounds/000002.json`).

Pinned ids:

- note: `277fcfaa3dd0719741534c828a4b2e605d486d9be08e1858534a815e292eea7e`
- closing: `cc509b8b4985c7bc57329d65bef5221e948366813dfe15c5897b557d797b9d64`

These files are never regenerated: the code that wrote them no longer exists, and a regenerated copy would be a 0.2
ledger that proves nothing about 0.1.
