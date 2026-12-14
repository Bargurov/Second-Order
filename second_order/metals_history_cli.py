"""Offline command line for copper history.

Run as `python -m second_order.metals_history_cli ...`. Nothing here fetches anything: retain reads the owner's inbox,
status, coverage, annual and long-history only read. --root has no default anywhere.
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from second_order import metals_history_coverage as cov
from second_order.metals_history_annual import annual_history
from second_order.metals_history_long import long_history
from second_order.metals_history_content import (ContentRefused, MONTH, canonical_sha256, check_checklist, check_inventory,
                                                 load_strict)
from second_order.metals_history_registry import GRADES, RegistryRefused, retain, verified_documents

CHECKLISTS = Path(__file__).resolve().parents[1] / "content" / "metals-history" / "checklists"
PILOT = "copper-mis-pilot-01"
PILOT_HASH = "ae0efb0c90fae77ecf04807d6c72e4a9e7cf354826c41ac8f8b9d9d63ef61aa1"
INVENTORY_HASH = "0193900aa08ed3dc4e3b16c10d25d38e48d949d3a7293cfa34e2024385aaa3b5"


def _trusted_checklists():
    for path in sorted(CHECKLISTS.glob("*.json")):
        checklist = check_checklist(load_strict(path))
        if (path.stem == PILOT or checklist["approval_id"] == PILOT) and canonical_sha256(checklist) != PILOT_HASH:
            raise ContentRefused("the copper pilot checklist differs from the reviewed version")
        yield checklist

_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


class Usage(Exception):
    """A malformed argument: exit code 2."""


class Refused(Exception):
    """A record or a root was refused: exit code 2, printed as 'refused: <reason>'."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Usage(message)


def _month(text: str) -> str:
    if not MONTH.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a month YYYY-MM")
    return text


def _day(text: str) -> date:
    if not _DATE.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a date YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a real date")


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="python -m second_order.metals_history_cli",
                     description="Check monthly copper documents and read annual USGS copper history offline.")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)
    r = sub.add_parser("retain", help="retain the owner's downloads from the inbox, with provenance")
    r.add_argument("--checklist", required=True, type=Path)
    r.add_argument("--inbox", required=True, type=Path)
    r.add_argument("--root", required=True, type=Path)
    r.add_argument("--downloaded-on", required=True, type=_day, metavar="YYYY-MM-DD")
    r.add_argument("--route", action="append", default=[], metavar="N=primary|fallback")
    r.add_argument("--downloaded", action="append", default=[], metavar="N=YYYY-MM-DD")
    s = sub.add_parser("status", help="what the registry holds, with each document's derived grade")
    s.add_argument("--root", required=True, type=Path)
    annual = sub.add_parser("annual", help="read verified U.S. copper MCS CSV vintages as annual context (JSON)")
    annual.add_argument("--root", required=True, type=Path, help="the retained sector-sources/copper folder")
    long = sub.add_parser("long-history", help="read DS-140 copper production, annual 1900–2020 (JSON)")
    long.add_argument("--root", required=True, type=Path, help="folder with the DS-140 workbook and receipt.json")
    c = sub.add_parser("coverage", help="the lanes and the eligible-years arithmetic, for the owner's review")
    c.add_argument("--inventory", required=True, type=Path)
    c.add_argument("--root", type=Path)
    c.add_argument("--last", type=_month, metavar="YYYY-MM")
    c.add_argument("--break", dest="breaks", action="append", default=[], type=_month, metavar="YYYY-MM")
    c.add_argument("--assume-combined", choices=("months", "totals"))
    return parser


def _pairs(values, what, valid, convert):
    out = {}
    for value in values:
        number, equals, rest = value.partition("=")
        if not equals or not number or not rest:
            raise Usage(f"{what} {value!r} must look like N=value")
        if number in out:
            raise Usage(f"{what} given twice for {number}")
        out[number] = convert(rest)
    return out


# ----- retain -------------------------------------------------------------------------------------------------------

def _routes(values, numbers):
    def convert(text):
        if text not in ("primary", "fallback"):
            raise Usage(f"--route value {text!r} must be primary or fallback")
        return text
    out = _pairs(values, "--route", None, convert)
    unknown = sorted(set(out) - numbers)
    if unknown:
        raise Usage("--route names an item that is not in the checklist: " + ", ".join(unknown))
    return out


