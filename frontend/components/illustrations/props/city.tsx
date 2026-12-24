import { col, f, rng, st, url, type Tone } from "../palette";

type Layer = {
  /** Body colour and its windows. */
  tone: Tone;
  win: Tone;
  winA: number;
  /** Height range, as a share of the city's height. */
  lo: number;
  hi: number;
  /** Window cell, in units; buildings snap to it so rows line up with edges. */
  cell: [number, number];
  /** Share of windows lit. */
  lit: number;
  roofs: boolean;
};

const LAYERS: Record<"far" | "mid" | "near" | "front", Layer> = {
  far: { tone: "far", win: "glow", winA: 0, lo: 0.42, hi: 0.86, cell: [9, 12], lit: 0, roofs: false },
  mid: { tone: "midHi", win: "glow", winA: 0.55, lo: 0.3, hi: 0.72, cell: [9, 12], lit: 0.05, roofs: true },
  near: { tone: "mid", win: "midHi", winA: 0.55, lo: 0.18, hi: 0.56, cell: [10, 13], lit: 0.14, roofs: true },
  front: { tone: "vio", win: "vioHi", winA: 0.75, lo: 0.08, hi: 0.32, cell: [11, 14], lit: 0.18, roofs: true },
};

/**
 * A skyline with depth: layers from hazy far towers to a near street front,
 * each building with a shaded side face, window rows (a few lit), and its own
 * roof: a setback, a spire, a water tower, a slope or plant. `rise` tilts the
 * height profile (positive: taller to the right). Deterministic per `seed`.
 */
export function City({
  u,
  x = 0,
  y = 0,
  w,
  h,
  seed = 7,
  rise = 0,
  layers = ["far", "mid", "near"],
  calm,
}: {
  u: string;
  x?: number;
  y?: number;
  w: number;
  h: number;
  seed?: number;
  rise?: number;
  layers?: (keyof typeof LAYERS)[];
  /** An x range [from, to] kept low and quiet, as behind a form. */
  calm?: [number, number];
}) {
  const r = rng(seed);
  return (
    <g transform={`translate(${x} ${y})`}>
      <defs>
        {layers.map((k) => {
          const L = LAYERS[k];
          const [cw, ch] = L.cell;
          return (
            <pattern key={k} id={`${u}win${seed}${k}`} width={cw} height={ch} patternUnits="userSpaceOnUse">
              <rect x={cw * 0.22} y={ch * 0.18} width={cw * 0.5} height={ch * 0.56} rx={0.6} style={f(L.win, L.winA)} />
            </pattern>
          );
        })}
      </defs>
      {layers.map((k, li) => {
        const L = LAYERS[k];
        const [cw, ch] = L.cell;
        const out = [];
        let bx = -Math.floor(r() * 3) * cw;
        while (bx < w) {
          const bw = cw * (3 + Math.floor(r() * 5));
          const t = (bx + bw / 2) / w;
          const tilt = Math.max(0.25, 1 + rise * (t - 0.5) * 2);
          const quiet = calm && bx + bw > calm[0] && bx < calm[1] ? 0.45 : 1;
          const bh = Math.round(h * (L.lo + r() * (L.hi - L.lo)) * tilt * quiet);
          out.push(<Building key={bx} u={u} id={`${u}win${seed}${k}`} L={L} x={bx} w={bw} h={bh} r={r} />);
          bx += bw + (r() < 0.3 ? cw : 0);
        }
        return (
          <g key={k}>
            {out}
            {/* Haze settles toward the ground and over the far layers. */}
            {li < layers.length - 1 ? <rect x={0} y={-h * 0.5} width={w} height={h * 0.5} style={url(u, "haze")} /> : null}
          </g>
        );
      })}
    </g>
  );
}

