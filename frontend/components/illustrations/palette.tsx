import { useId, type ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * The illustration palette. Every colour a drawing uses is one of these
 * variables (a brand token where one fits, else a same-hue step between two
 * tokens), set on the scene's root `svg` (class `il`) and redefined under
 * `.dark`, so a drawing recolours with the theme without a single `dark:`
 * class. Values are HSL triplets in the brand's one hue family (violet and
 * the violet-leaning ink), never green, never cream, never two hues mixed.
 */
export const PALETTE = {
  light: {
    bg: "var(--violet-50)", // pale ground
    bg2: "var(--surface)", // white ground
    ink: "var(--violet-900)", // ink silhouette
    inkHi: "232 46% 27%", // the same ink, lifted for volume
    vio: "var(--violet-700)", // deep violet silhouette
    vioHi: "var(--violet-600)",
    mid: "var(--violet-200)",
    midHi: "var(--violet-100)",
    far: "260 100% 95%", // far haze, between the 50 and 100 steps
    rim: "var(--violet-300)", // rim light
    line: "var(--violet-50)", // detail lines drawn on a silhouette
    paper: "var(--surface)",
    rule: "var(--border-token)",
    dev: "var(--violet-900)", // device bodies: laptop, monitor
    devHi: "232 40% 30%",
    glow: "var(--surface)", // reflections and pools of daylight
    lamp: "var(--surface)", // a lit window, a lit bulb
  },
  dark: {
    bg: "231.4 51.9% 21.2%", // #1A2252
    bg2: "229.2 61% 16.1%", // #101942
    ink: "261.4 72% 74%", // silhouettes lift to light violet on ink
    inkHi: "260 90% 88%",
    vio: "261.3 81.6% 59.4%",
    vioHi: "261.3 83.9% 68.4%",
    mid: "232 40% 36%",
    midHi: "231 42% 29%",
    far: "231 46% 25%",
    rim: "260 100% 93%",
    line: "231.4 51.9% 21.2%",
    paper: "230 48% 28%",
    rule: "232 38% 40%",
    dev: "232 42% 40%",
    devHi: "232 40% 52%",
    glow: "231 40% 36%",
    lamp: "260 90% 86%",
  },
} as const;

export type Tone = keyof (typeof PALETTE)["light"];

/** Every scene's props: `title` is the alt text and the SVG's accessible name. */
export type SceneProps = { title: string; className?: string };

/** A palette colour, optionally with alpha: `col("ink", 0.2)`. */
export const col = (v: Tone, a?: number) =>
  a === undefined ? `hsl(var(--il-${v}))` : `hsl(var(--il-${v}) / ${a})`;
/** Fill style object. */
export const f = (v: Tone, a?: number) => ({ fill: col(v, a) });
/** Stroke style object, no fill. */
export const st = (v: Tone, w = 1.5, a?: number) => ({
  fill: "none",
  stroke: col(v, a),
  strokeWidth: w,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
});
/** A gradient or pattern defined by the scene, by its short name. */
export const url = (u: string, name: string) => ({ fill: `url(#${u}${name})` });

const vars = (p: Record<string, string>) =>
  Object.entries(p)
    .map(([k, v]) => `--il-${k}:${v};`)
    .join("");

// Motion is opt-in by the media query, the CSS twin of Tailwind's `motion-safe:`.
const CSS =
  `.il{${vars(PALETTE.light)}}.dark .il{${vars(PALETTE.dark)}}` +
  "@media (prefers-reduced-motion:no-preference){" +
  ".il .il-blink{animation:il-blink 1.1s steps(2,start) infinite}" +
  ".il .il-draw{stroke-dasharray:1;stroke-dashoffset:1;animation:il-draw 2.6s cubic-bezier(.2,.7,.2,1) .4s forwards}" +
  ".il .il-float{animation:il-float 6s ease-in-out infinite}" +
  ".il .il-wave{transform-box:fill-box;transform-origin:center;animation:il-wave 1.4s ease-in-out infinite}" +
  "}" +
  "@keyframes il-blink{to{visibility:hidden}}" +
  "@keyframes il-draw{to{stroke-dashoffset:0}}" +
  "@keyframes il-float{50%{transform:translateY(-6px)}}" +
  "@keyframes il-wave{50%{transform:scaleY(.45)}}";

/** A per-instance id prefix, so two scenes on one page never share an id. */
export function useScenePrefix() {
  return "il" + useId().replace(/[^a-zA-Z0-9]/g, "");
}

