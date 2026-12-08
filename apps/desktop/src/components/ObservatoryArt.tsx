const terrain = Array.from({ length: 38 }, (_, row) => {
  const depth = row / 37;
  return Array.from({ length: 101 }, (_, column) => {
    const u = column / 100;
    const x = 460 + (u - 0.5) * (545 + depth * 580);
    const ridge = (center: number, width: number) => Math.exp(-(((u - center) / width) ** 2));
    const height =
      (95 * ridge(0.54, 0.13) + 68 * ridge(0.76, 0.095) + 51 * ridge(0.23, 0.105)) *
      Math.exp(-(((depth - 0.37) / 0.29) ** 2));
    const y = 103 + depth * 218 - height + Math.sin(u * 35 + depth * 10) * 4;
    return `${column ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
});

export function ObservatoryTerrain() {
  return (
    <svg className="terrain-art" viewBox="0 0 920 340" aria-hidden="true">
      <g fill="none" strokeWidth="0.85">
        {terrain.map((path, index) => (
          <path
            key={path}
            d={path}
            stroke={index < 18 ? "var(--ok)" : "var(--accent)"}
            opacity={0.13 + (index % 5 === 0 ? 0.22 : 0.04)}
          />
        ))}
        <ellipse
          cx="506"
          cy="220"
          rx="172"
          ry="39"
          stroke="var(--accent)"
          opacity=".75"
          transform="rotate(-8 506 220)"
        />
        <ellipse
          cx="506"
          cy="220"
          rx="205"
          ry="57"
          stroke="var(--accent)"
          opacity=".35"
          transform="rotate(-8 506 220)"
          strokeDasharray="3 6"
        />
        <path
          d="M506 104v116h189m-189 0H347m159 0v84"
          stroke="var(--accent)"
          opacity=".45"
          strokeDasharray="3 5"
        />
      </g>
      <circle cx="506" cy="220" r="12" fill="var(--accent)" opacity=".18" />
      <circle cx="506" cy="220" r="4" fill="var(--accent)" />
      <circle cx="663" cy="210" r="2.5" fill="var(--ok)" />
      <circle cx="352" cy="232" r="2.5" fill="var(--violet)" />
    </svg>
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
