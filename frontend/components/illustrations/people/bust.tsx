import type { ReactNode } from "react";

import { f, place, st } from "../palette";
import {
  beard,
  bunLow,
  bunTop,
  curls,
  gradCap,
  hairFront,
  headFront,
  ponytailFront,
  torsoFront,
  turban,
  turbanFolds,
} from "./geometry";
import { Body, Line, Patch, Silhouette, tint, type BodyTone } from "./silhouette";

export type Hair = keyof typeof hairFront | "curls" | "bun" | "lowBun" | "ponytail" | "turban" | "none";
export type Outfit =
  | "suit"
  | "suitOpen"
  | "blazer"
  | "shirt"
  | "tee"
  | "kurta"
  | "bandhgala"
  | "saree"
  | "turtleneck"
  | "cardigan";
export type Extra =
  | "glasses"
  | "headset"
  | "lanyard"
  | "backpack"
  | "gradCap"
  | "earrings"
  | "beard"
  | "grey"
  | "thinking"
  | "laptop"
  | "folder"
  | "bag";

export type Look = {
  build?: "slim" | "regular" | "broad";
  feminine?: boolean;
  hair: Hair;
  outfit: Outfit;
  extras?: Extra[];
};

const BUILD = { slim: 84, regular: 94, broad: 104 } as const;

/** Clothing detail lines over the chest, for a front view. */
function outfitDetail(o: Outfit, u: string, tone: BodyTone, fem: boolean): ReactNode {
  const shirtV = fem ? "M-13,-101Q0,-96 13,-101L0,-58Z" : "M-16,-100Q0,-95 16,-100L2,-44L-2,-44Z";
  const lapels = fem
    ? "M-15,-100C-24,-86 -27,-77 -22,-70L-3,-40M15,-100C24,-86 27,-77 22,-70L3,-40"
    : "M-17,-99L-29,-73L-21,-70L-4,-38M17,-99L29,-73L21,-70L4,-38";
  switch (o) {
    case "suit":
      return (
        <>
          <Patch d={shirtV} />
          <Body u={u} tone={tone} d="M-5,-96L5,-96L3.5,-87L-3.5,-87ZM-3.5,-87L3.5,-87L7,-56L0,-46L-7,-56Z" />
          <path d="M-12,-103L-5,-86L0,-94M12,-103L5,-86L0,-94" style={st("ink", 1.2, 0.35)} />
          <Line d={lapels} w={2.2} />
          <Line d="M-58,-60L-44,-60" w={1.6} a={0.6} />
        </>
      );
    case "suitOpen":
      return (
        <>
          <Patch d={shirtV} />
          <path d="M-12,-103L-5,-86L0,-94M12,-103L5,-86L0,-94" style={st("ink", 1.2, 0.35)} />
          <Line d={lapels} w={2.2} />
        </>
      );
    case "blazer":
      return (
        <>
          <Patch d={shirtV} />
          <Line d={lapels} w={2.2} />
          <Line d="M-10,-103L-16,-92L-6,-84M10,-103L16,-92L6,-84" w={1.4} a={0.6} />
        </>
      );
    case "shirt":
      return (
        <>
          <Line d="M-13,-105L-21,-90L-6,-80L0,-88L6,-80L21,-90L13,-105" w={1.9} />
          <Line d="M0,-88L0,-20" w={1.4} a={0.6} />
          <circle cx={0} cy={-62} r={1.5} style={f("line", 0.7)} />
          <circle cx={0} cy={-40} r={1.5} style={f("line", 0.7)} />
        </>
      );
    case "tee":
      return <Line d="M-17,-100C-12,-88 12,-88 17,-100" w={2} />;
    case "turtleneck":
      return (
        <>
          <Line d="M-14,-112C-6,-108 6,-108 14,-112M-15,-102C-6,-97 6,-97 15,-102" w={1.8} />
          <Line d="M-15,-107C-6,-103 6,-103 15,-107" w={1.1} a={0.5} />
        </>
      );
    case "kurta":
      return (
        <>
          <Line d="M-13,-107C-8,-101 8,-101 13,-107M-14,-101C-8,-96 8,-96 14,-101" w={1.7} />
          <Line d="M4,-98L4,-48" w={1.3} a={0.7} />
          {[-88, -76, -64].map((y) => (
            <circle key={y} cx={4} cy={y} r={1.7} style={f("line", 0.85)} />
          ))}
        </>
      );
    case "bandhgala":
      return (
        <>
          <Line d="M-13,-108C-8,-101 8,-101 13,-108M-14,-101C-8,-96 8,-96 14,-101" w={1.8} />
          <Line d="M0,-97L0,-4" w={1.3} a={0.65} />
          {[-84, -66, -48, -30].map((y) => (
            <circle key={y} cx={0} cy={y} r={1.9} style={f("line", 0.9)} />
          ))}
          <Line d="M-44,-58L-30,-58" w={1.5} a={0.6} />
        </>
      );
    case "saree":
      // The pallu crosses from the wearer's left shoulder to the waist, edged in zari.
      return (
        <>
          <Patch d="M18,-99C30,-96 52,-92 66,-86C50,-60 10,-24 -40,2L-82,2C-32,-28 4,-64 18,-99Z" tone="mid" a={0.42} />
          <Line d="M66,-86C50,-60 10,-24 -40,2" w={2.2} a={0.9} />
          <Line d="M60,-88C44,-62 4,-28 -48,2" w={1} a={0.55} />
          <Line d="M18,-99C4,-64 -32,-28 -82,2" w={1.4} a={0.7} />
          <Line d="M-15,-100C-12,-86 4,-82 12,-92" w={1.7} />
          <Line d="M40,-78C26,-56 0,-30 -30,-8M30,-84C16,-60 -10,-34 -44,-6" w={0.9} a={0.35} />
        </>
      );
    case "cardigan":
      return (
        <>
          <Line d="M-13,-104L-19,-91L-6,-84L0,-92L6,-84L19,-91L13,-104" w={1.6} />
          <Line d="M-8,-86L-4,-20M8,-86L4,-20" w={2} />
          {[-62, -44, -26].map((y) => (
            <circle key={y} cx={-6} cy={y} r={1.6} style={f("line", 0.8)} />
          ))}
        </>
      );
  }
}

