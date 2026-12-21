"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import { useSubmit } from "./use-submit";

/** An act that keeps its record and needs a reason: voiding a cost, cancelling a position. */
export function ReasonDialog({
  title,
  description,
  confirmLabel,
  failure,
  onConfirm,
  onClose,
}: {
  title: string;
  description: string;
  confirmLabel: string;
  failure: string;
  onConfirm: (reason: string) => Promise<void>;
  onClose: () => void;
}) {
  const [reason, setReason] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const { busy, submit } = useSubmit();
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <FormField label="Reason" htmlFor="act-reason" required error={error}>
          <Textarea id="act-reason" rows={3} value={reason} onChange={(event) => setReason(event.target.value)} />
        </FormField>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={busy}>Go back</Button>
          <Button
            disabled={busy}
            onClick={() => {
              if (!reason.trim()) return setError("Give a reason.");
              setError(null);
              void submit(failure, () => onConfirm(reason.trim()));
            }}
          >
            {busy ? "Saving" : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
