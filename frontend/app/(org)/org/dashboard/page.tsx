"use client";

// HR/Recruiter dashboard (FR-10.x), nav-gated by capability `view_dashboard`.

import * as React from "react";

import { DashboardSummaryView } from "@/components/dashboard-summary";
import { LoadingRows } from "@/components/page-primitives";

export default function OrgDashboardPage() {
  // The selector reads `?job=`, which needs a Suspense boundary to prerender.
  return (
    <React.Suspense fallback={<LoadingRows rows={3} label="Loading your dashboard" />}>
      <DashboardSummaryView />
    </React.Suspense>
  );
}
