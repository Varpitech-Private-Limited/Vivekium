"use client";

// The review of spoken answers, then the deletion of the voice (Final Build
// Document section 5, "Voice").
//
// The full text of the candidate's spoken answers is shown once, read only,
// for about ten minutes. A line can be marked "Heard wrongly" once, and it is
// changed into text again from the held audio. Then every voice copy is
// deleted, and only after the server has recorded the deletion does this
// screen say "Your voice has been deleted". Every word here is the server's.

import * as React from "react";

import { Button } from "@/components/ui/button";
import { apiGet, apiPost } from "@/lib/api";
import { useVisibleInterval } from "@/lib/visible-poll";

export interface VoiceReviewLine {
  line: number;
  text: string;
  state: "rechecking" | "rechecked" | "kept" | "not_heard" | "review" | null;
  can_recheck: boolean;
}

export interface VoiceReviewOut {
  state: "none" | "waiting" | "open" | "closing" | "deleted";
  lines: VoiceReviewLine[];
  closes_at: string | null;
  server_now: string;
  deleted_message: string | null;
}

export const REVIEW_TITLE = "Check the text of your spoken answers";
export const REVIEW_HINT =
  "This is the text we heard. It cannot be edited. If a line was heard wrongly, mark it and it is changed into text once more. Your voice is then deleted.";
export const HEARD_WRONGLY = "Heard wrongly";
export const REVIEW_DONE = "I have checked the text";
export const DELETING = "Deleting your voice";
export const POLL_MS = 3000;

const STATE_WORDS: Record<Exclude<VoiceReviewLine["state"], null>, string> = {
  rechecking: "Being changed into text again",
  rechecked: "Changed into text again",
  kept: "Kept as first heard",
  not_heard: "Could not be heard again, kept as first heard",
  review: "Kept as first heard, and marked to be checked",
};

export function VoiceReview({ conversationId }: { conversationId: string }) {
  const base = `/api/v2/assessments/conversations/${conversationId}/voice-review`;
  const [review, setReview] = React.useState<VoiceReviewOut | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      setReview(await apiGet<VoiceReviewOut>(base));
      return true;
    } catch {
      return false;
    }
  }, [base]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const polling =
    review !== null &&
    (review.state === "closing" ||
      review.state === "waiting" ||
      (review.state === "open" && review.lines.some((line) => line.state === "rechecking")));
  useVisibleInterval(load, POLL_MS, polling, { subject: conversationId });

  const act = async (path: string) => {
    setBusy(true);
    setError(null);
    try {
      setReview(await apiPost<VoiceReviewOut>(path));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Please try again.");
      await load();
    } finally {
      setBusy(false);
    }
  };

  if (review === null || review.state === "none") return null;
  if (review.state === "deleted") {
    return (
      <p className="font-medium" role="status" data-testid="voice-deleted">
        {review.deleted_message}
      </p>
    );
  }
  return (
    <section className="space-y-4 rounded-xl border border-border p-5" data-testid="voice-review" aria-label={REVIEW_TITLE}>
      <h2 className="text-subheading font-semibold">{REVIEW_TITLE}</h2>
      <p className="text-sm">{REVIEW_HINT}</p>
      <ol className="space-y-3">
        {review.lines.map((line) => (
          <li key={line.line} className="flex flex-wrap items-start justify-between gap-3 border-t border-border pt-3">
            <p className="min-w-0 flex-1 whitespace-pre-wrap">{line.text}</p>
            {line.state ? (
              <span className="text-sm">{STATE_WORDS[line.state]}</span>
            ) : line.can_recheck ? (
              <Button size="sm" variant="outline" disabled={busy} onClick={() => void act(`${base}/lines/${line.line}`)}>
                {HEARD_WRONGLY}
              </Button>
            ) : null}
          </li>
        ))}
      </ol>
      {error ? (
        <p role="alert" className="text-sm font-medium">
          {error}
        </p>
      ) : null}
      {review.state === "open" ? (
        <Button disabled={busy} onClick={() => void act(`${base}/done`)}>
          {REVIEW_DONE}
        </Button>
      ) : (
        <p role="status" className="text-sm">
          {DELETING}
        </p>
      )}
    </section>
  );
}