def _dates(values, numbers):
    def convert(text):
        if not _DATE.fullmatch(text):
            raise Usage(f"--downloaded date {text!r} is not YYYY-MM-DD")
        try:
            return date.fromisoformat(text)
        except ValueError:
            raise Usage(f"--downloaded date {text!r} is not a real date")
    out = _pairs(values, "--downloaded", None, convert)
    unknown = sorted(set(out) - numbers)
    if unknown:
        raise Usage("--downloaded names an item that is not in the checklist: " + ", ".join(unknown))
    return out


def _grade_note(entry: dict) -> str:
    """The grade, with what its check said and whether this run wrote the record."""
    check = entry["check"]
    if check is None:
        said = "no check was available"
    elif check["match"]:
        said = f"{check['kind']} matched"
    else:
        said = f"{check['kind']} did not match"
    return f"{entry['grade']} ({said}; {'recorded' if entry['record_written'] else 'record already existed'})"


def _run_retain(args, now, out) -> int:
    try:
        checklist = check_checklist(load_strict(args.checklist))
        if canonical_sha256(checklist) not in {canonical_sha256(c) for c in _trusted_checklists()}:
            raise ContentRefused("no matching committed checklist")
    except (ContentRefused, OSError) as error:
        raise Refused(f"the checklist {args.checklist} was refused: {error}")
    numbers = {item["n"] for item in checklist["items"]}
    routes = _routes(args.route, numbers)
    dates = _dates(args.downloaded, numbers)
    try:
        result = retain(args.inbox, args.root, checklist, routes, dates, args.downloaded_on, now)
    except RegistryRefused as error:
        print(f"refused: {error}", file=out)
        return 1
    print(f"retained: {len(result['retained'])}", file=out)
    for e in result["retained"]:
        print(f"  {e['item']}  {e['file']}  {e['sha256'][:12]}  {e['route']}  {_grade_note(e)}", file=out)
    print(f"already recorded: {len(result['already_recorded'])}", file=out)
    for e in result["already_recorded"]:
        print(f"  {e['item']}  {e['file']}  {e['sha256'][:12]}  {e['route']}  {_grade_note(e)}", file=out)
    print(f"refused: {len(result['refused'])}", file=out)
    for e in result["refused"]:
        print(f"  {e['item'] or '-'}  {e['file']}: {e['why']}", file=out)
    print(f"unmatched files: {len(result['unmatched'])}", file=out)
    for name in result["unmatched"]:
        print(f"  {name}", file=out)
    print(f"missing items: {len(result['missing'])}", file=out)
    for n in result["missing"]:
        print(f"  {n}", file=out)
    print(f"report: {result['report_path']}", file=out)
    return 1 if result["refused"] or result["missing"] else 0


# ----- status -------------------------------------------------------------------------------------------------------

def _run_status(args, out) -> int:
    root = args.root
    try:
        documents = list(verified_documents(root, _trusted_checklists(), allow_missing=True))
        attention = _needs_attention(root)
    except (RegistryRefused, ContentRefused, OSError) as error:
        print(f"refused: {error}", file=out)
        return 1
    print(f"documents: {len(documents)}", file=out)
    grades = Counter(d[2]["grade"] for d in documents)
    for grade in GRADES:
        if grades[grade]:
            print(f"grade {grade}: {grades[grade]}", file=out)
    hosts = Counter(h for d in documents for h in {r["host"] for _, r in d[1]})
    for host in sorted(hosts):
        print(f"host {host}: {hosts[host]}", file=out)
    approvals = Counter(a for d in documents for a in {r["approval_id"] for _, r in d[1]})
    for approval in sorted(approvals):
        print(f"approval {approval}: {approvals[approval]}", file=out)
    for sha, records, derived in documents:
        names = ", ".join(f"{r['route']} on {r['host']}" for _, r in records)
        line = (f"{records[0][1]['file_name']}  {sha[:12]}  {derived['grade']}  from {', '.join(derived['from'])}  "
                f"retrievals {len(records)} ({names})")
        if derived["mismatches"]:
            line += f"  mismatches {derived['mismatches']}"
        print(line, file=out)
    if attention:
        print(f"needs attention: {len(attention)} (listed only; nothing is changed)", file=out)
        for text in attention:
            print(f"  {text}", file=out)
    return 0


