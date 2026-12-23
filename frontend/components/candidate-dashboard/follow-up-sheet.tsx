"use client";

/** Messages or the background check for one candidate, from a row's menu. */

import * as React from "react";

import { CandidateCasePanel, type CandidateCaseTab } from "@/components/candidate-case-panel";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import type { RankedCandidate } from "@/lib/types";

export interface FollowUp {
  row: RankedCandidate;
  tab: CandidateCaseTab;
}

export function FollowUpSheet({
  followUp,
  can,
  onClose,
}: {
  followUp: FollowUp | null;
  can: (capability: string) => boolean;
  onClose: () => void;
}) {
  return (
    <Sheet open={followUp !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-2xl">
        <SheetHeader>
          <SheetTitle className="pr-6">{followUp?.row.full_name}</SheetTitle>
          <SheetDescription>Messages, background verification and projects.</SheetDescription>
        </SheetHeader>
        {followUp ? (
          <div className="mt-4">
            <CandidateCasePanel
              candidateId={followUp.row.candidate_id}
              candidateName={followUp.row.full_name}
              can={can}
              initialTab={followUp.tab}
            />
          </div>
        ) : null}
      </SheetContent>
    </Sheet>
  );
}
