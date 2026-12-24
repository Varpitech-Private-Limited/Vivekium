/**
 * Outline geometry for the silhouette library, as SVG path data.
 *
 * One local frame for everyone: the head is about 80 units tall with its
 * centre near (0, -150), the neck meets the shoulders near y -100, and a
 * head-and-shoulders bust is cropped at y 0. Waist-up figures run to y 60,
 * standing figures to y 410 (about seven and a half heads). Front views are
 * symmetric about x 0; profiles face +x (mirror them to face left).
 */

const p = (n: number) => +n.toFixed(1);

/** A circle as a path, so it can join a silhouette union. */
export const circle = (cx: number, cy: number, r: number) =>
  `M${p(cx - r)},${p(cy)}a${r},${r} 0 1,0 ${p(2 * r)},0a${r},${r} 0 1,0 ${p(-2 * r)},0Z`;

// ---------------------------------------------------------------- front head

/** Front (or back) head with ears. `hw` half width, `chin` its y, `jw` jaw half width. */
export function headFront(hw = 30, chin = -110, jw = 13, top = -190) {
  const e = hw; // ear root x
  return [
    `M0,${top}`,
    `C${p(hw * 0.58)},${top} ${p(hw * 0.97)},${top + 13} ${e},-160`,
    `C${e + 0.4},-156 ${e + 0.4},-153 ${e + 1},-152`,
    `C${e + 5},-155 ${e + 8},-151 ${e + 7},-145`,
    `C${e + 6},-138 ${e + 3},-134 ${e},-134`,
    `C${e - 2},-124 ${jw + 9},${chin - 5} ${jw},${chin - 1}`,
    `C${jw - 5},${chin + 1} ${-jw + 5},${chin + 1} ${-jw},${chin - 1}`,
    `C${-jw - 9},${chin - 5} ${-e + 2},-124 ${-e},-134`,
    `C${-e - 3},-134 ${-e - 6},-138 ${-e - 7},-145`,
    `C${-e - 8},-151 ${-e - 5},-155 ${-e - 1},-152`,
    `C${-e - 0.4},-153 ${-e - 0.4},-156 ${-e},-160`,
    `C${p(-hw * 0.97)},${top + 13} ${p(-hw * 0.58)},${top} 0,${top}Z`,
  ].join("");
}

/** Shoulders and chest, cropped at y 0. `w` half width, `n` neck half width, `sh` shoulder line. */
export function torsoFront(w = 96, n = 12, sh = -84) {
  return [
    `M${-n},-124C${-n},-112 ${-n - 1},-105 ${-n - 3},-100`,
    `C${-n - 18},-95 ${p(-w * 0.55)},${sh - 5} ${p(-w * 0.76)},${sh}`,
    `C${p(-w * 0.93)},${sh + 6} ${-w},${sh + 22} ${-w},${sh + 46}`,
    `L${-w - 3},2L${w + 3},2L${w},${sh + 46}`,
    `C${w},${sh + 22} ${p(w * 0.93)},${sh + 6} ${p(w * 0.76)},${sh}`,
    `C${p(w * 0.55)},${sh - 5} ${n + 18},-95 ${n + 3},-100`,
    `C${n + 1},-105 ${n},-112 ${n},-124Z`,
  ].join("");
}

// ---------------------------------------------------------- front hair, beard

export const hairFront = {
  /** Short, tidy crop with a little lift at the front. */
  crop: "M-31,-158C-34,-183 -20,-199 0,-199C13,-199 22,-196 28,-188C33,-181 33,-170 31,-158C29,-170 22,-178 11,-181C-1,-184 -17,-182 -25,-174C-28,-170 -30,-165 -31,-158Z",
  /** Side part, swept to one side with volume over the brow. */
  side: "M-31,-157C-35,-181 -25,-199 -6,-202C8,-205 25,-201 31,-190C35,-182 34,-170 31,-157C29,-167 25,-174 18,-178C10,-182 0,-181 -8,-185C-13,-181 -20,-178 -25,-172C-28,-168 -30,-163 -31,-157Z",
  /** Thinning and receding, for an older leader. */
  receding: "M-31,-156C-33,-176 -26,-190 -14,-195C-6,-198 6,-198 14,-195C26,-190 33,-176 31,-156C29,-166 27,-174 22,-180C14,-186 -14,-186 -22,-180C-27,-174 -29,-166 -31,-156Z",
  /** Smooth hair pulled back, for a bun or a ponytail. */
  sleek: "M-31,-154C-33,-181 -18,-197 0,-197C18,-197 33,-181 31,-154C29,-168 20,-180 4,-183C-8,-181 -22,-174 -27,-165C-29,-161 -30,-158 -31,-154Z",
  /** Long hair, a curtain behind the head falling past the shoulders. */
  long: "M-31,-150C-36,-184 -20,-200 0,-200C20,-200 37,-185 33,-150C33,-130 34,-112 40,-96C45,-84 44,-74 38,-66C33,-72 26,-76 18,-80C16,-90 15,-100 15,-108L-15,-108C-15,-100 -16,-90 -18,-80C-26,-76 -33,-72 -38,-66C-44,-74 -45,-84 -40,-96C-34,-112 -32,-130 -31,-150Z",
  /** Shoulder-length, with a side fringe. */
  bob: "M-32,-150C-38,-186 -18,-201 2,-200C22,-200 38,-184 33,-150C33,-136 35,-124 38,-112C36,-106 30,-104 24,-105C26,-118 26,-132 24,-146C20,-162 12,-172 -2,-176C-10,-170 -18,-166 -24,-160C-26,-146 -26,-126 -24,-105C-30,-104 -36,-106 -38,-112C-35,-124 -33,-136 -32,-150Z",
  /** Swept long hair worn to one side, over one shoulder. */
  swept: "M-31,-152C-36,-186 -14,-202 6,-200C26,-198 38,-182 34,-154C33,-140 36,-124 42,-110C48,-98 48,-84 42,-72C38,-80 30,-86 22,-92C22,-104 22,-118 22,-130C20,-150 14,-166 0,-174C-12,-170 -22,-164 -27,-156C-28,-150 -29,-146 -31,-152Z",
} as const;

