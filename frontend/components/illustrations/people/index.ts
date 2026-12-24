import type { Look } from "./bust";
import type { ProfileLook } from "./figures";

export { Bust, type Look, type Hair, type Outfit, type Extra } from "./bust";
export { Profile, StandingBack, HoldHand, type Pose, type ProfileLook } from "./figures";
export { Silhouette, Line, Patch, type BodyTone } from "./silhouette";

/**
 * The cast: head-and-shoulders silhouettes of the people the product serves,
 * across ages, builds, dress and hair. Place one with
 * `<Bust u={u} look={PEOPLE.chro} x={..} y={..} s={..} flip tone="vio" />`.
 */
export const PEOPLE = {
  ceo: { build: "broad", hair: "receding", outfit: "suit", extras: ["grey"] },
  founder: { hair: "side", outfit: "suitOpen" },
  cfo: { hair: "crop", outfit: "suit", extras: ["glasses"] },
  chro: { feminine: true, hair: "lowBun", outfit: "blazer", extras: ["glasses", "earrings"] },
  director: { feminine: true, hair: "bob", outfit: "blazer", extras: ["earrings"] },
  managerSaree: { feminine: true, hair: "bun", outfit: "saree", extras: ["earrings"] },
  managerKurta: { hair: "side", outfit: "kurta", extras: ["beard"] },
  bandhgala: { build: "broad", hair: "receding", outfit: "bandhgala", extras: ["grey", "glasses"] },
  sikhLeader: { build: "broad", hair: "turban", outfit: "suit", extras: ["beard"] },
  recruiter: { feminine: true, hair: "ponytail", outfit: "blazer", extras: ["headset", "lanyard"] },
  recruiterMan: { hair: "crop", outfit: "shirt", extras: ["headset", "lanyard"] },
  engineer: { hair: "curls", outfit: "tee", extras: ["glasses", "laptop"] },
  analyst: { feminine: true, hair: "long", outfit: "tee", extras: ["laptop"] },
  candidate: { hair: "crop", outfit: "shirt" },
  candidateWoman: { feminine: true, hair: "ponytail", outfit: "blazer" },
  graduate: { hair: "crop", outfit: "suit", extras: ["gradCap"] },
  student: { hair: "side", outfit: "tee", extras: ["backpack"] },
  studentWoman: { feminine: true, hair: "ponytail", outfit: "cardigan", extras: ["folder", "bag"] },
  intern: { hair: "curls", outfit: "tee", extras: ["lanyard"] },
  designer: { feminine: true, hair: "swept", outfit: "shirt" },
  senior: { feminine: true, hair: "lowBun", outfit: "shirt", extras: ["grey", "glasses"] },
  thinker: { hair: "side", outfit: "suit", extras: ["glasses", "thinking"] },
  consultant: { feminine: true, hair: "long", outfit: "blazer" },
  operations: { build: "broad", hair: "crop", outfit: "turtleneck", extras: ["beard"] },
  advisor: { hair: "receding", outfit: "cardigan", extras: ["grey", "glasses"] },
} satisfies Record<string, Look>;

/** The same cast in profile, for figures that act: shake, point, hold, gesture. */
export const PROFILES = {
  leader: { hair: "crop", outfit: "suit", grey: true },
  leaderWoman: { feminine: true, hair: "bun", outfit: "blazer", glasses: true },
  manager: { hair: "crop", outfit: "shirt", beard: true },
  managerWoman: { feminine: true, hair: "ponytail", outfit: "blazer" },
  sareeLeader: { feminine: true, hair: "bun", outfit: "saree" },
  kurta: { hair: "curly", outfit: "kurta", glasses: true },
  candidate: { hair: "crop", outfit: "tee" },
  candidateWoman: { feminine: true, hair: "long", outfit: "shirt" },
  recruiter: { feminine: true, hair: "ponytail", outfit: "shirt" },
} satisfies Record<string, ProfileLook>;