/** Outline pieces for the hair, joined into the silhouette. */
function hairShapes(h: Hair): string[] {
  switch (h) {
    case "none":
      return [];
    case "curls":
      return [curls()];
    case "bun":
      return [hairFront.sleek, bunTop];
    case "lowBun":
      return [hairFront.sleek, bunLow];
    case "ponytail":
      return [hairFront.sleek, ponytailFront];
    case "turban":
      return [turban];
    default:
      return [hairFront[h]];
  }
}

/** Head-and-shoulders bust. Local origin is the bottom centre; it is about 210 wide and 212 tall. */
export function Bust({
  u,
  look,
  x = 0,
  y = 0,
  s = 1,
  flip = false,
  tone = "ink",
  rim,
  back = false,
}: {
  u: string;
  look: Look;
  x?: number;
  y?: number;
  s?: number;
  flip?: boolean;
  tone?: BodyTone;
  rim?: boolean;
  /** Seen from behind: no face-side details, a jacket collar at the nape. */
  back?: boolean;
}) {
  const fem = !!look.feminine;
  const ex = new Set(look.extras ?? []);
  const w = BUILD[look.build ?? (fem ? "slim" : "regular")];
  const n = fem ? 10.5 : 12.5;
  const head = fem ? headFront(28, -113, 11, -188) : headFront(30.5, -110, 13.5);
  const shapes = [torsoFront(w, n, fem ? -82 : -84), head, ...hairShapes(look.hair)];
  if (ex.has("beard")) shapes.push(beard);
  if (ex.has("gradCap")) shapes.push(gradCap, "M38,-189L40,-189L41,-160L37,-160Z", "M35,-162C35,-166 43,-166 43,-162L44,-150L34,-150Z");
  if (ex.has("headset")) shapes.push("M30,-160C28,-156 28,-140 31,-136L40,-136C42,-140 42,-156 40,-160Z", "M-30,-160C-28,-156 -28,-140 -31,-136L-40,-136C-42,-140 -42,-156 -40,-160Z");
  if (ex.has("backpack")) shapes.push("M-58,-90C-84,-104 -106,-90 -108,-56L-110,2L-90,2Z");
  if (ex.has("thinking")) shapes.push("M30,2C33,-30 36,-62 33,-94C32,-102 28,-108 23,-112C19,-117 20,-126 27,-128C33,-130 39,-124 41,-116C43,-108 45,-98 47,-90C53,-60 60,-28 64,2Z");
  return (
    <g transform={place(x, y, s, flip)}>
      <Silhouette u={u} d={shapes} tone={tone} flip={flip} rim={rim}>
        {back ? <Line d="M-15,-103C-6,-97 6,-97 15,-103" w={1.6} a={0.6} /> : outfitDetail(look.outfit, u, tone, fem)}
        {ex.has("grey") ? <path d={hairShapes(look.hair)[0]} style={tint(0.55)} /> : null}
        {look.hair === "turban" ? turbanFolds.map((d) => <Line key={d} d={d} w={1.6} a={0.55} />) : null}
        {look.hair === "long" || look.hair === "swept" ? (
          <Line d="M-25,-128C-22,-112 -22,-96 -30,-76M25,-128C22,-112 22,-96 30,-76" w={1.3} a={0.55} />
        ) : null}
        {look.hair === "bob" ? <Line d="M-24,-130C-23,-120 -22,-112 -24,-106M24,-130C23,-120 22,-112 24,-106" w={1.2} a={0.5} /> : null}
        {ex.has("glasses") && !back ? (
          <g style={st("line", 1.4, 0.95)}>
            <rect x={-23} y={-157} width={16} height={10.5} rx={4} />
            <rect x={7} y={-157} width={16} height={10.5} rx={4} />
            <path d="M-7,-152Q0,-155 7,-152M-23,-153L-30,-155M23,-153L30,-155" />
          </g>
        ) : null}
        {ex.has("earrings") ? (
          <>
            <circle cx={-31} cy={-130} r={2} style={f("line", 0.9)} />
            <circle cx={31} cy={-130} r={2} style={f("line", 0.9)} />
          </>
        ) : null}
        {ex.has("headset") ? (
          <>
            <path d="M-35,-158C-38,-206 38,-206 35,-158" style={st("line", 2.4, 0.9)} />
            <path d="M36,-142C38,-124 28,-116 12,-117" style={st("line", 1.8, 0.9)} />
            <rect x={6} y={-120} width={8} height={5} rx={2.5} style={f("line", 0.95)} />
          </>
        ) : null}
        {ex.has("gradCap") ? <Line d="M-50,-189L0,-171L50,-189M0,-190L38,-189" w={1.2} a={0.55} /> : null}
        {ex.has("lanyard") ? (
          <>
            <Line d="M-12,-101L-4,-58M12,-101L4,-58" w={1.6} />
            <rect x={-8} y={-58} width={16} height={21} rx={2.5} style={f("line", 0.95)} />
            <rect x={-4.5} y={-52} width={9} height={5} rx={1} style={f("mid")} />
          </>
        ) : null}
        {ex.has("backpack") ? <Line d="M-46,-90C-44,-60 -46,-30 -50,2M46,-90C44,-60 46,-30 50,2" w={3.6} a={0.85} /> : null}
        {ex.has("bag") ? <Line d="M44,-92C30,-60 -6,-26 -40,2" w={3.2} a={0.85} /> : null}
        {ex.has("thinking") ? <Line d="M33,-20C35,-50 36,-76 33,-96C32,-104 28,-109 23,-112" w={1.3} a={0.6} /> : null}
        {ex.has("laptop") ? (
          <g>
            <path d="M-4,-58L98,-58L104,2L-10,2Z" style={f("dev")} />
            <path d="M-4,-58L98,-58" style={st("line", 1.5, 0.8)} />
            <circle cx={47} cy={-28} r={4} style={f("line", 0.5)} />
          </g>
        ) : null}
        {ex.has("folder") ? (
          <g transform="rotate(-8 40 -30)">
            <rect x={8} y={-66} width={64} height={70} rx={4} style={f("dev")} />
            <path d="M8,-58L72,-58M8,-52L72,-52" style={st("line", 1.2, 0.7)} />
            <rect x={14} y={-72} width={56} height={10} rx={2} style={f("line", 0.92)} />
          </g>
        ) : null}
      </Silhouette>
    </g>
  );
}
