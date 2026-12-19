"use client";

import * as React from "react";

import { EmptyState } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Textarea } from "@/components/ui/textarea";
import { day } from "@/lib/demo-sim/format";
import { KIND_LABEL, finishedAssessments, isLocked, kindOf, reclassify, type Kind } from "@/lib/demo-sim/provider";
import { useDemo } from "@/lib/demo-sim/store";
import type { Job } from "@/lib/demo-sim/types";
import { companyName } from "@/lib/demo-sim/workspace";
import { DataTable } from "../../_components/data-table";
import { DemoPage } from "../../_components/demo-shell";
import { useRun } from "../../_components/workspace";

function ReclassifyDialog({ job, kind, onClose }: { job: Job; kind: Kind; onClose: () => void }) {
  const { busy, run } = useRun();
  const [reason, setReason] = React.useState("");
  const [checked, setChecked] = React.useState(false);
  const next = KIND_LABEL[kind === "STEM" ? "NON_STEM" : "STEM"];

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!reason.trim()) return;
    if (await run((draft) => reclassify(draft, job.id, reason), { title: "Job reclassified", description: `${job.title} is now ${next}.` })) onClose();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Reclassify this job</DialogTitle>
          <DialogDescription>
            {job.title} is {KIND_LABEL[kind]} now and becomes {next}. The reason is kept in the customer&apos;s activity log.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={save} noValidate className="space-y-4">
          <FormField label="Reason" htmlFor="reclassify-reason" required error={checked && !reason.trim() ? "Enter a reason." : null}>
            <Textarea id="reclassify-reason" rows={3} value={reason} onChange={(event) => setReason(event.target.value)} />
          </FormField>
          <DialogFooter className="gap-2">
            <Button type="button" variant="outline" disabled={busy} onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={busy}>{busy ? "Saving" : "Confirm"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function ClassificationPage() {
  const state = useDemo();
  const [openId, setOpenId] = React.useState<string | null>(null);
  const queue = state.classifications.flatMap((item) => {
    const job = state.jobs.find((row) => row.id === item.jobId);
    return job ? [{ item, job }] : [];
  });
  const target = queue.find(({ job }) => job.id === openId);
  const split = state.companies.map((company) => {
    const ofKind = (kind: Kind) => state.jobs.filter((job) => job.companyId === company.id && kindOf(state, job) === kind);
    const used = (kind: Kind) => ofKind(kind).reduce((sum, job) => sum + finishedAssessments(state, job.id), 0);
    return { key: company.id, cells: [company.name, ofKind("STEM").length, ofKind("NON_STEM").length, used("STEM"), used("NON_STEM")] };
  });

  return (
    <DemoPage title="Classification" description="Jobs the platform was unsure about, and how each sample customer's jobs divide between STEM and Non-STEM.">
      <div className="space-y-8">
        <section className="space-y-3">
          <h2 className="text-subheading font-semibold">Review queue</h2>
          <p className="max-w-prose text-sm">Check each against the actual role. A job is locked once someone has finished its assessment.</p>
          {queue.length === 0 ? (
            <EmptyState title="Nothing to review" description="Every job was classified with confidence." />
          ) : (
            <DataTable
              label="Review queue"
              columns={["Job", "Customer", "Classified as", "Confidence", "Signals", "Created", "Action"]}
              rows={queue.map(({ item, job }) => ({
                key: job.id,
                cells: [
                  job.title,
                  companyName(state, job.companyId),
                  `${KIND_LABEL[item.kind]}${item.overridden ? " (changed by hand)" : ""}`,
                  item.confidence,
                  item.signals.join(", "),
                  day(item.at),
                  isLocked(state, job.id) ? (
                    <Badge key="action" variant="outline">Locked, assessments finished</Badge>
                  ) : (
                    <Button key="action" size="sm" variant="outline" aria-label={`Reclassify ${job.title}`} onClick={() => setOpenId(job.id)}>Reclassify</Button>
                  ),
                ],
              }))}
            />
          )}
        </section>
        <section className="space-y-3">
          <h2 className="text-subheading font-semibold">STEM and Non-STEM by customer</h2>
          <DataTable label="Split by customer" columns={["Customer", "STEM jobs", "Non-STEM jobs", "STEM reports used", "Non-STEM reports used"]} rows={split} />
        </section>
      </div>
      {target ? <ReclassifyDialog job={target.job} kind={target.item.kind} onClose={() => setOpenId(null)} /> : null}
    </DemoPage>
  );
}
