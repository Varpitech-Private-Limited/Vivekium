"use client";

import * as React from "react";
import Link from "next/link";

import { PageHeader } from "@/components/app-shell";
import { ErrorState, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";

/** The frame of the two data-entry pages, for the people who enter the data. */
export function ManageIntelligencePage({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  const { can, loading } = usePermissions();
  return (
    <div>
      <PageHeader
        title={title}
        description={description}
        actions={<Button asChild variant="outline"><Link href="/org/intelligence">Intelligence Dashboard</Link></Button>}
      />
      {loading ? (
        <LoadingRows rows={4} label="Checking your access" />
      ) : can(CAP.manageIntelligenceConfiguration) ? (
        children
      ) : (
        <ErrorState title={`${title} is not part of your access`} description="HR keeps this up to date for the company." />
      )}
    </div>
  );
}
