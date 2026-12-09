const hills = [
  [-0.76, 0.52, 112, 0.15, 0.21],
  [-0.28, 0.25, 156, 0.21, 0.19],
  [0.12, 0.29, 205, 0.19, 0.19],
  [0.42, 0.41, 124, 0.29, 0.23],
  [0.04, 0.82, 77, 0.28, 0.16],
] as const;

function project(x: number, depth: number) {
  const elevation = hills.reduce(
    (height, [cx, cy, peak, width, length]) =>
      height + peak * Math.exp(-(((x - cx) / width) ** 2 + ((depth - cy) / length) ** 2)),
    0,
  );
  return [600 + x * (440 + depth * 440), 161 + depth * 325 - elevation + 9 * Math.sin(x * 13 + depth * 7)];
}

function trace(points: number[][]) {
  return points.map(([x, y], i) => (i ? "L" : "M") + x!.toFixed(1) + "," + y!.toFixed(1)).join("");
}

const crossSections = Array.from({ length: 57 }, (_, i) =>
  trace(Array.from({ length: 121 }, (_, j) => project((j - 60) / 51, (i / 56) ** 1.35))),
);
const meridians = Array.from({ length: 67 }, (_, i) =>
  trace(Array.from({ length: 77 }, (_, j) => project((i - 33) / 29, j / 76))),
);

export function ObservatoryTerrain({
  snapshot,
  projects,
  findings,
}: {
  snapshot: boolean;
  projects?: number;
  findings?: number;
}) {
  return (
    <div className="terrain-plate">
      <svg className="terrain-art" viewBox="0 0 1200 500" aria-hidden="true" preserveAspectRatio="none">
        <defs>
          <linearGradient id="terrain-ink" x2="0" y2="1">
            <stop stopColor="#a0c1aa" stopOpacity=".64" />
            <stop offset=".45" stopColor="#678e7f" stopOpacity=".48" />
            <stop offset=".78" stopColor="#b28a57" stopOpacity=".5" />
            <stop offset="1" stopColor="#666151" stopOpacity="0" />
          </linearGradient>
          <radialGradient id="beacon-halo">
            <stop stopColor="#ffd197" stopOpacity=".73" />
            <stop offset="1" stopColor="#da9957" stopOpacity="0" />
          </radialGradient>
        </defs>
        <g fill="none" stroke="url(#terrain-ink)" strokeWidth=".8">
          {crossSections.map((path, index) => (
            <path key={path} d={path} opacity={index % 5 ? ".58" : ".91"} />
          ))}
          {meridians.map((path, index) => (
            <path key={path} d={path} opacity={index % 6 ? ".25" : ".44"} />
          ))}
        </g>
        <g fill="none" stroke="var(--accent)">
          <ellipse cx="630" cy="347" rx="240" ry="77" transform="rotate(-9 630 347)" opacity=".82" />
          <ellipse cx="630" cy="347" rx="253" ry="85" transform="rotate(-9 630 347)" opacity=".25" />
          <ellipse
            cx="630"
            cy="347"
            rx="271"
            ry="93"
            transform="rotate(-9 630 347)"
            opacity=".37"
            strokeDasharray="2 7"
          />
          {snapshot && <path d="M420 372 357 291H237" opacity=".65" />}
          {projects !== undefined && <path d="M658 270 703 146H812" opacity=".65" />}
          {findings !== undefined && <path d="M840 332 909 241H1009" opacity=".65" />}
          <path d="M658 270v172" opacity=".4" />
        </g>
        <circle cx="658" cy="270" r="44" fill="url(#beacon-halo)" />
        <circle cx="658" cy="270" r="6" fill="#ffe1b8" />
        <g fill="var(--accent)">
          <circle cx="420" cy="372" r="3" />
          <circle cx="840" cy="332" r="3" />
        </g>
      </svg>
      {[
        [237, 291, "Snapshot", snapshot ? "Collected" : undefined],
        [812, 146, "Projects", projects === undefined ? undefined : projects + " submitted"],
        [1009, 241, "Skills", findings === undefined ? undefined : findings + " findings"],
      ].map(
        ([x, y, label, value]) =>
          value !== undefined && (
            <span
              key={label}
              className="terrain-label"
              style={{ left: Number(x) / 12 + "%", top: Number(y) / 5 + "%" }}
            >
              <strong>{label}</strong>
              <small>{value}</small>
            </span>
          ),
      )}
    </div>
  );
}

