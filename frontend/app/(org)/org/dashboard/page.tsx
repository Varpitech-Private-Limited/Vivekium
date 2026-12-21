"use client";

// HR/Recruiter dashboard (FR-10.x), nav-gated by capability `view_dashboard`.

import * as React from "react";

import { DashboardSummaryView } from "@/components/dashboard-summary";

export default function OrgDashboardPage() {
  // The selector reads `?job=`, which needs a Suspense boundary to prerender.
  return (
    <React.Suspense fallback={null}>
      <DashboardSummaryView />
    </React.Suspense>
  );
}
