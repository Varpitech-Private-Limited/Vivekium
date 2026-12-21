import type { Metadata } from "next";
import { Suspense } from "react";

import { CandidateDashboard } from "@/components/candidate-dashboard/candidate-dashboard";
import { LoadingRows } from "@/components/page-primitives";

/**
 * The Candidates page, at `/org/candidates`: the ONE candidate dashboard
 * (owner, 2026-12-21). A job selector chooses whose candidates show
 * (`?job=<id>`), and every candidate action for that job lives here.
 */
export const metadata: Metadata = {
  // No site name here: `app/layout.tsx` sets the title template.
  title: "Candidates",
  description:
    "Every candidate for the job you choose, with their AI Match, stage, resume and reports.",
};

export default function CandidatesPage() {
  // The selector reads `?job=`, which needs a Suspense boundary to prerender.
  return (
    <Suspense fallback={<LoadingRows rows={3} label="Loading your jobs" />}>
      <CandidateDashboard />
    </Suspense>
  );
}
