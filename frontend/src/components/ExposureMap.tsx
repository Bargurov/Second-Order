import { useState } from "react";
import type { ChainView } from "../chains";
import { plainWord } from "../chainWords";
import { mapExposures, sharedSupply } from "../exposureMap";
import "../exposureMap.css";

const units = (s: string) => /^\d{1,9}$/.test(s) ? Number(s) : NaN;
const range = ([a, b]: number[]) => a === b ? String(a) : a + "–" + b;

function Capacity() {
  const [inputs, set] = useState(["80", "80", "100"]);
  const r = sharedSupply(units(inputs[0]), units(inputs[1]), units(inputs[2]));
  return <details className="ex-cap">
    <summary>Try a separate example · two plants, one substitute supplier</summary>
    <p>Illustrative units per day. Assume interchangeable inputs, full use of available supply up to the
      combined loss, no inventory and unknown contract priority.</p>
    <div className="ex-fields">{["Plant A loss", "Plant B loss", "Shared supply"].map((label, i) =>
      <label key={label}>{label}<input type="text" inputMode="numeric" maxLength={9} value={inputs[i]}
        onChange={e => set(inputs.map((n, j) => j === i ? e.target.value : n))} /></label>)}</div>
    <div aria-live="polite" className="ex-result">{r === null ? "Enter a whole number from 0 to 999999999 in each field." :
      <><b>Still short: {r.total} units per day</b><br />Plant A: {range(r.first)} · Plant B: {range(r.second)}
      {r.first[0] !== r.first[1] && <p>When A has the smaller shortfall, B has the larger one.
        Adding both upper bounds would overstate the shortage. Contract priority could narrow these ranges.</p>}</>}</div>
  </details>;
}

export function ExposureMap({ view }: { view: ChainView }) {
  const [excluded, select] = useState("");
  const rows = mapExposures(view, excluded || undefined);
  if (!rows?.groups.length) return null;
  return <details className="ex-map" data-ex-map="">
    <summary>Exposure map · which parties share a mechanism?</summary>
    <p>Explore the links drawn in this version. Each choice sets aside every direct step with the same
      reference. A remaining path does not establish an effect. The chain and your review stay unchanged.</p>
    <label>Set aside a mechanism reference
      <select value={excluded} onChange={e => select(e.target.value)}>
        <option value="">Keep all steps</option>
        {rows.groups.map(g => <option key={g.ref} value={g.ref}>Step {g.steps.join(", ")} · {g.ref}</option>)}
      </select>
    </label>
    <div className="ex-parties" aria-live="polite">
      {rows.parties.map(p => <div className="ex-party" key={p.id} data-party-map={p.id}>
        <h3 dir="auto">{p.name}</h3>
        {p.removed.length > 0 && <p className="ex-aside">Set aside: {p.removed.join(", ")}</p>}
        {([["Main", p.main], ["Offsets", p.offsets]] as const).map(([title, steps]) =>
          <div className="ex-branch" key={title}>
            <b>{title}</b>
            {steps.length ? steps.map(m => <p key={m.id}>Step {m.step} · {m.ref} · {plainWord(m.rests_on.state)}
              {m.words === null ? " · line withheld" : ""}</p>)
              : <p>{title === "Main" ? "No main path shown" : "No offset shown"}</p>}
          </div>)}
        <p><b>Conditions</b> · {p.conditions.join(" · ") || "None named"}</p>
        <p><b>Gaps</b> · {p.missing.join(" · ") || "None named"}</p>
      </div>)}
    </div>
    <p className="ch-meta">Step numbers refer to the chain below. Different references may still rely on
      the same source. Alternative explanations of figures remain in the full chain.</p>
    <Capacity />
  </details>;
}
