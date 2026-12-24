import type { ReactNode } from "react";

import { f, place, st, url, type Tone } from "../palette";

/** A sheet of paper with a soft shadow, a folded corner and ruled text lines. */
export function Sheet({
  u,
  x,
  y,
  w = 150,
  h = 196,
  rot = 0,
  lines = 7,
  head = true,
  faded = false,
  children,
}: {
  u: string;
  x: number;
  y: number;
  w?: number;
  h?: number;
  rot?: number;
  lines?: number;
  head?: boolean;
  faded?: boolean;
  children?: ReactNode;
}) {
  const fold = w * 0.14;
  const ink = faded ? 0.1 : 0.2;
  return (
    <g transform={`translate(${x} ${y}) rotate(${rot} ${w / 2} ${h / 2})`}>
      <rect x={4} y={8} width={w} height={h} rx={6} style={f("ink", 0.08)} filter={`url(#${u}soft)`} />
      <path d={`M6,0H${w - fold}L${w},${fold}V${h - 6}Q${w},${h} ${w - 6},${h}H6Q0,${h} 0,${h - 6}V6Q0,0 6,0Z`} style={url(u, "paperB")} />
      <path d={`M${w - fold},0V${fold - 3}Q${w - fold},${fold} ${w - fold + 3},${fold}H${w}Z`} style={f("rule")} />
      <path d={`M6,0H${w - fold}L${w},${fold}V${h - 6}Q${w},${h} ${w - 6},${h}H6Q0,${h} 0,${h - 6}V6Q0,0 6,0Z`} style={st("rule", 1.2)} />
      {head ? <rect x={w * 0.12} y={h * 0.1} width={w * 0.46} height={h * 0.045} rx={h * 0.022} style={f("ink", faded ? 0.3 : 0.75)} /> : null}
      {Array.from({ length: lines }, (_, i) => (
        <rect
          key={i}
          x={w * 0.12}
          y={h * 0.24 + i * h * 0.085}
          width={w * (i % 3 === 2 ? 0.5 : 0.76)}
          height={h * 0.026}
          rx={h * 0.013}
          style={f("ink", ink)}
        />
      ))}
      {children}
    </g>
  );
}

/** A stack of CVs, slightly fanned, the pile a recruiter no longer sends. */
export function Pile({ u, x, y, s = 1, faded = true }: { u: string; x: number; y: number; s?: number; faded?: boolean }) {
  return (
    <g transform={place(x, y, s)}>
      {[
        [-14, 6, -9],
        [18, -2, 7],
        [-4, -10, -3],
        [10, -18, 4],
        [0, -26, -1],
      ].map(([dx, dy, r], i) => (
        <Sheet key={i} u={u} x={dx} y={dy} w={132} h={172} rot={r} faded={faded} lines={6}>
          <circle cx={112} cy={24} r={9} style={f("midHi", faded ? 0.6 : 1)} />
        </Sheet>
      ))}
    </g>
  );
}

const CHIP: Tone[] = ["vio", "mid", "midHi", "rule"];

/** One clear report: a header, grade-word chips per row, and the reasons. */
export function ReportSheet({
  u,
  x,
  y,
  w = 200,
  h = 260,
  rot = 0,
  grades = [0, 1, 0, 2],
  checks = true,
}: {
  u: string;
  x: number;
  y: number;
  w?: number;
  h?: number;
  rot?: number;
  grades?: number[];
  checks?: boolean;
}) {
  const row = h * 0.105;
  return (
    <Sheet u={u} x={x} y={y} w={w} h={h} rot={rot} lines={0} head>
      <rect x={w * 0.12} y={h * 0.165} width={w * 0.3} height={h * 0.026} rx={h * 0.013} style={f("ink", 0.25)} />
      {grades.map((g, i) => {
        const ry = h * 0.25 + i * row;
        return (
          <g key={i}>
            {checks ? (
              <path d={`M${w * 0.12},${ry + row * 0.42}l${w * 0.025},${w * 0.025}l${w * 0.045},${-w * 0.05}`} style={st("vioHi", 2.2)} />
            ) : null}
            <rect x={w * (checks ? 0.22 : 0.12)} y={ry + row * 0.3} width={w * 0.3} height={row * 0.24} rx={row * 0.12} style={f("ink", 0.2)} />
            <rect x={w * 0.62} y={ry + row * 0.14} width={w * 0.26} height={row * 0.56} rx={row * 0.28} style={f(CHIP[g])} />
          </g>
        );
      })}
      <path d={`M${w * 0.12},${h * 0.7}H${w * 0.88}`} style={st("rule", 1.2)} />
      {[0, 1, 2].map((i) => (
        <rect key={i} x={w * 0.12} y={h * 0.75 + i * h * 0.065} width={w * (i === 2 ? 0.46 : 0.76)} height={h * 0.024} rx={h * 0.012} style={f("ink", 0.16)} />
      ))}
    </Sheet>
  );
}

