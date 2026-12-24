import Link from "next/link";

import { cn } from "@/lib/utils";

/**
 * Vivekium's mark and wordmark, drawn as one vector from
 * `public/brand/vivekium-logo.png` (owner brief, 2026-12-24, W-102). The ink
 * parts are `currentColor` on `text-ink`, so the dark theme turns them white;
 * the centre and both i dots stay violet (#7F43EC, `violet-600`, which is the
 * same in both themes).
 */
const ALT = "Vivekium";

export interface LogoProps {
  variant?: "full" | "mark";
  height?: number;
  href?: string;
  /**
   * Retained so the call sites that pass it still compile, and it is a NO-OP:
   * the logo is inline SVG, so there is no image request to prioritise.
   */
  priority?: boolean;
  className?: string;
}

/** Four chevrons pointing outwards, on a 48 unit square centred at 24,24. */
const CHEVRONS =
  "M17.7 14 L24 3.25 L30.3 14 M34 17.7 L44.75 24 L34 30.3 M30.3 34 L24 44.75 L17.7 34 M14 30.3 L3.25 24 L14 17.7";

function MarkShapes({ core = true }: { core?: boolean }) {
  return (
    <>
      <path
        d={CHEVRONS}
        stroke="currentColor"
        strokeWidth="2.65"
        strokeLinecap="butt"
        strokeLinejoin="miter"
        fill="none"
      />
      {core ? <circle cx="24" cy="24" r="5.2" className="fill-violet-600" /> : null}
    </>
  );
}

/** The one drawing of the mark. The AI mark and the loader turn this geometry. */
export function LogoGlyph({
  className,
  core = true,
}: {
  className?: string;
  /** The violet centre point. The turning AI mark draws it as a ball. */
  core?: boolean;
}) {
  return (
    <svg viewBox="0 0 48 48" className={className} role="presentation">
      <MarkShapes core={core} />
    </svg>
  );
}

/**
 * "Vivekium" in the logo's own geometric letters, traced from the brand PNG
 * in its pixel space (baseline 202, x-height 123, cap 89). Letters are paths,
 * not type, so the logo never waits on a web font.
 */
function WordmarkShapes() {
  return (
    <>
      <g fill="currentColor">
        {/* V, v and the k's arm and leg */}
        <path d="M313 89 H334 L365.5 178 L397 89 H418 L377 202 H354 Z" />
        <path d="M457 123 H477 L497.5 180 L518 123 H538 L508 202 H487 Z" />
        <path d="M676 123 H698 L640 189.9 V164.5 Z" />
        <path d="M664 145 L701.7 202 H680.7 L652 159 Z" />
      </g>
      <g stroke="currentColor" strokeWidth="18.5" strokeLinecap="butt" fill="none">
        {/* i stems, k stem, u, m */}
        <path d="M437 123 V202 M721 123 V202 M638.5 86 V202" />
        <path d="M756 123 V165 C756 184 768 195.5 783 195.5 C797 195.5 807 186 809 172 M809 123 V202" />
        <path d="M843 123 V202 M843 150 C843 136 855 130 868.5 130 C884 130 894.5 138 894.5 155 V202 M894.5 155 C894.5 138 906 130 920 130 C936 130 946 138 946 155 V202" />
      </g>
      {/* e: an open ring and its bar */}
      <path
        d="M608.5 162.5 A30 33 0 1 0 603.1 181.4"
        stroke="currentColor"
        strokeWidth="17"
        strokeLinecap="butt"
        fill="none"
      />
      <path d="M541 160.5 H616.5" stroke="currentColor" strokeWidth="13.5" />
      <circle cx="437" cy="99" r="11.5" className="fill-violet-600" />
      <circle cx="721.5" cy="99" r="11.5" className="fill-violet-600" />
    </>
  );
}

// The full lockup's frame in the PNG's pixel space, trimmed to the drawing.
const FULL_VIEWBOX = { x: 2, y: 4, w: 956, h: 270 };
// Places the 48 unit mark on the PNG's mark: centre 136.5,139, 266.5px across.
const MARK_PLACE = "translate(0.7 3.2) scale(5.658)";

/** "Vivekium" alone, both i dots violet. Read as one word. */
export function Wordmark({ fontSize }: { fontSize: number }) {
  // The cap height (113px of the 270px frame) tracks a type size's cap height.
  return (
    <span className="inline-flex text-ink" style={{ height: fontSize }}>
      <span className="sr-only">{ALT}</span>
      <svg
        aria-hidden="true"
        viewBox="306 80 654 128"
        style={{ height: fontSize, width: (fontSize * 654) / 128 }}
      >
        <WordmarkShapes />
      </svg>
    </span>
  );
}

export function Logo({ variant = "full", height = 32, href, className }: LogoProps) {
  const { x, y, w, h } = FULL_VIEWBOX;
  const content = (
    <span
      className={cn("inline-flex shrink-0 items-center text-ink", className)}
      style={{ height }}
    >
      {variant === "full" ? (
        <>
          <span className="sr-only">{ALT}</span>
          <svg
            aria-hidden="true"
            viewBox={`${x} ${y} ${w} ${h}`}
            className="block shrink-0"
            style={{ height, width: (height * w) / h }}
          >
            <g transform={MARK_PLACE}>
              <MarkShapes />
            </g>
            <WordmarkShapes />
          </svg>
        </>
      ) : (
        <span aria-hidden="true" className="block aspect-square shrink-0" style={{ height, width: height }}>
          <LogoGlyph className="h-full w-full" />
        </span>
      )}
    </span>
  );

  if (!href) return content;
  return (
    <Link
      href={href}
      aria-label={ALT}
      className="inline-flex shrink-0 items-center rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
    >
      {content}
    </Link>
  );
}
