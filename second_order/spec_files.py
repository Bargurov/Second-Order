"""The specification kept as files: SPEC.md is an index, spec/changes/ holds one file per release entry and
spec/sections/ one file per section.

A release entry is named by its version (changes/0.5.83.md) or, on a branch before integration, changes/next-<slug>.md
with an unnumbered label ("Changes in 0.5.x ("). A section is named sections/<four digits>-<slug>.md and begins with its
own "## " line. The whole text is the index's title with the newest numbered version, then the entries newest first,
then the sections in prefix order, joined by one blank line. Every file is UTF-8 with LF line endings, ends with one
newline and holds no doubled blank line, so splitting the assembled text gives back the same files.
"""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from typing import Iterable, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
TITLE_BASE = "# Second Order v2 — specification"
ENTRY = re.compile(r"Changes in (\d+(?:\.\d+)*(?:\.x)?) \(")
NUMBERED_NAME = re.compile(r"changes/(\d+(?:\.\d+)*)\.md")
NEXT_NAME = re.compile(r"changes/next-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
SECTION_NAME = re.compile(r"sections/(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
STEP = 100


class SpecError(ValueError):
    """A specification text or folder that cannot be split or assembled as it stands."""


class Split(NamedTuple):
    title: str
    files: dict
    restored: list


def parse_version(label: str) -> tuple:
    parts = label.split(".")
    if not all(part.isdigit() for part in parts):
        raise SpecError("not a version: %r" % label)
    return tuple(int(part) for part in parts)


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "section"


def ordered(paths: Iterable[str]) -> list:
    """Assembly order: unnumbered entries by name, numbered entries newest first, then sections by prefix."""
    paths = list(paths)
    nexts = sorted(p for p in paths if NEXT_NAME.fullmatch(p))
    numbered = sorted((p for p in paths if NUMBERED_NAME.fullmatch(p)),
                      key=lambda p: parse_version(NUMBERED_NAME.fullmatch(p).group(1)), reverse=True)
    sections = sorted(p for p in paths if p.startswith("sections/"))
    return nexts + numbered + sections


def assemble_files(title_base: str, files: dict) -> str:
    order = ordered(files)
    numbered = [p for p in order if NUMBERED_NAME.fullmatch(p)]
    if not numbered:
        raise SpecError("no numbered release entry, so the title has no version")
    title = "%s %s" % (title_base, NUMBERED_NAME.fullmatch(numbered[0]).group(1))
    return "\n".join([title + "\n"] + [files[p] for p in order])


def _block(lines: list) -> str:
    while lines and lines[-1] == "":
        lines = lines[:-1]
    return "\n".join(lines) + "\n"


def _section_prefixes(titles: list, existing: dict) -> list:
    """The prefix for each section title, in text order: an existing title keeps its prefix; a new one takes the
    midpoint between its neighbours (STEP past the last; half the first)."""
    if not existing:
        if len(titles) * STEP > 9999:
            raise SpecError("more than %d sections" % (9999 // STEP))
        return [STEP * (k + 1) for k in range(len(titles))]
    known = {}
    for path, text in existing.items():
        match = SECTION_NAME.fullmatch(path)
        if match:
            known[text.split("\n", 1)[0][3:]] = int(match.group(1))
    kept = [known[t] for t in titles if t in known]
    for before, after, title in zip(kept, kept[1:], [t for t in titles if t in known][1:]):
        if after <= before:
            raise SpecError("the section order disagrees with the existing prefixes at '## %s'" % title)
    prefixes, previous = [], 0
    for k, title in enumerate(titles):
        if title in known:
            previous = known[title]
            prefixes.append(previous)
            continue
        following = next((known[t] for t in titles[k + 1:] if t in known), None)
        prefix = previous + STEP if following is None else (previous + following) // 2
        if prefix <= previous or (following is not None and prefix >= following) or prefix > 9999:
            raise SpecError("no free prefix for '## %s' between %04d and %s"
                            % (title, previous, "%04d" % following if following is not None else "9999"))
        prefixes.append(prefix)
        previous = prefix
    return prefixes


def split_text(text: str, existing: dict = None) -> Split:
    """Split a whole specification into files. With `existing` (a folder's files), sections keep their names by title
    and unnumbered entries take its next-* names in order. A history line beginning "Changes in <version> (" with no
    blank line before it starts an entry; the blank line is restored and noted in `restored`."""
    if "\r" in text:
        raise SpecError("line %d: a carriage return (CRLF)" % (text[:text.index("\r")].count("\n") + 1))
    if not text.endswith("\n"):
        raise SpecError("line %d: no newline at the end" % (text.count("\n") + 1))
    lines = text[:-1].split("\n")
    for i in range(1, len(lines)):
        if lines[i] == "" and lines[i - 1] == "":
            raise SpecError("line %d: a doubled blank line" % (i + 1))
    if not lines[0].startswith("# ") or len(lines) < 3 or lines[1] != "":
        raise SpecError("line 1: the text must begin with a '# ' title and one blank line")
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    if not starts:
        raise SpecError("no '## ' section")
    for i in starts:
        if lines[i - 1] != "":
            raise SpecError("line %d: no blank line before '%s'" % (i + 1, lines[i]))

    entries, restored = [], []
    for i in range(2, starts[0]):
        match = ENTRY.match(lines[i])
        if match:
            if lines[i - 1] != "":
                restored.append("line %d: blank line restored before Changes in %s" % (i + 1, match.group(1)))
            entries.append((match.group(1), i, [lines[i]]))
        elif not entries:
            raise SpecError("line %d: the history must begin with 'Changes in <version> ('" % (i + 1))
        else:
            entries[-1][2].append(lines[i])

    files, labels = {}, set()
    nexts = sorted(p for p in (existing or {}) if NEXT_NAME.fullmatch(p))
    unnumbered = []
    for label, i, body in entries:
        if label.endswith(".x"):
            if len(unnumbered) < len(nexts):
                path = nexts[len(unnumbered)]
            else:
                k = len(unnumbered) + 1
                while "changes/next-%d.md" % k in nexts or "changes/next-%d.md" % k in unnumbered:
                    k += 1
                path = "changes/next-%d.md" % k
            unnumbered.append(path)
        else:
            if label in labels:
                raise SpecError("line %d: a second entry for %s" % (i + 1, label))
            labels.add(label)
            path = "changes/%s.md" % label
        files[path] = _block(body)
    if unnumbered != sorted(unnumbered):
        raise SpecError("the unnumbered entries would be named %s, which assemble in another order; name them in "
                        "the text's order" % ", ".join(unnumbered))

    titles = [lines[i][3:] for i in starts]
    for k, title in enumerate(titles):
        if title in titles[:k]:
            raise SpecError("line %d: a second section titled '%s'" % (starts[k] + 1, title))
    for start, end, title, prefix in zip(starts, starts[1:] + [len(lines)], titles,
                                         _section_prefixes(titles, existing)):
        files["sections/%04d-%s.md" % (prefix, slug(title))] = _block(lines[start:end])
    return Split(lines[0], files, restored)


def problems(raw: dict) -> list:
    """What is wrong with a folder's files (path -> bytes), one line each; empty when they assemble losslessly."""
    found, versions, prefixes = [], {}, {}
    for path in sorted(raw):
        numbered, section = NUMBERED_NAME.fullmatch(path), SECTION_NAME.fullmatch(path)
        if not (numbered or section or NEXT_NAME.fullmatch(path)):
            found.append("%s: the name is not changes/<version>.md, changes/next-<slug>.md or "
                         "sections/<4 digits>-<slug>.md" % path)
            continue
        try:
            text = raw[path].decode("utf-8")
        except UnicodeDecodeError:
            found.append("%s: not UTF-8" % path)
            continue
        faults = []
        if "\r" in text:
            faults.append("CRLF line endings")
        if not text.strip("\r\n"):
            faults.append("empty")
        elif not text.endswith("\n"):
            faults.append("no newline at its end")
        elif text.endswith("\n\n"):
            faults.append("a blank line at its end")
        if text.startswith("\n"):
            faults.append("a blank line at its start")
        if "\n\n\n" in text:
            faults.append("a doubled blank line")
        lines = text.split("\n")
        if section:
            if not lines[0].startswith("## ") or sum(line.startswith("## ") for line in lines) != 1:
                faults.append("must hold exactly one ## line, its first")
            prefixes.setdefault(section.group(1), []).append(path)
        else:
            match = ENTRY.match(lines[0])
            if not match:
                faults.append("does not begin 'Changes in <version> ('")
            elif numbered and match.group(1) != numbered.group(1):
                faults.append("names %s, its file name says %s" % (match.group(1), numbered.group(1)))
            elif not numbered and not match.group(1).endswith(".x"):
                faults.append("an unnumbered entry (next-*) names %s; it takes a number only at integration"
                              % match.group(1))
            if any(ENTRY.match(line) for line in lines[1:]):
                faults.append("holds a second entry")
            if any(line.startswith("## ") for line in lines):
                faults.append("holds a ## line")
            if numbered:
                versions.setdefault(parse_version(numbered.group(1)), []).append(path)
        found.extend("%s: %s" % (path, fault) for fault in faults)
    found.extend("duplicate version %s: %s" % (".".join(map(str, v)), ", ".join(paths))
                 for v, paths in sorted(versions.items()) if len(paths) > 1)
    found.extend("duplicate section prefix %s: %s" % (prefix, ", ".join(paths))
                 for prefix, paths in sorted(prefixes.items()) if len(paths) > 1)
    if raw and not versions:
        found.append("no numbered release entry")
    return found


def read_tree(spec_root: Path) -> dict:
    """Every file under spec_root, as relative path -> bytes; problems() names any that is not directly in changes/
    or sections/, so a misplaced entry is never left out without a word."""
    if not spec_root.is_dir():
        return {}
    return {path.relative_to(spec_root).as_posix(): path.read_bytes()
            for path in sorted(spec_root.rglob("*")) if path.is_file()}


def write_tree(spec_root: Path, files: dict) -> None:
    for folder in ("changes", "sections"):
        if (spec_root / folder).is_dir() and any((spec_root / folder).iterdir()):
            raise SpecError("%s already holds files" % (spec_root / folder))
    for path, text in files.items():
        (spec_root / path).parent.mkdir(parents=True, exist_ok=True)
        (spec_root / path).write_bytes(text.encode("utf-8"))


def _title_base(root: Path) -> str:
    return (root / "SPEC.md").read_bytes().decode("utf-8").split("\n", 1)[0]


def check_tree(root: Path) -> list:
    """Problems of root's index and spec folder, then the round trip: splitting the assembled text must give back the
    same files and restore nothing."""
    if not (root / "SPEC.md").is_file():
        return ["SPEC.md: missing"]
    if not _title_base(root).startswith("# "):
        return ["SPEC.md: the first line must be the '# ' title"]
    if re.search(r"\s\d+(?:\.\d+)*\s*$", _title_base(root)):
        return ["SPEC.md: the first line carries a version number; the title's number comes from the newest entry "
                "in spec/changes/, so the index's first line never changes"]
    raw = read_tree(root / "spec")
    if not raw:
        return ["spec/changes and spec/sections: missing or empty"]
    found = problems(raw)
    if found:
        return found
    files = {path: data.decode("utf-8") for path, data in raw.items()}
    try:
        again = split_text(assemble_files(_title_base(root), files), existing=files)
    except SpecError as error:
        return ["the assembled text does not split: %s" % error]
    differing = sorted(set(files) ^ set(again.files)) or [p for p in sorted(files) if files[p] != again.files[p]]
    if differing or again.restored:
        return ["the assembled text does not split back into the same files: %s"
                % ", ".join(differing or again.restored)]
    return []


def assemble(root: Path = ROOT) -> str:
    found = check_tree(root)
    if found:
        raise SpecError("; ".join(found))
    raw = read_tree(root / "spec")
    return assemble_files(_title_base(root), {path: data.decode("utf-8") for path, data in raw.items()})


def _digest(text: str) -> str:
    data = text.encode("utf-8")
    return "%d bytes, sha256 %s, %d lines" % (len(data), hashlib.sha256(data).hexdigest(), text.count("\n"))


def _outline(text: str) -> tuple:
    """(section titles, entry labels) in the order the text gives them."""
    lines = text.split("\n")
    first = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    labels = [m.group(1) for m in (ENTRY.match(line) for line in lines[2:first]) if m]
    return [line[3:] for line in lines[first:] if line.startswith("## ")], labels


def _beside(kind: str, mine: list, theirs: list) -> list:
    out = ["%s: %d assembled, %d in the original" % (kind, len(mine), len(theirs))]
    for k in range(max(len(mine), len(theirs))):
        a = mine[k] if k < len(mine) else "(none)"
        b = theirs[k] if k < len(theirs) else "(none)"
        out.append("  = %s" % a if a == b else "  != %s | original: %s" % (a, b))
    return out


def against(assembled: str, original: str) -> tuple:
    """Compare the assembled text with an original whole SPEC.md. The original's missing entry boundaries (a history
    line beginning "Changes in <version> (" with no blank line before it) are restored first and named; everything
    else must be byte-identical. Returns (identical, report lines)."""
    report = ["original: " + _digest(original)]
    lines = original[:-1].split("\n") if original.endswith("\n") else original.split("\n")
    first = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    glued = [i for i in range(3, first) if ENTRY.match(lines[i]) and lines[i - 1] != ""]
    for i in glued:
        report.append("restored: line %d: blank line restored before Changes in %s"
                      % (i + 1, ENTRY.match(lines[i]).group(1)))
    for i in reversed(glued):
        lines.insert(i, "")
    expected = "\n".join(lines) + ("\n" if original.endswith("\n") else "")
    if glued:
        report.append("original with the restored boundaries: " + _digest(expected))
    report.append("assembled: " + _digest(assembled))
    mine, theirs = _outline(assembled), _outline(expected)
    report += _beside("sections", mine[0], theirs[0]) + _beside("entries", mine[1], theirs[1])
    if assembled == expected:
        report.append("identical: the assembled text equals the original%s"
                      % (" with %d restored boundaries" % len(glued) if glued else ""))
        return True, report
    a, b = assembled.split("\n"), expected.split("\n")
    k = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
    where = next((line for line in reversed(b[:k + 1]) if line.startswith("## ")), None)
    if where is None:
        where = next((line for line in reversed(b[:k + 1]) if ENTRY.match(line)), "the title")
    report.append("DIFFERENT: first at line %d, in '%s': assembled %r | original %r"
                  % (k + 1, where[:80], a[k] if k < len(a) else "(end)", b[k] if k < len(b) else "(end)"))
    return False, report


def main(argv: list = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="python -m second_order.spec_files",
                                     description="Assemble, split and check the specification kept in spec/.")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("assemble", help="print or write the whole specification")
    one.add_argument("--root", type=Path, default=ROOT)
    one.add_argument("--out", type=Path)
    two = commands.add_parser("split", help="split a whole specification into a spec folder")
    two.add_argument("source", type=Path)
    two.add_argument("--into", type=Path, required=True, help="a spec folder (it gets changes/ and sections/)")
    two.add_argument("--names-from", type=Path, help="a spec folder whose section and next-* names are kept")
    three = commands.add_parser("check", help="check the spec folder; with --against, compare with a git ref's SPEC.md")
    three.add_argument("--root", type=Path, default=ROOT)
    three.add_argument("--against", metavar="REF")
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return int(stop.code or 0)
    try:
        if args.command == "assemble":
            text = assemble(args.root)
            if args.out:
                args.out.write_bytes(text.encode("utf-8"))
            elif hasattr(sys.stdout, "buffer"):
                sys.stdout.flush()
                sys.stdout.buffer.write(text.encode("utf-8"))
            else:
                sys.stdout.write(text)
            return 0
        if args.command == "split":
            existing = None
            if args.names_from:
                if not any((args.names_from / folder).is_dir() for folder in ("changes", "sections")):
                    print("error: --names-from %s holds no changes/ or sections/ folder (give a spec folder, such as "
                          "spec)" % args.names_from)
                    return 2
                existing = {p: d.decode("utf-8") for p, d in read_tree(args.names_from).items()}
            split = split_text(args.source.read_bytes().decode("utf-8"), existing=existing)
            write_tree(args.into, split.files)
            for note in split.restored:
                print("restored: " + note)
            print("wrote %d entries and %d sections to %s"
                 % (sum(p.startswith("changes/") for p in split.files),
                    sum(p.startswith("sections/") for p in split.files), args.into))
            return 0
        found = check_tree(args.root)
        for line in found:
            print(line)
        if found:
            return 1
        if not args.against:
            raw = read_tree(args.root / "spec")
            print("ok: %d entries, %d sections" % (sum(p.startswith("changes/") for p in raw),
                                                  sum(p.startswith("sections/") for p in raw)))
            return 0
        shown = subprocess.run(["git", "-C", str(args.root), "show", "%s:SPEC.md" % args.against],
                               capture_output=True)
        if shown.returncode != 0:
            message = shown.stderr.decode("utf-8", "replace").strip().splitlines()
            print("error: git show %s:SPEC.md failed: %s" % (args.against, message[0] if message else "no output"))
            return 2
        identical, report = against(assemble(args.root), shown.stdout.decode("utf-8"))
        for line in report:
            print(line)
        return 0 if identical else 1
    except (SpecError, OSError, UnicodeDecodeError) as error:
        print("error: %s" % error)
        return 2


if __name__ == "__main__":
    sys.exit(main())
