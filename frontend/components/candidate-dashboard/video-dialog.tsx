"use client";

/**
 * The player a row's Video button opens. The viewing copy lives in this
 * window's memory only: closing it lets the copy go, and opening it again
 * loads the video again (V-49).
 */

import * as React from "react";

import type { RankedCandidate } from "@/lib/types";
import { AssessmentVideoSection } from "@/components/assessment-video-section";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

export function VideoDialog({
  row,
  canDownload,
  onClose,
}: {
  row: RankedCandidate | null;
  canDownload: boolean;
  onClose: () => void;
}) {
  return (
    <Dialog open={row !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[92vh] max-w-3xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="pr-6">Assessment video, {row?.full_name}</DialogTitle>
          <DialogDescription>
            The video is held only while this window is open. Open it again to load it again.
          </DialogDescription>
        </DialogHeader>
        {row ? (
          <AssessmentVideoSection key={row.link_id} linkId={row.link_id} canDownload={canDownload} player />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
