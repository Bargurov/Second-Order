# Aluminium: stages, electricity and supply (research package)

Status: **research package, 2026-11-17, for the owner's review, before any page is planned.** It follows the scope
approved on 2026-11-16 with the owner's seven corrections
(`docs/superpowers/specs/2026-11-16-aluminum-research-design.md` (private; not in the public repository)
at d07d317).

- **Who wrote it:** the assistant (Claude). Fact extraction was split among three helpers and merged by the assistant.
- **Review state:** every figure is quoted from a retained source and checked by a script. **All readings and the
  research note are AI drafts awaiting the owner's review.** An independent review was run before handover. Its
  must-fix findings are applied (commit after d65c663), and its notes for the owner are in `gaps.md`.
- **What it is not:** a page, a valuation, a price view, a forecast or advice. No code in `second_order/` or
  `frontend/`, no test, no `data/` outside the new retained files, no server and no owner field changed.

## The question

How do the stages of production, and the availability and cost of electricity, affect the supply of aluminium and
the companies and industries that use it?

## Parts

| Part | File |
| --- | --- |
| The research note: Q1–Q7 and the case, every sentence tagged and tied to ids | `findings.md` (AI draft) |
| What the approved sources do not settle | `gaps.md` (AI draft) |
| Every figure, calculation, mechanism and reading | `facts.json` |
| The sources: what, how acquired, terms, what each is used for | `sources.md`, `sources.json`, `acquisition/` |
| The checker and the source texts | `tools/check_facts.py`, `tools/source_text.py` |

## How the numbers are kept honest

- **One value per record.** Each record in `facts.json` has:
  - a kind: reported, outlook, calculation, mechanism or interpretation;
  - a quantity type: output, capacity, stocks, reserves, share, ratio, energy, intensity and so on;
  - a period, a geography, a production stage and a definition.
- **Each kind has its locator:**
  - a reported or outlook record quotes its source with the page (PDF, HTML), the cell (XLSX) or the row (CSV);
  - a calculation names its formula, inputs and rounding, and in `based_on` any other record whose figure its
    statement restates (five do: the two ratios against the rule, the restore against Century's own estimate, and the
    two checks);
  - a mechanism names its "if", "then" and conditions, and who states it;
  - a reading names the records it reads.
- **`tools/check_facts.py` confirms:**
  - every retained file's SHA-256, and each 8-K cover's designation of exhibit 99.1;
  - every quote on its stated page, every cell and CSV row, and that each printed value occurs in its quote (in a
    quoted table row with several figures, it does not tell which one is meant);
  - every calculation recomputed, half-even;
  - the owner's rules, as far as a script can:
    - output with capacity only as a ratio flagged "not a utilisation rate", and no subtraction setting output against
      capacity anywhere in a formula;
    - no stock combined with another quantity;
    - mixed periods or geographies declared;
    - sources limited to `sources.json`, with the non-approved ids refused;
    - no JRC quote followed within 1,000 characters by an IAI citation;
  - every same-figure pair across sources agreeing (USGS chapter against the data release and the yearbook; Century
    against the yearbook);
  - each part of USGS's 4 : 2 : 1 rule of thumb (three records) having its number as a whole word of the note it is
    read from;
  - each reused source (the data release and the copper chapter) matching its entry in the copper thesis in url,
    SHA-256, size and approval id, with no acquisition attempt of its own;
  - the package's `review` field present and null, until the owner has reviewed the package;
  - every id named in a `based_on` existing;
  - every id cited in the Markdown files existing.
- **What the checker cannot confirm:** that a record's statement, period, geography, stage or unit says no more than
  its quote. The independent review read all 139 page-located quotes in context for that; records added after it
  were read by the assistant.
- **Current size:** 251 records:
  - 197 reported, 7 outlook, 33 calculations, 8 mechanisms, 6 readings;
  - 12 cross-source pairs, two of them check-only (the owner's decision of 2026-11-17).

  The scope's estimate was about 150. The count is higher because each figure is its own record so that it can be
  checked: seven end-use shares, both ends of each range used in a calculation, each plant line of a table. About 35
  records the note did not use were removed.

Run from the repository root:

```text
python -I research/aluminum/tools/check_facts.py
```

- Without the private retained files (`data/sector-sources/aluminum/` and the two reused copper files), the file and
  quote checks are skipped, and the run ends INCOMPLETE (exit code 2), never OK.
- PDF quotes need `pypdf`, which is not a project requirement.

## Sources in one line

25 document files were acquired on 2026-11-16, under the owner's approval of that day:

- USGS: two 2026 chapters and two 2022 yearbook workbooks;
- six Century filings, with the four 8-K covers;
- Alcoa's 10-K and 10-Q;
- the Crown, Ball and Ford 10-Ks;
- DOE's bandwidth study, four EIA documents and the JRC report.

Two retained sources were reused, not fetched again: the USGS 2026 data release and the copper chapter. Details are
in `sources.md`.
