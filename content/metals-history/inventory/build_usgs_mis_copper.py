#!/usr/bin/env python3
"""One-off generator for content/metals-history/inventory/usgs-mis-copper.json (the USGS copper MIS issue inventory).

It reads only the lists embedded below (nothing else on disk, no network) and writes the JSON with LF line endings and
one trailing newline, to the path given as its one argument (default: usgs-mis-copper.json beside this script). It
never overwrites: an existing file is refused. It is run once and is not imported by any module; a test runs it as a
script into a temporary folder and compares the bytes with the committed file.

Where each list comes from (all read on 2026-12-13, nothing downloaded):
- CAPTURES: the Internet Archive capture-index dumps of minerals.usgs.gov and minerals.er.usgs.gov (a status-200 line
  per original address), reduced to the issue file names. A file has V-cap on web-archive only if its original name has
  one there.
- SEARCH_NAMED: the search excerpts that name a file on the USGS archive host (apps.usgs.gov), evidence S.
- the open S3 host (usgs-s3), June 2017 to September 2025: the HEAD results (V-head), the live copper page (V), the
  archived page listings (L) and one inferred name (U), as the research notes and the inventory's section 1 record.
- LISTED: the months an archived page listing names for 1996 to 2004 (the others are not established).
Evidence per file: V-head only where a HEAD request returned 200 for that file; V where it was opened or is linked
from the live page; V-cap a status-200 capture; L named only in an archived page listing; S a search excerpt; U
inferred. An issue counts as V-head when any file is, otherwise as V when any is. Nothing is upgraded to fill a gap.
"""
import json
import sys
from pathlib import Path

VERSION = "metals-history-inventory-0.1"
SERIES = "usgs-mis-cu"
READ_ON = "2026-12-13"
ORIGIN = "minerals.usgs.gov/minerals/pubs/commodity/copper/"
S3_BASE = "https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/"

# Months with no issue established, and months not yet posted.
NOT_ESTABLISHED = [("1996-01", "1996-04"), ("1997-07", "1999-04"), ("2000-06", "2000-07"), ("2001-09", "2001-09")]
NOT_POSTED = [("2025-10", "2025-12")]
# 1996 to 2004: the months listed on archived pages of the old copper directory.
LISTED = [("1996-05", "1997-06"), ("1999-05", "2000-05"), ("2000-08", "2001-08"), ("2001-10", "2004-12")]
# Combined issues of the archive era: (first month, last month, base file name).
COMBINED = [
    ("2008-01", "2008-06", "mis-200801_02_03_04_05_06-coppe"), ("2008-07", "2008-12", "mis-200807_08_09_10_11_12-coppe"),
    ("2009-01", "2009-06", "mis-200901_02_03_04_05_06-coppe"), ("2009-07", "2009-09", "mis-200907_08_09-coppe"),
    ("2009-10", "2009-12", "mis-200910_11_12-coppe"), ("2010-01", "2010-03", "mis-201001_02_03-coppe"),
    ("2010-04", "2010-06", "mis-201004_05_06-coppe"),
]
# Combined issues with no capture: the formats a search excerpt names.
UNCAPTURED_COMBINED_EXTS = {"mis-201001_02_03-coppe": ("pdf",)}
# Files on the USGS archive host (apps.usgs.gov/minerals-information-archives/copper/mis/) named by a search excerpt.
SEARCH_NAMED = {
    "mis-200505-coppe.pdf", "mis-200506-coppe.pdf", "mis-200507-coppe.pdf", "mis-200510-coppe.pdf",
    "mis-200511-coppe.pdf", "mis-200907_08_09-coppe.pdf", "mis-200910_11_12-coppe.pdf", "mis-201001_02_03-coppe.pdf",
    "mis-201007-coppe.pdf", "mis-201009-coppe.pdf", "mis-201010-coppe.pdf", "mis-201011-coppe.pdf",
    "mis-201012-coppe.pdf", "mis-201101-coppe.pdf",
}
# Capture times (the checklist's pilot items only), by file name, on the web-archive host.
PILOT_CAPTURES = {
    "24000100.pdf": "20000824091034", "cumis0102.pdf": "20030416114728", "cumis0104.xls": "20041031054458",
    "mis-200901_02_03_04_05_06-coppe.xls": "20100603104224", "mis-201301-coppe.xlsx": "20130528083702",
    "mis-201701-coppe.xlsx": "20170427024341",
}
# The open S3 host: paths by period, file-name oddities, and what each test showed.
S3_PATHS = [("2017-06", "2018-06", "mineral-pubs/copper/"), ("2018-07", "2021-04", "s3fs-public/atoms/files/"),
            ("2021-05", "2025-09", "s3fs-public/media/files/")]
