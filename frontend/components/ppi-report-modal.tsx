"use client";

// The V-HINT Analysis in a dialog, opened from the job's candidate table. V-HINT
// Analysis is the document; Tatva Assessment is the process that produces it.
//
// The file, the component and the backend route still say "ppi": the name is
// in links already issued and in stored traces. No reader sees it.
//
// The report is immutable: no edit or delete control exists here, and the
// server refuses both.
import dynamic from "next/dynamic";

import { LoadingText } from "@/components/page-primitives";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

// Only needed once a recruiter opens a report.
const VHintReportScreen = dynamic(
  () => import("@/components/vhint/report-screen").then((module) => module.VHintReportScreen),
  { loading: () => <LoadingText lines={12} label="Loading the report" /> }
);

export function PPIReportModal({
  open,
  onOpenChange,
  linkId,
  candidateName,
  jobTitle,
  can,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  linkId: string | null;
  candidateName: string;
  jobTitle?: string | null;
  /** What the reader may do on this job: reading a report is not downloading it. */
  can: (capability: string) => boolean;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[94vh] max-w-7xl grid-cols-[minmax(0,1fr)] overflow-y-auto p-4 sm:p-6">
        <DialogHeader className="pr-8">
          <DialogTitle>V-HINT Analysis</DialogTitle>
          <DialogDescription>
            {candidateName}
            {jobTitle ? `, ${jobTitle}` : ""}. A permanent record: it cannot be edited or deleted.
          </DialogDescription>
        </DialogHeader>
        {open && linkId ? <VHintReportScreen linkId={linkId} can={can} inDialog /> : null}
      </DialogContent>
    </Dialog>
  );
}
