"use client";

// The live warning, in the server's words.
//
// The candidate cannot answer while it is open. The server measures the hold
// from the moment it issued the warning until the candidate acknowledges it
// (`POST /proctoring/sessions/{id}/warnings/ack`, capped on the server). The
// message is composed there and says which warning this is; the client never
// writes warning text and never counts warnings. A warning for leaving
// fullscreen or the window is shown as the leaving screen instead.

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

export const WARNING_TITLE = "Please read this before you carry on";
export const WARNING_ACKNOWLEDGE = "I understand";

export function WarningModal({
  message,
  onAcknowledge,
}: {
  /** Null when no warning is open. */
  message: string | null;
  onAcknowledge: () => void;
}) {
  const open = message !== null;
  return (
    <AlertDialog open={open}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{WARNING_TITLE}</AlertDialogTitle>
          <AlertDialogDescription className="text-ink">{message}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogAction onClick={onAcknowledge}>{WARNING_ACKNOWLEDGE}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
