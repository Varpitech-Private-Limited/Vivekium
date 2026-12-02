/**
 * A monochrome gradient-ASCII metropolis: Charminar and the Cyber Towers of
 * Hitec City, the Gateway of India and a sea link, the Empire State, and a
 * neon city between them. The scene is painted as brightness (0 to 1) and then
 * written out through a character ramp, so depth and light read as gradient.
 * Composed once from a fixed seed: server and browser draw the same city.
 * Decorative.
 */

export const COLS = 170;
export const ROWS = 58;

const RAMP = " .,:-=+*#%@";
const GROUND = ROWS - 7;

function random(seed: number) {
  let state = seed;
  return () => {
    state = (state * 48271) % 2147483647;
    return state / 2147483647;
  };
}

function paint(): string {
  const next = random(20261126);
  const light = Array.from({ length: ROWS }, () => Array<number>(COLS).fill(0));
  const signs: [number, number, string][] = [];

  const set = (x: number, y: number, value: number) => {
    const cx = Math.round(x);
    const cy = Math.round(y);
    if (cx >= 0 && cx < COLS && cy >= 0 && cy < ROWS) light[cy][cx] = Math.min(1, Math.max(0, value));
  };
  const fill = (x0: number, y0: number, x1: number, y1: number, value: (x: number, y: number) => number) => {
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) set(x, y, value(x, y));
  };
  const line = (x0: number, y0: number, x1: number, y1: number, value: number) => {
    const steps = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0), 1);
    for (let i = 0; i <= steps; i++) set(x0 + ((x1 - x0) * i) / steps, y0 + ((y1 - y0) * i) / steps, value);
  };

  // Stars, then a moon lit from the upper left.
  for (let i = 0; i < 150; i++) set(next() * COLS, next() * (GROUND - 24), 0.1 + next() * 0.12);
  fill(112, 3, 128, 13, (x, y) => {
    const dx = (x - 120) / 8;
    const dy = (y - 8) / 5;
    const d = Math.hypot(dx, dy);
    return d > 1 ? light[y][x] : 0.52 - (dx + dy) * 0.16;
  });

  // Far towers: faint, brighter at the crown.
  for (let x = 0; x < COLS; ) {
    const width = 4 + Math.floor(next() * 6);
    const top = GROUND - 14 - Math.floor(next() * 24);
    fill(x, top, x + width - 1, GROUND, (_, y) => 0.27 - ((y - top) / (GROUND - top)) * 0.17);
    if (next() > 0.6) line(x + (width >> 1), top - 4, x + (width >> 1), top, 0.22);
    x += width + Math.floor(next() * 2);
  }

  // Near towers: a lit left edge, a fading face, windows.
  for (let x = 0; x < COLS; ) {
    const width = 7 + Math.floor(next() * 7);
    const top = GROUND - 8 - Math.floor(next() * 18);
    const shade = 0.16 + next() * 0.12;
    fill(x, top, x + width - 1, GROUND, (cx, y) => {
      const fall = (y - top) / (GROUND - top);
      if (cx === x || y === top) return 0.72 - fall * 0.35;
      if (cx === x + width - 1) return 0.08;
      const window = (cx - x) % 2 === 0 && (y - top) % 2 === 0;
      if (window) return next() > 0.82 ? 0.95 : 0.46 - fall * 0.2;
      return shade * (1 - fall * 0.6);
    });
    x += width + 1 + Math.floor(next() * 3);
  }

  // Empire State: setbacks and a mast.
  const tier = (cx: number, half: number, top: number, bottom: number) =>
    fill(cx - half, top, cx + half, bottom, (x, y) => {
      if (x === cx - half || y === top) return 0.95;
      if (x === cx + half) return 0.2;
      return (x - cx) % 2 === 0 ? 0.72 - ((y - top) / 60) : 0.3;
    });
  line(44, 2, 44, 10, 0.8);
  tier(44, 2, 10, 15);
  tier(44, 4, 15, 22);
  tier(44, 6, 22, GROUND);
  tier(44, 9, GROUND - 8, GROUND);

  // Cyber Towers: a drum, rounded by its own shading, ringed by floors.
  fill(61, 25, 91, GROUND, (x, y) => {
    const u = (x - 76) / 15.5;
    const curve = Math.sqrt(Math.max(0, 1 - u * u));
    const dome = 25 + (1 - curve) * 6;
    if (y < dome) return light[y][x];
    if (y - dome < 1) return 0.95;
    return ((y - 25) % 3 === 0 ? 0.85 : 0.28) * (0.35 + 0.65 * curve) - u * 0.08;
  });
  signs.push([72, 34, "HITEC"], [72, 37, "CITY"]);

  // Charminar: four minarets, a parapet and the great arch.
  const minaret = (cx: number) => {
    set(cx, 20, 0.7);
    line(cx - 1, 21, cx + 1, 21, 0.9);
    line(cx - 2, 22, cx + 2, 22, 0.8);
    fill(cx - 1, 23, cx + 1, GROUND, (x, y) => (y % 5 === 0 ? 0.95 : x < cx ? 0.82 : x > cx ? 0.35 : 0.6));
  };
  fill(100, 33, 126, GROUND, (x, y) => {
    const arch = Math.abs(x - 113) < 7 && y > 41 - Math.sqrt(Math.max(0, 49 - (x - 113) ** 2)) * 0.7;
    if (arch) return 0.03;
    if (y === 33 || y === 36) return 0.95;
    if (y < 36) return x % 3 === 0 ? 0.8 : 0.2;
    return 0.62 - (x - 100) * 0.011;
  });
  [99, 108, 118, 127].forEach(minaret);

  // Gateway of India: a block, a tall central arch and two turrets.
  fill(133, 36, 163, GROUND, (x, y) => {
    const main = Math.abs(x - 148) < 6 && y > 44 - Math.sqrt(Math.max(0, 36 - (x - 148) ** 2)) * 0.8;
    const side = (Math.abs(x - 137) < 2 || Math.abs(x - 159) < 2) && y > 44;
    if (main || side) return 0.03;
    if (y === 36 || y === 39) return 0.92;
    return 0.58 - Math.abs(x - 143) * 0.012;
  });
  [135, 141, 155, 161].forEach((x) => {
    set(x, 32, 0.7);
    fill(x - 1, 33, x + 1, 35, () => 0.8);
  });

  // The sea link, running off the left edge.
  for (let i = 1; i <= 7; i++) {
    line(17, 24, 17 - i * 3, GROUND - 3, 0.5);
    line(17, 24, 17 + i * 3, GROUND - 3, 0.5);
  }
  line(17, 21, 17, GROUND, 0.95);
  line(0, GROUND - 3, 39, GROUND - 3, 0.9);

  signs.push([57, 39, "MUMBAI"], [95, 14, "NYC"], [166, 30, "HYD"], [4, 33, "AI"]);

  // Street, then water: the city again, upside down, broken and dim.
  line(0, GROUND + 1, COLS - 1, GROUND + 1, 0.8);
  for (let y = GROUND + 2; y < ROWS; y++) {
    const depth = y - GROUND - 1;
    for (let x = 0; x < COLS; x++) {
      const ripple = Math.round(Math.sin(x * 0.9 + y * 2.1) * 1.4);
      const above = light[GROUND - depth * 2]?.[x + ripple] ?? 0;
      light[y][x] = next() > 0.45 ? above * (0.62 - depth * 0.08) : 0;
    }
  }

  const rows = light.map((row) => row.map((v) => RAMP[Math.round(v * (RAMP.length - 1))]));
  // Vertical neon signs, boxed so the letters stay readable in the noise.
  for (const [x, y, word] of signs) {
    word.split("").forEach((letter, i) => {
      const horizontal = word === "HITEC" || word === "CITY";
      const sx = horizontal ? x + i * 2 : x;
      const sy = horizontal ? y : y + i * 2;
      if (rows[sy]?.[sx] === undefined) return;
      rows[sy][sx] = letter;
      if (rows[sy][sx - 1] !== undefined) rows[sy][sx - 1] = horizontal ? " " : "[";
      if (rows[sy][sx + 1] !== undefined) rows[sy][sx + 1] = horizontal ? " " : "]";
    });
  }
  return rows.map((row) => row.join("")).join("\n");
}

export const CITY = paint();

export function AsciiSkyline({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={className}>
      <pre className="m-0 select-none whitespace-pre font-mono text-[max(5.5px,0.74vw)] leading-none">
        {CITY}
      </pre>
    </div>
  );
}
