// Exercise both entry points on the existing signed-in synthetic event server.
export async function checkEventCase({ send, evaluate, waitFor, go, shot, check, click, setValue, text, fits,
  address, pageReady, event, view, earlier, row, home }) {
  const path = "/events/event/" + event;
  const target = path + "?case=1&version=2";
  const ready = "!!document.querySelector('[data-case-version=\"2\"] [data-case-tracking]')";
  const has = s => `!!document.querySelector(${JSON.stringify(s)})`;
  const select = (s, prefix) => evaluate(`document.querySelector('${s} option[value^="${prefix}"]')?.value ?? ""`);
  const all = "[data-case-version]";
  for (const width of [1280, 375]) {
    await send("Emulation.setDeviceMetricsOverride", {width, height: width === 375 ? 667 : 900, mobile: width === 375,
      deviceScaleFactor: 1});
    await go("/", home + " && " + has(row + " a[data-case-link]"));
    await click(row + " a[data-case-link]");
    check(`case at ${width}: Events opens the selected version and both signatures`,
      await waitFor(ready) && (await address()) === target && (await text(all)).includes(view.sha256)
      && (await text(all)).includes(earlier.sha256) && await fits());
    await shot("case-compare", String(width), "window.scrollTo(0, 0);");
    const snap = view.measured.find(m => m.state === "verified");
    const link = await evaluate(`document.querySelector('[data-case-snapshot="${snap.snapshot}"][href*="${snap.series}"]')?.getAttribute("href")`);
    check(`case at ${width}: a measurement opens its exact Data Hub receipt`,
      link === "/data/series/eia%3A" + snap.series + "?vintage=" + snap.snapshot + "&observed=" + snap.observed, link);
    const distillate = view.measured.find(m => m.series === "WDISTUS1");
    check(`case at ${width}: the historical comparison stays on the cited week`, !!distillate
      && await evaluate(has('a[href="/fuels/analogues?week=' + distillate?.observed + '"]')));
    const original = await text("[data-case-result]");
    const report = await select("[data-case-omit]", "text:");
    await setValue("[data-case-omit]", report);
    check(`case at ${width}: a source can be removed without exposing the saved note`,
      report && await waitFor(has("[data-case-report=Removed]")) && !await evaluate(has("[data-case-tracking]"))
      && await fits());
    await shot("case-test", String(width), 'document.querySelector("#ec-test")?.scrollIntoView({block: "center"});');
    await click(".ec-test button");
    check(`case at ${width}: restoring recovers the same evidence`, await waitFor(ready)
      && await text("[data-case-result]") === original);
    await setValue("[data-case-omit]", "file:" + snap.snapshot);
    check(`case at ${width}: the snapshot disappears everywhere, with no false correction`,
      await waitFor("!" + has('[data-case-snapshot="' + snap.snapshot + '"]')) && (await text(all)).includes("Excluded"));
    const cutoff = await evaluate('document.querySelector("[data-case-cut] option:nth-child(2)")?.value');
    await setValue("[data-case-cut]", cutoff);
    check(`case at ${width}: cutoff resets omission and hides editorial hypotheses`,
      !!cutoff && await waitFor('document.querySelector("[data-case-omit]").value === ""')
      && !await evaluate(has("[data-case-explanation]")) && await fits());
    await setValue("[data-case-select]", "1");
    check(`case at ${width}: switching to the first version clears the comparison and the simulation`,
      await waitFor(has('[data-case-version="1"] [data-case-tracking]')) && !await evaluate(has("[data-case-from]"))
      && !(await text(all)).includes(view.sha256) && await fits());
    await go(path + "?version=2", pageReady(2));
    await click("article.me-page a[data-case-link]");
    check(`case at ${width}: the original event opens the same case`, await waitFor(ready) && await address() === target);
  }
  await go(target + "&from=2", has("[data-case-error]"));
  check("case refuses a non-earlier baseline, without displaying a figure",
    await evaluate(has("[data-case-error]")) && !await evaluate(has(all)));
  await send("Emulation.setDeviceMetricsOverride", {width: 1280, height: 900, deviceScaleFactor: 1, mobile: false});
}
