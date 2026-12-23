// The words of a question: paragraphs, with `code` set in the mono face, and
// the read-only code a question is about. Nothing else in the text is markup.

import * as React from "react";

import { languageLabel } from "@/lib/assessment/answers";
import { cn } from "@/lib/utils";

/** One line of text with every `backticked` run set as code. */
export function InlineCode({ text }: { text: string }) {
  return (
    <>
      {text.split("`").map((part, index, all) =>
        // An odd backtick at the end is a character, not an opening mark.
        index % 2 === 1 && index < all.length - 1 ? (
          <code key={index} className="rounded-sm bg-muted px-1 py-0.5 font-mono text-[0.9em]">
            {part}
          </code>
        ) : (
          <React.Fragment key={index}>{index % 2 === 1 ? `\`${part}` : part}</React.Fragment>
        )
      )}
    </>
  );
}

export function Paragraphs({ text, className }: { text: string; className?: string }) {
  return (
    <div className={cn("space-y-3 break-words", className)}>
      {text.split(/\n{2,}/).map((paragraph, index) => (
        <p key={index} className="whitespace-pre-line">
          <InlineCode text={paragraph} />
        </p>
      ))}
    </div>
  );
}

/** Read-only code with its language named and its lines numbered, so a
 *  question can say "line 4". It scrolls sideways inside its own frame. */
export function CodeBlock({ language, text }: { language: string; text: string }) {
  const lines = text.replace(/\n+$/, "").split("\n");
  const label = languageLabel(language);
  return (
    <figure className="overflow-hidden rounded-lg border border-border bg-surface">
      <figcaption className="border-b border-border bg-muted px-4 py-1.5 text-xs font-medium">
        {label}
      </figcaption>
      <pre
        tabIndex={0}
        aria-label={`${label} code for this question`}
        className="overflow-x-auto py-3 font-mono text-xs leading-6 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <code className="block w-max min-w-full">
          {lines.map((line, index) => (
            <span key={index} className="flex pr-4">
              <span aria-hidden="true" className="w-11 shrink-0 select-none pr-4 text-right tabular-nums opacity-70">
                {index + 1}
              </span>
              <span className="whitespace-pre">{line || " "}</span>
            </span>
          ))}
        </code>
      </pre>
    </figure>
  );
}
