import { ASSISTANT_NAME } from "@/lib/assistant";
import { cn } from "@/lib/utils";

import { LogoGlyph } from "./logo";

// Stacked along Z so the mark keeps a visible edge while it turns.
const DEPTHS = [-3, -2, -1, 0, 1, 2, 3];

/**
 * Vivekium AI's avatar: the product mark, and while `thinking` its four
 * chevrons turn in three dimensions around a glossy violet ball (`.vk-ai-ball` in globals.css). It is CSS
 * transforms and a gradient on the vector mark, not a 3D model, and it holds
 * still under `prefers-reduced-motion`. Decorative: pair it with words that say what is
 * happening.
 */
export function VivekiumAiMark({
  size = 20,
  thinking = false,
  className,
}: {
  size?: number;
  thinking?: boolean;
  className?: string;
}) {
  return (
    <span
      aria-hidden="true"
      className={cn("vk-ai-mark relative inline-block shrink-0 align-middle text-ink", className)}
      style={{ width: size, height: size }}
      data-thinking={thinking}
    >
      <span className="vk-ai-solid relative block h-full w-full">
        {(thinking ? DEPTHS : [0]).map((z) => (
          <span
            key={z}
            className={cn("absolute inset-0", Math.abs(z) < 3 && z !== 0 && "opacity-35")}
            style={{ transform: `translateZ(${(z * size) / 48}px)` }}
          >
            <LogoGlyph className="h-full w-full" core={!thinking} />
          </span>
        ))}
      </span>
      {/* A ball looks the same from every side, so it holds the centre. */}
      {thinking ? <span className="vk-ai-ball" /> : null}
    </span>
  );
}

/** The rotating mark beside a sentence, for any place Vivekium AI is working. */
export function VivekiumAiThinking({
  label = `${ASSISTANT_NAME} is thinking`,
  size = 20,
  className,
}: {
  label?: string;
  size?: number;
  className?: string;
}) {
  return (
    <span role="status" className={cn("inline-flex items-center gap-2.5", className)}>
      <VivekiumAiMark size={size} thinking />
      <span className="vk-shimmer">{label}</span>
    </span>
  );
}