export function Telescope() {
  return (
    <svg className="telescope-art" viewBox="0 0 420 300" aria-hidden="true" fill="none">
      <g stroke="currentColor" strokeWidth="1.2" opacity=".35">
        <circle cx="226" cy="135" r="105" />
        <circle cx="226" cy="135" r="88" strokeDasharray="2 6" />
        <path d="M104 135h244M226 12v246M26 276h360M45 266v20m332-20v20" />
        <path d="m67 75 31 20 23-29m198-32 31 30 38-11" strokeDasharray="3 4" />
      </g>
      <g stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round">
        <path d="m93 160 182-86 16 34-183 84zM103 166l165-78m-152 97 165-79m-170 46 17 34m111-96 17 34M271 70l23-10 20 42-23 10zM289 62l20 42M93 162l-19 9 11 23 20-9m-29-10-12 6 6 12 12-5" />
        <circle cx="178" cy="169" r="12" />
        <circle cx="178" cy="169" r="5" />
        <path d="M171 181h14l6 19h-25zM166 200l-53 76h10l55-69 38 69h11l-37-76m-14 8-7 68h10l5-59m-42 21h57" />
        <path d="M350 43v26m-13-13h26m-22-9 18 18m0-18-18 18M87 63v11m-5-6h10m252 128v17m-8-8h16" />
      </g>
    </svg>
  );
}

function gearOutline(radius: number, teeth: number) {
  return Array.from({ length: teeth * 4 }, (_, index) => {
    const angle = (index * 2 * Math.PI) / (teeth * 4);
    const edge = radius * (index % 4 === 1 || index % 4 === 2 ? 1 : 0.83);
    return (Math.cos(angle) * edge).toFixed(2) + "," + (Math.sin(angle) * edge).toFixed(2);
  }).join(" ");
}

export function SystemGear() {
  return (
    <svg viewBox="0 0 200 140" className="system-gear" aria-hidden="true" fill="none" stroke="currentColor">
      <g transform="translate(101 72) rotate(-10)">
        <polygon points={gearOutline(53, 12)} />
        <circle r="34" />
        <circle r="28" opacity=".45" />
        <circle r="11" />
        <path d="M-69 0H69M0-66V66" strokeDasharray="2 4" />
      </g>
      <g transform="translate(156 37) rotate(8)" opacity=".72">
        <polygon points={gearOutline(25, 8)} />
        <circle r="12" />
      </g>
      <g transform="translate(52 112) rotate(18)" opacity=".72">
        <polygon points={gearOutline(22, 8)} />
        <circle r="10" />
      </g>
      <path d="M22 25v13m-6-6h12m150 80v12m-6-6h12" opacity=".55" />
    </svg>
  );
}

const settingsPaths = {
  integrations: "M4 10h5m6 0h5M8 6v8m8-8v8M9 14h6m-3 0v6",
  privacy: "M7 11V8a5 5 0 0 1 10 0v3m-12 0h14v10H5zm7 4v3",
  account: "M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm-8 10a8 8 0 0 1 16 0",
  system: "M3 6h18M3 12h18M3 18h18M8 3v6m8 0v6m-5 0v6",
};

export function SettingsIcon({ name }: { name: keyof typeof settingsPaths }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="26"
      height="26"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={settingsPaths[name]} />
    </svg>
  );
}
