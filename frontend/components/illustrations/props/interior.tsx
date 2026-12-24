import type { ReactNode } from "react";

import { f, place, st, url } from "../palette";

/**
 * A floor-to-ceiling glass wall: the view (children) behind panes split by
 * mullions, a transom, blinds half drawn at the head, and the soft diagonal
 * reflections real glass throws.
 */
export function GlassWall({
  u,
  x,
  y,
  w,
  h,
  panes = 3,
  blinds = 0.16,
  children,
}: {
  u: string;
  x: number;
  y: number;
  w: number;
  h: number;
  panes?: number;
  blinds?: number;
  children?: ReactNode;
}) {
  const pw = w / panes;
  const bh = h * blinds;
  const id = `${u}glw${x}${y}`;
  return (
    <g transform={`translate(${x} ${y})`}>
      <clipPath id={id}>
        <rect width={w} height={h} />
      </clipPath>
      <g clipPath={`url(#${id})`}>
        <rect width={w} height={h} style={url(u, "bg")} />
        {children}
        <rect width={w} height={h} style={url(u, "glass")} />
        {/* Reflections: two soft diagonal streaks per pane. */}
        {Array.from({ length: panes }, (_, i) => (
          <g key={i} style={f("glow", 0.22)}>
            <path d={`M${i * pw + pw * 0.15},${h}L${i * pw + pw * 0.55},0H${i * pw + pw * 0.68}L${i * pw + pw * 0.28},${h}Z`} />
            <path d={`M${i * pw + pw * 0.38},${h}L${i * pw + pw * 0.78},0H${i * pw + pw * 0.83}L${i * pw + pw * 0.43},${h}Z`} />
          </g>
        ))}
        {/* Blinds, each slat lit on its upper edge. */}
        <rect width={w} height={bh} style={f("paper", 0.92)} />
        {Array.from({ length: Math.floor(bh / 7) }, (_, i) => (
          <path key={i} d={`M0,${i * 7 + 6}H${w}`} style={st("rule", 1.2)} />
        ))}
        <path d={`M0,${bh}H${w}`} style={st("devHi", 3)} />
      </g>
      {/* Mullions and frame. */}
      <rect x={-6} y={-6} width={w + 12} height={h + 12} rx={2} style={{ ...st("dev", 8) }} />
      {Array.from({ length: panes - 1 }, (_, i) => (
        <g key={i}>
          <rect x={(i + 1) * pw - 4} y={0} width={8} height={h} style={url(u, "devB")} />
          <path d={`M${(i + 1) * pw - 3},0V${h}`} style={st("glow", 1, 0.25)} />
        </g>
      ))}
      <rect x={0} y={h * 0.62} width={w} height={5} style={f("dev", 0.85)} />
    </g>
  );
}

/** A snake plant in a tapered pot: tall blade leaves with midribs. */
export function Plant({ u, x, y, s = 1, flip = false }: { u: string; x: number; y: number; s?: number; flip?: boolean }) {
  const leaves = [
    [-14, -150, -6],
    [2, -190, 2],
    [16, -160, 8],
    [-26, -112, -14],
    [26, -120, 16],
    [-4, -128, -2],
  ];
  return (
    <g transform={place(x, y, s, flip)}>
      <ellipse cx={0} cy={2} rx={44} ry={6} style={url(u, "shadow")} />
      {leaves.map(([bx, ty, lean], i) => (
        <g key={i}>
          <path
            d={`M${bx - 7},-58C${bx - 9},${ty * 0.5} ${bx + lean - 6},${ty * 0.85} ${bx + lean},${ty}C${bx + lean + 5},${ty * 0.82} ${bx + 9},${ty * 0.5} ${bx + 7},-58Z`}
            style={url(u, i % 2 ? "vioB" : "inkB")}
          />
          <path d={`M${bx},-60C${bx},${ty * 0.5} ${bx + lean * 0.6},${ty * 0.8} ${bx + lean},${ty + 6}`} style={st("rim", 1, 0.55)} />
        </g>
      ))}
      <path d="M-34,-62H34L27,0H-27Z" style={url(u, "paperB")} />
      <path d="M-34,-62H34L33,-54H-33Z" style={f("rule")} />
      <path d="M22,-54L27,0H18L15,-54Z" style={f("ink", 0.06)} />
    </g>
  );
}

