/** A schematic route. Recovered scrap is another input, described in the adjoining text. */
export function CopperFigure() {
  return (
    <figure className="cr-route" aria-label="One route to copper wire">
      <div>
        <svg viewBox="0 0 100 64" aria-hidden="true">
          {/* An open pit with terraced benches and a haul road. */}
          <path d="M3 29 20 14l6 4L41 5l18 15 10-8 24 17M13 27l13-9 7 6m4-9 4-10 5 13m13 2 8 5" />
          <ellipse cx="50" cy="36" rx="47" ry="13" />
          <path d="M6 40q6-11 44-11t44 11M14 44q5-10 36-10t36 10M23 46q4-7 27-7t27 7" />
          <path className="cr-copper" d="M34 48q0-4 16-4t16 4M74 25q13 4 6 12l-9 8" />
          <path d="M3 36v5q3 14 47 14t47-14v-5M12 49l3-3m2 5 3-4m2 5 3-5m2 6 3-5m2 6 3-5" />
        </svg>
        Mine
      </div>
      <div>
        <svg viewBox="0 0 100 64" aria-hidden="true">
          {/* Refinery buildings, tank and pipework. */}
          <path d="M3 55h94M23 55V32l19-10v10l19-10v33M28 29l1-23h7l1 18m-8-13h7M45 30l1-19h7l1 14m-8-9h7" />
          <path d="M7 55V38a6 6 0 0 1 12 0v17M7 40h12M7 50h12m-6-18v-7h10v9M61 38h13v17M67 38V24h12v9" />
          <path d="M61 31l13 7m-45-3h26m-26 5h26m-22-5v5m6-5v5m6-5v5m6-5v5M31 55V45h16v10m-16-6h16" />
          <path className="cr-copper" d="M77 54V34l13-4v20l-13 4m4-1V37l13-4v20l-8 2" />
        </svg>
        Refinery
      </div>
      <div>
        <svg viewBox="0 0 100 64" aria-hidden="true">
          {/* A reel of drawn wire. */}
          <ellipse cx="67" cy="28" rx="16" ry="23" />
          <path d="M67 5h4a16 23 0 0 1 0 46h-4" />
          <path className="cr-copper" fill="var(--paper)" d="M26 17 62 9a13 19 0 0 1 0 38l-36 8Z" />
          {[0, 5, 10, 15, 20, 25].map((x) => (
            <path key={x} className="cr-copper" transform={`translate(${x} ${-x * 2 / 9})`}
              d="M32 16a13 19 0 0 1 0 38" />))}
          <path className="cr-copper" d="M39 52c21 10 36-7 55 3" />
          <path fill="var(--paper)" d="M22 13h4a16 23 0 0 1 0 46h-4" />
          <ellipse cx="22" cy="36" rx="16" ry="23" />
          <ellipse cx="22" cy="36" rx="5" ry="7" />
          <path d="M22 17v6m0 26v6M9 36h4m18 0h4" />
        </svg>
        Wire
      </div>
    </figure>
  );
}
