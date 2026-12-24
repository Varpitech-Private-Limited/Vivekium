import type { ReactNode } from "react";

import { f, place, st, url } from "../palette";

/**
 * A balance scale: a stepped plinth, a turned column, a beam on a pivot
 * and two pans on chains. `tilt` in degrees (positive drops the right pan).
 * Pan contents draw centred on each pan's rim, from (0, 0) upward.
 */
export function Scales({
  u,
  x,
  y,
  s = 1,
  tilt = 0,
  left,
  right,
}: {
  u: string;
  x: number;
  y: number;
  s?: number;
  tilt?: number;
  left?: ReactNode;
  right?: ReactNode;
}) {
  const arm = 190;
  const rad = (tilt * Math.PI) / 180;
  const lx = -arm * Math.cos(rad);
  const ly = -arm * Math.sin(rad);
  const pan = (px: number, py: number, content: ReactNode, k: string) => (
    <g key={k} transform={`translate(${px} ${py})`}>
      <path d="M0,0L-62,128M0,0L62,128M0,0L0,128" style={st("dev", 1.8, 0.75)} />
      <circle r={7} style={f("dev")} />
      <circle r={3} style={f("rim")} />
      <g transform="translate(0 124)">{content}</g>
      <path d="M-84,128H84C78,162 44,178 0,178C-44,178 -78,162 -84,128Z" style={url(u, "vioB")} />
      <path d="M-84,128H84" style={st("vio", 5)} />
      <path d="M-70,138C-56,160 -30,168 0,168" style={st("glow", 2, 0.35)} />
    </g>
  );
  return (
    <g transform={place(x, y, s)}>
      <ellipse cx={0} cy={300} rx={170} ry={14} style={url(u, "shadow")} />
      <path d="M-96,280H96Q104,280 104,288V296H-104V288Q-104,280 -96,280Z" style={url(u, "devB")} />
      <path d="M-62,262H62L72,280H-72Z" style={url(u, "devB")} />
      <path d="M-60,263H60" style={st("glow", 1.4, 0.4)} />
      <path d="M-12,262L-8,20H8L12,262Z" style={url(u, "devB")} />
      <path d="M-5,24L-8,258" style={st("glow", 1.4, 0.35)} />
      <ellipse cx={0} cy={150} rx={16} ry={6} style={f("dev")} />
      <ellipse cx={0} cy={24} rx={20} ry={8} style={f("dev")} />
      {pan(lx, ly, left, "l")}
      {pan(-lx, -ly, right, "r")}
      <g transform={`rotate(${tilt})`}>
        <path d={`M${-arm},-5H${arm}L${arm - 8},5H${-arm + 8}Z`} style={url(u, "devB")} />
        <path d={`M${-arm + 6},-4H${arm - 6}`} style={st("glow", 1.4, 0.35)} />
        <circle cx={-arm} cy={0} r={8} style={f("dev")} />
        <circle cx={arm} cy={0} r={8} style={f("dev")} />
      </g>
      <path d="M0,-34L-16,4H16Z" style={url(u, "vioB")} />
      <circle cx={0} cy={0} r={13} style={url(u, "vioB")} />
      <circle cx={-4} cy={-4} r={4} style={f("glow", 0.6)} />
    </g>
  );
}

/** A padlock, shut: a polished shackle and a body with a keyhole. */
export function Lock({ u, x, y, s = 1 }: { u: string; x: number; y: number; s?: number }) {
  return (
    <g transform={place(x, y, s)}>
      <ellipse cx={0} cy={66} rx={58} ry={8} style={url(u, "shadow")} />
      <path d="M-30,-6V-34C-30,-56 -16,-70 0,-70C16,-70 30,-56 30,-34V-6" style={st("dev", 13)} />
      <path d="M-26,-14V-34C-26,-52 -14,-64 0,-64" style={st("glow", 2, 0.35)} />
      <rect x={-48} y={-10} width={96} height={74} rx={14} style={url(u, "vioB")} />
      <rect x={-44} y={-6} width={88} height={18} rx={9} style={f("glow", 0.16)} />
      <circle cx={0} cy={22} r={9} style={f("ink")} />
      <path d="M-4,26L-6,44H6L4,26Z" style={f("ink")} />
    </g>
  );
}