/** Tight curls as a cluster of small circles over a cap. */
export function curls(rx = 33, ry = 44, cy = -158, r = 9.5) {
  const out: string[] = [
    "M-31,-156C-34,-182 -18,-196 0,-196C18,-196 34,-182 31,-156C28,-168 18,-176 0,-176C-18,-176 -28,-168 -31,-156Z",
  ];
  for (let i = 0; i <= 10; i++) {
    const a = Math.PI * (1.05 + (0.9 * i) / 10);
    const wob = i % 2 ? 1 : -1.5;
    out.push(circle(Math.cos(a) * rx, cy + Math.sin(a) * (ry + wob), r + (i % 3) * 0.8));
  }
  out.push(circle(-12, -190, 9), circle(10, -192, 9.5), circle(0, -183, 8));
  return out.join("");
}

export const bunTop = circle(0, -203, 15);
export const bunLow = circle(-31, -166, 13.5);
/** A ponytail falling behind the head on one side. */
export const ponytailFront =
  "M20,-182C38,-180 48,-160 46,-136C45,-120 44,-104 50,-90C43,-90 36,-98 33,-110C30,-124 30,-140 27,-156C26,-166 24,-174 20,-182Z";
export const beard =
  "M-30,-140C-31,-124 -24,-108 -13,-101C-6,-97 6,-97 13,-101C24,-108 31,-124 30,-140C28,-130 22,-124 14,-122C6,-120 -6,-120 -14,-122C-22,-124 -28,-130 -30,-140Z";
/** A turban, wrapped in rising folds. */
export const turban =
  "M-33,-150C-38,-170 -34,-192 -18,-204C-8,-211 10,-212 22,-205C36,-196 40,-172 33,-150C28,-158 20,-163 10,-165L0,-158L-10,-165C-20,-163 -28,-158 -33,-150Z";
export const turbanFolds = [
  "M-30,-168C-18,-184 2,-194 26,-196",
  "M-31,-158C-14,-176 10,-186 32,-180",
  "M-24,-196C-8,-204 10,-206 24,-200",
];
/** The mortarboard of a graduation cap, with its skullcap. */
export const gradCap =
  "M-27,-184L-27,-172C-12,-166 12,-166 27,-172L27,-184ZM-52,-189L0,-208L52,-189L0,-171Z";

// ------------------------------------------------------------- profile head

/**
 * Profile head facing +x: crown, sloping forehead, brow, the small dip at
 * the bridge, nose, lips, chin, the line under the jaw, and the throat.
 * `nose` is the tip's x, `chin` the chin's x; smaller for a softer face.
 */
function profileHead(nose: number, chin: number) {
  const n = nose;
  const c = chin;
  return [
    "M-4,-192C10,-193 21,-187 26,-176C30,-168 32,-160 31,-155",
    "C30.5,-152 30,-151 30.5,-149",
    `C33,-146 ${n - 1.5},-141 ${n},-138C${n + 1},-136 ${n - 0.5},-133.5 ${n - 3.5},-133.5`,
    "C33,-133.5 31.5,-133 31.5,-132C32,-131 33.5,-130 33.5,-128.5C33.5,-127 31.5,-126.5 31,-126",
    "C32,-125 32.5,-123.5 32,-122C31,-120 29,-120 29,-118.5",
    `C29.5,-116 ${c + 0.5},-115 ${c},-112.5C${c - 1},-109 ${c - 5},-107 ${c - 10},-107`,
    "C17,-107 13,-106 11,-104C11,-98 13,-92 17,-88L-20,-96",
    "C-20,-104 -21,-112 -24,-120C-32,-128 -38,-142 -38,-158C-38,-178 -24,-192 -4,-192Z",
  ].join("");
}
export const headProfile = profileHead(38.5, 31);
export const headProfileSoft = profileHead(36.5, 29.5);

