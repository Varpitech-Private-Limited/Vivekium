import { useId, type ReactNode } from "react";

import { f, place, st, url, type Tone } from "../palette";
import { Bust, type Look } from "../people";

/** Grade-word chip colours, strongest first: Very High, High, Medium, Low. */
const CHIP: Tone[] = ["vio", "mid", "midHi", "rule"];

/**
 * The report as a screen shows it: a header with the person, rows of
 * parameters each with a grade-word chip (shape only, never a number), and
 * the reasons as a short paragraph. Drawn in a `w` by `h` box from 0,0.
 */
export function ReportScreen({
  u,
  w,
  h,
  grades = [0, 1, 0, 2],
  who,
  cursor = true,
}: {
  u: string;
  w: number;
  h: number;
  grades?: number[];
  who?: Look;
  cursor?: boolean;
}) {
  const clip = u + "av" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const pad = w * 0.07;
  const rowH = (h * 0.46) / grades.length;
  const top = h * 0.24;
  return (
    <g>
      <rect width={w} height={h} style={f("paper")} />
      <rect width={w} height={h * 0.17} style={f("bg")} />
      <circle cx={pad + h * 0.05} cy={h * 0.085} r={h * 0.05} style={f("midHi")} />
      {who ? (
        <>
          <clipPath id={clip}>
            <circle cx={pad + h * 0.05} cy={h * 0.085} r={h * 0.05} />
          </clipPath>
          <g clipPath={`url(#${clip})`}>
            <Bust u={u} look={who} x={pad + h * 0.05} y={h * 0.15} s={(h * 0.1) / 170} rim={false} />
          </g>
        </>
      ) : null}
      <rect x={pad + h * 0.13} y={h * 0.06} width={w * 0.34} height={h * 0.035} rx={h * 0.017} style={f("ink", 0.85)} />
      <rect x={pad + h * 0.13} y={h * 0.11} width={w * 0.22} height={h * 0.025} rx={h * 0.012} style={f("ink", 0.25)} />
      {grades.map((g, i) => {
        const ry = top + i * rowH;
        return (
          <g key={i}>
            <rect x={pad} y={ry + rowH * 0.3} width={w * (0.34 - (i % 2) * 0.06)} height={rowH * 0.26} rx={rowH * 0.13} style={f("ink", 0.2)} />
            <rect x={w - pad - w * 0.2} y={ry + rowH * 0.16} width={w * 0.2} height={rowH * 0.56} rx={rowH * 0.28} style={f(CHIP[g])} />
            {i < grades.length - 1 ? <path d={`M${pad},${ry + rowH}H${w - pad}`} style={st("rule", 1)} /> : null}
          </g>
        );
      })}
      {[0, 1, 2].map((i) => (
        <rect key={i} x={pad} y={h * 0.76 + i * h * 0.06} width={w * (i === 2 ? 0.5 : 0.84)} height={h * 0.026} rx={h * 0.013} style={f("ink", 0.16)} />
      ))}
      {cursor ? <rect x={pad + w * 0.52} y={h * 0.875} width={2} height={h * 0.04} className="il-blink" style={f("vioHi")} /> : null}
    </g>
  );
}

/** A laptop square to the viewer: lid with bezel and camera, base in slight top view. */
export function Laptop({
  u,
  x,
  y,
  s = 1,
  children,
}: {
  u: string;
  x: number;
  y: number;
  s?: number;
  /** Screen content, drawn in a 236 by 148 box. */
  children?: ReactNode;
}) {
  return (
    <g transform={place(x, y, s)}>
      <ellipse cx={0} cy={6} rx={170} ry={9} style={url(u, "shadow")} />
      <rect x={-130} y={-178} width={260} height={172} rx={10} style={url(u, "devB")} />
      <rect x={-128} y={-176} width={256} height={168} rx={9} style={st("glow", 1, 0.18)} />
      <circle cx={0} cy={-170} r={1.6} style={f("glow", 0.5)} />
      <g transform="translate(-118 -164)">{children}</g>
      <path d="M-150,-6H150L160,4C160,6 158,8 154,8H-154C-158,8 -160,6 -160,4Z" style={url(u, "devB")} />
      <path d="M-150,-6H150" style={st("glow", 1.2, 0.45)} />
      <path d="M-26,-6H26L22,-2H-22Z" style={f("ink", 0.35)} />
    </g>
  );
}

/**
 * A laptop turned three-quarters, its screen facing up-left toward a person
 * on the left while staying readable to the viewer.
 */
export function LaptopAngled({ u, x, y, s = 1, children }: { u: string; x: number; y: number; s?: number; children?: ReactNode }) {
  return (
    <g transform={place(x, y, s)}>
      <ellipse cx={30} cy={8} rx={150} ry={10} style={url(u, "shadow")} />
      {/* Base: a parallelogram on the desk, keyboard faintly ruled. */}
      <path d="M-120,0L80,0L160,-40L-20,-40Z" style={url(u, "devB")} />
      <path d="M-120,0L80,0L82,6L-118,6Z" style={f("dev")} />
      <path d="M-80,-8L70,-8L120,-32L-30,-32Z" style={f("ink", 0.28)} />
      <path d="M-120,0L80,0" style={st("glow", 1.2, 0.4)} />
      {/* Lid hinged at the back edge, leaning back. */}
      <g transform="matrix(1 0 -0.35 1 0 0)">
        <g transform="translate(-20 -40)">
          <path d="M0,0L0,-170Q0,-176 6,-176L174,-176Q180,-176 180,-170L180,0Z" style={url(u, "devB")} />
          <g transform="translate(9 -167)">{children}</g>
        </g>
      </g>
    </g>
  );
}