function Building({ u, id, L, x, w, h, r }: { u: string; id: string; L: Layer; x: number; w: number; h: number; r: () => number }) {
  const [cw, ch] = L.cell;
  const side = Math.max(4, Math.round(w * 0.16));
  const roof = L.roofs ? Math.floor(r() * 7) : -1;
  const top = -h;
  const parts = [];
  // The face, the shaded side receding to the right, and a sky-lit top edge.
  parts.push(<rect key="face" x={x} y={top} width={w} height={h + 1} style={f(L.tone)} />);
  parts.push(<path key="side" d={`M${x + w},${top}l${side},${-side * 0.4}V1H${x + w}Z`} style={f(L.tone)} />);
  parts.push(<path key="sh" d={`M${x + w},${top}l${side},${-side * 0.4}V1H${x + w}Z`} style={f("ink", 0.1)} />);
  parts.push(<path key="lid" d={`M${x},${top}h${w}l${side},${-side * 0.4}h${-w}Z`} style={f("glow", 0.35)} />);
  if (L.winA > 0) {
    const rows = Math.floor((h - ch * 1.5) / ch);
    const cols = Math.floor(w / cw);
    parts.push(<rect key="win" x={x} y={top + ch} width={cols * cw} height={rows * ch} style={{ fill: `url(#${id})` }} />);
    for (let i = 0; i < rows * cols * L.lit; i++) {
      const c = Math.floor(r() * cols);
      const rr = Math.floor(r() * rows);
      parts.push(
        <rect key={`l${i}`} x={x + c * cw + cw * 0.22} y={top + ch + rr * ch + ch * 0.18} width={cw * 0.5} height={ch * 0.56} rx={0.6} style={f("lamp", 0.95)} />,
      );
    }
  }
  // Light falls from the sky: the upper face is brighter.
  parts.push(<rect key="fall" x={x} y={top} width={w} height={Math.min(h, 120)} style={url(u, "fade")} opacity={0.5} />);
  const cx = x + w / 2;
  if (roof === 0) {
    // A setback crown.
    parts.push(<rect key="r0" x={x + w * 0.18} y={top - ch * 2} width={w * 0.64} height={ch * 2 + 1} style={f(L.tone)} />);
    parts.push(<rect key="r0b" x={x + w * 0.34} y={top - ch * 3.2} width={w * 0.32} height={ch * 1.3} style={f(L.tone)} />);
  } else if (roof === 1) {
    // A spire with an antenna.
    parts.push(<path key="r1" d={`M${x + w * 0.2},${top}L${cx},${top - w * 0.9}L${x + w * 0.8},${top}Z`} style={f(L.tone)} />);
    parts.push(<path key="r1a" d={`M${cx},${top - w * 0.9}v${-ch * 2}`} style={st(L.tone, 1.4)} />);
  } else if (roof === 2 && w > cw * 3) {
    // A water tower on legs, the city's oldest roofline.
    const tx = x + w * 0.62;
    parts.push(
      <g key="r2" style={st(L.tone, 1.3)}>
        <path d={`M${tx - 7},${top}l2,-12M${tx + 7},${top}l-2,-12M${tx - 6},${top - 5}h12`} />
      </g>,
    );
    parts.push(<rect key="r2b" x={tx - 8} y={top - 26} width={16} height={15} rx={2} style={f(L.tone)} />);
    parts.push(<path key="r2c" d={`M${tx - 9},${top - 26}L${tx},${top - 34}L${tx + 9},${top - 26}Z`} style={f(L.tone)} />);
    parts.push(<path key="r2d" d={`M${tx - 8},${top - 21}h16M${tx - 8},${top - 16}h16`} style={st("ink", 0.8, 0.12)} />);
  } else if (roof === 3) {
    // A sloped glass crown.
    parts.push(<path key="r3" d={`M${x},${top}L${x + w},${top - w * 0.35}V${top}Z`} style={f(L.tone)} />);
    parts.push(<path key="r3g" d={`M${x},${top}L${x + w},${top - w * 0.35}`} style={st("glow", 1, 0.6)} />);
  } else if (roof === 4) {
    // Plant: cooling boxes and a mast.
    parts.push(<rect key="r4" x={x + w * 0.12} y={top - 7} width={w * 0.3} height={7} style={f(L.tone)} />);
    parts.push(<rect key="r4b" x={x + w * 0.5} y={top - 11} width={w * 0.22} height={11} style={f(L.tone)} />);
    parts.push(<path key="r4c" d={`M${x + w * 0.85},${top}v-22`} style={st(L.tone, 1.2)} />);
  }
  return <g>{parts}</g>;
}

/** A rising chart line with a soft area under it, as projected on glass. */
export function GrowthLine({
  u,
  x,
  y,
  w,
  h,
  tone = "vioHi",
}: {
  u: string;
  x: number;
  y: number;
  w: number;
  h: number;
  tone?: Tone;
}) {
  const d = `M0,${h}C${w * 0.18},${h * 0.92} ${w * 0.26},${h * 0.62} ${w * 0.4},${h * 0.66}S${w * 0.6},${h * 0.38} ${w * 0.72},${h * 0.32}S${w * 0.88},${h * 0.1} ${w},0`;
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d={`${d}V${h}Z`} style={url(u, "fade")} />
      {[0.25, 0.5, 0.75].map((k) => (
        <path key={k} d={`M0,${h * k}H${w}`} style={st("glow", 1, 0.35)} strokeDasharray="3 6" />
      ))}
      <path d={d} pathLength={1} className="il-draw" style={{ ...st(tone, 4), filter: "none" }} />
      {[
        [w * 0.4, h * 0.66],
        [w * 0.72, h * 0.32],
      ].map(([cx, cy]) => (
        <circle key={cx} cx={cx} cy={cy} r={5.5} style={{ fill: col("glow"), stroke: col(tone), strokeWidth: 3 }} />
      ))}
      <path d={`M${w - 22},${-2}L${w + 3},${-3}L${w - 4},${21}`} style={st(tone, 4)} />
    </g>
  );
}
