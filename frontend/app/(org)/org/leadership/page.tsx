"use client";

// Leadership Intelligence (owner spec 2026-09-29, section 28), which replaced
// the Drishti page. The screen is `components/leadership-intelligence`; this
// route only mounts it, so a test can render the component without a router.

import * as React from "react";

import { LeadershipIntelligencePage } from "@/components/leadership-intelligence";
import { LoadingRows } from "@/components/page-primitives";

export default function LeadershipPage() {
  // useSearchParams (the role a checklist link names) needs a Suspense boundary.
  return (
    <React.Suspense fallback={<LoadingRows rows={3} label="Loading Leadership Intelligence" />}>
      <LeadershipIntelligencePage />
    </React.Suspense>
  );
}
