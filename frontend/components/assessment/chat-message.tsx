// The two voices of the assessment, laid out as a conversation: Vivekium AI
// speaks in the open column beside its mark, the candidate in a soft bubble on
// the right. History, the exchange being sent and the current question all
// render through these, so the three can never drift apart.

import * as React from "react";

import { VivekiumAiMark } from "@/components/brand";

export function AssistantMessage({
  aside,
  children,
}: {
  /** Sits on the name's line: the turn's clock. */
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="flex gap-3 sm:gap-4">
      <VivekiumAiMark size={30} className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <div className="flex min-h-8 flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-semibold">Vivekium AI</span>
          {aside}
        </div>
        <div className="text-body leading-7">{children}</div>
      </div>
    </div>
  );
}

export function CandidateMessage({ children }: { children: React.ReactNode }) {
  return (
    <div className="ml-auto w-fit max-w-[85%] rounded-3xl rounded-br-lg bg-secondary px-5 py-3.5 text-body leading-7">
      {children}
    </div>
  );
}
