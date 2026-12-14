// A CBS release row of the Events home (spec 2.3, 2.7): the month's figures as CBS wrote them, the three dates apart, the
// Changed line when the version shown replaced an earlier one, the licence credit on the face in right-to-left Hebrew
// with its two links (spec 2.2), then Open source and a closed Details. It offers no triage, Analyze or Follow. Showing
// a row requests nothing; no word here says CBS approved anything.
import type { NewsItem } from "../deskNews";
import { formatUtc } from "../format";
import { regionWords } from "../homeFeed";
import {
  changedLine, CREDIT_BEFORE, CREDIT_INFO, CREDIT_LICENCE, CREDIT_MIDDLE, documentWords, figuresLine, releaseDateParts, type Release,
  versionWords,
} from "../release";

function Out({ href, children }: { href: string; children: string }) {
  return <a href={href} target="_blank" rel="noreferrer">{children} <span aria-hidden="true">↗</span></a>;
}

function ReleaseDetails({ release }: { release: Release }) {
  const { document } = release;
  return (
    <details className="desk-news-details home-details" data-row-details="">
      <summary>Details</summary>
      <p data-detail="request">Request: <code>{release.request_url}</code></p>
      <p data-detail="answer">Answer SHA-256 <code>{release.answer_sha256}</code> · {versionWords(release)}</p>
      <p data-detail="base">Base: {release.base_desc} (CBS's baseDesc){release.other_bases.length === 0
        ? " · this month on no other base" : ` · the same month on ${release.other_bases.length === 1 ? "another base" : "other bases"}:`}
        {release.other_bases.map((one) => <span key={`${one.base_desc}:${one.retrieved_at}`} data-other-base="">{" "}
          {one.base_desc} {one.value} (retrieved {formatUtc(one.retrieved_at)});</span>)}</p>
      <p data-detail="document">{document === null ? "No CBS release document is held."
        : <>{documentWords(document)} · <Out href={document.url}>{document.url.replace(/^https:\/\//, "")}</Out>
          {" "}· document SHA-256 <code>{document.sha256}</code></>}</p>
      <p data-detail="publication">The API's answer states no publication date.</p>
    </details>
  );
}

export function ReleaseRow({ item, topic }: { item: NewsItem; topic: string }) {
  const release = item.release as Release;
  const region = regionWords(item);
  const changed = changedLine(release);
  return (
    <li className="home-row" data-home-item={item.id} data-record="release" data-type={item.role}
        data-release={item.entry_id}>
      <div className="home-row-main">
        <p className="home-row-source" data-row-source=""><span className="desk-type">Official release</span>{" "}
          {item.short_name} · statistical release</p>
        <p className="home-row-title"><a href={item.link} target="_blank" rel="noreferrer" data-headline="">{item.title}{" "}
          <span className="desk-out" aria-hidden="true">↗</span></a></p>
        <p className="home-row-figures" data-release-figures="">{figuresLine(release)}</p>
        {changed !== null && <p className="home-row-changed" data-release-changed="">{changed}</p>}
        <p className="home-row-dates" data-release-dates="">{releaseDateParts(release).join(" · ")}</p>
        <p className="home-row-region"><span className="home-tag" data-region-tag="">{region.tag}</span>
          {region.note !== null && <span className="home-region-note" data-region-note="">{region.note}</span>}</p>
        <p className="home-row-topic"><span data-topic="">{topic}</span></p>
        <p className="home-release-credit" dir="rtl" lang="he" data-release-credit="">
          {CREDIT_BEFORE(release.credit.product, release.credit.extracted_on)}
          <a href={release.credit.info_url} target="_blank" rel="noreferrer">{CREDIT_INFO}</a>{CREDIT_MIDDLE}
          <a href={release.credit.licence_url} target="_blank" rel="noreferrer">{CREDIT_LICENCE}</a>.</p>
        <div className="home-row-foot">
          <p className="home-actions"><a href={item.link} target="_blank" rel="noreferrer" data-open-source="">Open source{" "}
            <span aria-hidden="true">↗</span></a></p>
          <ReleaseDetails release={release} />
        </div>
      </div>
    </li>
  );
}
