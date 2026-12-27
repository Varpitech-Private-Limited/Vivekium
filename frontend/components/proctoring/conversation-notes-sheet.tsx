"use client";

// The Conversation notes of one application, for the hiring team (owner,
// 2026-12-28: the candidate menu item opens these, not the Stage box). Facts
// only, in the server's words; the notes never change a grade.

import * as React from "react";

import { InlineError, LoadingText } from "@/components/page-primitives";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { ApiError } from "@/lib/api";
import { fetchConversationNotes, type ConversationNotesOut } from "@/lib/proctoring/api";

export const NOTES_TITLE = "Conversation notes";
export const NOTES_NOT_READY = "The conversation notes are not ready yet. They are written once the conversation ends.";

const GROUPS: [label: string, key: keyof ConversationNotesOut["findings"]][] = [
  ["Screen and browser", "screen_browser"],
  ["Sound", "audio"],
  ["Answers", "answer_patterns"],
];

export function ConversationNotesSheet({
  linkId,
  name,
  open,
  onOpenChange,
}: {
  linkId: string | null;
  name: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [notes, setNotes] = React.useState<ConversationNotesOut | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open || linkId === null) return;
    let cancelled = false;
    setNotes(null);
    setError(null);
    fetchConversationNotes(linkId)
      .then((loaded) => !cancelled && setNotes(loaded))
      .catch((cause: unknown) => {
        if (cancelled) return;
        if (cause instanceof ApiError && cause.status === 404) setError(NOTES_NOT_READY);
        else setError(cause instanceof Error ? cause.message : "The conversation notes could not be loaded.");
      });
    return () => {
      cancelled = true;
    };
  }, [linkId, open]);

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle>{NOTES_TITLE}</SheetTitle>
          <SheetDescription>{name}</SheetDescription>
        </SheetHeader>
        <div className="mt-6 space-y-5 text-sm">
          {error !== null ? (
            <InlineError>{error}</InlineError>
          ) : notes === null ? (
            <LoadingText lines={6} className="py-4" />
          ) : (
            <>
              <p className="text-meta">{notes.date_line}</p>
              <p>
                {notes.outcome} {notes.summary}
              </p>
              {GROUPS.map(([label, key]) => (
                <section key={key} className="space-y-1">
                  <h3 className="font-medium">{label}</h3>
                  {notes.findings[key].map((line) => (
                    <p key={line}>{line}</p>
                  ))}
                </section>
              ))}
              {notes.activity_log.length > 0 ? (
                <section className="space-y-1">
                  <h3 className="font-medium">When</h3>
                  <ul className="space-y-1">
                    {notes.activity_log.map((row, index) => (
                      <li key={`${row.time}-${index}`}>
                        {row.time} {row.what_happened}. {row.how_long}.
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              <p className="border-t pt-4 text-meta">{notes.closing}</p>
            </>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
