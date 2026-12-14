"""The one approved GET for check 1 (approval treasury-par-yield-2026-check-1). One request: no retry, no redirect."""
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
import httpx

URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
       "?data=daily_treasury_yield_curve&field_tdr_date_value=2026")
root = Path(sys.argv[1])
requested = datetime.now(timezone.utc)
folder = root / requested.strftime("%Y%m%dT%H%M%SZ")
folder.mkdir(parents=True, exist_ok=False)
headers = {"User-Agent": "SecondOrder/0.1 (local research tool; one-off Treasury par yield inspection)",
           "Accept-Encoding": "identity"}
record = {"record_version": "source-inspection-0.1", "approval_id": "treasury-par-yield-2026-check-1",
          "purpose": "Check 1 of docs/superpowers/specs/2026-12-12-daily-h15-rejection-checks.md",  # (private; not in the public repository)
          "url": URL, "method": "GET", "request_headers": headers, "retries": 0, "follow_redirects": False,
          "tls_verified": True, "terms": "U.S. Department of the Treasury data: public domain",
          "requested_at": requested.isoformat()}
try:
    with httpx.Client(follow_redirects=False, timeout=60.0, verify=True) as client:
        response = client.get(URL, headers=headers)
    body = response.content
    record.update(received_at=datetime.now(timezone.utc).isoformat(), http_status=response.status_code,
                  http_version=response.http_version,
                  response_headers={k: v for k, v in response.headers.items()
                                    if k.lower() in {"content-type", "content-length", "content-encoding", "date",
                                                     "last-modified", "etag", "location", "cache-control"}},
                  bytes=len(body), sha256=hashlib.sha256(body).hexdigest(), outcome="received")
    if response.status_code == 200:
        (folder / "response.xml").write_bytes(body)
        record["file"] = "response.xml"
    else:
        record["outcome"] = "not_kept_status_not_200"
except httpx.HTTPError as exc:
    record.update(outcome="failed", error=f"{type(exc).__name__}: {exc}")
(folder / "acquisition.json").write_bytes((json.dumps(record, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
print(json.dumps({k: record.get(k) for k in ("requested_at", "received_at", "http_status", "outcome", "bytes", "sha256",
                                                "response_headers")}, indent=1))
print("folder", folder)
