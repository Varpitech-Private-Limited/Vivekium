// The two voices of the assessment, laid out as a conversation: the AI
// assistant speaks in the open column under its mark and name, the candidate in
// a soft bubble on the right. History, the exchange being sent and the current
// question all render through these, so the three can never drift apart.

import * as React from "react";

import { VivekiumAiMark } from "@/components/brand";
import { ASSISTANT_NAME } from "@/lib/assistant";

export function AssistantMessage({
  aside,
  thinking,
  children,
}: {
  /** Sits on the name's line: the turn's clock. */
  aside?: React.ReactNode;
  /** The mark turns while the assistant is working. */
  thinking?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className="flex min-h-8 flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-2.5 text-sm font-semibold" data-testid="assistant-header">
          <VivekiumAiMark size={30} thinking={thinking} />
          {ASSISTANT_NAME}
        </span>
        {aside}
      </div>
      <div className="mt-1 text-body leading-7">{children}</div>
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