S3_NAMES = {"2018-10": ("mis-201810-coppe_0.pdf", "mis-201810-coppe_0.xlsx"),
            "2023-03": ("mis-202203-coppe_0.pdf", "mis-202203-copper.xlsx"),
            "2025-04": ("mis-202504-copper.pdf", "mis-202504-coppe.xlsx")}
# HEAD returned 200 (V-head), by format: month ranges.
# Ambiguity (final review M12): the research note records a HEAD 200 for each of 2017-09, 2017-10, 2017-11, 2018-01,
# 2018-02 and 2018-05, but does not say which file format was tested ("(pdf and xlsx)" and "(xlsx)" follow runs of
# months). Tagging that file V-head is this generator's assumption (PDF for 2017-09 to 2017-11, xlsx for 2018-01,
# 2018-02 and 2018-05). The other format is U in 2017-09 and L in the other five months (archived listing).
# The issue-level V-head stands either way.
HEAD_PDF = [("2017-06", "2017-12"), ("2018-07", "2018-07"), ("2018-10", "2018-10"), ("2019-01", "2021-12"),
            ("2022-01", "2022-01"), ("2022-06", "2022-06"), ("2022-12", "2022-12"), ("2023-01", "2023-02"),
            ("2023-04", "2023-04"), ("2023-06", "2023-06"), ("2023-09", "2023-12"), ("2025-04", "2025-04")]
HEAD_XLSX = [("2017-06", "2017-08"), ("2017-12", "2017-12"), ("2018-01", "2018-02"), ("2018-05", "2018-07"),
             ("2019-06", "2019-06"), ("2020-12", "2020-12"), ("2021-04", "2021-05"), ("2021-12", "2021-12"),
             ("2025-01", "2025-01")]
# Opened in memory and never saved (V): the issue's file, by name.
OPENED = {"mis-201912-coppe.xlsx", "mis-202001-coppe.xlsx", "mis-202212-coppe.xlsx", "mis-202506-coppe.pdf",
          "mis-20250709-coppe.pdf"}
# Linked from the live USGS copper page (V): January 2024 to June 2025.
LIVE = ("2024-01", "2025-06")
# Named only in archived page listings (L): whole issues, and the periods an archived listing covers.
S3_L_ISSUES = ["2018-03", "2018-04", "2018-08", "2018-09", "2018-11", "2018-12", "2022-02", "2022-03", "2022-04",
               "2022-05", "2022-07", "2022-08", "2022-09", "2022-10", "2022-11", "2023-05", "2023-07", "2023-08"]
S3_LISTED_PERIODS = [("2017-10", "2019-05"), ("2022-01", "2023-09")]
S3_U_ISSUES = ["2023-03"]
# The table windows reported as read (the inventory's section 2): issue -> (stocks, consumption), as (from, to).
WINDOWS_READ = {
    "2019-12": (("2018-12", "2019-12"), ("2018-12", "2019-12")),
    "2020-01": (("2019-01", "2020-01"), ("2019-01", "2020-01")),
    "2022-12": (("2021-12", "2022-12"), ("2021-12", "2022-12")),
    "2025-07/2025-09": (("2024-09", "2025-09"), ("2024-10", "2025-09")),
}
COMBINED_PRINTS = {"2025-07/2025-09": "months"}