/** A magnifying glass: a glass lens with a highlight, a rim and a handle. */
export function Magnifier({ u, x, y, s = 1, rot = 0, children }: { u: string; x: number; y: number; s?: number; rot?: number; children?: ReactNode }) {
  return (
    <g transform={`${place(x, y, s)} rotate(${rot})`}>
      <path d="M38,38L84,84" style={st("dev", 16)} />
      <path d="M40,38L80,78" style={st("glow", 2, 0.3)} />
      <path d="M34,34L46,46" style={st("devHi", 18)} />
      <circle r={48} style={url(u, "glass")} />
      {children}
      <circle r={48} style={st("dev", 9)} />
      <path d="M-30,-18A34,34 0 0,1 -10,-34" style={st("glow", 5, 0.8)} />
    </g>
  );
}

/** A question mark card, an open question still to ask. */
export function QuestionCard({ u, x, y, w = 92, h = 70, rot = 0 }: { u: string; x: number; y: number; w?: number; h?: number; rot?: number }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${rot})`} filter={`url(#${u}lift)`}>
      <rect x={-w / 2} y={-h} width={w} height={h} rx={10} style={f("paper")} />
      <rect x={-w / 2} y={-h} width={w} height={h} rx={10} style={st("mid", 2)} />
      <path d={`M-9,${-h * 0.62}C-9,${-h * 0.82} 11,${-h * 0.82} 11,${-h * 0.62}C11,${-h * 0.5} 1,${-h * 0.48} 1,${-h * 0.36}`} style={st("vio", 4.5)} />
      <circle cx={1} cy={-h * 0.2} r={3.2} style={f("vio")} />
    </g>
  );
}

/** A tick card, a piece of evidence that holds. */
export function CheckCard({ u, x, y, w = 92, h = 70, rot = 0 }: { u: string; x: number; y: number; w?: number; h?: number; rot?: number }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${rot})`} filter={`url(#${u}lift)`}>
      <rect x={-w / 2} y={-h} width={w} height={h} rx={10} style={f("paper")} />
      <rect x={-w / 2} y={-h} width={w} height={h} rx={10} style={st("mid", 2)} />
      <circle cx={-w * 0.22} cy={-h / 2} r={13} style={f("vio")} />
      <path d={`M${-w * 0.22 - 6},${-h / 2}l4,4l8,-8`} style={st("paper", 2.6)} />
      <rect x={-w * 0.04} y={-h * 0.6} width={w * 0.36} height={6} rx={3} style={f("ink", 0.25)} />
      <rect x={-w * 0.04} y={-h * 0.42} width={w * 0.24} height={6} rx={3} style={f("ink", 0.15)} />
    </g>
  );
}

/** A light bulb with a glow, an idea taking shape. */
export function Bulb({ u, x, y, s = 1 }: { u: string; x: number; y: number; s?: number }) {
  return (
    <g transform={place(x, y, s)}>
      <circle cx={0} cy={-6} r={70} style={url(u, "light")} />
      <path d="M-26,-14C-26,-44 26,-44 26,-14C26,2 14,10 12,24H-12C-14,10 -26,2 -26,-14Z" style={f("lamp")} />
      <path d="M-26,-14C-26,-44 26,-44 26,-14C26,2 14,10 12,24H-12C-14,10 -26,2 -26,-14Z" style={st("vioHi", 3)} />
      <path d="M-8,10L-4,-6L0,4L4,-6L8,10" style={st("vio", 2)} />
      <rect x={-12} y={26} width={24} height={7} rx={3} style={f("dev")} />
      <rect x={-9} y={35} width={18} height={6} rx={3} style={f("dev")} />
    </g>
  );
}