/** The gradients, patterns and filters every part may reference by name. */
function Defs({ u }: { u: string }) {
  const stop = (o: number, v: Tone, a = 1) => (
    <stop offset={o} style={{ stopColor: col(v), stopOpacity: a }} />
  );
  // People are drawn in one local frame (head near y -150, shoulders cropped
  // at y 0), so a user-space gradient gives every figure the same light.
  const person = (id: string, hi: Tone, lo: Tone) => (
    <linearGradient id={u + id} gradientUnits="userSpaceOnUse" x1="-60" y1="-200" x2="70" y2="140">
      {stop(0, hi)}
      {stop(0.55, lo)}
      {stop(1, lo)}
    </linearGradient>
  );
  const box = (id: string, hi: Tone, lo: Tone) => (
    <linearGradient id={u + id} x1="0" y1="0" x2="0.35" y2="1">
      {stop(0, hi)}
      {stop(1, lo)}
    </linearGradient>
  );
  return (
    <defs>
      <linearGradient id={u + "bg"} x1="0" y1="0" x2="0" y2="1">
        {stop(0, "bg")}
        {stop(1, "bg2")}
      </linearGradient>
      {person("ink", "inkHi", "ink")}
      {person("vio", "vioHi", "vio")}
      {person("mid", "midHi", "mid")}
      {box("inkB", "inkHi", "ink")}
      {box("vioB", "vioHi", "vio")}
      {box("midB", "midHi", "mid")}
      {box("devB", "devHi", "dev")}
      {box("paperB", "paper", "bg")}
      <linearGradient id={u + "glass"} x1="0" y1="0" x2="1" y2="1">
        {stop(0, "glow", 0.55)}
        {stop(0.5, "midHi", 0.15)}
        {stop(1, "glow", 0.35)}
      </linearGradient>
      <linearGradient id={u + "haze"} x1="0" y1="0" x2="0" y2="1">
        {stop(0, "bg", 0)}
        {stop(1, "bg", 0.9)}
      </linearGradient>
      <linearGradient id={u + "fade"} x1="0" y1="0" x2="0" y2="1">
        {stop(0, "vioHi", 0.28)}
        {stop(1, "vioHi", 0)}
      </linearGradient>
      <radialGradient id={u + "shadow"}>
        {stop(0, "ink", 0.22)}
        {stop(1, "ink", 0)}
      </radialGradient>
      <radialGradient id={u + "light"}>
        {stop(0, "glow", 0.9)}
        {stop(1, "glow", 0)}
      </radialGradient>
      <filter id={u + "soft"} x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="7" />
      </filter>
      <filter id={u + "lift"} x="-20%" y="-20%" width="140%" height="150%">
        <feDropShadow dx="0" dy="8" stdDeviation="10" style={{ floodColor: col("ink"), floodOpacity: 0.12 }} />
      </filter>
    </defs>
  );
}

/** The frame every scene draws in: title, palette, shared defs, ground. */
export function Scene({
  u,
  title,
  className,
  w = 800,
  h = 560,
  ground = true,
  children,
}: {
  u: string;
  title: string;
  className?: string;
  w?: number;
  h?: number;
  ground?: boolean;
  children: ReactNode;
}) {
  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label={title}
      className={cn("il block h-auto w-full", className)}
    >
      <title>{title}</title>
      <style dangerouslySetInnerHTML={{ __html: CSS }} />
      <Defs u={u} />
      <clipPath id={u + "frame"}>
        <rect width={w} height={h} rx={ground ? 20 : 0} />
      </clipPath>
      <g clipPath={`url(#${u}frame)`}>
        {ground ? <rect width={w} height={h} style={url(u, "bg")} /> : null}
        {children}
      </g>
    </svg>
  );
}

/** A soft elliptical contact shadow. */
export function Shadow({ u, cx, cy, rx, ry = rx * 0.14 }: { u: string; cx: number; cy: number; rx: number; ry?: number }) {
  return <ellipse cx={cx} cy={cy} rx={rx} ry={ry} style={url(u, "shadow")} />;
}

/** A deterministic pseudo-random sequence, so server and client draw the same city. */
export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Placement for any part: translate, uniform scale, optional mirror. */
export const place = (x: number, y: number, s = 1, flip = false) =>
  `translate(${x} ${y}) scale(${flip ? -s : s} ${s})`;