/** A desk seen from the front: a lit top with a thin edge, and a pale modesty panel in its shadow. */
export function Desk({ u, x, y, w, h = 18 }: { u: string; x: number; y: number; w: number; h?: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d={`M10,0H${w - 10}L${w},${h}H0Z`} style={f("paper")} />
      <path d={`M10,0H${w - 10}`} style={st("glow", 1.5)} />
      <rect x={0} y={h} width={w} height={9} style={f("mid")} />
      <rect x={0} y={h + 9} width={w} height={240} style={url(u, "paperB")} />
      <rect x={0} y={h + 9} width={w} height={36} style={url(u, "fade")} opacity={0.5} />
      <rect x={0} y={h + 9} width={w} height={240} style={f("midHi", 0.35)} />
    </g>
  );
}

/** An ergonomic office chair in profile, facing +x. */
export function Chair({ u, x, y, s = 1, flip = false }: { u: string; x: number; y: number; s?: number; flip?: boolean }) {
  return (
    <g transform={place(x, y, s, flip)}>
      <ellipse cx={0} cy={4} rx={70} ry={7} style={url(u, "shadow")} />
      <path d="M-58,-200C-70,-160 -72,-110 -60,-70C-56,-62 -48,-60 -44,-66C-50,-110 -48,-160 -40,-196C-42,-204 -54,-206 -58,-200Z" style={url(u, "inkB")} />
      <path d="M-56,-190C-64,-150 -64,-110 -56,-78" style={st("rim", 1.2, 0.6)} />
      <path d="M-52,-72L-40,-56" style={st("dev", 6)} />
      <path d="M-50,-60H44C50,-60 52,-52 46,-48H-50C-56,-48 -56,-60 -50,-60Z" style={url(u, "inkB")} />
      <path d="M-2,-48V-14" style={st("devHi", 7)} />
      <path d="M-2,-14V-34" style={st("glow", 1.2, 0.5)} />
      <path d="M-48,-6L-2,-16L44,-6M-30,0L-2,-16L26,0" style={st("dev", 5)} />
      {[-48, -30, 26, 44].map((cx) => (
        <circle key={cx} cx={cx} cy={-2} r={4} style={f("dev")} />
      ))}
    </g>
  );
}

/** A conference table in perspective, its far edge narrower than the near. */
export function Table({ u, x, y, w, depth = 70, inset = 60 }: { u: string; x: number; y: number; w: number; depth?: number; inset?: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <ellipse cx={w / 2} cy={depth + 70} rx={w * 0.55} ry={16} style={url(u, "shadow")} />
      <path d={`M${inset},0H${w - inset}L${w},${depth}H0Z`} style={url(u, "paperB")} />
      <path d={`M${inset},0H${w - inset}`} style={st("glow", 2)} />
      <path d={`M${inset * 0.5},${depth * 0.5}H${w - inset * 0.5}`} style={st("rule", 1, 0.6)} />
      <rect x={0} y={depth} width={w} height={10} rx={3} style={url(u, "devB")} />
      <path d={`M${w * 0.22},${depth + 10}V${depth + 64}M${w * 0.78},${depth + 10}V${depth + 64}`} style={st("dev", 9)} />
    </g>
  );
}

/** A floor plane with light from the window pooling on it. */
export function Floor({ u, y, w, h }: { u: string; y: number; w: number; h: number }) {
  return (
    <g>
      <rect x={0} y={y} width={w} height={h} style={f("midHi", 0.7)} />
      <rect x={0} y={y} width={w} height={h} style={url(u, "haze")} opacity={0.6} />
      <path d={`M0,${y}H${w}`} style={st("rule", 2)} />
    </g>
  );
}
