// A CBS release row (second_order/desk_releases.py, spec 2.3): one CPI month with the figures as CBS wrote them (number
// text, never computed here), read fail-closed with exactly its keys, and the words the row prints: the figures line,
// the three dates apart, the Changed line and the licence credit (spec 2.2). Nothing here says CBS approved anything.
import { need } from "./deskChains.ts";
import { formatDay, formatUtc } from "./format.ts";

export type ChangedField = "value" | "percent" | "percent_year";
export type Release = {
  series: 120010; series_name: string; series_name_he: string; period: string; value: string; base_desc: string;
  percent: string; percent_year: string; version: number; versions: number;
  changed: { fields: ChangedField[]; from_value: string; from_percent: string; from_percent_year: string;
    from_retrieved_at: string; to_retrieved_at: string } | null;
  first_retrieved_at: string; retrieved_at: string; last_held_at: string; request_url: string; answer_sha256: string;
  document: { number: string; dated: string; url: string; sha256: string } | null;
  other_bases: { base_desc: string; value: string; retrieved_at: string }[];
  credit: { product: string; extracted_on: string; info_url: string; licence_url: string };
};

type Rec = Record<string, unknown>;
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
  "November", "December"];
const FIELDS: readonly ChangedField[] = ["value", "percent", "percent_year"];
const isRec = (value: unknown): value is Rec => typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string => typeof value === "string" && value.length > 0;
const isNumberText = (value: unknown): boolean => typeof value === "string" && /^-?\d+(\.\d+)?$/.test(value);
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isInteger(value) && value >= 1;
const isSha = (value: unknown): boolean => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
const isMoment = (value: unknown): boolean => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$/.test(value) && !Number.isNaN(Date.parse(value));
const isDay = (value: unknown): boolean => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
  && !Number.isNaN(Date.parse(value));
const isHttps = (value: unknown): boolean => {
  try {
    const url = new URL(String(value));
    return url.protocol === "https:" && !url.username && !url.password && !url.port;
  } catch {
    return false;
  }
};

function exact(value: unknown, keys: readonly string[], where: string): Rec {
  need(isRec(value) && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)),
    where, "does not have exactly the expected fields");
  return value;
}

/** Reads a release block; throws a refusal naming the place and the rule, never the served value. */
export function releaseOf(value: unknown, where: string): void {
  const release = exact(value, ["series", "series_name", "series_name_he", "period", "value", "base_desc", "percent",
    "percent_year", "version", "versions", "changed", "first_retrieved_at", "retrieved_at", "last_held_at", "request_url",
    "answer_sha256", "document", "other_bases", "credit"], where);
  need(release.series === 120010, `${where}.series`, "is not the CPI series 120010");
  need(isText(release.series_name) && isText(release.series_name_he) && isText(release.base_desc), where,
    "does not name its series and base");
  need(typeof release.period === "string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(release.period), `${where}.period`,
    "is not an index month");
  need(isNumberText(release.value) && isNumberText(release.percent) && isNumberText(release.percent_year), where,
    "holds a figure that is not number text");
  need(isCount(release.version) && isCount(release.versions) && release.version <= release.versions, `${where}.version`,
    "is not a version of the versions held");
  need(isMoment(release.first_retrieved_at) && isMoment(release.retrieved_at) && isMoment(release.last_held_at), where,
    "holds a time that is not one");
  need(isHttps(release.request_url) && isSha(release.answer_sha256), where, "does not name its request and its answer");
  if (release.changed !== null) {
    const where2 = `${where}.changed`;
    const changed = exact(release.changed, ["fields", "from_value", "from_percent", "from_percent_year",
      "from_retrieved_at", "to_retrieved_at"], where2);
    const fields = changed.fields;
    need(Array.isArray(fields) && fields.length > 0 && fields.every((one) => FIELDS.includes(one))
      && fields.every((one, at) => at === 0 || FIELDS.indexOf(fields[at - 1]) < FIELDS.indexOf(one)), where2,
    "does not name the figures that changed, in order");
    need(isNumberText(changed.from_value) && isNumberText(changed.from_percent) && isNumberText(changed.from_percent_year)
      && isMoment(changed.from_retrieved_at) && isMoment(changed.to_retrieved_at), where2, "holds a field of the wrong kind");
  }
  if (release.document !== null) {
    const where2 = `${where}.document`;
    const document = exact(release.document, ["number", "dated", "url", "sha256"], where2);
    need(typeof document.number === "string" && /^\d{1,4}\/\d{4}$/.test(document.number) && isDay(document.dated)
      && isHttps(document.url) && isSha(document.sha256), where2, "is not a release document");
  }
  need(Array.isArray(release.other_bases), `${where}.other_bases`, "is not a list");
  (release.other_bases as unknown[]).forEach((one, at) => {
    const where2 = `${where}.other_bases[${at}]`;
    const base = exact(one, ["base_desc", "value", "retrieved_at"], where2);
    need(isText(base.base_desc) && isNumberText(base.value) && isMoment(base.retrieved_at), where2, "is not another base");
  });
  const credit = exact(release.credit, ["product", "extracted_on", "info_url", "licence_url"], `${where}.credit`);
  need(isText(credit.product) && typeof credit.extracted_on === "string" && /^\d{2}\/\d{2}\/\d{4}$/.test(credit.extracted_on)
    && isHttps(credit.info_url) && isHttps(credit.licence_url), `${where}.credit`, "is not the licence credit with its links");
}

