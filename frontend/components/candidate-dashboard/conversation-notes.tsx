"use client";

/**
 * Conversation notes: what was noted during the candidate's assessment
 * session, in the server's words (build document 2026-12-27, items 6 and 10).
 * The candidate menu's item opens THIS, never the stage box. Facts only: no
 * camera or face line is shown here, and nothing here changes a grade.
 */

import * as React from "react";

import { apiGet } from "@/lib/api";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";

/** `GET /api/v2/proctoring/links/{id}/report`, the fields shown here. */
interface NotesReport {
  outcome: string;
  summary: string;
  findings: { screen_browser: string[]; audio: string[]; answer_patterns: string[] };
  activity_log: Array<{ time: string; what_happened: string }>;
  closing: string;
}

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div>
      <h3 className="mb-1 text-sm font-semibold">{title}</h3>
      <ul className="list-disc space-y-1 pl-5 text-sm">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

export function ConversationNotesDialog({
  linkId,
  candidateName,
  onClose,
  onRecordDecision,
}: {
  linkId: string | null;
  candidateName: string;
  onClose: () => void;
  /** Only for a reader who may record a decision on an open finding. */
  onRecordDecision?: () => void;
}) {
  const [notes, setNotes] = React.useState<NotesReport | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  React.useEffect(() => {
    if (!linkId) return;
    let live = true;
    setNotes(null);
    setError(null);
    apiGet<NotesReport>(`/api/v2/proctoring/links/${linkId}/report`)
      .then((report) => live && setNotes(report))
      .catch((e) => live && setError(e instanceof Error ? e.message : "The notes could not be loaded."));
    return () => {
      live = false;
    };
  }, [linkId]);

  return (
    <Dialog open={linkId !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[88vh] max-w-xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Conversation notes: {candidateName}</DialogTitle>
          <DialogDescription>Facts noted during the assessment session. They never change a grade.</DialogDescription>
        </DialogHeader>
        {error ? (
          <p className="text-sm">{error}</p>
        ) : !notes ? (
          <Skeleton className="h-32 w-full" />
        ) : (
          <div className="space-y-4">
            <p className="text-sm font-semibold">{notes.outcome}</p>
            <p className="text-sm">{notes.summary}</p>
            <List title="Screen and browser" items={notes.findings.screen_browser} />
            <List title="Audio" items={notes.findings.audio} />
            <List title="Answers" items={notes.findings.answer_patterns} />
            <List
              title="During the session"
              items={notes.activity_log.map((row) => `${row.time}: ${row.what_happened}`)}
            />
            <p className="text-sm">{notes.closing}</p>
          </div>
        )}
        {onRecordDecision ? (
          <DialogFooter>
            <Button variant="outline" onClick={onRecordDecision}>
              Record a decision on these notes
            </Button>
          </DialogFooter>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