/** A desktop monitor on a stand. Screen content draws in a `w` by `h` box. */
export function Monitor({ u, x, y, w = 300, h = 190, children }: { u: string; x: number; y: number; w?: number; h?: number; children?: ReactNode }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <ellipse cx={w / 2 + 10} cy={h + 70} rx={w * 0.4} ry={9} style={url(u, "shadow")} />
      <path d={`M${w / 2 - 14},${h + 12}H${w / 2 + 14}L${w / 2 + 22},${h + 62}H${w / 2 - 22}Z`} style={url(u, "devB")} />
      <path d={`M${w / 2 - 60},${h + 62}H${w / 2 + 60}Q${w / 2 + 66},${h + 62} ${w / 2 + 66},${h + 68}H${w / 2 - 66}Q${w / 2 - 66},${h + 62} ${w / 2 - 60},${h + 62}Z`} style={f("dev")} />
      <rect x={-12} y={-12} width={w + 24} height={h + 26} rx={12} style={url(u, "devB")} />
      <path d={`M-4,-11H${w + 4}`} style={st("glow", 1.2, 0.35)} />
      <g>{children}</g>
    </g>
  );
}

/**
 * A video call window: title bar, the remote participant's tile (a bust,
 * lit from a window behind them), a self-view, and the call controls.
 */
export function CallWindow({
  u,
  x,
  y,
  w,
  h,
  who,
  self,
  side,
}: {
  u: string;
  x: number;
  y: number;
  w: number;
  h: number;
  who: Look;
  self?: Look;
  /** Optional panel content on the right, drawn in a box of its own size. */
  side?: (pw: number, ph: number) => ReactNode;
}) {
  const id = `${u}call${x}${y}`;
  const bar = 26;
  const tileW = side ? w * 0.58 : w;
  const tileH = h - bar - 44;
  const sw = tileW * 0.3;
  const sh = sw * 0.72;
  return (
    <g transform={`translate(${x} ${y})`} filter={`url(#${u}lift)`}>
      <rect width={w} height={h} rx={14} style={f("paper")} />
      <path d={`M0,${bar}V14Q0,0 14,0H${w - 14}Q${w},0 ${w},14V${bar}Z`} style={f("bg")} />
      {["mid", "midHi", "rule"].map((t, i) => (
        <circle key={t} cx={16 + i * 14} cy={bar / 2} r={4} style={f(t as Tone)} />
      ))}
      <rect x={w / 2 - 50} y={bar / 2 - 4} width={100} height={8} rx={4} style={f("ink", 0.12)} />
      <clipPath id={id}>
        <rect x={10} y={bar + 8} width={tileW - 20} height={tileH} rx={10} />
      </clipPath>
      <g clipPath={`url(#${id})`}>
        <rect x={10} y={bar + 8} width={tileW - 20} height={tileH} style={url(u, "midB")} />
        {/* Their room: a window and a shelf, out of focus. */}
        <rect x={tileW * 0.62} y={bar + 24} width={tileW * 0.28} height={tileH * 0.5} rx={4} style={f("glow", 0.55)} />
        <path d={`M${tileW * 0.76},${bar + 24}V${bar + 24 + tileH * 0.5}`} style={st("mid", 3)} />
        <rect x={20} y={bar + tileH * 0.42} width={tileW * 0.22} height={5} style={f("glow", 0.4)} />
        <Bust u={u} look={who} x={tileW * 0.4} y={bar + 8 + tileH + 4} s={tileH / 230} tone="vio" />
      </g>
      {self ? (
        <g>
          <clipPath id={id + "s"}>
            <rect x={tileW - 18 - sw} y={bar + tileH - sh} width={sw} height={sh} rx={5} />
          </clipPath>
          <rect x={tileW - 18 - sw} y={bar + tileH - sh} width={sw} height={sh} rx={5} style={f("dev")} />
          <g clipPath={`url(#${id}s)`}>
            <Bust u={u} look={self} x={tileW - 18 - sw / 2} y={bar + tileH + 2} s={sh / 190} tone="mid" rim={false} />
          </g>
          <rect x={tileW - 18 - sw} y={bar + tileH - sh} width={sw} height={sh} rx={5} style={st("glow", 1.5, 0.85)} />
        </g>
      ) : null}
      {side ? <g transform={`translate(${tileW} ${bar + 8})`}>{side(w - tileW - 10, tileH)}</g> : null}
      {/* Controls: microphone, camera, share, and leave. */}
      <g transform={`translate(${tileW / 2} ${h - 22})`}>
        {[-48, -16, 16].map((cx) => (
          <circle key={cx} cx={cx} cy={0} r={12} style={f("bg")} />
        ))}
        <rect x={-50.5} y={-7} width={5} height={9} rx={2.5} style={f("vio")} />
        <path d="M-53,-1Q-48,7 -43,-1M-48,3V7" style={st("vio", 1.6)} />
        <rect x={-22} y={-4} width={9} height={8} rx={1.5} style={st("vio", 1.8)} />
        <path d="M-13,-2L-9,-4V4L-13,2" style={st("vio", 1.8)} />
        <path d="M11,3L16,-3L21,3M16,-3V5" style={st("vio", 1.8)} />
        <rect x={34} y={-12} width={34} height={24} rx={12} style={f("vio")} />
        <path d="M43,1Q51,-5 59,1" style={st("paper", 2.4)} />
      </g>
    </g>
  );
}