/** "Monthly change 0.3% · 12-month change 2.6% (CBS's figures)": CBS's two figures, as written. */
export const figuresLine = (release: Release): string =>
  `Monthly change ${release.percent}% · 12-month change ${release.percent_year}% (CBS's figures)`;

/** "April 2031" for an index month "2031-04". */
export const monthWords = (period: string): string => `${MONTHS[Number(period.slice(5, 7)) - 1]} ${period.slice(0, 4)}`;

/** The three dates, each its own fact: the index month, the release document when one is held (else that none is), and
 * the first retrieval that placed the row. Never a publication time. */
export function releaseDateParts(release: Release): string[] {
  const { document } = release;
  return [`Index month ${monthWords(release.period)}`,
    document === null ? "No CBS release document held" : `CBS release dated ${formatDay(document.dated)} (${document.number})`,
    `Placed by its first retrieval here: ${formatUtc(release.first_retrieved_at)}`];
}

/** "Changed at the source: 117.4 (retrieved 16 May 2031) → 117.5 (retrieved 15 Jun 2031).": the first changed figure
 * carries the retrieval dates, each further one follows; null when the version shown is the first. No cause is given. */
export function changedLine(release: Release): string | null {
  const { changed } = release;
  if (changed === null) return null;
  const now = { value: release.value, percent: release.percent, percent_year: release.percent_year };
  const before = { value: changed.from_value, percent: changed.from_percent, percent_year: changed.from_percent_year };
  const parts = changed.fields.map((field, at) => {
    const label = field === "percent" ? "monthly change " : field === "percent_year" ? "12-month change " : "";
    const unit = field === "value" ? "" : "%";
    const dates = (day: string) => at === 0 ? ` (retrieved ${formatDay(day)})` : "";
    return `${label}${before[field]}${unit}${dates(changed.from_retrieved_at)} → ${now[field]}${unit}${dates(changed.to_retrieved_at)}`;
  });
  return `Changed at the source: ${parts.join("; ")}.`;
}

/** Details' version and retrievals (spec 2.3): "version 2 of 2 · first retrieved 16 May 2031, 06:02 UTC · this version
 * retrieved 15 Jun 2031, 06:00 UTC · last held by the retrieval of 15 Jun 2031, 06:00 UTC". */
export const versionWords = (release: Release): string => `version ${release.version} of ${release.versions}`
  + ` · first retrieved ${formatUtc(release.first_retrieved_at)} · this version retrieved ${formatUtc(release.retrieved_at)}`
  + ` · last held by the retrieval of ${formatUtc(release.last_held_at)}`;

/** The release document's number and date as Details states them: "CBS release 140/2031 dated 15 May 2031". */
export const documentWords = (document: NonNullable<Release["document"]>): string =>
  `CBS release ${document.number} dated ${formatDay(document.dated)}`;

/** The licence credit's words (spec 2.2), in Hebrew: before the first link, and between the two. */
export const CREDIT_BEFORE = (product: string, extractedOn: string): string =>
  `הלשכה המרכזית לסטטיסטיקה (הלמ"ס), ${product}, (${extractedOn}), ניתן לצפייה באתר: `;
export const CREDIT_MIDDLE = " מועתק ומופץ כמות שהוא – as is – על פי רישיון שימוש של הלמ\"ס בכתובת אתר האינטרנט ";
export const CREDIT_INFO = "קישור למידע";
export const CREDIT_LICENCE = "תנאי השימוש";

/** The credit as one line of text (the row renders the same words with its two links). */
export const creditText = (release: Release): string => CREDIT_BEFORE(release.credit.product, release.credit.extracted_on)
  + CREDIT_INFO + CREDIT_MIDDLE + CREDIT_LICENCE + ".";
