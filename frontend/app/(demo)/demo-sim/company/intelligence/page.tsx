"use client";

import * as React from "react";
import Link from "next/link";

import { IntelligenceDashboard } from "@/components/intelligence/dashboard";
import { Button } from "@/components/ui/button";
import { demoIntelligence } from "@/lib/demo-sim/intelligence";
import { CompanyPage, useWorkspace } from "../../_components/workspace";

const ROOT = "/demo-sim/company";

export default function IntelligencePage() {
  const { can } = useWorkspace();
  const manages = can("manage_intelligence_configuration");
  return (
    <CompanyPage
      title="Intelligence Dashboard"
      needs={["view_intelligence_dashboards"]}
      description="Seven views of hiring. Every result is sample data and stays the same whatever you filter by."
      actions={
        manages ? (
          <>
            <Button asChild variant="outline"><Link href={`${ROOT}/intelligence/configuration`}>HR Configuration</Link></Button>
            <Button asChild variant="outline"><Link href={`${ROOT}/intelligence/expenses`}>Expenses</Link></Button>
          </>
        ) : null
      }
    >
      <React.Suspense>
        <IntelligenceDashboard
          source={demoIntelligence}
          jobHref={(id) => `${ROOT}/jobs/${id}`}
          configurationHref={manages ? `${ROOT}/intelligence/configuration` : undefined}
        />
      </React.Suspense>
    </CompanyPage>
  );
}