# Status-200 captures on the two old hosts: a code for the address prefix, then the file name.
PREFIXES = {
    "a": "http://minerals.usgs.gov/minerals/pubs/commodity/copper/",
    "b": "http://minerals.usgs.gov:80/minerals/pubs/commodity/copper/",
    "c": "http://minerals.er.usgs.gov:80/minerals/pubs/commodity/copper/",
    "d": "https://minerals.usgs.gov/minerals/pubs/commodity/copper/",
    "e": "http://minerals.er.usgs.gov/minerals/pubs/commodity/copper/",
}
CAPTURES = """
b 24000100.pdf
c 24000197.pdf
c 24000297.pdf
c 24000397.pdf
c 24000497.pdf
b 24000500.pdf
c 24000596.pdf
c 24000597.pdf
b 24000599.pdf
c 24000696.pdf
c 24000697.pdf
b 24000699.pdf
c 24000796.pdf
b 24000799.pdf
c 24000896.pdf
b 24000899.pdf
c 24000996.pdf
c 24001096.pdf
b 24001099.pdf
c 24001196.pdf
b 24001199.pdf
c 24001296.pdf
b 24001299.pdf
c cumis0102.pdf
a cumis0103.pdf
a cumis0103.xls
a cumis0104.pdf
a cumis0104.xls
b cumis0105.pdf
b cumis0105.xls
b cumis0106.pdf
b cumis0106.xls
a cumis0107.pdf
a cumis0107.xls
d cumis0202.pdf
a cumis0203.pdf
b cumis0203.xls
a cumis0204.pdf
a cumis0204.xls
b cumis0205.pdf
b cumis0205.xls
b cumis0206.pdf
b cumis0206.xls
a cumis0302.pdf
a cumis0303.pdf
d cumis0303.xls
a cumis0304.pdf
a cumis0304.xls
b cumis0305.pdf
b cumis0305.xls
a cumis0306.pdf
a cumis0306.xls
a cumis0402.pdf
a cumis0403.pdf
b cumis0404.pdf
a cumis0404.xls
b cumis0405.pdf
b cumis0405.xls
a cumis0406.pdf
a cumis0406.xls
d cumis0502.pdf
b cumis0503.pdf
c cumis0503.xls
a cumis0504.pdf
a cumis0504.xls
b cumis0505.pdf
b cumis0505.xls
a cumis0506.pdf
a cumis0506.xls
a cumis0602.pdf
d cumis0603.pdf
e cumis0603.xls
a cumis0604.pdf
a cumis0604.xls
b cumis0605.pdf
b cumis0605.xls
b cumis0606.pdf
b cumis0606.xls
c cumis0702.pdf
b cumis0703.pdf
a cumis0703.xls
a cumis0704.pdf
a cumis0704.xls
b cumis0705.pdf
b cumis0705.xls
b cumis0706.pdf
b cumis0706.xls
a cumis0802.pdf
a cumis0803.pdf
a cumis0803.xls
b cumis0804.pdf
b cumis0804.xls
b cumis0805.pdf
b cumis0805.xls
b cumis0806.pdf
b cumis0806.xls
a cumis0902.pdf
a cumis0903.pdf
a cumis0903.xls
b cumis0904.pdf
b cumis0904.xls
a cumis0905.pdf
b cumis0905.xls
b cumis0906.pdf
b cumis0906.xls
a cumis1001.pdf
d cumis1002.pdf
b cumis1003.pdf
a cumis1003.xls
b cumis1004.pdf
b cumis1004.xls
a cumis1005.pdf
b cumis1005.xls
b cumis1006.pdf
b cumis1006.xls
a cumis1101.pdf
a cumis1102.pdf
a cumis1103.pdf
a cumis1103.xls
b cumis1104.pdf
b cumis1104.xls
a cumis1105.pdf
b cumis1105.xls
b cumis1106.pdf
b cumis1106.xls
a cumis1201.pdf
a cumis1202.pdf
b cumis1203.pdf
a cumis1203.xls
b cumis1204.pdf
b cumis1204.xls
a cumis1205.pdf
b cumis1205.xls
a cumis1206.pdf
a cumis1206.xls
a mis-200702-coppe.pdf
a mis-200702-coppe.xls
a mis-200703-coppe.pdf
a mis-200703-coppe.xls
a mis-200704-coppe.pdf
a mis-200704-coppe.xls
a mis-200705-coppe.pdf
a mis-200705-coppe.xls
a mis-200706-coppe.pdf
a mis-200706-coppe.xls
a mis-200707-coppe.pdf
a mis-200707-coppe.xls
a mis-200708-coppe.pdf
a mis-200708-coppe.xls
a mis-200709-coppe.pdf
a mis-200709-coppe.xls
a mis-200710-coppe.pdf
a mis-200710-coppe.xls
a mis-200711-coppe.pdf
a mis-200711-coppe.xls
a mis-200712-coppe.pdf
a mis-200712-coppe.xls
a mis-200801_02_03_04_05_06-coppe.pdf
a mis-200801_02_03_04_05_06-coppe.xls
a mis-200807_08_09_10_11_12-coppe.pdf
a mis-200807_08_09_10_11_12-coppe.xls
a mis-200901_02_03_04_05_06-coppe.pdf
a mis-200901_02_03_04_05_06-coppe.xls
a mis-200907_08_09-coppe.pdf
a mis-200907_08_09-coppe.xls
d mis-200910_11_12-coppe.pdf
a mis-201004_05_06-coppe.pdf
a mis-201004_05_06-coppe.xls
a mis-201007-coppe.pdf
a mis-201007-coppe.xls
a mis-201008-coppe.pdf
a mis-201008-coppe.xls
a mis-201009-coppe.pdf
a mis-201009-coppe.xls
a mis-201010-coppe.pdf
a mis-201010-coppe.xls
a mis-201011-coppe.pdf
a mis-201011-coppe.xls
a mis-201012-coppe.pdf
a mis-201012-coppe.xls
a mis-201101-coppe.pdf
a mis-201101-coppe.xls
a mis-201102-coppe.pdf
a mis-201102-coppe.xls
a mis-201103-coppe.pdf
a mis-201103-coppe.xls
a mis-201104-coppe.pdf
a mis-201104-coppe.xls
a mis-201105-coppe.pdf
a mis-201105-coppe.xls
a mis-201106-coppe.pdf
a mis-201106-coppe.xls
a mis-201107-coppe.pdf
a mis-201107-coppe.xls
a mis-201108-coppe.pdf
a mis-201108-coppe.xls
a mis-201109-coppe.pdf
a mis-201109-coppe.xls
a mis-201110-coppe.pdf
a mis-201110-coppe.xls
a mis-201111-coppe.pdf
a mis-201111-coppe.xls
b mis-201112-coppe.pdf
a mis-201112-coppe.xls
a mis-201201-coppe.pdf
a mis-201202-coppe.pdf
a mis-201202-coppe.xls
a mis-201203-coppe.pdf
a mis-201203-coppe.xls
a mis-201204-coppe.pdf
a mis-201204-coppe.xls
a mis-201205-coppe.pdf
a mis-201205-coppe.xls
a mis-201206-coppe.pdf
a mis-201206-coppe.xls
a mis-201207-coppe.pdf
a mis-201207-coppe.xls
a mis-201208-coppe.pdf
a mis-201208-coppe.xls
a mis-201209-coppe.pdf
a mis-201209-coppe.xls
a mis-201210-coppe.pdf
a mis-201210-coppe.xls
a mis-201211-coppe.pdf
a mis-201211-coppe.xls
a mis-201212-coppe.pdf
a mis-201212-coppe.xls
a mis-201301-coppe.pdf
a mis-201301-coppe.xlsx
a mis-201302-coppe.pdf
a mis-201302-coppe.xlsx
a mis-201303-coppe.pdf
a mis-201303-coppe.xlsx
a mis-201304-coppe.pdf
a mis-201304-coppe.xlsx
a mis-201305-coppe.pdf
a mis-201305-coppe.xlsx
a mis-201306-coppe.pdf
a mis-201306-coppe.xlsx
a mis-201307-coppe.pdf
a mis-201307-coppe.xlsx
a mis-201308-coppe.pdf
a mis-201308-coppe.xlsx
a mis-201309-coppe.pdf
a mis-201309-coppe.xlsx
b mis-201310-coppe.pdf
b mis-201310-coppe.xlsx
b mis-201311-coppe.pdf
b mis-201311-coppe.xlsx
b mis-201312-coppe.pdf
b mis-201312-coppe.xlsx
b mis-201401-coppe.pdf
b mis-201401-coppe.xlsx
b mis-201402-coppe.pdf
b mis-201402-coppe.xlsx
a mis-201403-coppe.pdf
a mis-201403-coppe.xlsx
a mis-201404-coppe.pdf
a mis-201404-coppe.xlsx
a mis-201405-coppe.pdf
a mis-201405-coppe.xlsx
a mis-201406-coppe.pdf
a mis-201406-coppe.xlsx
a mis-201407-coppe.pdf
a mis-201407-coppe.xlsx
a mis-201408-coppe.pdf
a mis-201408-coppe.xlsx
a mis-201409-coppe.pdf
a mis-201409-coppe.xlsx
a mis-201410-coppe.pdf
a mis-201410-coppe.xlsx
a mis-201411-coppe.pdf
a mis-201411-coppe.xlsx
a mis-201412-coppe.pdf
a mis-201412-coppe.xlsx
a mis-201501-coppe.pdf
a mis-201501-coppe.xlsx
a mis-201502-coppe.pdf
a mis-201502-coppe.xlsx
a mis-201503-coppe.pdf
a mis-201503-coppe.xlsx
a mis-201504-coppe.pdf
a mis-201504-coppe.xlsx
a mis-201505-coppe.pdf
a mis-201505-coppe.xlsx
a mis-201506-coppe.pdf
a mis-201506-coppe.xlsx
a mis-201507-coppe.pdf
a mis-201507-coppe.xlsx
a mis-201508-coppe.pdf
a mis-201508-coppe.xlsx
a mis-201509-coppe.pdf
a mis-201509-coppe.xlsx
a mis-201510-coppe.pdf
a mis-201510-coppe.xlsx
a mis-201511-coppe.pdf
a mis-201511-coppe.xlsx
a mis-201512-coppe.pdf
a mis-201512-coppe.xlsx
a mis-201601-coppe.pdf
a mis-201601-coppe.xlsx
a mis-201602-coppe.pdf
a mis-201602-coppe.xlsx
a mis-201603-coppe.pdf
a mis-201603-coppe.xlsx
a mis-201604-coppe.pdf
a mis-201604-coppe.xlsx
a mis-201605-coppe.pdf
a mis-201605-coppe.xlsx
a mis-201606-coppe.pdf
a mis-201606-coppe.xls
a mis-201607-coppe.pdf
a mis-201607-coppe.xlsx
a mis-201608-coppe.pdf
a mis-201608-coppe.xlsx
d mis-201609-coppe.pdf
d mis-201609-coppe.xlsx
d mis-201610-coppe.pdf
d mis-201610-coppe.xlsx
d mis-201611-coppe.pdf
d mis-201611-coppe.xlsx
d mis-201612-coppe.pdf
d mis-201612-coppe.xlsx
d mis-201701-coppe.pdf
d mis-201701-coppe.xlsx"""


