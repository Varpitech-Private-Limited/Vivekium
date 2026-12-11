"use client";

// The waiting screen after the third attempt (P-33). The server's sentence and
// nothing to press: the hiring team decides, and the next heartbeat either
// lifts this or ends the assessment.

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

export const HOLD_TITLE = "Your assessment is paused";

export function HoldOverlay({ message }: { message: string | null }) {
  return (
    <Dialog open={message !== null}>
      <DialogContent
        onEscapeKeyDown={(event) => event.preventDefault()}
        onInteractOutside={(event) => event.preventDefault()}
        className="[&>button]:hidden"
      >
        <DialogHeader>
          <DialogTitle>{HOLD_TITLE}</DialogTitle>
          <DialogDescription>{message}</DialogDescription>
        </DialogHeader>
      </DialogContent>
    </Dialog>
  );
}
