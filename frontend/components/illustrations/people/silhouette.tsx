import { useId, type ReactNode } from "react";

import { col, f, st, url } from "../palette";

export type BodyTone = "ink" | "vio" | "mid";

/**
 * A solid figure from a union of outlines, lit like a real shadow: a
 * same-hue gradient for volume and a thin rim of light on the lit edge
 * (the shape is drawn in rim colour, then again a few units off inside a
 * mask of itself, so only a crescent of rim shows). `children` are detail lines drawn on top.
 */
export function Silhouette({
  u,
  d,
  tone = "ink",
  flip = false,
  rim = true,
  children,
}: {
  u: string;
  d: string[];
  tone?: BodyTone;
  flip?: boolean;
  rim?: boolean;
  children?: ReactNode;
}) {
  const id = u + "c" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const body = url(u, tone);
  if (!rim) {
    return (
      <g>
        {d.map((p, i) => (
          <path key={i} d={p} style={body} />
        ))}
        {children}
      </g>
    );
  }
  // The light comes from the upper left of the scene, whichever way the figure faces.
  const dx = flip ? -2.6 : 2.6;
  return (
    <g>
      {/* A mask, not a clip path: a mask paints each outline, so the union
          holds whatever way each outline winds. */}
      <mask id={id} maskUnits="userSpaceOnUse" x={-180} y={-270} width={360} height={720}>
        {d.map((p, i) => (
          <path key={i} d={p} style={{ fill: "white" }} />
        ))}
      </mask>
      <g mask={`url(#${id})`}>
        {d.map((p, i) => (
          <path key={i} d={p} style={f("rim", tone === "mid" ? 0.9 : 1)} />
        ))}
        <g transform={`translate(${dx} 1.8)`}>
          {d.map((p, i) => (
            <path key={i} d={p} style={body} />
          ))}
        </g>
      </g>
      {children}
    </g>
  );
}

/** Detail line on a figure: a collar, a lapel, a hairline. */
export function Line({ d, w = 1.8, a = 0.85 }: { d: string; w?: number; a?: number }) {
  return <path d={d} style={st("line", w, a)} />;
}

/** Detail fill on a figure: a shirt front, a saree's pallu. */
export function Patch({ d, a = 1, tone = "line" }: { d: string; a?: number; tone?: "line" | "mid" | "midHi" | "rim" }) {
  return <path d={d} style={f(tone, a)} />;
}

/** A detail drawn in the figure's own body colour, over a patch. */
export function Body({ u, d, tone }: { u: string; d: string; tone: BodyTone }) {
  return <path d={d} style={url(u, tone)} />;
}

export const tint = (a: number) => ({ fill: col("mid", a) });
