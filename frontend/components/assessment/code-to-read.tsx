"use client";

// Invented code to read, never to write (Final Build Document section 5): 10
// to 20 lines the candidate is asked about. It is drawn as a picture, not as
// text, so it cannot be selected, copied or searched; the context menu and
// dragging are turned off. Pasting into the answer box is noted as a fact by
// the answer field, as for every question.

import * as React from "react";

const LINE_PX = 20;
const FONT = "14px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
const PAD_PX = 12;

export function codeLines(code: string): string[] {
  return code.replace(/\t/g, "    ").split("\n");
}

export function CodeToRead({ code }: { code: string }) {
  const canvas = React.useRef<HTMLCanvasElement>(null);
  const lines = React.useMemo(() => codeLines(code), [code]);

  React.useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext?.("2d");
    if (!element || !context) return;
    const ratio = window.devicePixelRatio || 1;
    context.font = FONT;
    const width = Math.max(...lines.map((line) => context.measureText(line).width), 200) + PAD_PX * 2;
    const height = lines.length * LINE_PX + PAD_PX * 2;
    element.width = Math.ceil(width * ratio);
    element.height = Math.ceil(height * ratio);
    element.style.width = `${Math.ceil(width)}px`;
    element.style.height = `${height}px`;
    context.scale(ratio, ratio);
    context.font = FONT;
    context.textBaseline = "top";
    context.fillStyle = getComputedStyle(element).color || "currentColor";
    lines.forEach((line, index) => context.fillText(line, PAD_PX, PAD_PX + index * LINE_PX));
  }, [lines]);

  return (
    <div
      className="mt-3 max-w-full select-none overflow-x-auto rounded-xl border border-border bg-muted"
      data-testid="code-to-read"
      onContextMenu={(event) => event.preventDefault()}
      onCopy={(event) => event.preventDefault()}
      onDragStart={(event) => event.preventDefault()}
    >
      <canvas ref={canvas} role="img" aria-label="Code to read" className="block text-foreground" />
    </div>
  );
}
