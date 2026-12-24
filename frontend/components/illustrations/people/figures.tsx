import { f, place, st } from "../palette";
import {
  armProfile,
  armSeam,
  armSide,
  beardProfile,
  bunProfile,
  hairFront,
  hairProfile,
  headFront,
  headProfile,
  headProfileSoft,
  ponytailProfile,
  shoulderProfile,
  mirrorX,
  standingBack,
  torsoProfile,
} from "./geometry";
import { Line, Patch, Silhouette, tint, type BodyTone } from "./silhouette";

export type Pose = keyof typeof armProfile;
export type ProfileLook = {
  feminine?: boolean;
  hair: keyof typeof hairProfile | "bun" | "ponytail" | "none";
  outfit: "suit" | "blazer" | "shirt" | "kurta" | "saree" | "tee";
  glasses?: boolean;
  beard?: boolean;
  grey?: boolean;
};

const hairOf = (h: ProfileLook["hair"]) =>
  h === "none" ? [] : h === "bun" ? [hairProfile.sleek, bunProfile] : h === "ponytail" ? [hairProfile.sleek, ponytailProfile] : [hairProfile[h]];

/**
 * A waist-up figure in profile facing +x, cropped at y 60, with one arm in
 * a pose: at a desk, shaking a hand, pointing, holding a sheet, gesturing,
 * or at rest. Mirror with `flip` to face left.
 */
export function Profile({
  u,
  look,
  pose = "rest",
  x = 0,
  y = 0,
  s = 1,
  flip = false,
  tone = "ink",
}: {
  u: string;
  look: ProfileLook;
  pose?: Pose;
  x?: number;
  y?: number;
  s?: number;
  flip?: boolean;
  tone?: BodyTone;
}) {
  const fem = !!look.feminine;
  const shapes = [
    torsoProfile(fem),
    shoulderProfile,
    fem ? headProfileSoft : headProfile,
    ...hairOf(look.hair),
    armProfile[pose],
  ];
  if (look.beard) shapes.push(beardProfile);
  return (
    <g transform={place(x, y, s, flip)}>
      <Silhouette u={u} d={shapes} tone={tone} flip={flip}>
        <Line d={armSeam[pose]} w={1.3} a={0.5} />
        {look.grey ? <path d={hairOf(look.hair)[0]} style={tint(0.4)} /> : null}
        {look.glasses ? (
          <g style={st("line", 1.6, 0.95)}>
            <rect x={22} y={-158} width={13} height={11} rx={4} />
            <path d="M22,-154L-6,-152" />
          </g>
        ) : null}
        {look.outfit === "suit" || look.outfit === "blazer" ? (
          <>
            <Line d="M12,-103L19,-88L25,-93" w={1.6} />
            <Line d="M19,-88C31,-78 38,-62 37,-40L34,12" w={2} />
          </>
        ) : null}
        {look.outfit === "shirt" ? <Line d="M12,-103L19,-88L26,-94M19,-88L34,-20" w={1.6} /> : null}
        {look.outfit === "tee" ? <Line d="M12,-99C13,-94 16,-90 21,-88" w={1.8} /> : null}
        {look.outfit === "kurta" ? (
          <>
            <Line d="M12,-106L20,-103M12,-100L20,-96" w={1.6} />
            <Line d="M24,-92L34,-36" w={1.2} a={0.6} />
          </>
        ) : null}
        {look.outfit === "saree" ? (
          <>
            <Patch d="M-30,-94C-10,-100 8,-96 18,-88C16,-54 -2,-20 -30,12L-36,-70Z" tone="mid" a={0.42} />
            <Line d="M18,-88C16,-54 -2,-20 -30,12" w={2} />
            <Line d="M12,-100C13,-94 16,-90 21,-88" w={1.6} />
          </>
        ) : null}
        {fem && look.outfit !== "saree" ? <circle cx={-6} cy={-130} r={1.8} style={f("line", 0.85)} /> : null}
      </Silhouette>
    </g>
  );
}

/** A standing figure seen from behind, as at a window. Feet near y 410. */
export function StandingBack({
  u,
  x = 0,
  y = 0,
  s = 1,
  flip = false,
  tone = "ink",
  grey = false,
  hair = "side",
}: {
  u: string;
  x?: number;
  y?: number;
  s?: number;
  flip?: boolean;
  tone?: BodyTone;
  grey?: boolean;
  hair?: keyof typeof hairFront;
}) {
  const arm = armSide(88);
  const seam = "M-74,-30C-76,-4 -74,30 -70,60C-68,76 -66,96 -64,116";
  return (
    <g transform={place(x, y, s, flip)}>
      <Silhouette u={u} tone={tone} flip={flip} d={[standingBack(88, 64), arm, mirrorX(arm), headFront(30.5, -110, 14), hairFront[hair]]}>
        <Line d={seam} w={1.3} a={0.45} />
        <Line d={mirrorX(seam)} w={1.3} a={0.45} />
        <Line d="M0,52L0,128M-64,130C-30,137 30,137 64,130" w={1.2} a={0.4} />
        <Line d="M-12,-104C-6,-99 6,-99 12,-104" w={1.6} a={0.7} />
        {grey ? <path d={hairFront[hair]} style={tint(0.5)} /> : null}
      </Silhouette>
    </g>
  );
}

/** Just the hand of a `hold` pose, to draw over a sheet the figure holds. Same placement props. */
export function HoldHand({ u, x = 0, y = 0, s = 1, flip = false, tone = "ink" }: { u: string; x?: number; y?: number; s?: number; flip?: boolean; tone?: BodyTone }) {
  return (
    <g transform={place(x, y, s, flip)}>
      <path d="M40,-22L52,-38C55,-44 58,-50 62,-50C67,-50 69,-44 66,-38L58,-26C56,-22 50,-18 44,-16Z" style={{ fill: `url(#${u}${tone})` }} />
      <path d="M55,-44C58,-48 62,-49 64,-47" style={st("rim", 1.2, 0.7)} />
    </g>
  );
}