export const hairProfile = {
  crop: "M24,-183C14,-193 -4,-198 -20,-192C-36,-184 -43,-166 -42,-148C-41,-136 -36,-128 -28,-122C-24,-130 -20,-138 -14,-143C-6,-149 2,-151 6,-145C7,-152 8,-160 10,-166C14,-174 18,-180 24,-183Z",
  sleek: "M24,-182C12,-192 -4,-196 -20,-191C-34,-184 -41,-168 -40,-150C-40,-140 -36,-132 -30,-126C-26,-134 -20,-142 -14,-148C-8,-156 2,-164 10,-170C16,-176 20,-180 24,-182Z",
  curly:
    "M24,-183C14,-193 -4,-198 -20,-192C-36,-184 -43,-166 -42,-148C-41,-136 -36,-128 -28,-122C-24,-130 -20,-138 -14,-143C-6,-149 2,-151 6,-145C7,-152 8,-160 10,-166C14,-174 18,-180 24,-183Z" +
    circle(-34, -176, 10) +
    circle(-20, -192, 10) +
    circle(-2, -198, 9.5) +
    circle(15, -192, 8.5) +
    circle(-41, -158, 9.5) +
    circle(-39, -140, 8.5),
  long: "M24,-183C12,-194 -6,-198 -22,-192C-38,-184 -45,-164 -44,-144C-44,-124 -40,-104 -34,-88C-30,-80 -24,-72 -18,-68C-14,-80 -14,-96 -16,-110C-14,-124 -10,-140 -4,-152C2,-162 12,-174 24,-183Z",
};
export const bunProfile = circle(-38, -172, 14);
export const ponytailProfile =
  "M-34,-180C-50,-182 -62,-166 -64,-148C-66,-128 -60,-108 -50,-92C-54,-108 -54,-126 -50,-144C-48,-154 -44,-160 -38,-164Z";
export const beardProfile =
  "M-6,-142C-4,-126 4,-112 14,-104C20,-100 28,-100 32,-106C34,-110 33,-116 31,-120L24,-122C14,-126 4,-134 -6,-142Z";

// ------------------------------------------------------------ profile torso

/** Waist-up body in profile facing +x, cropped at y 62, chest fullest near y -32 (two heads down). */
export function torsoProfile(feminine = false) {
  const front = feminine
    ? "C24,-84 30,-74 33,-62C38,-50 42,-40 41,-30C40,-20 34,-14 31,-8C29,4 30,30 33,62"
    : "C26,-84 34,-72 38,-56C41,-44 42,-34 40,-24C38,-12 35,0 34,12C33,30 34,46 36,62";
  const back = feminine
    ? "L-40,62C-38,52 -36,40 -36,24C-36,10 -38,-8 -40,-24C-42,-40 -42,-60 -38,-72C-34,-84 -26,-92 -20,-96"
    : "L-44,62C-42,52 -40,40 -40,24C-40,10 -42,-8 -44,-24C-46,-40 -46,-60 -42,-74C-38,-86 -28,-92 -20,-96";
  return `M9,-118L12,-104C12,-98 14,-92 18,-88${front}${back}L-16,-118Z`;
}
/** The shoulder's deltoid, on top of the torso line. */
export const shoulderProfile = "M-24,-86C-20,-98 2,-102 14,-94C20,-90 22,-82 20,-74L-20,-70Z";

/**
 * Arms in profile from the shoulder near (-2, -80), facing +x, in head
 * units: upper arm one and a half heads (elbow near y 26), forearm a head
 * and a quarter, hand three quarters of a head.
 */
