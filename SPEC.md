# Second Order v2 — specification

The specification is kept as files, so that a slice adds files instead of editing the lines every other slice edits.
Until 0.5.84 this file held the whole text.

- **[spec/changes/](spec/changes/)** holds one file per release entry, named by its version (`0.5.84.md`). The newest
  numbered entry is the current version. A branch adds its entry as `next-<slug>.md`, beginning "Changes in 0.5.x (",
  and never takes a number itself: at integration the entry is renamed to the next free version
  (`git mv spec/changes/next-<slug>.md spec/changes/0.5.85.md`) and the same number replaces `0.5.x` in its first
  line. Two branches therefore never edit the same line or add the same file.
- **[spec/sections/](spec/sections/)** holds one file per section, beginning with its `## ` heading, in the order of
  the four-digit prefix of its name. A new section takes a free prefix between its neighbours (4650 between 4600 and
  4700). A line beginning `## ` always starts a section.

Every file is UTF-8 with LF line endings, ends with one newline and holds no doubled blank line.

The whole text is this title with the current version, then the entries newest first, then the sections, one blank
line between each:

    python -m second_order.spec_files assemble --out <file>

`python -m second_order.spec_files check` names any file that breaks these rules and proves that the folders split
back into the same files; `tests/test_spec_files.py` runs it with the suite. `check --against 0ab4a1af` compares the
folders with this file as it stood at 0.5.84: identical, apart from the blank lines restored before the entries 0.5.74
and 0.5.34, which had none. `split --names-from <spec folder>` keeps existing file names, for moving the spec changes
of a branch made before the split.
