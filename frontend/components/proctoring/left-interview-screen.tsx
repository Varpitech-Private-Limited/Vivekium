"use client";

// The screen after leaving fullscreen, switching tabs or leaving the window
// (owner spec section 7). One sentence, one button back to fullscreen, and
// the interview waits behind it until the page is fullscreen again. The
// clock keeps running and the leaving is noted; nothing here ends the
// interview or warns the candidate (owner, 2026-12-28). It never claims that
// a key or a switch was blocked.

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

export const LEFT_MESSAGE = "You left the conversation screen, and this is noted.";
export const LEFT_TITLE = "Return to your interview";
export const LEFT_RETURN = "Return to fullscreen";
export const LEFT_CLOCK = "The clock keeps running. Your interview continues once you are back in fullscreen.";

export function LeftInterviewScreen({ open, onReturn }: { open: boolean; onReturn: () => void }) {
  return (
    <AlertDialog open={open}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{LEFT_TITLE}</AlertDialogTitle>
          <AlertDialogDescription className="text-ink">{LEFT_MESSAGE}</AlertDialogDescription>
          <p className="text-sm">{LEFT_CLOCK}</p>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogAction onClick={onReturn}>{LEFT_RETURN}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