def months(first, last):
    y, m = int(first[:4]), int(first[5:])
    out = []
    while "%04d-%02d" % (y, m) <= last:
        out.append("%04d-%02d" % (y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def expand(ranges):
    return [m for first, last in ranges for m in months(first, last)]


def in_ranges(month, ranges):
    return any(first <= month <= last for first, last in ranges)


def captured():
    out = {}
    for line in CAPTURES.split("\n"):
        if line.strip():
            code, name = line.split()
            out[name] = PREFIXES[code] + name
    return out


CAPTURED = captured()


def window(pair):
    return None if pair is None else {"from": pair[0], "to": pair[1]}


def issue(months_, files):
    first, last = months_[0], months_[-1]
    issue_id = first if first == last else first + "/" + last
    stocks, consumption = WINDOWS_READ.get(issue_id, (None, None))
    return {"issue_id": issue_id, "months": months_, "files": files, "printed": None,
            "windows_read": {"stocks": window(stocks), "consumption": window(consumption)},
            "combined_prints": COMBINED_PRINTS.get(issue_id)}


def file_entry(file_name, original_url, hosts):
    return {"file_name": file_name, "format": file_name.rsplit(".", 1)[1], "original_url": original_url, "hosts": hosts}


def archive_entry(name, original_name):
    """The web-archive host entry for a file whose original address carries original_name."""
    if original_name in CAPTURED:
        return {"host": "web-archive", "evidence": "V-cap", "capture": PILOT_CAPTURES.get(name)}
    return None


def early_issues():
    """1996 to 2004: the Internet Archive only (no apps.usgs.gov entry: whether it holds these years is not established)."""
    out = []
    for month in expand(LISTED):
        y, m = int(month[:4]), int(month[5:])
        stem = "2400%02d%02d" % (m, y % 100) if month < "2001-07" else "cumis%02d%02d" % (m, y % 100)
        files = []
        for ext in ("pdf", "xls"):
            name = f"{stem}.{ext}"
            if name in CAPTURED:
                files.append(file_entry(name, CAPTURED[name], [archive_entry(name, name)]))
            elif ext == "pdf":
                files.append(file_entry(name, "http://" + ORIGIN + name,
                                        [{"host": "web-archive", "evidence": "L", "capture": None}]))
        out.append(issue([month], files))
    return out


def archive_era_files(base, original, exts, uncaptured_scheme, apps_named=None):
    """Files of one archive-era issue: apps.usgs.gov (S where a search names it, else U) and the old address."""
    present = [e for e in exts if f"{original}.{e}" in CAPTURED]
    chosen = present if present else list(exts)
    files = []
    for ext in chosen:
        name, old = f"{base}.{ext}", f"{original}.{ext}"
        hosts = [{"host": "usgs-apps-archive", "evidence": "S" if name in SEARCH_NAMED else "U", "capture": None}]
        cap = archive_entry(name, old)
        if cap:
            hosts.append(cap)
        url = CAPTURED.get(old, uncaptured_scheme + "://" + ORIGIN + old)
        files.append(file_entry(name, url, hosts))
    return files


def archive_issues():
    out = {}
    in_combined = set()
    for first, last, base in COMBINED:
        in_combined |= set(months(first, last))
        exts = UNCAPTURED_COMBINED_EXTS.get(base, ("pdf", "xls"))
        files = archive_era_files(base, base, exts, "http")
        out[first] = issue(months(first, last), files)
    for month in months("2005-01", "2017-05"):
        if month in in_combined:
            continue
        y, m = int(month[:4]), int(month[5:])
        base = "mis-%04d%02d-coppe" % (y, m)
        original = "cumis%02d%02d" % (m, y % 100) if month <= "2007-01" else base
        exts = ("pdf", "xls") if y <= 2012 or month == "2016-06" else ("pdf", "xlsx")
        out[month] = issue([month], archive_era_files(base, original, exts, "https" if y == 2017 else "http"))
    return [out[k] for k in sorted(out)]


def s3_evidence(month, name, ext):
    """Evidence for one file on the S3 host, from its own test where there is one."""
    head = HEAD_PDF if ext == "pdf" else HEAD_XLSX
    if month == "2025-07":
        return "V-head" if ext == "xlsx" else "V"
    if in_ranges(month, head):
        return "V-head"
    if name in OPENED:
        return "V"
    if month in S3_L_ISSUES:
        return "L"
    if month in S3_U_ISSUES:
        return "U"
    if in_ranges(month, [LIVE]):
        return "V"
    if in_ranges(month, S3_LISTED_PERIODS):
        return "L"
    return "U"


def s3_issues():
    out = []
    for month in months("2017-06", "2025-06") + ["2025-07"]:
        combined = month == "2025-07"
        path = next(p for first, last, p in S3_PATHS if first <= (month if not combined else "2025-09") <= last)
        if combined:
            names = ("mis-20250709-coppe.pdf", "mis-20250709-coppe.xlsx")
        else:
            names = S3_NAMES.get(month) or ("mis-%s-coppe.pdf" % month.replace("-", ""),
                                            "mis-%s-coppe.xlsx" % month.replace("-", ""))
        files = [file_entry(n, S3_BASE + path + n,
                            [{"host": "usgs-s3", "evidence": s3_evidence(month, n, n.rsplit(".", 1)[1]),
                              "capture": None}]) for n in names]
        out.append(issue(months("2025-07", "2025-09") if combined else [month], files))
    return out


def build():
    issues = early_issues() + archive_issues() + s3_issues()
    return {"version": VERSION, "series": SERIES, "read_on": READ_ON, "not_established": expand(NOT_ESTABLISHED),
            "not_posted": expand(NOT_POSTED), "issues": issues}


def check_counts(record):
    issues = record["issues"]
    s3 = ["V-head" if "V-head" in ev else "V" if "V" in ev else "L" if "L" in ev else "U"
          for ev in ([h["evidence"] for f in i["files"] for h in f["hosts"] if h["host"] == "usgs-s3"]
                     for i in issues) if ev]
    assert len(issues) == 303, len(issues)
    assert len(record["not_established"]) == 29
    assert sum(1 for i in issues if len(i["months"]) > 1) == 8
    assert [s3.count(t) for t in ("V-head", "V", "L", "U")] == [63, 16, 18, 1], s3
    months_ = [m for i in issues for m in i["months"]]
    assert months_ == sorted(set(months_)) and not set(months_) & set(record["not_established"])


def render(record):
    """Pretty at the top, one issue per line: valid JSON, LF, one trailing newline."""
    def dump(value):
        return json.dumps(value, ensure_ascii=False)
    lines = ["{"]
    for key in ("version", "series", "read_on", "not_established", "not_posted"):
        lines.append(f'"{key}": {dump(record[key])},')
    lines.append('"issues": [')
    lines.append(",\n".join(dump(i) for i in record["issues"]))
    lines.append("]")
    lines.append("}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def main(argv):
    out = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().with_name("usgs-mis-copper.json")
    record = build()
    check_counts(record)
    with open(out, "xb") as handle:
        handle.write(render(record))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
