"use client";

// What became of an offer, and later of the joiner. Each is a dated fact the
// Intelligence Dashboard counts from, so the day is asked for, never assumed
// to be the day somebody clicked.

import * as React from "react";

import { SelectField } from "@/components/intelligence/schema-fields";
import { useSubmit } from "@/components/intelligence/use-submit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { apiPost } from "@/lib/api";
import { said } from "@/lib/intelligence-api";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";

type OfferEvent = "accepted" | "declined" | "withdrawn" | "joined";
const EVENTS: { value: OfferEvent; label: string; date: string }[] = [
  { value: "accepted", label: "The candidate accepted", date: "Accepted on" },
  { value: "declined", label: "The candidate declined", date: "Declined on" },
  { value: "withdrawn", label: "We withdrew the offer", date: "Withdrawn on" },
  { value: "joined", label: "The candidate joined", date: "Joined on" },
];

/** Today where the reader is, as a date field holds it. */
function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

function dateProblem(on: string): string | null {
  if (!on) return "Choose the day.";
  return on > today() ? "This day has not come yet." : null;
}

export function OfferDialog({
  linkId,
  candidateName,
  initial,
  onClose,
  onChanged,
}: {
  linkId: string;
  candidateName: string;
  initial: OfferEvent;
  onClose: () => void;
  onChanged?: () => void;
}) {
  const [event, setEvent] = React.useState<OfferEvent>(initial);
  const [on, setOn] = React.useState("");
  const [reason, setReason] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const { busy, submit } = useSubmit();
  const { toast } = useToast();
  const ended = event === "declined" || event === "withdrawn";
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Offer outcome, {candidateName}</DialogTitle>
          <DialogDescription>Record what happened and the day it happened.</DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <FormField label="What happened" htmlFor="offer-event" required>
            <SelectField id="offer-event" label="What happened" value={event} options={EVENTS} onChange={(next) => setEvent(next as OfferEvent)} />
          </FormField>
          <FormField label={EVENTS.find((item) => item.value === event)!.date} htmlFor="offer-on" required error={error}>
            <Input id="offer-on" type="date" max={today()} value={on} onChange={(change) => setOn(change.target.value)} />
          </FormField>
          {ended ? (
            <FormField label="Reason" htmlFor="offer-reason" hint="Internal. The candidate never sees it.">
              <Textarea id="offer-reason" rows={3} value={reason} onChange={(change) => setReason(change.target.value)} />
            </FormField>
          ) : null}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={busy}>Cancel</Button>
          <Button
            disabled={busy}
            onClick={() => {
              const problem = dateProblem(on);
              setError(problem);
              if (problem) return document.getElementById("offer-on")?.focus();
              void submit("The outcome was not recorded", async () => {
                await said(apiPost(`/intelligence/applications/${linkId}/offer`, { event, on, ...(ended && reason.trim() ? { reason: reason.trim() } : {}) }));
                toast({ title: "Offer outcome recorded" });
                onClose();
                onChanged?.();
              });
            }}
          >
            {busy ? "Saving" : "Record outcome"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Early attrition is counted from this. Only HR's own entry can supply it. */
export function JoinerExit({ linkId, candidateName, onChanged }: { linkId: string; candidateName: string; onChanged?: () => void }) {
  const { can } = usePermissions();
  const [open, setOpen] = React.useState(false);
  const [on, setOn] = React.useState("");
  const [source, setSource] = React.useState("");
  const [errors, setErrors] = React.useState<{ on?: string | null; source?: string | null }>({});
  const { busy, submit } = useSubmit();
  const { toast } = useToast();
  if (!can(CAP.manageIntelligenceConfiguration)) return null;
  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>Record exit</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Record exit, {candidateName}</DialogTitle>
            <DialogDescription>Only when this joiner has left the company. It counts towards early attrition.</DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <FormField label="Last working day" htmlFor="exit-on" required error={errors.on}>
              <Input id="exit-on" type="date" max={today()} value={on} onChange={(change) => setOn(change.target.value)} />
            </FormField>
            <FormField label="Where this is recorded" htmlFor="exit-source" required error={errors.source} hint="For example the HR system or the exit letter.">
              <Input id="exit-source" value={source} onChange={(change) => setSource(change.target.value)} />
            </FormField>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)} disabled={busy}>Cancel</Button>
            <Button
              disabled={busy}
              onClick={() => {
                const found = { on: dateProblem(on), source: source.trim() ? null : "Say where this is recorded." };
                setErrors(found);
                if (found.on || found.source) return;
                void submit("The exit was not recorded", async () => {
                  await said(apiPost(`/intelligence/applications/${linkId}/outcome`, { exited_on: on, source: source.trim() }));
                  toast({ title: "Exit recorded" });
                  setOpen(false);
                  onChanged?.();
                });
              }}
            >
              {busy ? "Saving" : "Record exit"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
