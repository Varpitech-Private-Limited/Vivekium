"use client";

// The answers already given, read-only (Appendix B section 3: "Fixed order,
// no skipping. Past answers viewable, never editable").
//
// THE SERVER'S WORDS, VERBATIM. Every line comes from the conversation's
// `history`: the question as the candidate read it and the answer as the
// server recorded it, which for a spoken answer is its final transcript, for
// a structured answer is the server's own rendering, and for a turn that ran
// out of time with nothing given is the server's own sentence saying so. Nothing here
// re-words, summarises or re-orders an entry, because the transcript a
// recruiter reads is written from the same record and the two must agree.
//
// THERE IS NO EDIT CONTROL, AND NONE CAN BE ADDED WITHOUT A ROUTE. The PATCH
// that let the latest prose answer be edited is deleted on the server. An
// answer is evaluated as it was given; letting it be rewritten after the next
// question has been seen would let the next question inform the last answer.

import * as React from "react";

import { AssistantMessage, CandidateMessage } from "@/components/assessment/chat-message";
import type { HistoryEntry } from "@/lib/assessment/contracts";

export function HistoryList({ entries }: { entries: HistoryEntry[] }) {
  if (entries.length === 0) return null;
  return (
    <ol className="space-y-8" aria-label="Your answers so far" data-testid="history-list">
      {entries.map((entry, index) => (
        <li key={index} className="space-y-6">
          <div>
            <p className="sr-only">Question</p>
            <AssistantMessage>
              <p className="whitespace-pre-wrap">{entry.question}</p>
            </AssistantMessage>
          </div>
          <div>
            <p className="sr-only">Your answer</p>
            <CandidateMessage>
              <p className="whitespace-pre-wrap" data-testid="answer-bubble">
                {entry.answer}
              </p>
            </CandidateMessage>
          </div>
        </li>
      ))}
    </ol>
  );
}