def _needs_attention(root: Path) -> list:
    """What an interrupted run leaves behind. Read only."""
    found = []
    documents = root / "documents"
    records = root / "retrievals"
    document_names = sorted(p for p in documents.iterdir() if p.is_file()) if documents.is_dir() else []
    held = {p.name.split(".")[0] for p in document_names if not p.name.startswith(".tmp-")}
    recorded = {p.name for p in records.iterdir() if p.is_dir() and any(p.glob("*.json"))} if records.is_dir() else set()
    for sha in sorted(held - recorded):
        found.append(f"document without a retrieval record: {sha[:12]}")
    for sha in sorted(recorded - held):
        found.append(f"retrieval records without their document: {sha[:12]}")
    for path in document_names:
        if path.name.startswith(".tmp-"):
            found.append(f"leftover temporary file: documents/{path.name}")
    return found


# ----- coverage -----------------------------------------------------------------------------------------------------

def _held_issue_ids(root: Path, inventory: dict) -> tuple:
    held, grades, mismatches = set(), {}, 0
    ids = {i["issue_id"] for i in inventory["issues"]}
    files = {(i["issue_id"], f["file_name"], f["original_url"]) for i in inventory["issues"] for f in i["files"]}
    for _, records, derived in verified_documents(root, _trusted_checklists()):
        record = records[0][1]
        issue = record["issue_id"]
        if issue not in ids:
            continue
        if inventory["series"] == "usgs-mis-cu" and (issue, record["file_name"], record["original_url"]) not in files:
            raise RegistryRefused(f"{issue}: document does not belong to this inventory")
        held.add(issue)
        grades.setdefault(derived["grade"], set()).add(issue)
        mismatches += derived["mismatches"]
    return held, grades, mismatches


def _verified_route(issue: dict) -> bool:
    for file in issue["files"]:
        for entry in file["hosts"]:
            if (entry["host"] == "usgs-s3" and entry["evidence"] in ("V-head", "V")) or \
                    (entry["host"] == "web-archive" and entry["evidence"] == "V-cap"):
                return True
    return False


def _ranges(months) -> str:
    months = sorted(months)
    if not months:
        return "none"
    runs, start, prev = [], months[0], months[0]
    for m in months[1:]:
        if cov.month_index(m) == cov.month_index(prev) + 1:
            prev = m
            continue
        runs.append((start, prev))
        start = prev = m
    runs.append((start, prev))
    return ", ".join(a if a == b else f"{a}..{b}" for a, b in runs)


def _table_lines(lane: dict, note: str, out):
    for label, key in (("stocks", "stocks"), ("use", "use")):
        held, missing = lane[key]["held"], lane[key]["not_established"]
        print(f"  {label}: held {len(held)}, not established {len(missing)} ({_ranges(missing)}){note}", file=out)