/** A speech bubble with a tail; content draws in a `w` by `h` box. */
export function Bubble({
  u,
  x,
  y,
  w,
  h,
  tail = "left",
  tone = "paper",
  children,
}: {
  u: string;
  x: number;
  y: number;
  w: number;
  h: number;
  tail?: "left" | "right";
  tone?: "paper" | "vio";
  children?: ReactNode;
}) {
  const t = tail === "left" ? `M${w * 0.2},${h - 1}L${w * 0.12},${h + 22}L${w * 0.38},${h - 1}Z` : `M${w * 0.62},${h - 1}L${w * 0.88},${h + 22}L${w * 0.8},${h - 1}Z`;
  const fill = tone === "vio" ? url(u, "vioB") : f("paper");
  return (
    <g transform={`translate(${x} ${y})`} filter={`url(#${u}lift)`}>
      <rect width={w} height={h} rx={Math.min(22, h / 2.4)} style={fill} />
      <path d={t} style={fill} />
      {children}
    </g>
  );
}

/** A sound wave of rounded bars, the shape of a voice. */
export function Wave({ x, y, n = 9, gap = 12, tone = "vioHi" }: { x: number; y: number; n?: number; gap?: number; tone?: Tone }) {
  const hs = [10, 22, 34, 18, 40, 26, 14, 30, 16, 24, 12];
  return (
    <g transform={`translate(${x} ${y})`}>
      {Array.from({ length: n }, (_, i) => (
        <rect
          key={i}
          x={i * gap}
          y={-hs[i % hs.length] / 2}
          width={gap * 0.5}
          height={hs[i % hs.length]}
          rx={gap * 0.25}
          className="il-wave"
          style={{ ...f(tone), animationDelay: `${(i % 5) * 0.12}s` }}
        />
      ))}
    </g>
  );
}

/** A wall calendar page, one day ringed. No numbers: the grid is the date. */
export function Calendar({ u, x, y, w = 120 }: { u: string; x: number; y: number; w?: number }) {
  const h = w * 0.9;
  const c = (w - 24) / 7;
  return (
    <g transform={`translate(${x} ${y})`} filter={`url(#${u}lift)`}>
      <rect width={w} height={h} rx={10} style={f("paper")} />
      <path d={`M0,${h * 0.24}V10Q0,0 10,0H${w - 10}Q${w},0 ${w},10V${h * 0.24}Z`} style={url(u, "vioB")} />
      {[0.28, 0.72].map((k) => (
        <rect key={k} x={w * k - 3} y={-7} width={6} height={16} rx={3} style={f("dev")} />
      ))}
      {Array.from({ length: 21 }, (_, i) => (
        <rect key={i} x={12 + (i % 7) * c + c * 0.2} y={h * 0.34 + Math.floor(i / 7) * c * 0.95} width={c * 0.6} height={c * 0.5} rx={1.5} style={f(i === 10 ? "vio" : "ink", i === 10 ? 1 : 0.14)} />
      ))}
      <circle cx={12 + 3 * c + c * 0.5} cy={h * 0.34 + c * 0.95 + c * 0.25} r={c * 0.62} style={st("vioHi", 2)} />
    </g>
  );
}

/** A clock face at half past, the half hour shaded. */
export function Clock({ u, x, y, r = 30 }: { u: string; x: number; y: number; r?: number }) {
  return (
    <g transform={`translate(${x} ${y})`} filter={`url(#${u}lift)`}>
      <circle r={r} style={f("paper")} />
      <circle r={r - 3} style={st("mid", 2)} />
      <path d={`M0,${-r * 0.82}A${r * 0.82},${r * 0.82} 0 0,1 0,${r * 0.82}Z`} style={f("vioHi", 0.18)} />
      {Array.from({ length: 12 }, (_, i) => (
        <path key={i} d={`M0,${-r + 7}V${-r + (i % 3 ? 10 : 13)}`} transform={`rotate(${i * 30})`} style={st("ink", 1.6, 0.5)} />
      ))}
      <path d={`M0,0V${r * 0.66}`} style={st("ink", 2.2)} />
      <path d={`M0,0L${-r * 0.34},${-r * 0.3}`} style={st("ink", 3)} />
      <circle r={3} style={f("vio")} />
    </g>
  );
}
