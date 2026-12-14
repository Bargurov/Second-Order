import assert from "node:assert/strict";
import { test } from "node:test";
import { changeText, checkedExposure } from "../src/issuerEngine.ts";

function sample() {
  const source = {
    id: "release-2026q3", title: "Example", date: "2026-10-22", date_kind: "Dateline",
    url: "https://www.sec.gov/Archives/edgar/data/1035002/example.htm", state: "verified",
    period_end: "2026-09-30", sha256: "a".repeat(64), retrieved_at: "2026-11-10T10:00:00Z",
  };
  const cell = (key: string, year: number) => ({
    id: `r3-${key}-q3-${year}`, source: source.id, value: String(year), display: String(year),
    period: { label: `Q3 ${year}`, kind: "quarter", start: `${year}-07-01`, end: `${year}-09-30` },
    page: 1, printed_page: "1", location: "Table", row: key, column: "Three Months Ended September 30, " + year,
  });
  const keys = ["refining-margin-per-bbl", "throughput-total", "rec-refining-oi"];
  return {
    view_version: "issuer-exposure-1", company: "valero", name: "Valero Energy", provider_called: false,
    release: source, filing: { ...source, id: "10q-2026q3", date: "2026-10-28" },
    rows: keys.map((id, i) => ({
      id, prior: cell(id, 2025), current: cell(id, 2026), metric: "Example", basis: "segment:refining",
      non_gaap: i === 0, delta: "1", problem: null, candidates: [],
      unit: ["USD per barrel", "thousand barrels per day", "USD millions"][i],
    })),
    passages: ["distillate", "gasoline", "throughput"].map(id => ({
      id: "q3-p-refining-q3-" + id, page: 3, printed_page: "1", location: "MD&A", quote: "Example", title: id,
    })),
  };
}

test("re-checks the issuer, sources, exact changes and period pins", () => {
  const body = sample();
  assert.ok(checkedExposure(body, "valero"));
  assert.equal(checkedExposure(body, "fcx"), null);
  for (const mutate of [
    (data: typeof body) => data.rows[0].current.period.start = "2026-01-01",
    (data: typeof body) => data.rows[1].delta = "1.00001",
    (data: typeof body) => data.rows[1].prior.display = "(2025)",
    (data: typeof body) => data.rows[1].unit = "barrels",
    (data: typeof body) => data.rows[0].current.source = "10q-2026q3",
    (data: typeof body) => data.rows[0].non_gaap = false,
    (data: typeof body) => data.release.state = "missing",
    (data: typeof body) => data.filing.state = "changed",
    (data: typeof body) => data.release.url = "https://example.org/",
    (data: typeof body) => data.rows.reverse(),
  ]) {
    const candidate = sample();
    mutate(candidate);
    assert.equal(checkedExposure(candidate, "valero"), null);
  }
});

test("allows a verified side to remain visible when the other is withheld", () => {
  const data = sample();
  Object.assign(data.rows[0], { prior: null, delta: null, problem: "Baseline missing." });
  assert.ok(checkedExposure(data, "valero"));
  Object.assign(data.rows[0], { delta: "1" });
  assert.equal(checkedExposure(data, "valero"), null);
});

test("formats decimal text without rounding or dropping precision", () => {
  assert.equal(changeText("10.20"), "+10.20");
  assert.equal(changeText("-12345"), "−12,345");
  assert.equal(changeText("0.00"), "0.00");
  assert.equal(changeText(null), "—");
});
