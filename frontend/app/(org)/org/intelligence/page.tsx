"use client";

import * as React from "react";
import Link from "next/link";

import { PageHeader } from "@/components/app-shell";
import { IntelligenceDashboard } from "@/components/intelligence/dashboard";
import { LoadingRows } from "@/components/page-primitives";
import { StageCounts } from "@/components/stage-counts";
import { Button } from "@/components/ui/button";
import { intelligenceSource } from "@/lib/intelligence-api";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";

const CONFIGURATION = "/org/intelligence/configuration";
const jobHref = (id: string) => `/org/jobs/${id}`;

export default function IntelligencePage() {
  const { can } = usePermissions();
  const manages = can(CAP.manageIntelligenceConfiguration);
  return (
    <div>
      <PageHeader
        title="Intelligence Dashboard"
        description="Seven views of your hiring. Open any measure to see how it is worked out."
        actions={
          manages ? (
            <>
              <Button asChild variant="outline"><Link href={CONFIGURATION}>HR Configuration</Link></Button>
              <Button asChild variant="outline"><Link href="/org/intelligence/expenses">Expenses</Link></Button>
            </>
          ) : undefined
        }
      />
      {/* The filters live in the address, which needs a boundary to prerender. */}
      <React.Suspense fallback={<LoadingRows rows={6} label="Loading the dashboard" />}>
        <IntelligenceDashboard
          source={intelligenceSource}
          jobHref={jobHref}
          configurationHref={manages ? CONFIGURATION : undefined}
          funnelExtra={<StageCounts />}
        />
      </React.Suspense>
    </div>
  );
}
