"use client";

// The interview so far, read-only: every line the server sent, in order
// (AI_INTERVIEW_DESIGN section 5, `InterviewOut.messages`).
//
// THE SERVER'S WORDS, VERBATIM. Questions, follow-ups, redirects, warnings,
// notices and the candidate's own answers all come from the server. Nothing
// here re-words, summarises or re-orders a line, because the transcript the
// hiring team reads is written from the same record.
//
// THERE IS NO EDIT CONTROL. Answers are final once sent: there is no route to
// change one, so there is nothing here to offer it.

import * as React from "react";

import { AssistantMessage, CandidateMessage } from "@/components/assessment/chat-message";
import { CodeToRead } from "@/components/assessment/code-to-read";
import type { InterviewMessage } from "@/lib/assessment/contracts";
import { ASSISTANT_GREETING } from "@/lib/assistant";

/** A question waiting for Ready arrives with no words: it opens on Ready. */
export const AWAITING_READY = "Your next question is ready. It opens when you press Ready, and its time starts then.";

export function HistoryList({ messages }: { messages: InterviewMessage[] }) {
  if (messages.length === 0) return null;
  return (
    // A log, so a new question is read out as it arrives. Around the list, which
    // keeps its own role. The candidate's own words are not read back.
    <div role="log">
      <ol className="space-y-6" aria-label="The interview so far" data-testid="history-list">
        <li data-kind="greeting" data-speaker="ai">
          <AssistantMessage>
            <p>{ASSISTANT_GREETING}</p>
          </AssistantMessage>
        </li>
        {messages.map((message, index) => (
          <li key={index} data-kind={message.kind} data-speaker={message.speaker} aria-live={message.speaker === "candidate" ? "off" : undefined}>
            {message.speaker === "candidate" ? (
              <CandidateMessage>
                <p className="sr-only">Your answer</p>
                <p className="whitespace-pre-wrap" data-testid="answer-bubble">
                  {message.text}
                </p>
              </CandidateMessage>
            ) : (
              <AssistantMessage>
                {message.kind === "warning" ? (
                  <p
                    className="whitespace-pre-wrap rounded-xl border border-warning bg-warning/10 p-3"
                    data-testid="warning-line"
                  >
                    {message.text}
                  </p>
                ) : message.kind === "notice" ? (
                  <p className="whitespace-pre-wrap text-sm text-muted-foreground">{message.text}</p>
                ) : message.text === "" ? (
                  <p className="text-sm" data-testid="awaiting-ready">
                    {AWAITING_READY}
                  </p>
                ) : (
                  <>
                    <p className="whitespace-pre-wrap text-pretty">{message.text}</p>
                    {message.code ? <CodeToRead code={message.code} /> : null}
                  </>
                )}
              </AssistantMessage>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