export const armProfile = {
  /** Forearm level and forward, hands on a desk near (128, 24). */
  desk: "M-20,-78C-24,-40 -18,0 -10,26C-6,38 6,42 16,40L90,34C102,34 118,34 126,30C132,28 132,22 126,20C116,18 102,18 92,18L22,14C18,-12 16,-50 14,-78Z",
  /** Extended to shake a hand, palm meeting near (120, -12). */
  shake: "M-20,-78C-24,-40 -18,0 -10,26C-6,38 8,42 18,36L84,4C94,0 106,-2 116,-4C124,-6 126,-14 120,-18C112,-22 100,-22 90,-20L78,-18L22,12C18,-12 16,-50 14,-78Z",
  /** Upper arm raised forward, forearm up, the index finger pointing near (109, -192). */
  point:
    "M-16,-92C10,-100 50,-104 80,-108C90,-108 96,-104 98,-98L108,-158C110,-164 111,-170 111,-176L112,-190C112,-194 106,-194 106,-190L104,-176C102,-172 99,-168 98,-164L84,-110C80,-96 70,-88 56,-84C30,-78 6,-70 -16,-66Z",
  /** Forearm raised, the hand holding a sheet near (60, -46). */
  hold: "M-20,-78C-24,-40 -18,0 -10,26C-6,38 6,42 16,36L52,-12C56,-20 60,-28 64,-34C68,-40 66,-48 60,-48C54,-48 50,-42 46,-36L20,4C18,-20 16,-50 14,-78Z",
  /** An open hand lifted mid-sentence, palm out near (68, -58). */
  gesture:
    "M-20,-78C-24,-40 -18,0 -10,26C-6,38 6,42 16,36L56,-14C60,-18 64,-22 68,-28L74,-48C75,-54 73,-60 70,-60C68,-60 67,-58 66,-54L64,-62C63,-66 59,-66 59,-62L60,-46L52,-30L20,4C18,-20 16,-50 14,-78Z",
  /** Hanging relaxed at the side. */
  rest: "M-20,-78C-24,-40 -20,0 -14,30C-12,46 -11,56 -11,62L12,62C12,50 12,30 14,0C16,-30 16,-60 14,-78Z",
};
/** The arm's back edge, drawn faintly so the arm reads against the body. */
export const armSeam: Record<keyof typeof armProfile, string> = {
  desk: "M-20,-70C-24,-40 -18,0 -10,26",
  shake: "M-20,-70C-24,-40 -18,0 -10,26",
  point: "M-14,-70C10,-74 40,-80 60,-86",
  hold: "M-20,-70C-24,-40 -18,0 -10,26",
  gesture: "M-20,-70C-24,-40 -18,0 -10,26",
  rest: "M-20,-70C-23,-40 -19,0 -14,30",
};

// ---------------------------------------------------------- standing, back

/** Full figure seen from behind, hands at the sides, feet near y 410. */
export function standingBack(w = 88, hip = 66) {
  return [
    "M-12,-124C-12,-112 -13,-105 -15,-100",
    `C-33,-95 ${-w * 0.6},-90 ${-w * 0.78},-84`,
    `C${-w * 0.92},-78 ${-w * 0.96},-64 ${-w * 0.94},-40`,
    `C${-w * 0.9},-10 ${-hip - 4},30 ${-hip},64`,
    `C${-hip},90 ${-hip - 2},112 ${-hip},132`,
    `L${-hip + 4},140C${-hip + 6},220 ${-hip + 10},300 ${-hip + 14},382`,
    `C${-hip + 14},394 ${-hip + 10},404 ${-hip + 8},410`,
    `C${-hip + 14},416 ${-hip + 40},416 ${-hip + 46},410`,
    "C-18,404 -16,396 -16,382C-12,300 -6,220 -2,162L2,162",
    "C6,220 12,300 16,382C16,396 18,404 20,410",
    `C${hip - 40},416 ${hip - 14},416 ${hip - 8},410`,
    `C${hip - 10},404 ${hip - 14},394 ${hip - 14},382`,
    `C${hip - 10},300 ${hip - 6},220 ${hip - 4},140L${hip},132`,
    `C${hip + 2},112 ${hip},90 ${hip},64`,
    `C${hip + 4},30 ${w * 0.9},-10 ${w * 0.94},-40`,
    `C${w * 0.96},-64 ${w * 0.92},-78 ${w * 0.78},-84`,
    `C${w * 0.6},-90 33,-95 15,-100C13,-105 12,-112 12,-124Z`,
  ].join("");
}

/** One arm hanging beside a standing figure (left side; mirror for right). */
export function armSide(w = 88) {
  const o = -w * 0.78;
  return [
    `M${o},-84C${o - 14},-80 ${o - 20},-64 ${o - 21},-44`,
    `C${o - 23},-10 ${o - 22},30 ${o - 18},70`,
    `C${o - 16},96 ${o - 14},116 ${o - 12},132`,
    `C${o - 11},146 ${o - 4},154 ${o + 2},148`,
    `C${o + 6},142 ${o + 6},130 ${o + 4},118`,
    `C${o + 2},98 ${o},78 ${o - 2},60`,
    `C${o - 6},30 ${o - 8},-4 ${o - 6},-30`,
    `C${o - 4},-56 ${o - 2},-74 ${o},-84Z`,
  ].join("");
}

/** Mirror absolute M/L/C/Q path data across x 0 (every pair's x is negated). */
export function mirrorX(d: string) {
  let i = 0;
  return d.replace(/-?\d+(\.\d+)?/g, (m) => (i++ % 2 === 0 ? String(-Number(m)) : m));
}