def _run_coverage(args, out) -> int:
    if args.root is not None and not args.root.is_dir():
        raise Refused(f"the root {args.root} is not a folder")
    try:
        inventory = check_inventory(load_strict(args.inventory))
        if inventory["series"] == "usgs-mis-cu" and canonical_sha256(inventory) != INVENTORY_HASH:
            raise ContentRefused("the copper inventory differs from the reviewed version")
        if args.root:
            held_ids, grades, mismatches = _held_issue_ids(args.root, inventory)
    except (ContentRefused, RegistryRefused, OSError) as error:
        raise Refused(f"{error}")
    if args.root:
        retrievable = lambda issue: issue["issue_id"] in held_ids
        basis = "retrievable: a retrieval record under the root and rechecked document bytes, all five grades accepted"
    else:
        retrievable = _verified_route
        basis = ("retrievable: a verified route (V-head or V on usgs-s3, or V-cap on web-archive); evidence L, S or "
                 "U is never a verified route")
    assumption = args.assume_combined
    note = f"; assuming combined issues print {assumption}" if assumption else ""
    breaks = sorted(set(args.breaks))
    latest = cov.lane_months(inventory, retrievable, "latest", assumption)
    last = args.last or latest["as_of"]
    print(f"inventory {inventory['series']} read on {inventory['read_on']}", file=out)
    issues = inventory["issues"]
    gaps = [i["issue_id"] for i in issues if not _verified_route(i)]
    print(f"{len(issues)} issues, {len(issues) - len(gaps)} with route evidence, {len(gaps)} unresolved", file=out)
    print(f"unresolved issues: {', '.join(gaps) or 'none'}", file=out)
    print(f"{len(inventory['not_established'])} unestablished months, {len(inventory['not_posted'])} not posted", file=out)
    print("Window estimates only, no monthly observations verified. No eligibility decision.", file=out)
    if args.root:
        print(f"retained issues: {len(held_ids)}, disclosed mismatches: {mismatches}", file=out)
        for grade in GRADES:
            if grade in grades:
                print(f"{grade}: {', '.join(sorted(grades[grade]))}", file=out)
    print(basis, file=out)
    print(f"last month {last}; breaks {', '.join(breaks) if breaks else 'none'}"
          + (f"; assuming combined issues print {assumption}" if assumption else ""), file=out)
    print("", file=out)
    print(f"latest lane (the reference lane) as of {latest['as_of']}:", file=out)
    _table_lines(latest, note, out)
    pool = cov.eligible_years(latest["stocks"]["held"], latest["use"]["held"], last, breaks, latest["availability"])
    print("", file=out)
    print(f"eligible years per target month (latest lane, stocks and use jointly{note}):", file=out)
    print("  eligible_years: [" + ",".join(str(pool[m]) for m in range(1, 13)) + "]", file=out)
    result = cov.go_no_go(pool)
    print(f"  limiting calendar month: {result['limiting_month']} with {result['eligible_years']} eligible years",
          file=out)
    print(f"  verdict: {result['verdict']}", file=out)
    print(f"  {result['text']}", file=out)
    print("  arithmetic for the owner's review; not a go/no-go decision", file=out)
    first = cov.lane_months(inventory, retrievable, "first_published", assumption)
    print("", file=out)
    print(f"first_published lane as of {first['as_of']} (separate; never matched on):", file=out)
    _table_lines(first, note, out)
    reprint = cov.january_reprint_set(inventory, retrievable)
    print("", file=out)
    print("January-reprint subset (feasibility only: not an engine lane; no parity with latest assumed):", file=out)
    print(f"  issues: {', '.join(reprint['issues']) or 'none'}", file=out)
    print(f"  uncovered months: {len(reprint['uncovered'])} ({_ranges(reprint['uncovered'])})", file=out)
    if reprint["unknown_windows"]:
        print(f"  listed with unknown windows: {', '.join(reprint['unknown_windows'])}", file=out)
    print("", file=out)
    print(f"issues with unknown windows (latest lane{note}): {', '.join(latest['unknown_issues']) or 'none'}",
          file=out)
    print(f"months resting on rule-2019 (latest lane{note}): {len(latest['rule_2019_months'])} "
          f"({_ranges(latest['rule_2019_months'])})", file=out)
    return 0


# ----- entry --------------------------------------------------------------------------------------------------------

def main(argv=None, now: datetime = None) -> int:
    out = sys.stdout
    try:
        args = _build_parser().parse_args(argv)
        if args.command == "retain":
            return _run_retain(args, now or datetime.now(timezone.utc), out)
        if args.command == "status":
            return _run_status(args, out)
        if args.command in ("annual", "long-history"):
            try:
                report = annual_history(args.root) if args.command == "annual" else long_history(args.root)
            except (OSError, ValueError, csv.Error) as error:
                raise Refused(f"annual copper history: {error}") from error
            print(json.dumps(report, indent=2, allow_nan=False), file=out)
            return 0
        return _run_coverage(args, out)
    except Usage as error:
        print(f"usage error: {error}", file=sys.stderr)
        return 2
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except SystemExit as stop:
        return stop.code if isinstance(stop.code, int) else 0


if __name__ == "__main__":
    sys.exit(main())
